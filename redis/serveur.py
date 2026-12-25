import sys 
from http.server import BaseHTTPRequestHandler , HTTPServer
from http.cookies import SimpleCookie
import uuid
import redis

NOM = sys.argv[1]
PORT = int(sys.argv[2])

# Le CAHIER CENTRAL : partagé par tous les serveurs (A, B...), hors de leur mémoire.
cahier = redis.Redis(host="127.0.0.1", port=6379, decode_responses=True)

class Serveur(BaseHTTPRequestHandler): 
    def do_GET(self):
        cookies = SimpleCookie(self.headers.get("Cookie"))
        print(f"Le cookie correspondant : {cookies}")

        ticket = cookies["TICKET"].value if "TICKET" in cookies else None
        print(f"Le cookie correspondant : {ticket}")

        # Ce ticket est-il dans le CAHIER CENTRAL ?
        if ticket is None:
            # Le client n'a montré aucun ticket
            nouveau = True
        elif cahier.exists(f"ticket:{ticket}"):
            # Le ticket est inscrit dans le cahier : on connaît ce client
            nouveau = False
        else:
            # Le ticket n'est pas dans le cahier (faux, ou trop ancien)
            nouveau = True
        if nouveau:
            ticket = uuid.uuid4().hex[:8]   # Créé une valeur au hasard et prend les 8 premiers caractères
            cahier.set(f"ticket:{ticket}", 1)   # on l'inscrit dans le cahier central

        corps = (
            f"Serveur  : {NOM}\n"
            f"Ticket   : {ticket}\n"
            f"Accueil  : {'Nouveau client' if nouveau else 'Je vous reconnais'}\n"
        )

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        if nouveau:
            
            self.send_header("Set-Cookie", f"TICKET={ticket}; Path=/")
        self.end_headers()# On donne le ticket au nouveau client : il le renverra à chaque requête
        self.wfile.write(corps.encode())
print(f"Le serveur {NOM} prend son service sur le port {PORT}")
HTTPServer(("127.0.0.1", PORT), Serveur).serve_forever()