# Interview walkthrough

## 1. Define success before writing the UI

An endpoint can respond quickly with a 503. Record HTTP status and elapsed time independently. A 401 shows the request reached an authentication boundary. A DNS failure means the computer could not resolve the host. Neither alone proves a global outage.

Trace a **Check API** click from the quick form in web/app.js to POST /probe, then action() in server.py and probe() in probe.py. The timer uses a monotonic performance counter. Wall-clock time timestamps each record. The response body is skipped to avoid downloading large payloads.

## 2. Turn a check into a monitor

POST /add stores one row in monitors with a unique normalized URL. The due time starts at zero, so the next scheduler pass picks it up. After a check, one transaction advances due, inserts the result into checks and trims old rows. The foreign key ties many results to one monitor. Deleting a monitor cascades to its checks.

Why SQLite? The workload is small, local and mostly reads. SQLite gives transactions and persistent storage without a separate database service. The index on monitor and descending check ID supports retrieving recent results.

## 3. Handle concurrency

Suppose you click Check while the scheduler is already checking that monitor. A lock around the busy set lets only one worker claim that ID at a time. The worker releases the lock before doing network I/O so other monitors can run. A finally block clears the claim after an error. The database update also tests whether the monitor is still active before storing a result.

This lock only works inside one process. To scale across machines, use a shared job queue, expiring leases and idempotent writes. Add user isolation, request budgets, egress restrictions and a production HTTP server before considering public hosting.

## 4. Explain the numbers

Imagine four checks returned 200 in 120 ms, 503 in 90 ms, a timeout and 204 in 150 ms. Two of four succeeded, so the displayed success rate is 50%. The latest response is healthy and contributes 150 ms to the overview. A short outage between checks could go unseen. Sampling more often improves detection but consumes more quota.

## 5. Show evidence

Run python -m unittest -v. Open test_real_http_statuses and explain how an injected local HTTP connection produces repeatable status codes. The dashboard integration test sends real HTTP requests while substituting a controlled probe result. These tests do not establish that external TLS or a particular public service is available.

Practice explaining one design choice, one failure case and one limitation in your own words. A useful follow-up experiment for ML is to collect enough normal latency data, compare new measurements with a rolling median, and measure false alarms against labeled slow periods. The current version uses explicit HTTP rules.
