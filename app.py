"""Small token-protected HTTP message relay, packaged for Render.

This is a text-message bridge only. It does not call the Herb/Phone Number MCP
or connect to a Codex conversation. Messages are held in memory and disappear
when the service restarts or spins down.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

TOKEN = os.environ.get("HERB_ENDPOINT_TOKEN", "")
PORT = int(os.environ.get("PORT", "8787"))
MAX_MESSAGES = 500
messages: list[dict[str, object]] = []
next_id = 1
lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    server_version = "HerbMessageEndpoint/1.0"

    def send_json(self, status: int, payload: object) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def authorized(self) -> bool:
        supplied = self.headers.get("Authorization", "")
        expected = f"Bearer {TOKEN}"
        if not TOKEN or not secrets.compare_digest(supplied, expected):
            self.send_json(401, {"error": "unauthorized"})
            return False
        return True

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self.send_json(200, {"ok": True})
            return
        if parsed.path != "/messages":
            self.send_json(404, {"error": "not_found"})
            return
        if not self.authorized():
            return
        try:
            after = max(0, int(parse_qs(parsed.query).get("after", ["0"])[0]))
        except ValueError:
            self.send_json(400, {"error": "after_must_be_an_integer"})
            return
        with lock:
            result = [item for item in messages if int(item["id"]) > after]
        self.send_json(200, {"messages": result})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/messages":
            self.send_json(404, {"error": "not_found"})
            return
        if not self.authorized():
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 16_384:
                raise ValueError
            payload = json.loads(self.rfile.read(length))
        except (ValueError, json.JSONDecodeError):
            self.send_json(400, {"error": "send_a_small_json_body"})
            return

        speaker = payload.get("speaker") if isinstance(payload, dict) else None
        message_text = payload.get("text") if isinstance(payload, dict) else None
        if speaker not in ("user", "herb") or not isinstance(message_text, str):
            self.send_json(400, {"error": "speaker_must_be_user_or_herb_and_text_must_be_a_string"})
            return
        message_text = message_text.strip()
        if not message_text or len(message_text) > 4_000:
            self.send_json(400, {"error": "text_must_contain_1_to_4000_characters"})
            return

        global next_id
        with lock:
            item = {"id": next_id, "speaker": speaker, "text": message_text}
            next_id += 1
            messages.append(item)
            del messages[:-MAX_MESSAGES]
        self.send_json(201, item)

    def log_message(self, format: str, *args: object) -> None:
        print(f"{self.address_string()} - {format % args}")


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("Set HERB_ENDPOINT_TOKEN before starting the endpoint.")
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Herb message endpoint listening on port {PORT}")
    server.serve_forever()
