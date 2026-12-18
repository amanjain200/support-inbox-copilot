"""Serve the local inbox review dashboard. No mail is sent by this demo."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from urllib.parse import urlparse

from support_agent import deepseek_agent_draft, process_all


ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "client-inbox.json"
UI_PATH = ROOT / "index.html"
REVIEW_PATH = ROOT / "review-state.json"
DATASET = json.loads(DATA_PATH.read_text(encoding="utf-8"))
RESULTS = process_all(DATASET)
RESULT_BY_ID = {result["id"]: result for result in RESULTS}


def read_reviews() -> dict:
    try:
        return json.loads(REVIEW_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def write_reviews(reviews: dict) -> None:
    temporary = REVIEW_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(reviews, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(REVIEW_PATH)


class Handler(BaseHTTPRequestHandler):
    server_version = "InboxReviewDemo/1.0"

    def _json(self, status: int, value: dict | list) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            body = UI_PATH.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/results":
            reviews = read_reviews()
            merged = []
            for result in RESULTS:
                row = dict(result)
                row["review"] = reviews.get(result["id"], {})
                merged.append(row)
            self._json(200, merged)
            return
        if path == "/api/config":
            self._json(200, {"deepseek_available": bool(os.environ.get("DEEPSEEK_API_KEY", "").strip())})
            return
        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0:
                raise ValueError("Negative content length")
            if length > 20_000:
                self._json(413, {"error": "Request too large"})
                return
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON object")
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"error": "Invalid JSON request"})
            return

        if path == "/api/review":
            message_id = payload.get("id")
            if message_id not in RESULT_BY_ID:
                self._json(404, {"error": "Unknown message"})
                return
            reviews = read_reviews()
            reviews[message_id] = {
                "reviewed": bool(payload.get("reviewed", True)),
                "reply_draft": str(payload.get("reply_draft", ""))[:4000],
                "reviewer_note": str(payload.get("reviewer_note", ""))[:1000],
            }
            write_reviews(reviews)
            self._json(200, {"ok": True, "review": reviews[message_id], "sent": False})
            return

        if path == "/api/deepseek":
            message_id = payload.get("id")
            result = RESULT_BY_ID.get(message_id)
            if not result:
                self._json(404, {"error": "Unknown message"})
                return
            try:
                draft = deepseek_agent_draft(result, DATASET["open_tickets_export"])
            except RuntimeError as error:
                self._json(400, {"error": str(error)})
                return
            self._json(200, draft)
            return

        self._json(404, {"error": "Not found"})

    def log_message(self, fmt: str, *args: object) -> None:
        # Keep the local demo logs small and avoid echoing message content.
        print(f"{self.address_string()} - {fmt % args}")


if __name__ == "__main__":
    port = int(os.environ.get("SUPPORT_DEMO_PORT", "8766"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Inbox review demo: http://127.0.0.1:{port}")
    print("Local fixture mode; replies are drafts and no email is sent.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDemo stopped.")
    finally:
        server.server_close()
