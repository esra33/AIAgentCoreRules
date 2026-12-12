"""A tiny local HTTP server standing in for Ollama's /api/embed endpoint, so engine/lookup
tests exercise the real HTTP + JSON round trip in _semantic_index_engine.embed_texts() without
a network call or a real Ollama install. Tests inject a text->vector function; the index-build
and lookup tests never touch urllib internals directly."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


class FakeOllamaServer:
    def __init__(self, vector_for_text):
        self._vector_for_text = vector_for_text
        self._httpd = HTTPServer(("127.0.0.1", 0), self._make_handler())
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    def _make_handler(self):
        vector_for_text = self._vector_for_text

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass  # keep test output quiet

            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                embeddings = [vector_for_text(text) for text in body["input"]]
                response = json.dumps({"embeddings": embeddings}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)

        return Handler

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self._httpd.server_port}"

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc_info):
        self._httpd.shutdown()
        self._httpd.server_close()
        return False
