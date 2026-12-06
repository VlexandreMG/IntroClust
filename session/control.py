import hashlib
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import docker
import httpx
from docker.errors import APIError, DockerException, NotFound
from fastapi import Body, Cookie, FastAPI, HTTPException, Response
from pydantic import BaseModel

SESSION_DB = Path(os.environ.get("SESSION_DB", "/control-data/sessions.db"))
SESSION_TTL = int(os.environ.get("SESSION_TTL_SECONDS", "28800"))
BACKEND_IMAGE = os.environ.get("BACKEND_IMAGE", "introclust-session:local")
DOCKER_NETWORK = os.environ.get("DOCKER_NETWORK", "session-network")
SESSION_COOKIE = "introclust_session"


def load_demo_users() -> dict[str, str]:
    raw_users = os.environ.get("DEMO_USERS", "")
    users: dict[str, str] = {}
    for item in raw_users.split(","):
        if not item.strip():
            continue
        username, separator, password = item.partition(":")
        if not separator or not username or not password:
            raise RuntimeError("DEMO_USERS must use username:password pairs separated by commas")
        users[username] = password
    if not users:
        raise RuntimeError("Set at least one local demo account in DEMO_USERS")
    return users


DEMO_USERS = load_demo_users()
docker_client = docker.from_env()


class Credentials(BaseModel):
    username: str
    password: str


@asynccontextmanager
async def lifespan(_: FastAPI):
    SESSION_DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(SESSION_DB) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS sessions ("
            "token TEXT PRIMARY KEY, username TEXT NOT NULL, expires_at INTEGER NOT NULL)"
        )
        connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (int(time.time()),))
    yield
    docker_client.close()


app = FastAPI(title="Sessions utilisateurs — IntroClust", lifespan=lifespan)


def get_username(token: str | None) -> str:
    if not token:
        raise HTTPException(status_code=401, detail="Connectez-vous d'abord")
    with sqlite3.connect(SESSION_DB) as connection:
        row = connection.execute(
            "SELECT username, expires_at FROM sessions WHERE token = ?", (token,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="Session invalide")
        username, expires_at = row
        if expires_at <= int(time.time()):
            connection.execute("DELETE FROM sessions WHERE token = ?", (token,))
            raise HTTPException(status_code=401, detail="Session expirée")
    return str(username)


def user_key(username: str) -> str:
    return hashlib.sha256(username.encode("utf-8")).hexdigest()[:16]


def ensure_user_backend(username: str) -> tuple[str, str]:
    key = user_key(username)
    container_name = f"user-backend-{key}"
    volume_name = f"user-data-{key}"
    try:
        volume = docker_client.volumes.get(volume_name)
    except NotFound:
        volume = docker_client.volumes.create(
            name=volume_name,
            labels={"introclust.user": username, "introclust.kind": "user-data"},
        )

    try:
        container = docker_client.containers.get(container_name)
        container.reload()
        if container.status != "running":
            container.start()
    except NotFound:
        container = docker_client.containers.run(
            BACKEND_IMAGE,
            name=container_name,
            command=[
                "uvicorn",
                "backend:app",
                "--host",
                "0.0.0.0",
                "--port",
                "8000",
            ],
            detach=True,
            network=DOCKER_NETWORK,
            volumes={volume.name: {"bind": "/data", "mode": "rw"}},
            environment={"USER_ID": username},
            labels={"introclust.user": username, "introclust.kind": "user-backend"},
            restart_policy={"Name": "unless-stopped"},
        )

    return container_name, volume_name


async def backend_request(username: str, method: str, path: str, body: Any = None) -> Any:
    container_name, _ = ensure_user_backend(username)
    url = f"http://{container_name}:8000{path}"
    for attempt in range(15):
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                result = await client.request(method, url, json=body)
            result.raise_for_status()
            return result.json()
        except (httpx.HTTPError, DockerException, APIError) as exc:
            if attempt == 14:
                raise HTTPException(status_code=502, detail="Backend utilisateur indisponible") from exc
            # A newly created container needs a short moment before its HTTP server is ready.
            import asyncio

            await asyncio.sleep(0.2)


@app.get("/healthz")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/login")
def login(credentials: Credentials, response: Response) -> dict[str, str]:
    expected = DEMO_USERS.get(credentials.username)
    if expected is None or not secrets.compare_digest(credentials.password, expected):
        raise HTTPException(status_code=401, detail="Identifiants invalides")

    token = secrets.token_urlsafe(32)
    expires_at = int(time.time()) + SESSION_TTL
    with sqlite3.connect(SESSION_DB) as connection:
        connection.execute(
            "INSERT INTO sessions(token, username, expires_at) VALUES (?, ?, ?)",
            (token, credentials.username, expires_at),
        )

    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL,
        path="/",
    )
    return {"message": "Session ouverte", "username": credentials.username}


@app.post("/logout")
def logout(response: Response, token: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict[str, str]:
    if token:
        with sqlite3.connect(SESSION_DB) as connection:
            connection.execute("DELETE FROM sessions WHERE token = ?", (token,))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"message": "Session fermée"}


@app.get("/api/me")
async def me(token: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict[str, str]:
    username = get_username(token)
    container_name, volume_name = ensure_user_backend(username)
    return {
        "username": username,
        "backend": container_name,
        "persistent_volume": volume_name,
    }


@app.get("/api/data")
async def read_data(token: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> Any:
    username = get_username(token)
    return await backend_request(username, "GET", "/data")


@app.put("/api/data")
async def write_data(
    payload: dict[str, Any] = Body(...),
    token: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> Any:
    username = get_username(token)
    return await backend_request(username, "PUT", "/data", payload)
