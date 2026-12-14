import sys 
from http.server import BaseHTTPRequestHandler , HTTPServer

NOM = sys.argv[1]
PORT = int(sys.argv[2])

class Serveur(BaseHTTPRequestHandler): 
    def do_GET(self):
        corps = f"Bonjour , je suis le serveur {NOM}\n"