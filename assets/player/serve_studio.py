"""Serve only the current studio index and numbered sections on loopback."""

import json
import re
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def permitted(root, url):
    root = root.resolve()
    index = root / "index.html"
    if index.is_symlink() or not index.is_file():
        return False
    if url == "/index.html":
        return True
    match = re.fullmatch(
        r"/(?:index\.html\?([1-9][0-9]{0,7})|([0-9]{2,8})/data\.js)", url
    )
    if not match:
        return False
    n = int(match[1] or match[2])
    if match[2] and match[2] != f"{n:02}":
        return False
    meta = json.JSONDecoder().raw_decode(
        index.read_text().split("const project=", 1)[1]
    )[0]
    track = root / f"{n:02}" / "data.js"
    return (
        1 <= n <= len(meta["ranges"]) and track.is_file() and track.resolve() == track
    )


class Player(SimpleHTTPRequestHandler):
    def send_head(self):
        port = self.server.server_port
        if self.headers.get("Host") not in (
            f"127.0.0.1:{port}",
            f"localhost:{port}",
        ) or not permitted(Path(self.directory), self.path):
            return self.send_error(404)
        self.server.last = time.monotonic()
        return super().send_head()

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        super().end_headers()


def serve(root, port=18775):
    with ThreadingHTTPServer(
        ("127.0.0.1", port), partial(Player, directory=str(root.resolve()))
    ) as server:
        server.timeout = 10
        server.last = time.monotonic()
        while time.monotonic() - server.last < 28800:
            server.handle_request()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--port", type=int, default=18775)
    args = parser.parse_args()
    serve(args.root, args.port)
