# PulseDeck

**[Open PulseDeck — Live API Monitor](https://pulsedeck-sage.vercel.app/)**

Paste a public HTTPS endpoint and click **Check API**, or select **GitHub** to try an example. No sign-in or installation required.

Check a public HTTPS API and track status, latency and recent failures in your browser.

[Deploy your own copy on Vercel](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2FCtrlAltDefeat21%2FPulseDeck)

## Public website

Import this repository into Vercel using the Other preset and the repository root. No keys or database required. The build runs node build.cjs to generate dist and Vercel serves api/check.py as a Python function.

Each visitor can save ten monitors in their own browser. Keep one dashboard tab open for scheduled checks. Browsers may slow or suspend background tabs. Clearing site data removes saved history. Only public URLs are appropriate. Each check sends the URL to the server and makes a GET request from Vercel. Never include secrets. Results reflect the hosting region. A service failure skips that sample. The function has a per-instance request cap. For wider distribution configure platform rate limits and watch usage.

## Optional desktop version


A personal API monitor built with Python, SQLite and vanilla JavaScript. Check a public HTTPS endpoint once or save it to track HTTP status, response time and recent failures. Runs locally without subscriptions, API keys or pip packages.

## Start in under a minute

1. Install Python 3.14 if needed. Download and extract the project or clone this repository.
2. On Windows double-click **Start.cmd**. On other platforms run `python3 server.py` in the project directory.
3. Open [the dashboard](http://127.0.0.1:8787/) if the browser does not open automatically.
4. Click **GitHub** to check https://api.github.com/ or paste a public HTTPS URL and select **Check API**. A quick check does not save anything.
5. Select **Monitor this API**, name it and choose 1, 5, 15 or 60 minutes. The monitor makes a fresh request. Open **History** to inspect results, or use **Check** to run an extra check.
6. Close the browser tab if you like. Keep the terminal running and the computer awake and online. Press Ctrl+C to stop. Restarting preserves your monitors and checks overdue ones once. Missed intervals are not filled in.

Use endpoints you have permission to check. Respect rate limits. Never paste secrets. Saved URLs including query strings are stored in plaintext in pulse.sqlite, excluded from Git. Removing a monitor deletes its history.

## Reading the dashboard

| Output | Meaning |
| --- | --- |
| Healthy | HTTP 200–299. A server can still send incorrect data with a 200. |
| HTTP error | A response outside 2xx. Check for redirects, authentication (401), access rules (403), path errors (404), rate limits (429) or server errors (5xx). |
| Unreachable | No HTTP status. Check your connection, DNS, certificate or destination restrictions. |
| Pending or paused | Waiting for a first result or stopped by the user. |
| Avg. response | Mean time to response headers from the latest result of each active monitor that returned HTTP. Includes connection setup and DNS. |
| Success rate | Successful checks divided by all retained checks, including manual ones. The strip shows the latest 20, newest on the right. History stores up to 100. |

## How the pieces fit together

The browser calls the local Python server. Python makes a separate HTTPS GET and returns a small JSON summary. This lets the UI check endpoints even when their browser CORS policy would prevent JavaScript reading a direct cross-origin response.

- **web/** contains the HTML, CSS and browser logic. Refreshing the dashboard every three seconds reads local data only.
- **probe.py** normalizes the URL, resolves IPv4 addresses and rejects non-public destinations. The TCP connection uses a checked address while TLS verifies the original hostname. Redirects are skipped. The eight-second timeout applies to socket operations. DNS and the total request may take longer.
- **server.py** serves the dashboard on loopback and uses a background thread to find due monitors approximately every two seconds. Four workers can run scheduled checks concurrently. A lock protects the set of in-flight IDs. SQLite uses a separate connection per operation.
- **test_pulse.py** uses temporary databases, a local HTTP fixture and controlled failures to test behavior without relying on public API availability.

This is a single-user local tool for up to 25 monitors. Keep it on loopback. It has no account system, distributed scheduling or public deployment hardening. It checks public IPv4 HTTPS GET endpoints on port 443. It does not validate JSON bodies or track availability while the laptop sleeps.

## Local HTTP interface

POST requests require JSON and the local dashboard origin. Try this from the dashboard in your browser, or use the tests as client examples.

| Route | Input |
| --- | --- |
| GET /monitors | All monitors with recent checks |
| POST /probe | `{"url":"https://api.github.com/"}` |
| POST /add | `{"name":"GitHub","url":"https://api.github.com/","minutes":5}` |
| POST /check, /pause, /resume, /remove | `{"id":1}` |

## Verification

Run `python -m unittest -v` from the project directory. If Node is available, run `node --check web/app.js` for a syntax check. Node is optional.

For a live smoke test run `python -c "from probe import probe; print(probe('https://api.github.com/'))"`. Inspect the returned status and message. Then save a one-minute monitor and check that two entries appear after about a minute. Pause it and refresh the page to verify persistence. If the dashboard does not load, check the terminal for a port conflict and use the exact address above.

See [Interview guide](INTERVIEW.md) for the development walkthrough and trade-offs.

