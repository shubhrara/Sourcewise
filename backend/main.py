import sys
import os
import json
import uuid
import logging
from pathlib import Path
from typing import Any, Optional
from pydantic import BaseModel

from dotenv import load_dotenv

# Load environment variables from .env file if present
load_dotenv()

# Minimal fix: Ensure GEMINI_API_KEY is set for ADK 2.3.0 and google-genai
if not os.environ.get("GEMINI_API_KEY") and os.environ.get("GOOGLE_API_KEY"):
    os.environ["GEMINI_API_KEY"] = os.environ["GOOGLE_API_KEY"]

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# Add project root to python path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sourcewise-backend")

# Import agents and ADK elements
from google.genai import types
from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.artifacts import InMemoryArtifactService

from agents.orchestrator_agent import orchestrator_agent
from agents.supplier_agent import run_combined_supplier_evaluation
from agents.rfq_agent import run_rfq_comparison
from agents.risk_agent import run_risk_comparison
from agents.negotiation_agent import run_negotiation_strategy
from agents.recommendation_agent import run_procurement_report

app = FastAPI(
    title="SourceWise AI Analyst Backend API",
    description="FastAPI REST adapter for SourceWise AI Procurement Specialist Agents",
    version="2.0"
)

# Enable CORS for the frontend development server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for dev simplicity, can be restricted to specific localhost ports
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize ADK Services globally
session_service = InMemorySessionService()
artifact_service = InMemoryArtifactService()

class SupplierEvaluationRequest(BaseModel):
    supplier_data: dict[str, Any]
    instructions: Optional[str] = None

@app.post("/api/supplier-evaluation")
async def evaluate_supplier(request: SupplierEvaluationRequest):
    supplier_data = request.supplier_data
    instructions = request.instructions or ""
    
    # 1. Clean supplier data key names (e.g. ensuring they match the skill inputs)
    # The skill expects fields like on_time_delivery_pct, defect_rate_pct, credit_rating, etc.
    # Check if manual forms send camelCase and convert if necessary
    
    session_id = f"eval-{uuid.uuid4()}"
    logger.info(f"Starting Supplier Evaluation session: {session_id}")
    
    # Formulate query prompt for ADK orchestrator
    prompt = (
        f"Please perform a combined supplier evaluation on the provided supplier data. "
        f"Instructions: {instructions if instructions else 'Evaluate capabilities and quality.'}\n\n"
        f"Supplier Data:\n{json.dumps(supplier_data)}"
    )
    
    tool_result: Optional[dict[str, Any]] = None
    
    # Attempt to call the orchestrator agent via ADK Runner
    try:
        # Create session
        await session_service.create_session(
            app_name="SourceWise",
            user_id="api-user",
            session_id=session_id
        )
        
        runner = Runner(
            app_name="SourceWise",
            agent=orchestrator_agent,
            session_service=session_service,
            artifact_service=artifact_service
        )
        
        user_message = types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt)]
        )
        
        logger.info("Executing orchestrator_agent via ADK Runner...")
        async for event in runner.run_async(
            user_id="api-user",
            session_id=session_id,
            new_message=user_message
        ):
            # Check if event has function responses (from tool execution)
            if hasattr(event, "get_function_responses"):
                responses = event.get_function_responses()
                for r in responses:
                    logger.info(f"Captured tool response: {r.name}")
                    if r.name == "run_combined_supplier_evaluation":
                        tool_result = r.response
                        break
            
            # If the event itself contains error code, raise it
            if hasattr(event, "error_code") and event.error_code:
                raise RuntimeError(f"ADK Execution Error: {event.error_message}")
                
    except Exception as e:
        logger.warning(f"ADK Orchestrator run failed or bypassed. Error: {e}")
        logger.info("Falling back to direct Python skill call...")
        tool_result = None
        
    # If orchestrator failed or did not return the tool result, execute the fallback direct tool call
    if not tool_result:
        try:
            logger.info("Running deterministic run_combined_supplier_evaluation fallback...")
            # We call the combined supplier evaluation directly on the payload
            tool_result = run_combined_supplier_evaluation(
                supplier_data=supplier_data,
                category="general_commodities"
            )
            logger.info("Direct Python skill evaluation completed successfully.")
        except Exception as e:
            logger.error(f"Fallback execution failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Supplier evaluation failed in both Orchestrator and Fallback mode: {str(e)}"
            )
            
    return tool_result

class RfqAnalysisRequest(BaseModel):
    rfq_data: dict[str, Any]
    quotes: list[dict[str, Any]]
    instructions: Optional[str] = None

@app.post("/api/rfq-analysis")
async def evaluate_rfq(request: RfqAnalysisRequest):
    rfq_data = request.rfq_data
    quotes = request.quotes
    instructions = request.instructions or ""
    
    session_id = f"rfq-{uuid.uuid4()}"
    logger.info(f"Starting RFQ Evaluation session: {session_id}")
    
    prompt = (
        f"Please perform an RFQ analysis comparing the provided supplier quotes against the RFQ requirements. "
        f"Instructions: {instructions if instructions else 'Compare compliance, commercial terms, and technical specifications.'}\n\n"
        f"RFQ Document:\n{json.dumps(rfq_data)}\n\n"
        f"Supplier Quotes:\n{json.dumps(quotes)}"
    )
    
    tool_result: Optional[dict[str, Any]] = None
    
    try:
        await session_service.create_session(
            app_name="SourceWise",
            user_id="api-user",
            session_id=session_id
        )
        
        runner = Runner(
            app_name="SourceWise",
            agent=orchestrator_agent,
            session_service=session_service,
            artifact_service=artifact_service
        )
        
        user_message = types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt)]
        )
        
        logger.info("Executing orchestrator_agent via ADK Runner...")
        async for event in runner.run_async(
            user_id="api-user",
            session_id=session_id,
            new_message=user_message
        ):
            if hasattr(event, "get_function_responses"):
                responses = event.get_function_responses()
                for r in responses:
                    logger.info(f"Captured tool response: {r.name}")
                    if r.name == "run_rfq_comparison":
                        tool_result = r.response
                        break
            
            if hasattr(event, "error_code") and event.error_code:
                raise RuntimeError(f"ADK Execution Error: {event.error_message}")
                
    except Exception as e:
        logger.warning(f"ADK Orchestrator run failed or bypassed. Error: {e}")
        logger.info("Falling back to direct Python skill call...")
        tool_result = None
        
    if not tool_result:
        try:
            logger.info("Running deterministic run_rfq_comparison fallback...")
            tool_result = run_rfq_comparison(
                rfq_data=rfq_data,
                quotes=quotes
            )
            logger.info("Direct Python skill RFQ evaluation completed successfully.")
        except Exception as e:
            logger.error(f"Fallback execution failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"RFQ analysis failed in both Orchestrator and Fallback mode: {str(e)}"
            )
            
    return tool_result


class RiskAssessmentRequest(BaseModel):
    suppliers: list[dict[str, Any]]
    instructions: Optional[str] = None

@app.post("/api/risk-assessment")
async def evaluate_risk(request: RiskAssessmentRequest):
    suppliers = request.suppliers
    instructions = request.instructions or ""
    
    session_id = f"risk-{uuid.uuid4()}"
    logger.info(f"Starting Risk Assessment session: {session_id}")
    
    prompt = (
        f"Please perform a risk assessment comparing the provided suppliers. "
        f"Instructions: {instructions if instructions else 'Analyze financial, operational, ESG, and geopolitical risks.'}\n\n"
        f"Suppliers Data:\n{json.dumps(suppliers)}"
    )
    
    tool_result: Optional[dict[str, Any]] = None
    
    try:
        await session_service.create_session(
            app_name="SourceWise",
            user_id="api-user",
            session_id=session_id
        )
        
        runner = Runner(
            app_name="SourceWise",
            agent=orchestrator_agent,
            session_service=session_service,
            artifact_service=artifact_service
        )
        
        user_message = types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt)]
        )
        
        logger.info("Executing orchestrator_agent via ADK Runner...")
        async for event in runner.run_async(
            user_id="api-user",
            session_id=session_id,
            new_message=user_message
        ):
            if hasattr(event, "get_function_responses"):
                responses = event.get_function_responses()
                for r in responses:
                    logger.info(f"Captured tool response: {r.name}")
                    if r.name == "run_risk_comparison":
                        tool_result = r.response
                        break
            
            if hasattr(event, "error_code") and event.error_code:
                raise RuntimeError(f"ADK Execution Error: {event.error_message}")
                
    except Exception as e:
        logger.warning(f"ADK Orchestrator run failed or bypassed. Error: {e}")
        logger.info("Falling back to direct Python skill call...")
        tool_result = None
        
    if not tool_result:
        try:
            logger.info("Running deterministic run_risk_comparison fallback...")
            tool_result = run_risk_comparison(
                suppliers=suppliers
            )
            logger.info("Direct Python skill Risk evaluation completed successfully.")
        except Exception as e:
            logger.error(f"Fallback execution failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Risk assessment failed in both Orchestrator and Fallback mode: {str(e)}"
            )
            
    return tool_result


class NegotiationStrategyRequest(BaseModel):
    negotiation_data: dict[str, Any]
    instructions: Optional[str] = None

@app.post("/api/negotiation-strategy")
async def evaluate_negotiation(request: NegotiationStrategyRequest):
    negotiation_data = request.negotiation_data
    instructions = request.instructions or ""
    
    session_id = f"neg-{uuid.uuid4()}"
    logger.info(f"Starting Negotiation Strategy session: {session_id}")
    
    prompt = (
        f"Please perform a negotiation strategy analysis for the provided supplier. "
        f"Instructions: {instructions if instructions else 'Formulate objectives, tactics, concessions, and Kraljic Quadrant.'}\n\n"
        f"Negotiation Data:\n{json.dumps(negotiation_data)}"
    )
    
    tool_result: Optional[dict[str, Any]] = None
    
    try:
        await session_service.create_session(
            app_name="SourceWise",
            user_id="api-user",
            session_id=session_id
        )
        
        runner = Runner(
            app_name="SourceWise",
            agent=orchestrator_agent,
            session_service=session_service,
            artifact_service=artifact_service
        )
        
        user_message = types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt)]
        )
        
        logger.info("Executing orchestrator_agent via ADK Runner...")
        async for event in runner.run_async(
            user_id="api-user",
            session_id=session_id,
            new_message=user_message
        ):
            if hasattr(event, "get_function_responses"):
                responses = event.get_function_responses()
                for r in responses:
                    logger.info(f"Captured tool response: {r.name}")
                    if r.name == "run_negotiation_strategy":
                        tool_result = r.response
                        break
            
            if hasattr(event, "error_code") and event.error_code:
                raise RuntimeError(f"ADK Execution Error: {event.error_message}")
                
    except Exception as e:
        logger.warning(f"ADK Orchestrator run failed or bypassed. Error: {e}")
        logger.info("Falling back to direct Python skill call...")
        tool_result = None
        
    if not tool_result:
        try:
            logger.info("Running deterministic run_negotiation_strategy fallback...")
            tool_result = run_negotiation_strategy(
                negotiation_data=negotiation_data
            )
            logger.info("Direct Python skill Negotiation evaluation completed successfully.")
        except Exception as e:
            logger.error(f"Fallback execution failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Negotiation analysis failed in both Orchestrator and Fallback mode: {str(e)}"
            )
            
    return tool_result


class ProcurementRecommendationRequest(BaseModel):
    metadata: dict[str, Any]
    suppliers: list[dict[str, Any]]
    instructions: Optional[str] = None

@app.post("/api/procurement-recommendation")
async def evaluate_procurement_recommendation(request: ProcurementRecommendationRequest):
    metadata = request.metadata
    suppliers = request.suppliers
    instructions = request.instructions or ""
    
    session_id = f"rec-{uuid.uuid4()}"
    logger.info(f"Starting Procurement Recommendation session: {session_id}")
    
    prompt = (
        f"Please perform a procurement recommendation report using the provided supplier evaluations. "
        f"Instructions: {instructions if instructions else 'Synthesise findings into final award recommendations.'}\n\n"
        f"Metadata:\n{json.dumps(metadata)}\n\n"
        f"Suppliers Data:\n{json.dumps(suppliers)}"
    )
    
    tool_result: Optional[dict[str, Any]] = None
    
    try:
        await session_service.create_session(
            app_name="SourceWise",
            user_id="api-user",
            session_id=session_id
        )
        
        runner = Runner(
            app_name="SourceWise",
            agent=orchestrator_agent,
            session_service=session_service,
            artifact_service=artifact_service
        )
        
        user_message = types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt)]
        )
        
        logger.info("Executing orchestrator_agent via ADK Runner...")
        async for event in runner.run_async(
            user_id="api-user",
            session_id=session_id,
            new_message=user_message
        ):
            if hasattr(event, "get_function_responses"):
                responses = event.get_function_responses()
                for r in responses:
                    logger.info(f"Captured tool response: {r.name}")
                    if r.name == "run_procurement_report":
                        tool_result = r.response
                        break
            
            if hasattr(event, "error_code") and event.error_code:
                raise RuntimeError(f"ADK Execution Error: {event.error_message}")
                
    except Exception as e:
        logger.warning(f"ADK Orchestrator run failed or bypassed. Error: {e}")
        logger.info("Falling back to direct Python skill call...")
        tool_result = None
        
    if not tool_result:
        try:
            logger.info("Running deterministic run_procurement_report fallback...")
            tool_result = run_procurement_report(
                metadata=metadata,
                suppliers=suppliers
            )
            logger.info("Direct Python skill Procurement Recommendation completed successfully.")
        except Exception as e:
            logger.error(f"Fallback execution failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Procurement Recommendation failed in both Orchestrator and Fallback mode: {str(e)}"
            )
            
    return tool_result


# ---------------------------------------------------------------------------
# Homepage free-text chat endpoint
# Thin forwarder — no routing logic here. The orchestrator decides which
# specialist agent(s) to invoke based on its system prompt.
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    prompt: str

@app.post("/api/chat")
async def chat(request: ChatRequest):
    session_id = f"chat-{uuid.uuid4()}"
    logger.info(f"[/api/chat] New session: {session_id}")
    logger.info(f"[/api/chat] Prompt: {request.prompt[:200]}...")

    try:
        await session_service.create_session(
            app_name="SourceWise",
            user_id="api-user",
            session_id=session_id,
        )

        runner = Runner(
            app_name="SourceWise",
            agent=orchestrator_agent,
            session_service=session_service,
            artifact_service=artifact_service,
        )

        user_message = types.Content(
            role="user",
            parts=[types.Part.from_text(text=request.prompt)],
        )

        final_text = ""
        agent_path: list[str] = []

        logger.info("[/api/chat] Executing orchestrator_agent via ADK Runner...")
        async for event in runner.run_async(
            user_id="api-user",
            session_id=session_id,
            new_message=user_message,
        ):
            # Track which agents participated
            author = getattr(event, "author", None)
            if author and author not in agent_path:
                agent_path.append(author)

            # Collect text content from events
            if hasattr(event, "content") and event.content and event.content.parts:
                for part in event.content.parts:
                    if hasattr(part, "text") and part.text:
                        final_text = part.text  # keep overwriting — last text wins

            if hasattr(event, "error_code") and event.error_code:
                raise RuntimeError(f"ADK Execution Error: {event.error_message}")

        logger.info(f"[/api/chat] Agent path: {' → '.join(agent_path)}")
        logger.info(f"[/api/chat] Response length: {len(final_text)} chars")

        if not final_text:
            raise HTTPException(
                status_code=502,
                detail="Orchestrator did not produce a text response.",
            )

        return {"response": final_text, "agent_path": agent_path}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[/api/chat] Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    _port = int(os.environ.get("PORT", 8000))
    logger.info(f"Starting SourceWise backend on port {_port}")
    # Force reload of prompts
    uvicorn.run(app, host="0.0.0.0", port=_port)
