"""Public HTTPS probes. Resolve once, pin the TCP connection, preserve TLS hostname."""
import http.client
import ipaddress
import socket
import ssl
import time
from urllib.parse import urlsplit, urlunsplit, quote


def normalize(url):
    if not isinstance(url, str) or not url.strip() or len(url) > 2048:
        raise ValueError("Enter an HTTPS URL up to 2048 characters.")
    parts = urlsplit(url.strip())
    if (parts.scheme != "https" or not parts.hostname or parts.port not in (443, None)
            or parts.username is not None or parts.fragment or "\\" in url):
        raise ValueError("Use a public HTTPS URL without credentials, fragments or custom ports.")
    host = parts.hostname.encode("idna").decode()
    if any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-." for c in host):
        raise ValueError("Use a domain name or public IPv4 address.")
    path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
    query = quote(parts.query, safe="/?%:@!$&'()*+,;=-._~")
    return urlunsplit(("https", host, path, query, ""))


def resolve(host):
    addresses = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
    for entry in addresses:
        ip = ipaddress.ip_address(entry[4][0])
        if not ip.is_global or ip.is_multicast:
            raise ValueError("Only public IPv4 destinations are allowed.")
    return addresses[0][4][0]


class PinnedHTTPS(http.client.HTTPSConnection):
    def connect(self):
        address = resolve(self.host)
        with socket.create_connection((address, 443), self.timeout) as raw:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


def probe(url, connection=PinnedHTTPS):
    parts = urlsplit(url)
    start = time.perf_counter()
    client = connection(parts.hostname, timeout=8)
    code = None
    try:
        client.request("GET", urlunsplit(("", "", parts.path, parts.query, "")),
                       headers={"User-Agent": "PulseDeck/1.0", "Connection": "close"})
        response = client.getresponse()
        code = response.status
        message = {401: "Authentication required", 403: "Access denied",
                   404: "Endpoint not found", 429: "Rate limit reached"}.get(code)
        if not message:
            message = ("Successful response" if 200 <= code < 300 else
                       "Redirect skipped" if 300 <= code < 400 else "Unexpected HTTP status")
    except socket.gaierror:
        message = "DNS lookup failed"
    except TimeoutError:
        message = "Connection timed out"
    except ssl.SSLError:
        message = "TLS verification or handshake failed"
    except ValueError:
        message = "Destination blocked"
    except (OSError, http.client.HTTPException):
        message = "Connection failed"
    finally:
        client.close()
    return dict(code=code, ms=round((time.perf_counter()-start)*1000),
                ok=code is not None and 200 <= code < 300,
                message=message, at=int(time.time()))
