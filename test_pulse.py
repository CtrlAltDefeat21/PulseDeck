"""Run with python -m unittest -v. No external network required."""
import http.client
import json
import socket
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import probe
import server

URL = "https://example.org/health?lang=en"


class Endpoint(server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(int(self.path[1:]))
        self.end_headers()

    def log_message(self, *args):
        pass


def serve(test, handler):
    httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    test.addCleanup(httpd.server_close)
    thread = threading.Thread(target=httpd.serve_forever, args=(0.02,), daemon=True)
    thread.start()
    test.addCleanup(httpd.shutdown)
    return httpd.server_port


class ProbeTests(unittest.TestCase):
    def test_real_http_statuses(self):
        port = serve(self, Endpoint)

        def local(host, timeout):
            return http.client.HTTPConnection("127.0.0.1", port, timeout=2)

        for status in (200, 204, 301, 401, 403, 404, 429, 503):
            with self.subTest(status=status):
                result = probe.probe(f"https://example.org/{status}", local)
                self.assertEqual(result["code"], status)
                self.assertEqual(result["ok"], status < 300)

    def test_normalization(self):
        self.assertEqual(probe.normalize("https://Example.Org:443"), "https://example.org/")
        self.assertEqual(probe.normalize(URL), URL)
        for url in ("http://example.org", "https://user:pass@example.org", "https://x:90", ""):
            with self.assertRaises(ValueError):
                probe.normalize(url)

    def test_private_and_mixed_dns(self):
        for address in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "224.1.1.1"):
            answers = [(None,)*4 + ((ip,443),) for ip in ("8.8.8.8", address)]
            with patch("socket.getaddrinfo", return_value=answers):
                self.assertEqual(probe.probe(URL)["message"], "Destination blocked")

    def test_network_failures(self):
        for exc, expected in [(TimeoutError, "Connection timed out"), (socket.gaierror, "DNS lookup failed")]:
            with patch("probe.resolve", side_effect=exc):
                self.assertEqual(probe.probe(URL)["message"], expected)


class DashboardTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = patch.object(server, "DB", Path(folder.name)/"test.sqlite")
        db.start()
        self.addCleanup(db.stop)
        server.init()
        mock = patch.object(server, "probe", return_value=dict(
            code=200, ok=True, ms=42, at=int(server.time.time()), message="Successful response"))
        self.mock = mock.start()
        self.addCleanup(mock.stop)

    def test_schedule_and_pause(self):
        server.action("/add", {"url":URL})
        server.tick()
        server.tick()
        self.assertEqual(self.mock.call_count, 1)
        server.action("/pause", {"id":1})
        server.tick()
        self.assertEqual(self.mock.call_count, 1)
        server.action("/resume", {"id":1})
        server.tick()
        server.init()
        self.assertEqual(len(server.snapshot()[0]["history"]), 2)

    def test_retention_and_deletion(self):
        server.action("/add", {"url":URL})
        for _ in range(102):
            server.check(1)
        with server.closing(server.db()) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM checks").fetchone()[0], 100)
            server.action("/remove", {"id":1})
            self.assertEqual(c.execute("SELECT count(*) FROM checks").fetchone()[0], 0)

    def test_duplicate_and_interval(self):
        server.action("/add", {"url":URL})
        with self.assertRaises(sqlite3.IntegrityError):
            server.action("/add", {"url":URL})
        with self.assertRaises(ValueError):
            server.action("/add", {"url":URL, "minutes":0})

    def test_http_dashboard(self):
        port = serve(self, server.Handler)
        def request(path, data=None, origin="http://"+server.HOST):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
            self.addCleanup(conn.close)
            conn.request("GET" if data is None else "POST", path,
                         None if data is None else json.dumps(data),
                         {"Host":server.HOST, "Origin":origin, "Content-Type":"application/json"})
            response = conn.getresponse()
            return response.status, response.read()
        for path in ("/", "/style.css", "/app.js"):
            self.assertEqual(request(path)[0], 200)
        self.assertEqual(request("/add", {"url":URL}, "https://example.org")[0], 403)
        self.assertEqual(request("/probe", {"url":URL})[0], 200)
        self.assertEqual(request("/monitors")[1], b"[]")
        self.assertEqual(request("/add", {"url":URL})[0], 200)
        self.assertEqual(request("/add", {"url":URL})[0], 409)
        self.assertEqual(request("/check", {"id":1})[0], 200)
        self.assertEqual(json.loads(request("/monitors")[1])[0]["history"][0]["ms"],42)
