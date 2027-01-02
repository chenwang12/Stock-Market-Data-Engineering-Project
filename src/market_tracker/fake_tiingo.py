"""A stand-in for the Tiingo API that serves made-up prices and can be told to fail.

uv run python -m market_tracker.fake_tiingo --limit 9          HTTP 429 after 9 requests
uv run python -m market_tracker.fake_tiingo --broken TSLA      HTTP 500 for one ticker
uv run python -m market_tracker.fake_tiingo --unpublished      latest day not available yet
"""

import argparse
import json
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from market_tracker.reference import load_trading_days
from market_tracker.sample_data import START, generate_bars


class FakeTiingo(ThreadingHTTPServer):
    def __init__(self, address=("127.0.0.1", 0), limit=None, broken=(), unpublished=False):
        super().__init__(address, Handler)
        self.limit = limit
        self.broken = set(broken)
        self.unpublished = unpublished
        self.requested: list[str] = []

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"


class Handler(BaseHTTPRequestHandler):
    server: FakeTiingo

    def do_GET(self):
        url = urlsplit(self.path)
        ticker = url.path.split("/")[3]
        self.server.requested.append(ticker)
        if not self.headers.get("Authorization", "").startswith("Token "):
            return self.reply(401, {"detail": "Please supply a token"})
        if self.server.limit is not None and len(self.server.requested) > self.server.limit:
            return self.reply(429, {"detail": "Request limit reached"})
        if ticker in self.server.broken:
            return self.reply(500, {"detail": "Internal error"})

        query = parse_qs(url.query)
        start, end = query["startDate"][0], query["endDate"][0]
        bars = generate_bars(ticker, load_trading_days(START, date.fromisoformat(end)))
        if self.server.unpublished:
            bars = bars[:-1]
        self.reply(200, [bar for bar in bars if bar["date"][:10] >= start])

    def reply(self, status: int, content) -> None:
        body = json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve made-up prices on port 8900")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--broken", action="append", default=[], metavar="TICKER")
    parser.add_argument("--unpublished", action="store_true")
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 may be needed on Linux")
    args = parser.parse_args()
    server = FakeTiingo((args.host, 8900), args.limit, args.broken, args.unpublished)
    print(f"Fake Tiingo API on {server.url}. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
