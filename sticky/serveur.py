import sys 
from http.server import BaseHTTPRequestHandler , HTTPServer

NOM = sys.argv[1]
PORT = int(sys.argv[2])

print(NOM , PORT)