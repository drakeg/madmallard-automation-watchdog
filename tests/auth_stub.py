"""Synthetic policy check for CI, deliberately not a production identity service."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        permitted = self.path == "/check" and self.headers.get("X-Synthetic-Gateway") == "authorized"
        self.send_response(200 if permitted else 401)
        self.send_header("Content-Length", "0")
        self.end_headers()


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8899), Handler).serve_forever()
