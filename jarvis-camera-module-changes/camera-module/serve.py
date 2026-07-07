#!/usr/bin/env python3
"""
Tiny static file server for the Camera Module.

Browsers only allow webcam access (getUserMedia) on a "secure context":
https://, or http://localhost. Opening index.html directly via file://
will fail camera permission in most browsers, so this trivial server
just serves the three static files on http://localhost.

This is NOT a backend/AI service — it serves no API, runs no model, and
contains no business logic. It's a one-file dev convenience so the HUD
loads over http://localhost instead of file://.

Usage:
    python serve.py [port]      # default port 8500
"""
import http.server
import socketserver
import sys
from pathlib import Path

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8500
DIRECTORY = Path(__file__).parent


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIRECTORY), **kwargs)

    def end_headers(self):
        # Permissive CORS so this can be opened from any origin during dev.
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()


if __name__ == "__main__":
    with socketserver.TCPServer(("0.0.0.0", PORT), Handler) as httpd:
        print(f"Camera Module served at: http://localhost:{PORT}/")
        print("Press Ctrl+C to stop.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")
