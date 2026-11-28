import requests
import json

url = "http://127.0.0.1:8000/api/supplier-evaluation"

supplier_data = {
    "supplier_id": "SUP-001",
    "supplier_name": "Apex Semiconductor Solutions",
    "country": "Taiwan",
    "years_in_business": 18,
    "annual_revenue_usd": 450000000.0,
    "credit_rating": "A+",
    "on_time_delivery_pct": 96.5,
    "defect_rate_pct": 0.4,
    "current_utilisation_pct": 78.0,
    "certifications": ["ISO 9001", "ISO 14001", "ISO 27001", "IATF 16949"],
    "regulatory_violations_last_3y": 0,
    "export_control_compliant": True,
    "single_source_risk": False,
    "geographic_risk_score": 3.5,
    "esg_score": 88.0
}

payload = {
    "supplier_data": supplier_data,
    "instructions": "Focus on certifications."
}

try:
    print(f"Sending POST request to {url}...")
    response = requests.post(url, json=payload)
    print("Status code:", response.status_code)
    if response.status_code == 200:
        result = response.json()
        print("Success! Summary result:")
        print(f"Supplier: {result['profile']['supplier_name']}")
        print(f"Recommendation: {result['profile']['recommendation']}")
        print(f"Composite Score: {result['profile']['scores']['composite']:.1f}")
        print(f"Strengths: {result['scorecard']['strengths']}")
    else:
        print("Error details:", response.text)
except Exception as e:
    print("Request failed:", e)
