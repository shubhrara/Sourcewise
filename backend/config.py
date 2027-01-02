"""
config.py

Central configuration for the SourceWise backend.

All tunable runtime settings are resolved here from environment variables with
safe defaults, so that endpoint modules never read ``os.environ`` directly.

Model providers
---------------
Two providers are supported and selected by ``SOURCEWISE_PROVIDER``:

    gemini  Google Gemini through ``google-genai``/ADK (``GEMINI_API_KEY``)
    groq    Groq through ADK's LiteLLM bridge (``GROQ_API_KEY``)

``SOURCEWISE_MODEL`` holds the provider-specific model id and defaults to a
known-good model for the selected provider, so switching provider never leaves a
model id that belongs to the other one.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger("sourcewise.config")

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = PROJECT_ROOT / "data"
DB_PATH: Path = DATA_DIR / "sourcewise.db"
DEMO_DATASET_ALLOWLIST: frozenset[str] = frozenset(
    {
        "suppliers",
        "rfqs",
        "quotes",
        "contracts",
        "risk_profiles",
        "supplier_history",
    }
)

# --- Providers --------------------------------------------------------------
# The model each provider uses when SOURCEWISE_MODEL is not set. These are
# defaults, not hard-coded choices: every agent asks ``llm_models.build_agent_model``
# for its model instead of naming one.
PROVIDER_DEFAULTS: dict[str, str] = {
    "gemini": "gemini-2.5-flash",
    # gpt-oss-120b is a production model on Groq with tool use and strict
    # structured outputs, a 131k context window and a 30 RPM free tier.
    "groq": "openai/gpt-oss-120b",
}

# Environment variable holding each provider's credential. Read only here.
PROVIDER_KEY_ENV: dict[str, tuple[str, ...]] = {
    "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "groq": ("GROQ_API_KEY",),
}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


def _resolve_provider() -> str:
    """Return the configured provider, falling back to Gemini with a warning."""
    raw = os.environ.get("SOURCEWISE_PROVIDER", "gemini").strip().lower() or "gemini"
    if raw in PROVIDER_DEFAULTS:
        return raw
    logger.warning(
        "Unknown SOURCEWISE_PROVIDER=%r; supported values are %s. Using 'gemini'.",
        raw,
        ", ".join(sorted(PROVIDER_DEFAULTS)),
    )
    return "gemini"


def _resolve_model(provider: str) -> str:
    """Model id for the provider; an explicit value always wins."""
    configured = os.environ.get("SOURCEWISE_MODEL", "").strip()
    if configured:
        return configured
    return PROVIDER_DEFAULTS[provider]


class Settings:
    """Resolved application settings."""

    # --- ADK / model provider ---------------------------------------------
    app_name: str = "SourceWise"
    # provider/model_name are resolved per instance in __init__ (not as class
    # attributes) so a second Settings() observes the environment as it is now,
    # which is what makes provider switching testable.
    provider: str
    model_name: str

    # Gemini's free tier allows 5 generate-content requests per minute AND only
    # 20 per day for a given model. A single multi-agent run needs 2-5 calls, so
    # a short demo can exhaust the daily allowance. Groq's free tier is 30 RPM /
    # 1,000 requests per day, so the same modest attempt/backoff policy suits
    # both providers.
    llm_max_attempts: int = _env_int("SOURCEWISE_LLM_MAX_ATTEMPTS", 2)
    llm_backoff_seconds: float = _env_float("SOURCEWISE_LLM_BACKOFF_SECONDS", 6.0)
    llm_timeout_seconds: float = _env_float("SOURCEWISE_LLM_TIMEOUT_SECONDS", 180.0)

    # Time limit for the short AI-written explanation that follows a result. It
    # allows for one full wait of Groq's one-minute token window.
    ai_summary_timeout_seconds: float = _env_float(
        "SOURCEWISE_AI_SUMMARY_TIMEOUT_SECONDS", 75.0
    )

    # --- Groq token window -------------------------------------------------
    # Groq's free tier is 8,000 tokens per minute *and* 30 requests per minute.
    # One orchestrator turn costs ~6.5k tokens (instructions + specialist
    # descriptions + tool declarations), so an unthrottled multi-turn run gets a
    # 429 on its second call and every whole-run retry re-spends the same
    # budget. The throttle spaces calls to fit the window instead. Set the limit
    # to 0 to disable (raise it if the account is on the Developer tier).
    groq_tpm: int = _env_int("SOURCEWISE_GROQ_TPM", 8000)
    groq_rpm: int = _env_int("SOURCEWISE_GROQ_RPM", 30)

    # Set SOURCEWISE_LLM_ENABLED=false to run the API purely on the
    # deterministic skill engines. Useful for demos, CI and low-quota
    # environments; every response is still labelled with its execution path.
    llm_enabled: bool = os.environ.get(
        "SOURCEWISE_LLM_ENABLED", "true"
    ).strip().lower() not in {"0", "false", "no", "off"}

    # --- HTTP -------------------------------------------------------------
    port: int = _env_int("PORT", 8000)
    # Bind loopback by default. The service has no user accounts, so exposing it
    # on every interface must be a deliberate, explicit choice.
    host: str = os.environ.get("SOURCEWISE_HOST", "127.0.0.1").strip() or "127.0.0.1"
    # Optional shared-secret gate. Empty (the default) means "local development":
    # no authentication is enforced. Setting it turns every /api route except
    # /api/health into an authenticated route, which is the minimum needed before
    # binding beyond loopback.
    api_key: str = os.environ.get("SOURCEWISE_API_KEY", "").strip()
    # Wildcard origins are incompatible with credentialed requests, so the
    # default is an explicit localhost list rather than "*".
    cors_origins: list[str] = _env_list(
        "SOURCEWISE_CORS_ORIGINS",
        [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ],
    )

    # --- Persistence ------------------------------------------------------
    history_limit: int = _env_int("SOURCEWISE_HISTORY_LIMIT", 50)

    # --- Document intake --------------------------------------------------
    # Upper bound on an uploaded document. Large enough for a real RFQ package,
    # small enough that a mistake cannot exhaust memory.
    max_upload_bytes: int = _env_int("SOURCEWISE_MAX_UPLOAD_BYTES", 10 * 1024 * 1024)

    def __init__(self) -> None:
        self.provider = _resolve_provider()
        self.model_name = _resolve_model(self.provider)

    @property
    def provider_key_env(self) -> tuple[str, ...]:
        return PROVIDER_KEY_ENV[self.provider]

    @property
    def provider_key_present(self) -> bool:
        """Whether the configured provider's credential is in the environment."""
        return any(os.environ.get(name, "").strip() for name in self.provider_key_env)

    @property
    def provider_label(self) -> str:
        """``provider/model`` as shown in the settings UI and health check."""
        return f"{self.provider}/{self.model_name}"


settings = Settings()

# Routes that stay reachable without the API key: a liveness probe must not
# require a secret, and CORS preflight is answered by the middleware itself.
API_KEY_EXEMPT_PATHS: frozenset[str] = frozenset({"/api/health"})


def ensure_provider_env() -> None:
    """Prepare provider credentials at startup.

    Gemini: ADK 2.x reads ``GEMINI_API_KEY``; many deployments export
    ``GOOGLE_API_KEY`` instead, so mirror it.

    Groq: LiteLLM reads ``GROQ_API_KEY`` directly. That name is standard, so
    nothing needs mirroring — only a check that it exists, logged without ever
    including the value.
    """
    if settings.provider == "gemini":
        if not os.environ.get("GEMINI_API_KEY") and os.environ.get("GOOGLE_API_KEY"):
            os.environ["GEMINI_API_KEY"] = os.environ["GOOGLE_API_KEY"]

    if settings.llm_enabled and not settings.provider_key_present:
        logger.warning(
            "SOURCEWISE_PROVIDER=%s but no %s is set: LLM orchestration will fail "
            "and every workflow will report its execution path as "
            "'deterministic_error'. Set the key, or set "
            "SOURCEWISE_LLM_ENABLED=false to run the deterministic engines.",
            settings.provider,
            " or ".join(settings.provider_key_env),
        )
    elif settings.llm_enabled:
        logger.info(
            "LLM provider: %s (credential %s present)",
            settings.provider_label,
            settings.provider_key_env[0],
        )


# Backwards-compatible alias: earlier code called this for Gemini only.
ensure_gemini_env = ensure_provider_env
