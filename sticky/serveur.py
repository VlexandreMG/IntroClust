import sys 
from http.server import BaseHTTPRequestHandler , HTTPServer

NOM = sys.argv[1]
PORT = int(sys.argv[2])

carnet = {}

class Serveur(BaseHTTPRequestHandler): 
    def do_GET(self):
        corps = f"Bonjour , je suis le serveur {NOM}\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(corps.encode())
print(f"Le serveur {NOM} prend son service sur le port {PORT}")
HTTPServer(("127.0.0.1", PORT), Serveur).serve_forever()