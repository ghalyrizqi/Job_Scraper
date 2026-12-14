"""Serve the triage dashboard from this clone behind HTTP basic auth (stdlib only).

The hourly runner keeps this clone current with `git pull`, so the page always
shows the latest scrape. Username comes from DASHBOARD_USER (if unset, any username works).

    DASHBOARD_PASSWORD=... python3 vps/serve.py --port 80

Password comes from the DASHBOARD_PASSWORD environment variable (on the server:
an EnvironmentFile readable only by its owner), never from the repo.
"""

from __future__ import annotations

import argparse
import base64
import hmac
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class AuthHandler(SimpleHTTPRequestHandler):
    password: bytes = b""
    username: bytes | None = None

    def _authorized(self) -> bool:
        header = self.headers.get("Authorization", "")
        if not header.startswith("Basic "):
            return False
        try:
            user, _, pw = base64.b64decode(header[6:]).partition(b":")
        except ValueError:
            return False
        user_ok = self.username is None or hmac.compare_digest(user, self.username)
        return hmac.compare_digest(pw, self.password) and user_ok

    def _deny(self) -> None:
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Job tracker", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _hidden(self) -> bool:
        # Never serve .git, .venv or other dotfiles.
        return any(part.startswith(".") for part in self.path.split("?")[0].split("/") if part)

    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET(head=True)

    def do_GET(self, head: bool = False) -> None:  # noqa: N802
        if not self._authorized():
            return self._deny()
        if self._hidden():
            return self.send_error(404)
        if self.path in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/triage.html")
            self.end_headers()
            return
        return super().do_HEAD() if head else super().do_GET()

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, fmt: str, *args: object) -> None:
        pass  # keep the journal quiet


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--bind", default="0.0.0.0")
    args = ap.parse_args()
    password = os.environ.get("DASHBOARD_PASSWORD", "")
    if not password:
        raise SystemExit("Set DASHBOARD_PASSWORD")
    AuthHandler.password = password.encode()
    AuthHandler.username = os.environ.get("DASHBOARD_USER", "").encode() or None
    handler = partial(AuthHandler, directory=str(ROOT))
    server = ThreadingHTTPServer((args.bind, args.port), handler)
    print(f"Serving {ROOT} on http://{args.bind}:{args.port}/ (basic auth)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
