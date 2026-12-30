import os
import requests
import json
import time

URL = "http://127.0.0.1:8000/chat"
VALID_API_KEY = os.environ.get("ADMIN_API_KEY", "<your-admin-api-key>")
INVALID_API_KEY = os.environ.get("ADMIN_API_KEY", "<your-admin-api-key>")

def run_tests():
    print("--- STARTING SECURITY TESTS ---")

    # Test 1: No API Key
    try:
        r1 = requests.post(URL, json={"message": "hello"})
        assert r1.status_code == 401, f"Expected 401, got {r1.status_code}"
        print("✅ Test 1 Passed: No API Key -> 401 Unauthorized")
    except AssertionError as e:
        print(f"❌ Test 1 Failed: {e}")

    # Test 2: Invalid API Key
    try:
        r2 = requests.post(URL, headers={"X-API-Key": INVALID_API_KEY}, json={"message": "hello"})
        assert r2.status_code == 401, f"Expected 401, got {r2.status_code}"
        print("✅ Test 2 Passed: Invalid API Key -> 401 Unauthorized")
    except AssertionError as e:
        print(f"❌ Test 2 Failed: {e}")

    # Test 3: Valid API Key
    try:
        r3 = requests.post(URL, headers={"X-API-Key": VALID_API_KEY}, json={"message": "Hello Jarvis", "session_id": "sec_test"})
        assert r3.status_code == 200, f"Expected 200, got {r3.status_code}"
        print("✅ Test 3 Passed: Valid API Key -> 200 OK")
    except AssertionError as e:
        print(f"❌ Test 3 Failed: {e}")

    # Test 4: Calculate tool hardening (exponent attack)
    try:
        long_expr = "9" * 150
        r4 = requests.post(URL, headers={"X-API-Key": VALID_API_KEY}, json={"message": f"calculate {long_expr}", "session_id": "sec_test"})
        assert r4.status_code == 200, f"Expected 200, got {r4.status_code}"
        resp4 = r4.json()
        assert resp4.get("type") == "tool" and resp4.get("tool") == "calculate", "Should have executed calculate tool"
        assert "too long" in str(resp4.get("result", {})).lower(), f"Did not catch length limit: {resp4.get('result')}"
        print("✅ Test 4 Passed: Calculate tool length limit caught massive input")
    except AssertionError as e:
        print(f"❌ Test 4 Failed: {e}")

    # Test 5: Rate Limiting
    print("Testing rate limiter (20 requests per minute) - sending 25 requests...")
    count_429 = 0
    count_200 = 0
    for i in range(25):
        rs = requests.post(URL, headers={"X-API-Key": VALID_API_KEY}, json={"message": f"test {i}"})
        if rs.status_code == 429:
            count_429 += 1
        elif rs.status_code == 200:
            count_200 += 1
        time.sleep(0.05)
    
    try:
        assert count_429 > 0, "Expected to hit rate limit (429), but didn't."
        print(f"✅ Test 5 Passed: Hit rate limit. ({count_200} succeeded, {count_429} rate-limited)")
    except AssertionError as e:
        print(f"❌ Test 5 Failed: {e} ({count_200} succeeded)")

    print("--- TESTS FINISHED ---")

if __name__ == "__main__":
    run_tests()
