"""Serve the built site on http://localhost:8000 for preview."""

import contextlib
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from berlin.build import DEFAULT_OUTPUT

PORT = 8000


def main() -> None:
    if not (DEFAULT_OUTPUT / "index.html").is_file():
        raise SystemExit(f"No site in {DEFAULT_OUTPUT}/. Run `uv run build` first.")
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(DEFAULT_OUTPUT))
    with ThreadingHTTPServer(("localhost", PORT), handler) as server:
        print(f"Serving {DEFAULT_OUTPUT}/ on http://localhost:{PORT} (Ctrl+C to stop)")
        with contextlib.suppress(KeyboardInterrupt):
            server.serve_forever()
