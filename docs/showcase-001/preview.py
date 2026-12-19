#!/usr/bin/env python3
"""Local-only SHOWCASE-001 preview using the real Research Center renderers.

Run from the repository root:
    python3 docs/showcase-001/preview.py --port 8765
    python3 docs/showcase-001/preview.py --production --port 8766
Then open /library on the chosen port. Both modes use temporary/local state only;
neither deploys nor touches a production database.
"""
from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from urllib.parse import parse_qs, unquote, urlsplit

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from medradar.radar import library_pages as lp  # noqa: E402


def document(title: str, body: str) -> bytes:
    return ("<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>" + title + "</title></head><body style=\"margin:0\">" + body + "</body></html>").encode("utf-8")


class PreviewHandler(BaseHTTPRequestHandler):
    def send_bytes(self, status: int, content: bytes, media_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlsplit(self.path)
        path = parsed.path
        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/library")
            self.end_headers()
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if path in ("/library", "/library/"):
            query = parse_qs(parsed.query)
            def value(key: str) -> str:
                return str(query.get(key, [""])[0])
            body = lp.index_body(q=value("q"), track=value("track"), company=value("company"),
                                 tech=value("tech"), year=value("year"), sort=value("sort") or "recent")
            self.send_bytes(200, document("MedRadar Research 研究中心", body), "text/html; charset=utf-8")
            return
        if path.startswith("/library/assets/"):
            rel = unquote(path.removeprefix("/library/assets/"))
            asset = lp.asset_path(relpath=rel)
            if asset is None:
                self.send_bytes(404, b"Not found", "text/plain; charset=utf-8")
                return
            self.send_bytes(200, asset.read_bytes(), lp.asset_media_type(asset))
            return
        if path.startswith("/library/"):
            rid = unquote(path.removeprefix("/library/")).strip("/")
            body = lp.report_body(report_id=rid)
            if body is not None:
                self.send_bytes(200, document(rid + " · MedRadar Research", body), "text/html; charset=utf-8")
                return
        self.send_bytes(404, document("Not found", "<p>Not found</p>"), "text/html; charset=utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--production", action="store_true", help="Use the real pages_router and public shell")
    args = parser.parse_args()
    if args.production:
        import tempfile
        from fastapi import FastAPI
        import uvicorn
        from medradar.radar.api import RadarService
        from medradar.radar.pages import pages_router

        state = tempfile.TemporaryDirectory(prefix="medradar-research-integration-")
        service = RadarService(state.name)
        app = FastAPI()
        app.include_router(pages_router(service))
        print(f"Production-router preview: http://{args.host}:{args.port}/library", flush=True)
        try:
            uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
        finally:
            state.cleanup()
    else:
        server = ThreadingHTTPServer((args.host, args.port), PreviewHandler)
        print(f"Research Center preview: http://{args.host}:{args.port}/library", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
