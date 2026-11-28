import sys
import asyncio
from pathlib import Path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from agents.orchestrator_agent import orchestrator_agent
from google.adk.agents import Context

prompt = "Evaluate this supplier: TEST-1, on time delivery 99%"

async def main():
    print("Running orchestrator with Context...")
    try:
        ctx = Context()
        async for event in orchestrator_agent.run(ctx=ctx, node_input=prompt):
            print("Event:", event)
    except Exception as e:
        print("Error:", e)

if __name__ == "__main__":
    asyncio.run(main())
