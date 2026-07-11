import asyncio
import os
from google.genai import types
from google.adk.agents import LlmAgent
from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.artifacts import InMemoryArtifactService

print("GEMINI_API_KEY in os.environ:", "GEMINI_API_KEY" in os.environ)

async def main():
    agent = LlmAgent(name="test", instruction="test", model="gemini-2.5-flash")
    session_service = InMemorySessionService()
    artifact_service = InMemoryArtifactService()
    
    await session_service.create_session(app_name="test", user_id="user", session_id="session")
    
    runner = Runner(
        app_name="test",
        agent=agent,
        session_service=session_service,
        artifact_service=artifact_service,
    )
    
    msg = types.Content(role="user", parts=[types.Part.from_text(text="hello")])
    try:
        async for event in runner.run_async(user_id="user", session_id="session", new_message=msg):
            if hasattr(event, "error_code") and event.error_code:
                print("Runner Event Error:", event.error_message)
            else:
                print("Event type:", type(event))
    except Exception as e:
        print("Exception:", e)

asyncio.run(main())
