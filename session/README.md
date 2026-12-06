# Scénario 3 — Sessions et backend dédié par utilisateur

Cette démonstration lance un backend Docker distinct à la première connexion de chaque utilisateur. Une session HTTP identifie l'utilisateur ; son backend lit et écrit ses données dans un volume Docker dédié. Le control plane garde les sessions dans SQLite.

## Démarrer sous WSL

```bash
cd /mnt/d/My_docs/Mr_Naina/clustering/IntroClust/session
docker compose up --build -d
docker compose ps
```

L'API de démonstration est disponible sur `http://localhost:8085` et sa documentation Swagger sur `http://localhost:8085/docs`.

Les comptes locaux sont définis dans `.env` : `alice/alice123` et `bob/bob123`. Ils ne sont que des identifiants d'exemple.

## Tester deux sessions isolées

Ouvre deux terminaux WSL. Les fichiers de cookies `alice.cookies` et `bob.cookies` représentent deux navigateurs/sessions distincts.

### Terminal 1 — Alice

```bash
curl -i -c alice.cookies -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"alice123"}' \
  http://localhost:8085/login

curl -b alice.cookies http://localhost:8085/api/me

curl -i -b alice.cookies -H 'Content-Type: application/json' \
  -X PUT -d '{"favorite_color":"blue","city":"Nairobi"}' \
  http://localhost:8085/api/data

curl -b alice.cookies http://localhost:8085/api/data
```

La réponse de `/api/me` doit indiquer un conteneur `user-backend-…` et un volume `user-data-…` propres à Alice.

### Terminal 2 — Bob

```bash
curl -i -c bob.cookies -H 'Content-Type: application/json' \
  -d '{"username":"bob","password":"bob123"}' \
  http://localhost:8085/login

curl -b bob.cookies http://localhost:8085/api/me
curl -b bob.cookies http://localhost:8085/api/data

curl -i -b bob.cookies -H 'Content-Type: application/json' \
  -X PUT -d '{"favorite_color":"green","city":"Mombasa"}' \
  http://localhost:8085/api/data
```

Bob doit avoir un backend et un volume différents ; sa première lecture doit retourner `data: null`, et non les données d'Alice.

### Vérifier la persistance

Supprime uniquement le conteneur backend d'Alice (pas son volume) :

```bash
ALICE_BACKEND=$(curl -s -b alice.cookies http://localhost:8085/api/me | python3 -c 'import json,sys; print(json.load(sys.stdin)["backend"])')
docker rm -f "$ALICE_BACKEND"
curl -b alice.cookies http://localhost:8085/api/data
```

Le control plane doit recréer le backend en réutilisant le volume d'Alice ; ses données doivent toujours être présentes.

Pour fermer une session sans supprimer le backend ni ses données :

```bash
curl -i -b alice.cookies -X POST http://localhost:8085/logout
```

## Arrêt et nettoyage

`docker compose down` arrête le control plane, mais les backends utilisateurs et leurs volumes persistent volontairement. Pour tout supprimer dans cet environnement de démonstration :

```bash
docker ps -aq --filter label=introclust.kind=user-backend | xargs -r docker rm -f
docker volume ls -q --filter label=introclust.kind=user-data | xargs -r docker volume rm
docker compose down -v
```

## Limites de la démo

- Les comptes et mots de passe sont uniquement prévus pour un exercice local.
- Le control plane monte `/var/run/docker.sock` pour créer les backends ; son accès donne des privilèges élevés sur le moteur Docker. Ne publie pas cette API telle quelle.
- Les sessions expirent après 8 heures. Elles sont stockées dans un volume SQLite ; les données utilisateur restent dans un volume distinct par utilisateur.
- Ce prototype n'implémente pas de TLS, de protection CSRF, de gestion de mots de passe de production, ni de suppression automatique des ressources utilisateurs.
