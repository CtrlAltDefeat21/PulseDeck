import http.client
import json
import unittest
from unittest.mock import patch
from test_pulse import serve
from api.check import handler


class CloudTests(unittest.TestCase):
    def test_public_function(self):
        port = serve(self, handler)
        for origin, url, status in [
                ("https://other.test", "https://example.org", 403),
                ("https://pulse.test", "http://example.org", 400),
                ("https://pulse.test", "https://example.org", 200)]:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
            with patch("api.check.probe", return_value={"code":200}):
                conn.request("POST", "/api/check", json.dumps({"url":url}),
                             {"Origin":origin, "Host":"pulse.test","Content-Type":"application/json"})
                response = conn.getresponse()
                self.assertEqual(response.status, status)
                response.read()
                conn.close()
