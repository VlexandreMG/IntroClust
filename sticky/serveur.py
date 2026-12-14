import sys 
from http.server import BaseHTTPRequestHandler , HTTPServer
from http.cookies import SimpleCookie

NOM = sys.argv[1]
PORT = int(sys.argv[2])

carnet = {}

class Serveur(BaseHTTPRequestHandler): 
    def do_GET(self):
        corps = f"Bonjour , je suis le serveur {NOM}\n"
        
        cookies = SimpleCookie(self.headers.get("Cookie"))
        print(f"Le cookie correspondant : {cookies}")

        ticket = cookies["TICKET"].value if "TICKET" in cookies else None
        print(f"Le cookie correspondant : {ticket}")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(corps.encode())
print(f"Le serveur {NOM} prend son service sur le port {PORT}")
HTTPServer(("127.0.0.1", PORT), Serveur).serve_forever()