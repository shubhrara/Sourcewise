import requests
import json

url = "http://localhost:8000/api/chat"
headers = {"Content-Type": "application/json"}

prompts = [
    "I want to evaluate a supplier",
    "Compare supplier quotes",
    "Assess supplier risk",
    "Help me negotiate",
    "Recommend the best supplier",
    "What is supplier risk?"
]

for p in prompts:
    print(f"\nPrompt: '{p}'")
    payload = {"prompt": p}
    try:
        response = requests.post(url, json=payload, headers=headers)
        if response.status_code == 200:
            res = response.json()
            print(f"Agent Path: {res.get('agent_path')}")
            print(f"Response: {res.get('response')}")
        else:
            print(f"Error {response.status_code}: {response.text}")
    except Exception as e:
        print(f"Error: {e}")
