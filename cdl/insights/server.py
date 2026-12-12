"""
insights/server.py - Lightweight HTTP server for the cdl web UI.

Routes:
    GET /                   → index page (activity heatmap + project list)
    GET /project/{name}     → project detail page
    GET /summary            → daily summary (?view=monthly for monthly)
    GET /summary/{period}   → per-project breakdown for YYYY-MM-DD or YYYY-MM
"""

from __future__ import annotations

import secrets
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from cdl.insights._templates import (
    breakdown_html,
    index_html,
    not_found_html,
    project_html,
    session_html,
    summary_html,
)
from cdl.insights.extractor import (
    activity_heatmap,
    daily_summary,
    monthly_summary,
    period_breakdown,
    project_detail,
    project_list,
    session_data,
)

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765


class _Handler(BaseHTTPRequestHandler):
    access_token = ""

    def do_GET(self) -> None:
        host = self.headers.get("Host", "").split(":", 1)[0]
        if host not in ("127.0.0.1", "localhost", "[::1]"):
            self.send_error(403)
            return
        parsed = urlparse(self.path)
        supplied = parse_qs(parsed.query).get("token", [""])[0]
        if supplied and secrets.compare_digest(supplied, self.access_token):
            self.send_response(302)
            self.send_header(
                "Set-Cookie", f"cdl_token={self.access_token}; HttpOnly; SameSite=Strict; Path=/"
            )
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Location", parsed.path or "/")
            self.end_headers()
            return
        cookie = self.headers.get("Cookie", "")
        tokens = [
            part.strip().partition("=")[2]
            for part in cookie.split(";")
            if part.strip().startswith("cdl_token=")
        ]
        if not any(secrets.compare_digest(token, self.access_token) for token in tokens):
            self.send_error(403)
            return
        path = parsed.path.rstrip("/") or "/"

        if path == "/":
            heatmap = activity_heatmap()
            projects = project_list()
            html = index_html(heatmap, projects)
            self._send_html(html)

        elif path.startswith("/project/"):
            tail = unquote(path[len("/project/") :])
            # Route: /project/{name}/session/{session_id}
            if "/session/" in tail:
                name, _, session_id = tail.partition("/session/")
                result = session_data(name, session_id)
                if result is None:
                    self._send_html(not_found_html(path), status=404)
                else:
                    meta, diffs = result
                    self._send_html(session_html(name, meta, diffs))
            # Route: /project/{name}
            else:
                detail = project_detail(tail)
                if detail is None:
                    self._send_html(not_found_html(path), status=404)
                else:
                    self._send_html(project_html(detail))

        elif path == "/summary":
            view = parse_qs(parsed.query).get("view", ["daily"])[0]
            if view == "monthly":
                self._send_html(summary_html(monthly_summary(), "monthly"))
            else:
                self._send_html(summary_html(daily_summary(), "daily"))

        elif path.startswith("/summary/"):
            breakdown = period_breakdown(path[len("/summary/") :])
            if breakdown is None:
                self._send_html(not_found_html(path), status=404)
            else:
                self._send_html(breakdown_html(breakdown))

        else:
            self._send_html(not_found_html(path), status=404)

    def _send_html(self, html: str, status: int = 200) -> None:
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: object) -> None:
        # Suppress per-request logs; the caller prints the server URL instead.
        pass


def serve(
    host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, access_token: str | None = None
) -> None:
    """Start the server and block until KeyboardInterrupt."""
    _Handler.access_token = access_token or secrets.token_urlsafe(32)
    server = HTTPServer((host, port), _Handler)
    url = f"http://{host}:{port}/?token={_Handler.access_token}"
    print(f"  cdl insights  →  {url}")
    print("  Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Server stopped.")
    finally:
        server.server_close()
