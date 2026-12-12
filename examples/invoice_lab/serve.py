"""Serve the sandbox on loopback. Only accepts predefined, synthetic invoice options."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import webbrowser
import json
import pipeline as p

HOST = "127.0.0.1:8765"
FILES = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css", "/model.js": "model.js"}
TYPES = {".html": "text/html", ".js": "application/javascript", ".css": "text/css"}


class Lab(BaseHTTPRequestHandler):
    def answer(self, data, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != HOST or self.path not in FILES:
            return self.send_error(404)
        path = Path(__file__).parent / "web" / FILES[self.path]
        self.answer(path.read_bytes(), TYPES[path.suffix])

    def do_POST(self):
        if (self.path != "/run" or self.headers.get("Host") != HOST
                or self.headers.get("Origin") != "http://" + HOST
                or self.headers.get_content_type() != "application/json"):
            return self.send_error(403)
        try:
            n = int(self.headers["Content-Length"])
            if not 0 < n <= 1024:
                raise ValueError
            cfg = json.loads(self.rfile.read(n))
            if not isinstance(cfg, dict) or set(cfg) != set(p.sample("normal")):
                raise ValueError
            data = p.run(use_ollama=True, **cfg)
        except (ValueError, KeyError, TypeError):
            return self.send_error(400)
        self.answer(json.dumps(data).encode(), "application/json")


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 8765), Lab) as server:
        print("http://" + HOST + "/   |   Ctrl+C para terminar", flush=True)
        webbrowser.open("http://" + HOST + "/")
        server.serve_forever()
