"""
main.py

FastAPI adapter for the SourceWise procurement analysis system.

Every structured workflow goes through :func:`backend.llm_runner.run_workflow`,
which reports *which* engine served the response via ``_meta.execution_path``:

    "adk"                 the ADK orchestrator delegated to a specialist whose
                          tool produced the returned payload
    "deterministic"       the orchestrator finished without invoking its tool
    "deterministic_error" the orchestrator raised (for example a quota error)

The deterministic skill engines are the same Python functions the specialists
call as tools, so both paths return identical structures; the difference is
where the orchestration decision was made, and that difference is never hidden.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

load_dotenv()

# Make the project root importable before any project module is imported.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import hmac

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from backend import ai_summary, demo_datasets, documents, repository
from backend.arg_check import ExpectedArgs
from backend.config import API_KEY_EXEMPT_PATHS, ensure_provider_env, settings
from backend.mcp_catalogue import (
    CATALOGUE_TOOLS,
    CatalogueLookupError,
    lookup_from_catalogue,
)
from backend.llm_runner import run_conversation, run_workflow

ensure_provider_env()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sourcewise-backend")

# --- Deterministic skill engines (also registered as ADK agent tools) --------
from agents.negotiation_agent import NegotiationData, run_negotiation_strategy
from agents.recommendation_agent import run_procurement_report
from agents.rfq_agent import run_rfq_comparison
from agents.risk_agent import run_risk_comparison
from agents.supplier_agent import (
    run_combined_supplier_evaluation,
    run_supplier_comparison,
)
from skills.risk_assessment_skill.scripts.risk_engine import (
    InsufficientRiskDataError,
    InvalidRiskInputError,
)

app = FastAPI(
    title="SourceWise AI Analyst Backend API",
    description="FastAPI REST adapter for SourceWise AI Procurement Specialist Agents",
    version="2.1",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def require_api_key(request: Request, call_next):
    """Enforce the optional shared-secret gate.

    Authentication is deliberately absent unless ``SOURCEWISE_API_KEY`` is set:
    this is a single-tenant analyst tool with no user accounts, and inventing a
    user system would be security theatre. What it does need is a way to stop a
    loopback-bound service being trivially opened up. When the key is set, every
    ``/api`` route except the health probe requires ``X-API-Key``.
    """
    if settings.api_key and request.method != "OPTIONS":
        path = request.url.path
        if path.startswith("/api") and path not in API_KEY_EXEMPT_PATHS:
            supplied = request.headers.get("x-api-key", "")
            if not hmac.compare_digest(supplied, settings.api_key):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Missing or invalid API key."},
                )
    return await call_next(request)


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------


class SupplierEvaluationRequest(BaseModel):
    supplier_data: dict[str, Any]
    category: str = "general_commodities"
    instructions: Optional[str] = None


class SupplierComparisonRequest(BaseModel):
    suppliers: list[dict[str, Any]] = Field(..., min_length=1)
    category: str = "general_commodities"
    instructions: Optional[str] = None


class RfqAnalysisRequest(BaseModel):
    rfq_data: dict[str, Any]
    quotes: list[dict[str, Any]] = Field(..., min_length=1)
    instructions: Optional[str] = None


class RiskAssessmentRequest(BaseModel):
    suppliers: list[dict[str, Any]] = Field(..., min_length=1)
    instructions: Optional[str] = None


class NegotiationStrategyRequest(BaseModel):
    negotiation_data: dict[str, Any]
    instructions: Optional[str] = None


class ProcurementRecommendationRequest(BaseModel):
    metadata: dict[str, Any]
    suppliers: list[dict[str, Any]] = Field(..., min_length=1)
    instructions: Optional[str] = None


class ChatRequest(BaseModel):
    prompt: str = Field(..., min_length=1)

    @field_validator("prompt")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        # min_length alone accepts a string of spaces, which would spend a model
        # call on an empty question.
        stripped = value.strip()
        if not stripped:
            raise ValueError("prompt must not be blank")
        return stripped


class CatalogueLookupRequest(BaseModel):
    """A question answerable from the supplier catalogue via MCP."""

    question: str = Field(..., min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("question must not be blank")
        return stripped


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _with_meta(result: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    """Attach execution provenance to a workflow payload."""
    payload = dict(result)
    payload["_meta"] = meta
    return payload


def _instruction_text(instructions: Optional[str], default: str) -> str:
    return instructions.strip() if instructions and instructions.strip() else default


async def _execute(
    workflow: str,
    *,
    prompt: str,
    tool_names: tuple[str, ...],
    fallback,
    request_payload: Any,
    expected_args: ExpectedArgs,
) -> dict[str, Any]:
    """Run a workflow, persist it, and return the payload with provenance."""
    result, meta = await run_workflow(
        prompt,
        tool_names=tool_names,
        fallback=fallback,
        workflow=workflow,
        expected_args=expected_args,
    )
    summary_status = ai_summary.STATUS_NOT_RUN
    if workflow in ai_summary.SUMMARY_WORKFLOWS:
        summary = None
        if meta.execution_path == "adk":
            started = time.monotonic()
            summary, summary_status = await ai_summary.write_summary(workflow, result)
            meta.duration_ms += int((time.monotonic() - started) * 1000)
        result = {**result, "ai_summary": summary}
    meta_dict = meta.as_dict()
    meta_dict["ai_summary_status"] = summary_status
    run_id = repository.save_run(
        workflow=workflow,
        meta=meta_dict,
        request_payload=request_payload,
        result=result,
    )
    meta_dict["run_id"] = run_id
    return _with_meta(result, meta_dict)


# ---------------------------------------------------------------------------
# Structured workflow endpoints
# ---------------------------------------------------------------------------


@app.post("/api/supplier-evaluation")
async def evaluate_supplier(request: SupplierEvaluationRequest) -> dict[str, Any]:
    """Profile and score a single supplier."""
    prompt = (
        "Call the run_combined_supplier_evaluation tool for this supplier. "
        "Do not call run_supplier_profile or run_supplier_scoring. "
        "Do not answer from your own reasoning.\n\n"
        f"Focus: {_instruction_text(request.instructions, 'Evaluate capabilities and quality.')}\n"
        f"Category: {request.category}\n\n"
        f"Supplier Data:\n{json.dumps(request.supplier_data)}"
    )
    return await _execute(
        "supplier-evaluation",
        prompt=prompt,
        tool_names=("run_combined_supplier_evaluation",),
        fallback=lambda: run_combined_supplier_evaluation(
            supplier_data=request.supplier_data, category=request.category
        ),
        request_payload=request.model_dump(),
        expected_args=ExpectedArgs(
            {"supplier_data": request.supplier_data, "category": request.category},
            defaults={"category": "general_commodities"},
        ),
    )


@app.post("/api/supplier-comparison")
async def compare_suppliers(request: SupplierComparisonRequest) -> dict[str, Any]:
    """Rank multiple suppliers against each other."""
    prompt = (
        "Call the run_supplier_comparison tool for these suppliers. "
        "Do not answer from your own reasoning.\n\n"
        f"Focus: {_instruction_text(request.instructions, 'Rank suppliers by weighted score.')}\n"
        f"Category: {request.category}\n\n"
        f"Suppliers:\n{json.dumps(request.suppliers)}"
    )
    return await _execute(
        "supplier-comparison",
        prompt=prompt,
        tool_names=("run_supplier_comparison",),
        fallback=lambda: run_supplier_comparison(
            suppliers=request.suppliers, category=request.category
        ),
        request_payload=request.model_dump(),
        expected_args=ExpectedArgs(
            {"suppliers": request.suppliers, "category": request.category},
            defaults={"category": "general_commodities"},
        ),
    )


@app.post("/api/rfq-analysis")
async def evaluate_rfq(request: RfqAnalysisRequest) -> dict[str, Any]:
    """Compare supplier quotes against an RFQ."""
    # Total cost and MOQ compliance are meaningless without a quantity, and the
    # engine's silent 1,000-unit default made real tenders look 25x cheaper.
    if not (request.rfq_data.get("quantity") or request.rfq_data.get("required_quantity")):
        raise HTTPException(
            status_code=422,
            detail=(
                "The RFQ must include a 'quantity' (or 'required_quantity'). "
                "Total cost and MOQ compliance cannot be calculated without it."
            ),
        )
    prompt = (
        "Call the run_rfq_comparison tool for this RFQ and its quotes. "
        "Do not answer from your own reasoning.\n\n"
        f"Focus: {_instruction_text(request.instructions, 'Compare compliance, commercial terms, and technical specifications.')}\n\n"
        f"RFQ Document:\n{json.dumps(request.rfq_data)}\n\n"
        f"Supplier Quotes:\n{json.dumps(request.quotes)}"
    )
    return await _execute(
        "rfq-analysis",
        prompt=prompt,
        tool_names=("run_rfq_comparison",),
        fallback=lambda: run_rfq_comparison(
            rfq_data=request.rfq_data, quotes=request.quotes
        ),
        request_payload=request.model_dump(),
        expected_args=ExpectedArgs(
            {"rfq_data": request.rfq_data, "quotes": request.quotes}
        ),
    )


def _risk_validation_error(exc: Exception) -> HTTPException:
    """Turn a risk-engine validation failure into an actionable 422.

    This runs before the orchestrator so an incomplete payload never spends a
    model call, and so the caller sees exactly which dimensions cannot be
    assessed instead of receiving a fabricated low-risk composite.
    """
    if isinstance(exc, InsufficientRiskDataError):
        return HTTPException(
            status_code=422,
            detail={
                "code": "insufficient_risk_data",
                "message": str(exc),
                "supplier_id": exc.supplier_id,
                "supplier_name": exc.supplier_name,
                "missing_dimensions": exc.missing_dimensions,
                "missing_inputs": exc.missing_inputs,
            },
        )
    return HTTPException(
        status_code=422,
        detail={"code": "invalid_risk_input", "message": str(exc)},
    )


@app.post("/api/risk-assessment")
async def evaluate_risk(request: RiskAssessmentRequest) -> dict[str, Any]:
    """Assess and rank supplier risk."""
    # Validate the deterministic input first: a payload without the ten
    # dimensions (or the raw signals needed to infer them) must fail clearly,
    # not be turned into a plausible-looking score by the model or by defaults.
    try:
        validated = run_risk_comparison(suppliers=request.suppliers)
    except (InsufficientRiskDataError, InvalidRiskInputError) as exc:
        raise _risk_validation_error(exc) from exc

    prompt = (
        "Call the run_risk_comparison tool for these suppliers. "
        "Call it even when only one supplier is given. Do not call "
        "run_risk_assessment. Do not answer from your own reasoning.\n\n"
        f"Focus: {_instruction_text(request.instructions, 'Analyze financial, operational, ESG, and geopolitical risks.')}\n\n"
        f"Suppliers Data:\n{json.dumps(request.suppliers)}"
    )
    return await _execute(
        "risk-assessment",
        prompt=prompt,
        tool_names=("run_risk_comparison",),
        fallback=lambda: validated,
        request_payload=request.model_dump(),
        expected_args=ExpectedArgs({"suppliers": request.suppliers}),
    )


def _normalise_negotiation_args(args: dict[str, Any]) -> dict[str, Any]:
    """Fill in the tool's own defaults, so leaving one out is not a change."""
    data = NegotiationData.model_validate(args["negotiation_data"])
    return {**args, "negotiation_data": data.model_dump()}


@app.post("/api/negotiation-strategy")
async def evaluate_negotiation(request: NegotiationStrategyRequest) -> dict[str, Any]:
    """Build a negotiation strategy for one supplier."""
    # Validate before spending a model call: a zero volume or price cannot
    # produce a price band, and the reservation-price arithmetic would divide
    # by zero. The deterministic result is reused as the fallback.
    try:
        validated = run_negotiation_strategy(negotiation_data=request.negotiation_data)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_negotiation_input", "message": str(exc)},
        ) from exc

    prompt = (
        "Call the run_negotiation_strategy tool for this supplier. "
        "Do not call run_negotiation_comparison. "
        "Do not answer from your own reasoning.\n\n"
        f"Focus: {_instruction_text(request.instructions, 'Formulate objectives, tactics, concessions, and Kraljic quadrant.')}\n\n"
        f"Negotiation Data:\n{json.dumps(request.negotiation_data)}"
    )
    return await _execute(
        "negotiation-strategy",
        prompt=prompt,
        tool_names=("run_negotiation_strategy",),
        fallback=lambda: validated,
        request_payload=request.model_dump(),
        expected_args=ExpectedArgs(
            {"negotiation_data": request.negotiation_data},
            normalise=_normalise_negotiation_args,
        ),
    )


@app.post("/api/procurement-recommendation")
async def evaluate_procurement_recommendation(
    request: ProcurementRecommendationRequest,
) -> dict[str, Any]:
    """Produce the consolidated award recommendation."""
    prompt = (
        "Call the run_procurement_report tool for these supplier summaries. "
        "Do not answer from your own reasoning.\n\n"
        f"Focus: {_instruction_text(request.instructions, 'Synthesise findings into final award recommendations.')}\n\n"
        f"Metadata:\n{json.dumps(request.metadata)}\n\n"
        f"Suppliers Data:\n{json.dumps(request.suppliers)}"
    )
    return await _execute(
        "procurement-recommendation",
        prompt=prompt,
        tool_names=("run_procurement_report",),
        fallback=lambda: run_procurement_report(
            metadata=request.metadata, suppliers=request.suppliers
        ),
        request_payload=request.model_dump(),
        expected_args=ExpectedArgs(
            {"metadata": request.metadata, "suppliers": request.suppliers}
        ),
    )


# ---------------------------------------------------------------------------
# Document intake
# ---------------------------------------------------------------------------


@app.post("/api/extract-document")
async def extract_document(
    file: UploadFile = File(...),
    kind: str = Form(...),
) -> dict[str, Any]:
    """Extract and interpret an uploaded procurement document.

    Accepts PDF (text layer), CSV, JSON and plain text. Extraction is separated
    from workflow execution so the client can show the user what was read
    before spending a model call on it.

    A document with no readable records is rejected rather than passed on as an
    empty payload: an empty extraction that silently becomes a zero-value
    analysis is worse than an error.
    """
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=(
                f"File is {len(data)} bytes; the limit is "
                f"{settings.max_upload_bytes} bytes."
            ),
        )

    try:
        parsed, extraction = documents.document_to_records(
            file.filename or "", data, kind
        )
    except documents.DocumentError as exc:
        logger.info(
            "[/api/extract-document] rejected %s (%s): %s",
            file.filename,
            kind,
            exc.message,
        )
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    logger.info(
        "[/api/extract-document] %s kind=%s parser=%s records=%d warnings=%d",
        file.filename,
        kind,
        extraction.parser,
        len(parsed.records),
        len(parsed.warnings),
    )
    return {
        "filename": file.filename,
        "content_type": file.content_type,
        "kind": kind,
        "parser": extraction.parser,
        "pages": extraction.pages,
        "text_chars": len(extraction.text),
        "record_count": len(parsed.records),
        "records": parsed.records,
        # Present for proposal documents, whose header block describes the
        # report while the rows describe suppliers.
        "metadata": parsed.metadata,
        "warnings": parsed.warnings,
        "fields_seen": parsed.fields_seen,
        "bytes": len(data),
    }


# ---------------------------------------------------------------------------
# Catalogue lookup — proves MCP execution through an agent
# ---------------------------------------------------------------------------


def _catalogue_records(result: Any) -> list[Any]:
    """Extract the supplier records from an MCP tool payload.

    Handles all three shapes a catalogue tool can return: the ``matches``
    envelope from the search tools, a bare list, and a single supplier dict.
    Used to report an explicit ``match_count``/``no_matches`` instead of leaving
    an empty array for the client (or the model) to interpret.
    """
    if isinstance(result, list):
        return result
    if isinstance(result, dict):
        matches = result.get("matches")
        if isinstance(matches, list):
            return matches
        # Structured MCP content: {"content": [...], "structuredContent": {...}}
        structured = result.get("structuredContent")
        if isinstance(structured, dict):
            inner = structured.get("result")
            if isinstance(inner, (list, dict)):
                return _catalogue_records(inner)
        if result.get("supplier_id") is not None or result.get("company_name"):
            return [result]
    return []


@app.post("/api/catalogue-lookup")
async def catalogue_lookup(request: CatalogueLookupRequest) -> dict[str, Any]:
    """Answer a catalogue question by making an agent call an MCP tool.

    This endpoint exists because "the MCP toolset is attached" is a much weaker
    claim than "an agent called an MCP tool and the API returned what it
    returned". There is no deterministic substitute for a catalogue lookup, so a
    run that does not reach the catalogue is reported as a failure rather than
    papered over with fallback output.
    """
    prompt = (
        "Answer this question using the SourceWise supplier catalogue. "
        "Call a catalogue tool (get_supplier, search_suppliers, or "
        "get_supplier_procurement_inputs) to read it. Do not answer from "
        "memory or general knowledge. "
        "If a tool reports no_matches (or returns null), say that no supplier "
        "matched; never name a supplier that a tool did not return.\n\n"
        f"Question: {request.question}"
    )
    result, meta = await run_workflow(
        prompt,
        tool_names=CATALOGUE_TOOLS,
        fallback=dict,
        workflow="catalogue-lookup",
    )
    meta_dict = meta.as_dict()
    mcp_calls = [
        call for call in meta.tool_calls if call["tool"] in CATALOGUE_TOOLS
    ]

    if meta.execution_path == "adk" and mcp_calls:
        catalogue_execution = "adk"
        meta_dict["catalogue_execution"] = catalogue_execution
    else:
        # The orchestrator listed or reasoned about the tools but did not call
        # one. Execute the real MCP tool deterministically instead of failing
        # the request or fabricating an answer.
        adk_error = meta.llm_error or (
            "The orchestrator returned no catalogue tool result."
        )
        try:
            fallback = await lookup_from_catalogue(request.question)
        except CatalogueLookupError as exc:
            meta_dict["catalogue_execution"] = "failed"
            meta_dict["adk_error"] = adk_error
            meta_dict["deterministic_error"] = str(exc)
            meta_dict["run_id"] = repository.save_run(
                workflow="catalogue-lookup",
                meta=meta_dict,
                request_payload=request.model_dump(),
                result={},
                status="failed",
            )
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "catalogue_lookup_failed",
                    "message": (
                        "The supplier catalogue could not be read by the "
                        "orchestrator or by the deterministic MCP fallback. "
                        "No catalogue values were returned."
                    ),
                    "adk_error": adk_error,
                    "deterministic_error": str(exc),
                    "run_id": meta_dict["run_id"],
                },
            ) from exc

        result = fallback.result
        catalogue_execution = "deterministic_mcp"
        meta_dict["execution_path"] = "deterministic"
        meta_dict["catalogue_execution"] = catalogue_execution
        meta_dict["adk_error"] = adk_error
        meta_dict["mcp_fallback"] = fallback.provenance()
        mcp_calls = [
            {
                "agent": "deterministic_mcp",
                "tool": fallback.tool,
                "args": fallback.arguments,
            }
        ]

    meta_dict["run_id"] = repository.save_run(
        workflow="catalogue-lookup",
        meta=meta_dict,
        request_payload=request.model_dump(),
        result=result,
    )
    match_count = len(_catalogue_records(result))
    payload: dict[str, Any] = {
        "question": request.question,
        "catalogue_data": result,
        "catalogue_execution": catalogue_execution,
        "mcp_calls": mcp_calls,
        "match_count": match_count,
        "no_matches": match_count == 0,
        "_meta": meta_dict,
    }
    if match_count == 0:
        payload["notice"] = (
            "No catalogue record matched this question. The values above are the "
            "tool's own empty result, not an inference."
        )
    if catalogue_execution == "deterministic_mcp":
        payload["notice"] = (
            (payload.get("notice", "") + " " if payload.get("notice") else "")
            + "The ADK orchestrator did not invoke a catalogue tool, so the "
            "deterministic MCP fallback executed the tool shown in mcp_calls."
        )
    return payload


# ---------------------------------------------------------------------------
# Homepage free-text chat
# ---------------------------------------------------------------------------


@app.post("/api/chat")
async def chat(request: ChatRequest) -> dict[str, Any]:
    """Free-text entry point. The orchestrator decides the routing.

    Unlike the structured workflows there is no deterministic equivalent for a
    natural-language answer, so LLM failures surface as 503 rather than being
    replaced by fabricated content.
    """
    logger.info("[/api/chat] prompt length=%d", len(request.prompt))
    try:
        text, meta = await run_conversation(request.prompt)
    except Exception as exc:  # noqa: BLE001 - mapped to a client-facing status
        logger.warning("[/api/chat] failed: %s", exc)
        raise HTTPException(
            status_code=503,
            detail=(
                f"{meta_message(exc)} The orchestrator could not complete this "
                "request. Structured workflows remain available."
            ),
        ) from exc

    repository.save_run(
        workflow="chat",
        meta=meta.as_dict(),
        request_payload=request.model_dump(),
        result={"response": text},
    )
    return {
        "response": text,
        "agent_path": meta.agent_path,
        "execution_path": meta.execution_path,
        "_meta": meta.as_dict(),
    }


def meta_message(exc: BaseException) -> str:
    from backend.llm_runner import friendly_llm_error

    return friendly_llm_error(exc)


# ---------------------------------------------------------------------------
# Demo datasets, history and health
# ---------------------------------------------------------------------------


@app.get("/api/demo-datasets")
def list_demo_datasets() -> dict[str, Any]:
    """List the curated JSON datasets shipped in ``data/``."""
    return {"datasets": demo_datasets.list_datasets()}


@app.get("/api/demo-datasets/{name}")
def get_demo_dataset(name: str) -> dict[str, Any]:
    """Return one curated dataset by name."""
    try:
        payload = demo_datasets.load_dataset(name)
    except demo_datasets.UnknownDatasetError:
        raise HTTPException(status_code=404, detail=f"Unknown dataset '{name}'.")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Dataset '{name}' is not available.")
    return {"name": name, "data": payload}


@app.get("/api/history")
def get_history(limit: int = Query(default=20, ge=1, le=200)) -> dict[str, Any]:
    """Return recent workflow runs, newest first."""
    return {"runs": repository.list_runs(limit=limit)}


@app.get("/api/history/{run_id}")
def get_history_run(run_id: str) -> dict[str, Any]:
    """Return one persisted run with its full request and result payload."""
    run = repository.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return run


@app.get("/api/health")
def health() -> dict[str, Any]:
    """Report service status and execution-path counters."""
    return {
        "status": "ok",
        # Which provider/model actually serve LLM orchestration, so a client can
        # tell a Gemini deployment from a Groq one without reading .env.
        "provider": settings.provider,
        "provider_label": settings.provider_label,
        "model": settings.model_name,
        "provider_ready": settings.provider_key_present,
        # Whether the LLM path is available, so a client (or a verification
        # script) can tell a deliberate deterministic mode from a failure.
        "llm_enabled": settings.llm_enabled,
        "auth_required": bool(settings.api_key),
        "cors_origins": settings.cors_origins,
        "execution": repository.execution_stats(),
        "datasets": [d["name"] for d in demo_datasets.list_datasets() if d["available"]],
    }


# ---------------------------------------------------------------------------
# React front end
# ---------------------------------------------------------------------------
# The production bundle is served by this same process, so the browser talks to
# `/api` on its own origin: no CORS entry, no second deploy target and no build-
# time API URL to keep in sync. When the bundle is absent (a bare backend
# checkout, or the test suite) these routes are simply not registered, and
# `/api` behaves exactly as before.
_FRONTEND_DIST = _PROJECT_ROOT / "frontend_v2" / "dist"

if (_FRONTEND_DIST / "index.html").is_file():
    if (_FRONTEND_DIST / "assets").is_dir():
        app.mount(
            "/assets",
            StaticFiles(directory=_FRONTEND_DIST / "assets"),
            name="assets",
        )

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str) -> FileResponse:
        """Serve a built asset, or ``index.html`` for a client-side route.

        React Router uses real paths (``/supplier-analysis``), so a deep link
        must return the app shell rather than a 404. Unknown ``/api`` paths stay
        404s instead of silently becoming HTML.
        """
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and _FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(_FRONTEND_DIST / "index.html")

    # The browser only ever GETs a page, so anything else aimed at a non-API
    # path is a mistake and must stay a 404 rather than becoming a 405 from the
    # single route above (which would be a silent change to the API contract).
    @app.api_route(
        "/{full_path:path}",
        methods=["POST", "PUT", "PATCH", "DELETE"],
        include_in_schema=False,
    )
    def reject_unknown_mutation(full_path: str) -> None:
        raise HTTPException(status_code=404, detail="Not found")


if __name__ == "__main__":
    import uvicorn

    logger.info("Starting SourceWise backend on %s:%d", settings.host, settings.port)
    if (_FRONTEND_DIST / "index.html").is_file():
        logger.info("Serving the React bundle from %s", _FRONTEND_DIST)
    if settings.host not in {"127.0.0.1", "localhost", "::1"} and not settings.api_key:
        logger.warning(
            "Binding to %s with SOURCEWISE_API_KEY unset: the API is reachable "
            "without authentication.",
            settings.host,
        )
    uvicorn.run(app, host=settings.host, port=settings.port)
