import sys 
from http.server import BaseHTTPRequestHandler , HTTPServer
from http.cookies import SimpleCookie
import uuid

NOM = sys.argv[1]
PORT = int(sys.argv[2])

carnet = {}

class Serveur(BaseHTTPRequestHandler): 
    def do_GET(self):
        cookies = SimpleCookie(self.headers.get("Cookie"))
        print(f"Le cookie correspondant : {cookies}")

        ticket = cookies["TICKET"].value if "TICKET" in cookies else None
        print(f"Le cookie correspondant : {ticket}")

        # Ce ticket est-il dans MON carnet ?
        nouveau = ticket not in carnet
        if nouveau:
            ticket = uuid.uuid4().hex[:8]   # Créé une valeur au hasard et prend les 8 premiers caractères
            carnet[ticket] = []             # Met le ticket en mode clé et en valeur , une liste vide , ratsy be le syntaxe 

        corps = (
            f"Serveur  : {NOM}\n"
            f"Ticket   : {ticket}\n"
            f"Accueil  : {'Nouveau client' if nouveau else 'Je vous reconnais'}\n"
        )

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        if nouveau:
            # On donne le ticket au nouveau client : il le renverra à chaque requête
            self.send_header("Set-Cookie", f"TICKET={ticket}; Path=/")
        self.end_headers()
        self.wfile.write(corps.encode())
print(f"Le serveur {NOM} prend son service sur le port {PORT}")
HTTPServer(("127.0.0.1", PORT), Serveur).serve_forever()