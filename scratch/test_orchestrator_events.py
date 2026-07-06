import sys
import asyncio
import json
from pathlib import Path

# Add project root to python path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from agents.orchestrator_agent import orchestrator_agent
from google.adk.agents import Context

async def main():
    print("Testing orchestrator with supplier evaluation data...")
    supplier_data = {
        "supplier_id": "SUP-001",
        "supplier_name": "Apex Semiconductor Solutions",
        "country": "Taiwan",
        "region": "East Asia",
        "years_in_business": 18,
        "primary_categories": ["Direct Materials", "Critical Components"],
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
        "esg_score": 88.0,
        "scores": {
            "quality": 95.0,
            "delivery": 92.0,
            "capacity": 85.0,
            "financial": 90.0,
            "compliance": 95.0
        }
    }
    
    prompt = (
        f"Please run a combined supplier evaluation on this supplier data. "
        f"Instructions: Focus on quality certifications and compliance.\n\n"
        f"Supplier Data:\n{json.dumps(supplier_data, indent=2)}"
    )
    
    ctx = Context()
    try:
        async for event in orchestrator_agent.run(ctx=ctx, node_input=prompt):
            print("-" * 50)
            print("Author:", getattr(event, "author", None))
            print("Event class:", event.__class__.__name__)
            print("Event properties:", dir(event))
            
            # Try to get function responses
            if hasattr(event, "get_function_responses"):
                responses = event.get_function_responses()
                if responses:
                    print("Found function responses:")
                    for r in responses:
                        print(f"Tool name: {r.name}")
                        print(f"Response: {r.response}")
            
            # Check content
            if getattr(event, "content", None):
                print("Content:")
                print(event.content)
    except Exception as e:
        print("Error during run:", e)

if __name__ == "__main__":
    asyncio.run(main())
