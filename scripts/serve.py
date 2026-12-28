from __future__ import annotations

import argparse
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import PUBLIC_DIR, load_env


def main() -> None:
    env = load_env()
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=int(env.get("SERVE_PORT") or 8765))
    args = parser.parse_args()
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(PUBLIC_DIR), **kw)

        def log_message(self, format: str, *log_args) -> None:
            return

    server = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    print(f"Serving {PUBLIC_DIR} at http://127.0.0.1:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
