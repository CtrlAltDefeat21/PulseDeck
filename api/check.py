"""Stateless Vercel endpoint. No monitor list or shared history."""
import json
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler
from probe import normalize, probe

requests = deque()
lock = threading.Lock()


def allowed():
    # Per warm instance, not a global quota.
    with lock:
        now = time.monotonic()
        while requests and requests[0] < now - 60:
            requests.popleft()
        if len(requests) >= 100:
            return False
        requests.append(now)
        return True


class handler(BaseHTTPRequestHandler):
    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if (self.headers.get("Origin") != "https://" + self.headers.get("Host", "")
                or self.headers.get_content_type() != "application/json"):
            return self.reply(403, {"error":"Use the PulseDeck website."})
        if not allowed():
            return self.reply(429, {"error":"Busy. Please retry in one minute."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError()
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError()
            url = normalize(data.get("url"))
        except (ValueError, RecursionError):
            return self.reply(400, {"error":"Enter a valid public HTTPS URL."})
        self.reply(200, probe(url))
