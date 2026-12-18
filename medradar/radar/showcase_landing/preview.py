"""Standalone local preview for SHOWCASE-001; standard library only."""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .data import LandingLinks, STATIC_ROOT, case_payload
from .page import asset_media_type, asset_path, render_page

PRODUCTION = "https://medradar.icu"
PREVIEW_LINKS = LandingLinks(
    workbench=f"{PRODUCTION}/",
    library=f"{PRODUCTION}/library",
    case=f"{PRODUCTION}/library/B01",
    research_device=f"{PRODUCTION}/device?q=P230035",
    sources=f"{PRODUCTION}/sources",
    areas=f"{PRODUCTION}/areas",
    case_api="/api/case",
)


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - stdlib handler contract
            path = urlsplit(self.path).path
            if path in ("/", "/showcase", "/showcase/"):
                self._send(render_page(links=PREVIEW_LINKS, asset_prefix="/assets").encode(), "text/html; charset=utf-8")
                return
            if path in ("/api/case", "/showcase/api/case"):
                self._send(json.dumps(case_payload(), ensure_ascii=False).encode(), "application/json; charset=utf-8")
                return
            if path == "/favicon.ico":
                target = STATIC_ROOT / "assets/mark.svg"
                self._send(target.read_bytes(), "image/svg+xml")
                return
            if path.startswith("/assets/"):
                target = asset_path(path.removeprefix("/assets/"))
                if target is None:
                    self._send(b"Not found", "text/plain; charset=utf-8", 404)
                    return
                self._send(target.read_bytes(), asset_media_type(target))
                return
            self._send(b"Not found", "text/plain; charset=utf-8", 404)

        def _send(self, body: bytes, media_type: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", media_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-cache" if media_type.startswith("text/html") else "public, max-age=3600")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args: object) -> None:
            print(f"showcase preview: {self.address_string()} {fmt % args}")

    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview the isolated MedRadar commercial landing page")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = create_server(args.host, args.port)
    print(f"MedRadar SHOWCASE preview: http://{args.host}:{server.server_port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
