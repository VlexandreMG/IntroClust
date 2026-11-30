<!-- Lancer un serveur  -->
python3 -m http.server 8081 --directory "./serveur A" &

<!-- Lancer la replication -->
```docker
    docker compose up -d
    docker compose logs replica-setup
```