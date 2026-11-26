"""Local-only OpenAI-compatible response fixture for the Compose QA worker."""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/health":
            self.send_error(404)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def do_POST(self) -> None:
        if self.path == "/_stop":
            Thread(target=self.server.shutdown, daemon=True).start()
            self.send_response(204)
            self.end_headers()
            return
        if self.path != "/v1/chat/completions":
            self.send_error(403)
            return
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        result = {
            "category": "Other",
            "confidence": 88,
            "normalized_merchant": "Local Mock Vendor",
            "explanation": "Deterministic local QA provider response.",
            "relevant_signals": ["local_mock_fixture"],
        }
        payload = json.dumps({"choices": [{"message": {"content": json.dumps(result)}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, _format: str, *_args: object) -> None:
        return


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8765), Handler).serve_forever()
