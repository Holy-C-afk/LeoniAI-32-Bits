"""Petit serveur local (port 8765) qui sert points.json à la page CVAT (CORS)."""
from http.server import SimpleHTTPRequestHandler, HTTPServer
class H(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "http://localhost:8080")
        super().end_headers()
HTTPServer(("127.0.0.1", 8765), H).serve_forever()
