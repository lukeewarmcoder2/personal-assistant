import os
import requests
import json

# Test the chat endpoint
url = "http://127.0.0.1:8000/chat"
headers = {
    "X-API-Key": os.environ.get("ADMIN_API_KEY", "<your-admin-api-key>"),
    "Content-Type": "application/json"
}
data = {
    "message": "Hello Jarvis",
    "session_id": "test"
}

try:
    response = requests.post(url, headers=headers, json=data)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
except Exception as e:
    print(f"Error: {e}")
