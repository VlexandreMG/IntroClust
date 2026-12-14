import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

NOM = sys.argv[1]          # le nom du serveur : "A" ou "B"
PORT = int(sys.argv[2])    # sa place dans la salle : 8081 ou 8082

class Serveur(BaseHTTPRequestHandler):