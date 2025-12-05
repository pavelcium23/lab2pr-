# **Lab Report – Multithreaded HTTP Server, Race Conditions, and Rate Limiting**

## **1. Theory**

### **1.1 Multithreading in HTTP Servers**

A single-threaded server handles one request at a time. If a request takes long (e.g., file reading or artificial delay), all other clients must wait.
A multithreaded server creates a new thread per connection (or uses a pool), allowing the CPU to handle multiple requests concurrently.

Benefits:

* Higher throughput
* Reduced latency
* Each client is isolated

Drawback:

* Requires synchronization for shared data
* Can introduce race conditions
* More complex debugging

---

### **1.2 Race Conditions in Shared State**

A race condition occurs when multiple threads modify shared data **without synchronization**, producing inconsistent or corrupted results.

In our case:

```python
request_counters[file_path] += 1
```

Without locking, two threads might:

* Both read the same old value
* Both increment
* Both write the same result

→ increments lost.

Using a `Lock()` ensures only one thread updates a shared variable at a time.

---

### **1.3 Rate Limiting**

Rate limiting restricts how often a client (identified by IP) may send requests.

Our implementation:

* Store recent timestamps per IP
* Clean old timestamps (> 1 second old)
* If the number of entries ≥ limit (5/sec) → return `429 Too Many Requests`
* Uses a lock to avoid race conditions

This protects the server from:

* Abuse
* DDoS-style request floods
* Overwhelming resource consumption

---

## **2. Implemented Tasks & Files**

| Component | Purpose |
| --- | --- |
| `server.py` | Multithreaded HTTP file server with rate limiting, hit counters, and a styled directory listing. |
| `singletread.py` | Pure single-threaded version used as a performance baseline. |
| `test_concurrent.py` | Load-testing helper that can run concurrent requests, spam tests, and near-limit traffic simulations. |
| `client.py` | Minimal HTTP client for manual downloads and HTML inspection. |
| `Dockerfile` + `docker-compose.yml` | Containerized entrypoints for the server and a companion client container. |
| `content/` & `downloads/` | Sample assets served by the server and a mount point for downloaded files. |

All concurrency-focused tasks listed in the assignment are represented by concrete, runnable artifacts in this repository.

---

## **3. Implementation Details**

### **3.1 Multithreaded Server (`server.py`)

* A fresh `threading.Thread` is spawned for each accepted socket, enabling overlapping `time.sleep(SIMULATED_DELAY)` calls to illustrate concurrency.
* Directory traversal is prevented via `Path.resolve()` checks, so clients cannot escape the configured `content/` directory.
* Each successful file response updates `request_counters` under a lock and exposes the live counts in the HTML directory listing.
* Per-IP rate limiting happens before any file I/O; hitting the limit immediately returns `429` while other clients continue unaffected.
* Binary assets (PDF/PNG) are streamed exactly as stored; text-based formats are served with UTF-8 encoding to keep things simple.

### **3.2 Single-Threaded Baseline (`singletread.py`)

This file reuses the exact same request-handling logic but processes every connection sequentially in the accept loop. Because the simulated delay remains 1 second per file, it provides an easy way to contrast throughput and latency against the multithreaded build.

### **3.3 Request Counters & Race Condition Demonstration**

The production-safe build wraps counter increments with `counter_lock`. To demonstrate the hazard, comment out the `with counter_lock:` line (annotated in the source) and run concurrent fetches; the total served files will become inconsistent. Reinstating the lock instantly restores correctness.

### **3.4 Rate Limiting (5 requests/second/IP)**

`check_rate_limit` keeps a sliding one-second window of timestamps per client IP. The helper removes expired entries each time it runs, ensuring the list never grows unbounded. When at least five requests arrive inside the window, the request short-circuits with `429 Too Many Requests` and logs the offending IP.

### **3.5 Directory Listing UX**

`generate_directory_listing` produces a clean HTML page with breadcrumb navigation, per-file request counts, modification timestamps, and lightweight emoji icons for common file types, making it trivial to visualize which assets received traffic while running experiments.

---

## **4. Running & Comparing Throughput**

1. **Start the multithreaded server**
   ```bash
   python server.py ./content 8080
   ```
2. **(Optional) Start the single-threaded baseline**
   ```bash
   python singletread.py ./content 8081
   ```
3. **Launch the concurrency test (default 10 requests)**
   ```bash
   python test_concurrent.py http://localhost:8080/celebrities.pdf 10
   ```
   *Expect ~1–2 seconds total because all 10 one-second sleeps overlap.*
4. **Re-run against the single-threaded server**
   ```bash
   python test_concurrent.py http://localhost:8081/celebrities.pdf 10
   ```
   *Expect ~10 seconds total because requests queue behind one another.*
5. **Inspect `http://localhost:8080/` in a browser** (or fetch via `client.py`) to confirm that request counters increased exactly once per successful file fetch.

---

## **5. Race Condition Experiment Steps**

1. Comment out the `with counter_lock:` line inside `update_request_counter` in either server file (there is an inline note showing where to edit).
2. Restart the multithreaded server and run the concurrency test with at least 20 requests.
3. Observe mismatched totals in the HTML listing or via log output to confirm lost increments.
4. Restore the lock, restart the server, and verify that counters now align with the number of HTTP 200 responses.

This exercise demonstrates precisely why synchronization primitives are mandatory when multiple threads touch shared dictionaries.

---

## **6. Rate Limiting Exercises**

`test_concurrent.py` includes two helper flows:

* **Spam test:**
  ```bash
  python test_concurrent.py http://localhost:8080/celebrities.pdf 15
  ```
  The script's `test_rate_limiting` block fires rapid sequential requests. At least 10 of them should receive `429`, validating the 5 req/sec guardrail.
* **Near-limit traffic:**
  ```bash
  python test_concurrent.py http://localhost:8080/ 4
  ```
  The `test_normal_rate` routine keeps traffic just under the ceiling (4 req/sec) for 3 seconds. Results should show nearly 100% success, proving that normal clients experience no throttling.

Because the limiter executes before disk I/O, denied requests do not waste resources beyond a dictionary lookup and a lightweight list prune.

---

## **7. Supporting Tooling**

* **Manual client:**
  ```bash
  python client.py localhost 8080 /celebrities.pdf ./downloads
  ```
  Saves binary responses into `./downloads` and prints HTML to stdout for directory views.
* **Docker Compose workflow:**
  ```bash
  docker compose up --build
  ```
  This runs the multithreaded server on port 8080 and leaves a separate client container idling so you can exec into it (`docker exec -it http_client bash`) and run the Python scripts against the in-cluster server.

---

## **8. Conclusion**

The concurrency-focused tasks are fully implemented and verifiable:

* Multithreading cuts total latency from ~10s to ~1s for 10 simulated requests.
* Removing the counter lock immediately reproduces a race condition, demonstrating the value of synchronization.
* Rate limiting reliably blocks abusive bursts without punishing polite clients.
* The load-testing script, manual client, and Docker setup make it easy to showcase each behavior live.

Together, these artifacts document and prove the desired concurrency, race-condition, and defensive networking concepts for the lab. If further instrumentation or benchmarks are required, the provided scripts form a solid base for extension.
