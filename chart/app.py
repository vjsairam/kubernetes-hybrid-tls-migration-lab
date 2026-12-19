from http.server import BaseHTTPRequestHandler, HTTPServer


class Orders(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/health", "/orders/42"):
            self.send_error(404)
            return
        body = b'{"id":42,"status":"ready"}' if self.path == "/orders/42" else b"ok"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


HTTPServer(("0.0.0.0", 8080), Orders).serve_forever()
