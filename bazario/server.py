"""Serve the prototype and record local search misses for catalog review."""
import argparse
import errno
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit

from bazario import BASELINE_VERSION, RULES_VERSION, VERSION
from bazario.associations import DIALECT_WORDS
from bazario.demo import SCENARIOS
from bazario.search import LIMIT, SearchIndex, clean, tokens

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
PAGES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/assets/catalog-editorial.jpg": ("assets/catalog-editorial.jpg", "image/jpeg"),
    "/assets/fonts/manrope-latin.woff2": ("assets/fonts/manrope-latin.woff2", "font/woff2"),
    "/assets/fonts/roboto-latin.woff2": ("assets/fonts/roboto-latin.woff2", "font/woff2"),
}
MAX_QUERY = 180


class ReviewQueue:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def open(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("""
                CREATE TABLE IF NOT EXISTS misses (
                    id INTEGER PRIMARY KEY,
                    query_key TEXT NOT NULL UNIQUE,
                    query TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    hits INTEGER NOT NULL,
                    last_seen TEXT NOT NULL
                )
            """)
            yield db

    def record(self, query, reason):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        key = " ".join(clean(query).split())
        with self.open() as db:
            db.execute("""
                INSERT INTO misses (query_key, query, reason, hits, last_seen)
                VALUES (?, ?, ?, 1, ?)
                ON CONFLICT(query_key) DO UPDATE SET
                    hits = misses.hits + 1, last_seen = excluded.last_seen,
                    query = excluded.query, reason = excluded.reason
            """, (key, query, reason, now))
            row = db.execute("SELECT id FROM misses WHERE query_key = ?", (key,)).fetchone()
        return f"BZ-{row['id']:04d}"

    def list(self):
        with self.open() as db:
            rows = db.execute("""
                SELECT id, query, reason, hits, last_seen
                FROM misses ORDER BY last_seen DESC, id DESC LIMIT 25
            """).fetchall()
        return [dict(row) | {"id": f"BZ-{row['id']:04d}"} for row in rows]


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, index, queue, references, **kwargs):
        self.index = index
        self.queue = queue
        self.references = references
        super().__init__(*args, **kwargs)

    def reply(self, body, content_type, status=HTTPStatus.OK):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def json(self, payload, status=HTTPStatus.OK):
        self.reply(json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8", status)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route in PAGES:
            name, mime = PAGES[route]
            self.reply((WEB / name).read_bytes(), mime)
        elif route == "/api/config":
            self.json({"version": VERSION, "baseline": BASELINE_VERSION, "rules": RULES_VERSION,
                       "catalog_count": len(self.index.listings), "pilot_catalog_count": len(self.index.scope),
                       "department_count": len(self.index.categories),
                       "scenarios": SCENARIOS, "dialect_words": DIALECT_WORDS})
        elif route == "/api/reference":
            self.json({"products": list(self.references.values())})
        elif route.startswith("/api/products/"):
            sku = route.removeprefix("/api/products/")
            if listing := self.index.listings.get(sku):
                self.json(listing.details())
            elif sku in self.references:
                self.json(self.references[sku])
            else:
                self.json({"error": "Product not found."}, HTTPStatus.NOT_FOUND)
        elif route == "/api/review":
            try:
                entries = self.queue.list()
            except (OSError, sqlite3.Error):
                self.json({"error": "The review queue is temporarily unavailable."}, HTTPStatus.SERVICE_UNAVAILABLE)
                return
            self.json({"events": entries})
        else:
            self.json({"error": "Page not found."}, HTTPStatus.NOT_FOUND)

    def do_POST(self):
        if urlsplit(self.path).path != "/api/search":
            self.json({"error": "Page not found."}, HTTPStatus.NOT_FOUND)
            return
        if self.headers.get_content_type() != "application/json":
            self.json({"error": "Send the search as JSON."}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError
            payload = json.loads(self.rfile.read(length))
            query = payload["query"].strip()
            if not query or len(query) > MAX_QUERY or not tokens(query):
                raise ValueError
        except (ValueError, AttributeError, KeyError, TypeError):
            self.json({"error": f"Enter a search query of 1 to {MAX_QUERY} characters."}, HTTPStatus.BAD_REQUEST)
            return
        offset = payload.get("offset", 0)
        if type(offset) is not int or offset < 0 or offset % LIMIT or offset >= len(self.index.listings):
            self.json({"error": "Invalid result page."}, HTTPStatus.BAD_REQUEST)
            return
        start = perf_counter()
        result = self.index.search(query, offset=offset)
        result["latency_ms"] = round((perf_counter() - start) * 1000, 1)
        result["review_id"] = None
        result["review_error"] = False
        if offset == 0 and result["reason"] and result["reason"] != "no_keyword_match":
            try:
                result["review_id"] = self.queue.record(query, result["reason"])
            except (OSError, sqlite3.Error):
                self.log_error("Could not save a review event")
                result["review_error"] = True
        self.json(result)


def run(port, events):
    print("Building the search index…", flush=True)
    index = SearchIndex(ROOT / "data")
    queue = ReviewQueue(events)
    reference_rows = json.loads((ROOT / "data" / "reference-products.json").read_text(encoding="utf-8"))
    references = {row["sku"]: row for row in reference_rows}
    if len(references) != len(reference_rows) or references.keys() & index.listings.keys():
        raise ValueError("Duplicate reference SKU.")
    handler = partial(Handler, index=index, queue=queue, references=references)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    except OSError as error:
        if error.errno == errno.EADDRINUSE:
            raise SystemExit(f"Port {port} is already in use. To use an available port, run "
                             "python3 -m bazario.server --port 0 and open the URL it prints.") from None
        raise
    with server:
        try:
            print(f"Bazario {VERSION} · http://127.0.0.1:{server.server_port}", flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nBazario stopped.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000, help="loopback port, defaults to 8000")
    parser.add_argument("--events", type=Path, default=ROOT / "var" / "review.sqlite3",
                        help="path to the local review queue")
    args = parser.parse_args()
    run(args.port, args.events)


if __name__ == "__main__":
    main()
