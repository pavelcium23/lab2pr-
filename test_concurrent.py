#!/usr/bin/env python3
"""
Test script for concurrent requests to the server - FIXED VERSION
"""

import requests
import threading
import time
import sys

def make_request(url, request_id):
    """Make a single request and measure time."""
    start_time = time.time()
    try:
        response = requests.get(url, timeout=10)
        end_time = time.time()
        duration = end_time - start_time
        print(f"Request {request_id}: {response.status_code} in {duration:.2f}s")
        return duration, response.status_code
    except Exception as e:
        end_time = time.time()
        duration = end_time - start_time
        print(f"Request {request_id}: ERROR {e} in {duration:.2f}s")
        return duration, 0

def test_concurrent_requests(base_url, num_requests, test_name):
    """Test multiple concurrent requests."""
    print(f"\n{'='*50}")
    print(f"Starting {test_name}")
    print(f"{'='*50}")
    
    threads = []
    results = []
    
    start_time = time.time()
    
    # Create and start threads
    for i in range(num_requests):
        thread = threading.Thread(
            target=lambda idx=i: results.append(make_request(base_url, idx))
        )
        threads.append(thread)
        thread.start()
    
    # Wait for all threads to complete
    for thread in threads:
        thread.join()
    
    total_time = time.time() - start_time
    
    # Calculate statistics
    successful_requests = sum(1 for _, status in results if status == 200)
    total_duration = sum(duration for duration, _ in results)
    avg_duration = total_duration / len(results) if results else 0
    
    print(f"\n{test_name} Results:")
    print(f"Total time: {total_time:.2f}s")
    print(f"Successful requests: {successful_requests}/{num_requests}")
    print(f"Average request duration: {avg_duration:.2f}s")
    if total_time > 0:
        print(f"Requests per second: {successful_requests/total_time:.2f}")
    else:
        print(f"Requests per second: ∞")
    
    return total_time, successful_requests

def test_rate_limiting(base_url, num_requests=10):
    """Test rate limiting by making rapid requests."""
    print(f"\n{'='*50}")
    print(f"Testing Rate Limiting with {num_requests} requests")
    print(f"{'='*50}")
    
    # Make rapid requests (should hit rate limit)
    print(f"Making {num_requests} rapid requests (should trigger rate limiting):")
    
    successful = 0
    rate_limited = 0
    errors = 0
    
    for i in range(num_requests):
        start_time = time.time()
        try:
            response = requests.get(base_url, timeout=5)
            duration = time.time() - start_time
            status_msg = f"Status: {response.status_code}"
            if response.status_code == 429:
                status_msg += " (RATE LIMITED)"
                rate_limited += 1
            elif response.status_code == 200:
                successful += 1
            print(f"Request {i+1}: {status_msg} in {duration:.2f}s")
        except Exception as e:
            duration = time.time() - start_time
            errors += 1
            print(f"Request {i+1}: ERROR {e} in {duration:.2f}s")
        
        # Small delay between requests to make them rapid but not instantaneous
        time.sleep(0.05)
    
    print(f"\nRate Limiting Results:")
    print(f"Successful: {successful}/{num_requests}")
    print(f"Rate Limited: {rate_limited}/{num_requests}")
    print(f"Errors: {errors}/{num_requests}")

def test_normal_rate(base_url, requests_per_second=4, duration_seconds=5):
    """Test requests just below rate limit."""
    print(f"\n{'='*50}")
    print(f"Testing Normal Rate ({requests_per_second} req/sec for {duration_seconds} seconds)")
    print(f"{'='*50}")
    
    successful = 0
    total = 0
    
    # Test over specified seconds
    for second in range(duration_seconds):
        print(f"\nSecond {second + 1}:")
        for req in range(requests_per_second):
            total += 1
            start_time = time.time()
            try:
                response = requests.get(base_url, timeout=5)
                duration = time.time() - start_time
                if response.status_code == 200:
                    successful += 1
                    print(f"  Request {req+1}: 200 OK in {duration:.2f}s")
                else:
                    print(f"  Request {req+1}: {response.status_code} in {duration:.2f}s")
            except Exception as e:
                print(f"  Request {req+1}: ERROR {e}")
        
        time.sleep(1)  # Wait for next second
    
    print(f"\nNormal Rate Results: {successful}/{total} successful requests")
    print(f"Success rate: {(successful/total)*100:.1f}%")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_concurrent.py <base_url> [num_requests]")
        print("Example: python test_concurrent.py http://localhost:8080/celebrities.pdf")
        print("Example: python test_concurrent.py http://localhost:8080/celebrities.pdf 7")
        print("Example: python test_concurrent.py http://localhost:8080/ 15")
        sys.exit(1)
    
    base_url = sys.argv[1]
    
    # Get number of requests from command line, default to 10
    num_requests = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    
    print(f"Testing URL: {base_url}")
    print(f"Number of concurrent requests: {num_requests}")
    
    # Test 1: Concurrent requests with user-specified number
    test_concurrent_requests(base_url, num_requests, f"{num_requests} Concurrent Requests")
    
    # Test 2: Rate limiting (use smaller number for demo)
    test_rate_limiting(base_url, min(num_requests, 15))
    
    # Test 3: Normal rate (use same number of requests per second as user specified, max 4)
    test_normal_rate(base_url, min(num_requests, 4), 3)