#!/usr/bin/env python3
"""Portfolio static + contact backend server with optional Gmail SMTP delivery."""

import datetime
import functools
import http.server
import json
import os
import re
import smtplib
import socketserver
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUBMISSIONS_FILE = ROOT / "submissions.jsonl"
ENV_FILE = ROOT / ".env"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def load_env_file():
    if not ENV_FILE.exists():
        return
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def send_gmail_notification(visitor_email: str) -> tuple[bool, str]:
    gmail_user = os.environ.get("GMAIL_USER", "").strip()
    gmail_pass = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    gmail_to = os.environ.get("GMAIL_TO", "").strip() or gmail_user
    if not gmail_user or not gmail_pass:
        return False, "gmail_not_configured"

    msg = EmailMessage()
    msg["Subject"] = f"Portfolio contact from {visitor_email}"
    msg["From"] = gmail_user
    msg["To"] = gmail_to
    msg["Reply-To"] = visitor_email
    msg.set_content(
        f"New contact / note dropped on your portfolio:\n\n"
        f"Email: {visitor_email}\n"
        f"Time: {datetime.datetime.now(datetime.timezone.utc).isoformat()}\n"
    )
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
        smtp.login(gmail_user, gmail_pass)
        smtp.send_message(msg)
    return True, "sent"


class PortfolioHandler(http.server.SimpleHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/api/health":
            configured = bool(
                os.environ.get("GMAIL_USER", "").strip()
                and os.environ.get("GMAIL_APP_PASSWORD", "").strip()
            )
            self._send_json(200, {"ok": True, "gmail_configured": configured})
            return
        if self.path.split("?", 1)[0] == "/api/interactions/home":
            self._send_json(200, {})
            return
        super().do_GET()

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path not in ("/api/contact", "/api/subscribe"):
            self._send_json(404, {"ok": False, "message": "Not found"})
            return

        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(min(length, 32768))
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            self._send_json(400, {"ok": False, "message": "Invalid JSON"})
            return

        email = str(data.get("email", "")).strip()
        if not EMAIL_RE.match(email):
            self._send_json(400, {"ok": False, "message": "Please enter a valid email."})
            return

        gmail_sent = False
        gmail_status = "not_configured"
        try:
            gmail_sent, gmail_status = send_gmail_notification(email)
        except Exception as exc:
            gmail_status = f"smtp_error: {exc}"

        entry = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "email": email,
            "gmail_sent": gmail_sent,
            "gmail_status": gmail_status,
        }
        with SUBMISSIONS_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

        self._send_json(
            200,
            {"ok": True, "saved": True, "gmail_sent": gmail_sent, "status": gmail_status},
        )


class ReusableTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    load_env_file()
    port = int(os.environ.get("PORT", "8765"))
    handler = functools.partial(PortfolioHandler, directory=str(ROOT))
    with ReusableTCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"Serving portfolio + backend on http://127.0.0.1:{port}", flush=True)
        httpd.serve_forever()
