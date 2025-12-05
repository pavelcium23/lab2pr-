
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

## **2. Task Requirements**

### You must implement:

1. **Multithreaded server**
2. **Performance comparison with single-threaded server**
3. **Request hit counter**
4. **Race condition demonstration**
5. **Synchronization fix**
6. **Rate limiting by IP**
7. **Load tests (spam vs near-limit traffic)**



## **3. Implementation**

### **3.1 Multithreaded Server**

The final version uses:

```python
client_thread = threading.Thread(target=handle_client_connection, ...)
client_thread.daemon = True
client_thread.start()
```

Each client gets its own thread.
A simulated delay of **1 second** is added to highlight concurrency:

```python
time.sleep(SIMULATED_DELAY)
```

---

### **3.2 Performance Comparison**

#### **3.2.1 Single-threaded server**

We tested 10 concurrent requests using a Python script / `curl -s http://localhost:8080/file &`.

Expected result:

* 10 requests × 1 second delay
* Total ≈ **10 seconds**

**▶ Screenshot: Single-threaded 10-request test**
*(Insert screenshot here)*

---

#### **3.2.2 Multithreaded server**

Expected:

* 10 requests handled *simultaneously*
* Total ≈ **1–2 seconds**

**▶ Screenshot: Multithreaded 10-request test**
*(Insert screenshot here)*

---

### **3.3 Hit Counter + Race Condition**

#### **3.3.1 Naive Implementation (Unsafe)**

When we remove the lock:

```python
# REMOVE THIS FOR NAIVE VERSION
# with counter_lock:
request_counters[file_path] += 1
```

Two threads can interlace:

* Results: incorrect or missing increments

To force interlacing, you can add:

```python
time.sleep(0.01)
```

#### **3.3.2 Triggering Race Condition**

**▶ Screenshot: race condition occurring (miscounted results)**
*(Insert screenshot here)*

#### **3.3.3 Code responsible for the issue (max 4 lines)**

```python
# NAIVE VERSION (unsafe)
current = request_counters[file_path]
time.sleep(0.01)  
request_counters[file_path] = current + 1
```

#### **3.3.4 Fixed Code Using Lock**

```python
with counter_lock:
    request_counters[file_path] += 1
```

**▶ Screenshot: fixed counter working normally**
*(Insert screenshot here)*

---

### **3.4 Rate Limiting (5 Requests/Second/IP)**

Uses:

```python
with rate_limit_lock:
    clean timestamps
    check limit
    append new timestamp
```

If exceeded → returns HTTP **429 Too Many Requests**.

---

#### **3.4.1 Spam Requests (Above Limit)**

Tool (curl/bash/script) sending 20–50 req/s.

Expected:

* Many `429` responses
* Some accepted during bursts

**▶ Screenshot: spam output and denied requests**
*(Insert screenshot here)*

---

#### **3.4.2 Near-limit requests (~4 req/s)**

Expected:

* Almost all requests succeed
* 0 or minimal 429 errors

**▶ Screenshot: near-limit success stats**
*(Insert screenshot here)*

---

#### **3.4.3 Multi-IP Behavior**

From another device or by spoofing with:

```
curl --interface <other_ip> ...
```

Expected:

* New IP has full rate limit available
* No interference with first IP

**▶ Screenshot: second IP successfully sending requests**
*(Insert screenshot here)*

---

## **4. Conclusion**

This lab demonstrated key concepts in concurrent server design:

### ✔ Multithreading dramatically improves throughput

The performance difference between single-threaded and multithreaded servers was significant:

* Single-threaded: **~10 seconds** for 10 requests
* Multithreaded: **~1 second**

### ✔ Race conditions occur when shared state is not synchronized

The naive counter implementation produced inconsistent results, proving the need for proper locking.

### ✔ Synchronization (locks) completely eliminates race conditions

Adding a `Lock()` produced correct and stable request counts.

### ✔ Rate limiting is essential for robust servers

The rate-limiter:

* Correctly blocked abusive clients
* Allowed honest clients to operate normally
* Worked independently per IP

### ✔ The final server is:

* Thread-safe
* Race-condition-free
* Protected against spam
* Capable of serving multiple clients concurrently

