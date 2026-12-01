"""Serve the static workspace and its production handler locally."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from api.analyze import handler


class WorkspaceHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path == "/api/analyze":
            handler.do_GET(self)
        else:
            super().do_GET()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4173
    with ThreadingHTTPServer(("127.0.0.1", port), partial(WorkspaceHandler, directory=ROOT / "public")) as server:
        server.serve_forever()
