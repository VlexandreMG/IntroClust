# Squelette de `serveur.py` — le serveur du restaurant

## Vue d'ensemble

`sticky/serveur.py` tient en 4 blocs : les imports, la configuration, la fiche de poste (la classe `Serveur`) et la prise de service. Le même fichier sert pour le serveur A et le serveur B ; seuls le nom et le port changent au lancement.

| Bloc | Lignes de code | Au restaurant |
| --- | --- | --- |
| 1. Imports | `import sys` + `from http.server import ...` | les outils que le serveur emporte en salle |
| 2. Configuration | `NOM = sys.argv[1]`, `PORT = int(sys.argv[2])` | le badge (son nom) et sa place dans la salle |
| 3. Classe `Serveur` + `do_GET` | `class Serveur(BaseHTTPRequestHandler)` | la fiche de poste : quoi faire quand un client lève la main |
| 4. Démarrage | `HTTPServer(...).serve_forever()` | le serveur prend son service et attend les clients |

L'hôte d'accueil (HAProxy) n'apparaît pas dans ce fichier : il viendra se placer devant A et B à une étape suivante.

## Bloc 1 — Les imports

Trois outils, tous fournis avec Python : rien à installer avec `pip`.

```python
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
```

| Outil | Rôle | Au restaurant |
| --- | --- | --- |
| `sys` | lit les arguments donnés au lancement (`sys.argv`) | lire le badge que le patron a remis au serveur |
| `BaseHTTPRequestHandler` | le modèle de base pour répondre à une requête HTTP | la fiche de poste vierge, qu'on complète |
| `HTTPServer` | écoute sur un port et passe chaque requête au handler | la salle, avec la place où le serveur attend |

## Bloc 2 — La configuration

Le nom et le port sont lus sur la ligne de commande : un seul fichier suffit pour A et pour B.

```python
NOM = sys.argv[1]          # le nom du serveur : "A" ou "B"
PORT = int(sys.argv[2])    # sa place dans la salle : 8081 ou 8082
```

`sys.argv` est la liste des mots tapés au lancement :

| Commande | `sys.argv[0]` | `sys.argv[1]` → `NOM` | `sys.argv[2]` → `PORT` |
| --- | --- | --- | --- |
| `python3 sticky/serveur.py A 8081` | `sticky/serveur.py` | `A` | `8081` |
| `python3 sticky/serveur.py B 8082` | `sticky/serveur.py` | `B` | `8082` |

`int(...)` est nécessaire : tout ce qui arrive par la ligne de commande est du texte, et le port doit être un nombre. Les ports 8081 et 8082 sont ceux que [`haproxy.cfg`](../haproxy.cfg) connaît déjà.

## Bloc 3 — La fiche de poste : la classe `Serveur`

`do_GET` ne lance aucune requête : il est appelé quand une requête GET arrive, et il fabrique la **réponse** HTTP.

```python
class Serveur(BaseHTTPRequestHandler):
    def do_GET(self):
        corps = f"Bonjour, je suis le serveur {NOM}\n"

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(corps.encode())
```

- `class Serveur(BaseHTTPRequestHandler)` : on part de la fiche de poste vierge et on ajoute nos consignes.
- `do_GET` : le nom est imposé. Python appelle `do_` + la méthode HTTP reçue (`GET` → `do_GET`, `POST` → `do_POST`).
- `self` : l'objet qui représente la requête en cours. Python en crée un nouveau à chaque client.

Chaque ligne écrit un morceau de la réponse, toujours dans cet ordre :

| Ligne | Partie de la réponse HTTP | Au restaurant |
| --- | --- | --- |
| `self.send_response(200)` | ligne de statut `HTTP/1.0 200 OK` | « Oui, je vous écoute » |
| `self.send_header("Content-Type", ...)` | un en-tête : le type du contenu | « Je vous réponds en texte » |
| `self.end_headers()` | la ligne vide qui ferme les en-têtes | le serveur a fini les présentations |
| `self.wfile.write(corps.encode())` | le corps, le message lui-même | ce que le serveur dit au client |

`.encode()` transforme le texte Python en octets, la seule chose qu'on peut envoyer sur le réseau. Inverser l'ordre (un en-tête après `end_headers`) casse la réponse.

## Bloc 4 — La prise de service

La dernière ligne ouvre le port et attend les clients, sans jamais s'arrêter.

```python
print(f"Le serveur {NOM} prend son service sur le port {PORT}")
HTTPServer(("127.0.0.1", PORT), Serveur).serve_forever()
```

| Morceau | Rôle | Au restaurant |
| --- | --- | --- |
| `("127.0.0.1", PORT)` | l'adresse et le port où écouter | la place du serveur dans la salle |
| `Serveur` | la classe à utiliser pour chaque requête | la fiche de poste qu'il applique |
| `.serve_forever()` | une boucle infinie : attendre, répondre, recommencer | il reste en service jusqu'à la fermeture |

`127.0.0.1` veut dire « cette machine seulement » : un autre ordinateur ne peut pas joindre ce serveur directement, seul HAProxy, sur la même machine, le pourra. Le service s'arrête avec `Ctrl+C`.

La classe est passée **sans parenthèses** (`Serveur`, pas `Serveur()`) : c'est `HTTPServer` qui en crée une nouvelle à chaque requête.

## Le trajet d'une requête

Un `curl http://127.0.0.1:8081/` déclenche, dans l'ordre :

1. `curl` envoie la **requête** sur le port 8081 : le client lève la main.
2. `HTTPServer`, qui attendait grâce à `serve_forever()`, la reçoit.
3. Il crée un objet `Serveur` et voit que la méthode est `GET` : il appelle `do_GET`.
4. `do_GET` écrit la **réponse** : statut, en-têtes, ligne vide, corps.
5. `curl` affiche le corps ; `HTTPServer` retourne attendre le client suivant.

La requête, envoyée par `curl` :

```http
GET / HTTP/1.1
Host: 127.0.0.1:8081
User-Agent: curl/8.x
```

La réponse, fabriquée par `do_GET` :

```http
HTTP/1.0 200 OK
Server: BaseHTTP/0.6 Python/3.x
Date: ...
Content-Type: text/plain; charset=utf-8

Bonjour, je suis le serveur A
```

`Server` et `Date` sont ajoutés automatiquement par Python. Pour voir les deux de ses propres yeux : `curl -v http://127.0.0.1:8081/` (lignes `>` = requête, lignes `<` = réponse).

## Lancer, tester, et la suite

Deux terminaux suffisent : l'un fait tourner le serveur, l'autre joue le client.

```bash
# Terminal 1 : le serveur A prend son service
python3 sticky/serveur.py A 8081

# Terminal 2 : un client lève la main
curl http://127.0.0.1:8081/
```

Résultat attendu : `Bonjour, je suis le serveur A`.

Au morceau 2, le squelette reste le même ; on ajoute dans `do_GET` :

- un **carnet de poche** : un dictionnaire `carnet = {}` qui garde la commande de chaque client, dans la mémoire de ce serveur seulement ;
- la lecture du **ticket** que montre le client : l'en-tête `Cookie:` de la requête ;
- la remise d'un ticket au nouveau client : l'en-tête `Set-Cookie:` de la réponse, envoyé avec `send_header` avant `end_headers`.
