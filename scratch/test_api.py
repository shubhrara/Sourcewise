import requests
import json
import sys

url = "http://localhost:8000/api/chat"
headers = {"Content-Type": "application/json"}
payload = {"prompt": "Hello!"}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=30)
    print("Status Code:", response.status_code)
    print("Response JSON:", response.json())
    if response.status_code == 200:
        print("Success! /api/chat returns HTTP 200.")
        sys.exit(0)
    else:
        print("Failed.")
        sys.exit(1)
except Exception as e:
    print("Error:", e)
    sys.exit(1)
