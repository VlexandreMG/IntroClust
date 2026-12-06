import json
import os
import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException

app = FastAPI(title="Backend utilisateur", docs_url=None, redoc_url=None)
DATA_FILE = Path("/data/state.json")
USER_ID = os.environ.get("USER_ID", "unknown")


@app.get("/healthz")
def health() -> dict[str, str]:
    return {"status": "ok", "user_id": USER_ID}


@app.get("/data")
def read_data() -> dict[str, Any]:
    if not DATA_FILE.exists():
        return {"user_id": USER_ID, "data": None}
    try:
        value = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail="Stored user data is unreadable") from exc
    return {"user_id": USER_ID, "data": value}


@app.put("/data")
def write_data(value: dict[str, Any]) -> dict[str, Any]:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=DATA_FILE.parent, delete=False
        ) as temporary_file:
            json.dump(value, temporary_file, ensure_ascii=False)
            temporary_name = temporary_file.name
        os.replace(temporary_name, DATA_FILE)
    except OSError as exc:
        if temporary_name:
            Path(temporary_name).unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Could not persist user data") from exc
    return {"user_id": USER_ID, "data": value, "saved": True}
