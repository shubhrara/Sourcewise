import os
from google.adk.agents import LlmAgent

print("GEMINI_API_KEY set:", "GEMINI_API_KEY" in os.environ)
print("GOOGLE_API_KEY set:", "GOOGLE_API_KEY" in os.environ)

try:
    agent = LlmAgent(name="test", instruction="test", model="gemini-2.5-flash")
    print("Agent created successfully.")
    # Attempt to see if it complains about API key
    client = getattr(agent, "client", None)
    if client:
        print("Agent client:", client)
except Exception as e:
    print("Error creating agent:", e)

# Test google.genai directly if present
try:
    from google import genai
    client = genai.Client()
    print("genai.Client created successfully.")
except Exception as e:
    print("Error creating genai.Client:", e)
