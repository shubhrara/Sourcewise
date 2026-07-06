import sys
import asyncio
from pathlib import Path

# Add project root to python path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from google.adk import Runner
from google.genai import types
from agents.orchestrator_agent import orchestrator_agent
from google.adk.sessions import InMemorySessionService
from google.adk.artifacts import InMemoryArtifactService

async def main():
    print("Initializing Runner...")
    try:
        session_service = InMemorySessionService()
        artifact_service = InMemoryArtifactService()
        
        session = await session_service.create_session(
            app_name="SourceWise",
            user_id="test-user",
            session_id="test-session"
        )
        print(f"Session created successfully: {session.id}")
        
        runner = Runner(
            app_name="SourceWise",
            agent=orchestrator_agent,
            session_service=session_service,
            artifact_service=artifact_service
        )
        print("Runner initialized successfully!")
        
        print("Running query...")
        prompt = "Evaluate this supplier: TEST-1, on time delivery 99%"
        user_message = types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt)]
        )
        
        async for event in runner.run_async(
            user_id="test-user",
            session_id="test-session",
            new_message=user_message
        ):
            print("Event yielded:", event)
            if hasattr(event, "content") and event.content:
                text_part = event.content.parts[0].text if event.content.parts else ""
                print("Text:", text_part)
            
            # Check for function responses in event
            if hasattr(event, "content") and event.content:
                # We can check get_function_responses
                if hasattr(event, "get_function_responses"):
                    responses = event.get_function_responses()
                    if responses:
                        print("Found function responses:")
                        for r in responses:
                            print(f"Tool: {r.name}, Output: {r.response}")
    except Exception as e:
        print("Error during runner execution:", e)

if __name__ == "__main__":
    asyncio.run(main())
