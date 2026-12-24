# Version Redis — vérifier que Python parle à Redis

Avant d'écrire `redis/serveur.py`, on vérifie à la main que Python sait lire et écrire dans Redis, le « cahier central » partagé par les serveurs A et B.

## Prérequis

1. Redis tourne dans Docker :
   ```bash
   cd redis && docker compose up -d && cd ..
   ```
2. L'environnement virtuel est activé, avec la bibliothèque `redis` installée :
   ```bash
   source redis/.venv/bin/activate     # l'invite affiche (.venv)
   pip install redis                   # une seule fois
   ```

## Le test

Dans le terminal `(.venv)`, lance `python3`, puis tape :

```python
import redis
r = redis.Redis(host="127.0.0.1", port=6379, decode_responses=True)
r.ping()
r.set("ticket:42", 1)
r.exists("ticket:42")
r.exists("ticket:99")
r.keys("ticket:*")
exit()
```

## Ce que fait chaque ligne

| Ligne Python | Commande Redis équivalente | Résultat attendu | Au fast-food |
| --- | --- | --- | --- |
| `import redis` | — | (rien) | le cuisinier prend l'outil pour lire le cahier |
| `redis.Redis(host="127.0.0.1", port=6379, decode_responses=True)` | se connecter | (rien) | il s'approche du cahier central |
| `r.ping()` | `PING` | `True` | « Le cahier est-il là ? » Oui |
| `r.set("ticket:42", 1)` | `SET ticket:42 1` | `True` | il inscrit le ticket n°42 |
| `r.exists("ticket:42")` | `EXISTS ticket:42` | `1` | « Le n°42 est-il inscrit ? » Oui |
| `r.exists("ticket:99")` | `EXISTS ticket:99` | `0` | ticket inconnu : nouveau client |
| `r.keys("ticket:*")` | `KEYS ticket:*` | `['ticket:42', ...]` | relire tous les numéros inscrits |

- `host="127.0.0.1", port=6379` : l'adresse de Redis, celle ouverte par `docker-compose.yml`.
- `decode_responses=True` : Redis renvoie du texte (`'ticket:42'`) au lieu d'octets (`b'ticket:42'`).
- La valeur `1` ne sert à rien : Redis exige une valeur, mais seule l'existence de la clé compte.

## Le lien avec le serveur

Ce sont les deux seules opérations dont le serveur a besoin. Elles remplacent le carnet en mémoire de la version sticky :

| `sticky/serveur.py` (carnet en mémoire) | `redis/serveur.py` (cahier central) |
| --- | --- |
| `ticket not in carnet` | `not r.exists(f"ticket:{ticket}")` |
| `carnet[ticket] = []` | `r.set(f"ticket:{ticket}", 1)` |

## En cas d'erreur

| Message | Cause | Solution |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'redis'` | le `.venv` n'est pas activé, ou `redis` pas installé | `source redis/.venv/bin/activate` puis `pip install redis` |
| `ConnectionError: Error 111 ... Connection refused` | Redis ne tourne pas | `cd redis && docker compose up -d` |
