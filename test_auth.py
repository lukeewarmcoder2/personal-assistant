import os
import requests
import json
import uuid

URL_REG = "http://127.0.0.1:8000/auth/register"
URL_LOG = "http://127.0.0.1:8000/auth/login"
URL_CHAT = "http://127.0.0.1:8000/chat/"

ADMIN_KEY = os.environ.get("ADMIN_API_KEY", "<your-admin-api-key>")
test_user = f"user_{uuid.uuid4().hex[:6]}"
test_pass = "secure123"

def run_tests():
    print("--- STARTING AUTHENTICATION TESTS ---")

    # 1. Admin Access
    print("1. Testing Admin Access...")
    r1 = requests.post(URL_CHAT, headers={"X-API-Key": ADMIN_KEY}, json={"message": "I am admin"})
    assert r1.status_code == 200, f"Expected 200, got {r1.status_code}. Response: {r1.text}"
    print("✅ Admin access successful")

    # 2. Register
    print("2. Testing User Registration...")
    r2 = requests.post(URL_REG, json={"username": test_user, "password": test_pass})
    assert r2.status_code == 200, f"Expected 200, got {r2.status_code}"
    print(f"✅ User {test_user} registered")

    # 3. Login
    print("3. Testing User Login...")
    r3 = requests.post(URL_LOG, json={"username": test_user, "password": test_pass})
    assert r3.status_code == 200, "Failed to login"
    token = r3.json().get("token")
    assert token, "No token returned"
    print("✅ Session token received")

    # 4. Access API with Token
    print("4. Testing Chat Access with Bearer Token...")
    r4 = requests.post(
        URL_CHAT, 
        headers={"Authorization": f"Bearer {token}"}, 
        json={"message": "I am a standard user. Add 2 + 2.", "session_id": "test"}
    )
    assert r4.status_code == 200, f"Expected 200, got {r4.status_code}"
    print("✅ User chat accepted")

    # 5. Invalid Login
    print("5. Testing Bad Login...")
    r5 = requests.post(URL_LOG, json={"username": test_user, "password": "wrong"})
    assert r5.status_code == 401, "Expected 401 for bad password"
    print("✅ Bad login correctly rejected")

    print("--- ALL TESTS PASSED ---")

if __name__ == "__main__":
    run_tests()
