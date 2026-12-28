"""Single-user dashboard with a background polling loop."""
import json
import sqlite3
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from probe import normalize, probe

ROOT = Path(__file__).resolve().parent
DB = ROOT / "pulse.sqlite"
HOST = "127.0.0.1:8787"
busy = set()
lock = threading.Lock()


def db():
    conn = sqlite3.connect(DB, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init():
    with closing(db()) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS monitors(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, url TEXT UNIQUE,
            minutes INTEGER, due INTEGER DEFAULT 0, paused INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS checks(
            id INTEGER PRIMARY KEY, monitor INTEGER REFERENCES monitors(id) ON DELETE CASCADE,
            at INTEGER, code INTEGER, ms INTEGER, ok INTEGER, message TEXT);
        CREATE INDEX IF NOT EXISTS recent ON checks(monitor,id DESC);
        """)


def snapshot():
    with closing(db()) as c, lock:
        c.execute("BEGIN")
        rows = []
        for row in c.execute("SELECT * FROM monitors ORDER BY id DESC"):
            history = c.execute("SELECT * FROM checks WHERE monitor=? ORDER BY id DESC LIMIT 100",
                                (row["id"],))
            rows.append(dict(row, busy=row["id"] in busy, history=list(map(dict, history))))
        return rows


def check(mid):
    with lock:
        if mid in busy:
            return
        busy.add(mid)
    try:
        with closing(db()) as c:
            row = c.execute("SELECT * FROM monitors WHERE id=?", (mid,)).fetchone()
            if not row or row["paused"]:
                return
            result = probe(row["url"])
            with c:
                changed = c.execute("UPDATE monitors SET due=? WHERE id=? AND paused=0",
                                    (result["at"] + row["minutes"]*60, mid))
                if changed.rowcount:
                    c.execute("""INSERT INTO checks(monitor,at,code,ms,ok,message)
                                 VALUES(:mid,:at,:code,:ms,:ok,:message)""", dict(result, mid=mid))
                    c.execute("""DELETE FROM checks WHERE monitor=? AND id NOT IN
                              (SELECT id FROM checks WHERE monitor=? ORDER BY id DESC LIMIT 100)""",
                              (mid, mid))
    finally:
        with lock:
            busy.remove(mid)


def tick():
    with closing(db()) as c:
        ids = [r[0] for r in c.execute("SELECT id FROM monitors WHERE paused=0 AND due<=?",
                                       (int(time.time()),))]
    if ids:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(check, ids))


def scheduler():
    while True:
        try:
            tick()
        except Exception as exc:
            print("Scheduler error", type(exc).__name__)
        time.sleep(2)


def action(path, data):
    if path in ("/probe", "/add"):
        url = normalize(data.get("url"))
        if path == "/probe":
            return probe(url)
        minutes = data.get("minutes", 5)
        if type(minutes) is not int or minutes not in (1, 5, 15, 60):
            raise ValueError("Invalid interval.")
        name = str(data.get("name", "")).strip()[:50] or urlsplit(url).hostname
        with closing(db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT count(*) FROM monitors").fetchone()[0] >= 25:
                raise ValueError("Limit of 25 monitors reached.")
            c.execute("INSERT INTO monitors(name,url,minutes) VALUES(?,?,?)", (name,url,minutes))
    else:
        mid = data.get("id")
        if type(mid) is not int or not 0 < mid < 2**63:
            raise ValueError("Invalid monitor.")
        if path == "/check":
            check(mid)
        elif path in ("/pause", "/resume", "/remove"):
            with closing(db()) as c, c:
                if path == "/remove":
                    c.execute("DELETE FROM monitors WHERE id=?", (mid,))
                else:
                    c.execute("UPDATE monitors SET paused=?, due=0 WHERE id=?", (path=="/pause", mid))
        else:
            raise ValueError("Unknown action.")
    return snapshot()


class Handler(BaseHTTPRequestHandler):
    def reply(self, value, status=200, kind="application/json"):
        body = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind+"; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.reply({}, 403)
        if self.path == "/monitors":
            return self.reply(snapshot())
        files = {"/": ("index.html","text/html"), "/app.js": ("app.js","text/javascript"),
                 "/style.css": ("style.css","text/css")}
        if self.path not in files:
            return self.reply({}, 404)
        file, kind = files[self.path]
        self.reply((ROOT/"web"/file).read_bytes(), kind=kind)

    def do_POST(self):
        if (self.headers.get("Host") != HOST or self.headers.get("Origin") != "http://"+HOST
                or self.headers.get_content_type() != "application/json"):
            return self.reply({}, 403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 8192:
                raise ValueError("Invalid request size.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Expected JSON object.")
            self.reply(action(self.path, data))
        except sqlite3.IntegrityError:
            self.reply({"error":"You already monitor this URL."}, 409)
        except (ValueError, RecursionError) as exc:
            self.reply({"error":str(exc)}, 400)


if __name__ == "__main__":
    init()
    server = ThreadingHTTPServer(("127.0.0.1", 8787), Handler)
    threading.Thread(target=scheduler, daemon=True).start()
    print("PulseDeck running at http://"+HOST+"  |  Ctrl+C to stop", flush=True)
    webbrowser.open("http://"+HOST)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()

