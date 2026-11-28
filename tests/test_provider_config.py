"""Provider selection tests (Gemini / Groq).

These assert configuration wiring only — no model request is made, so they cost
no API quota.
"""

from __future__ import annotations

import importlib
import logging

import pytest

from backend import llm_models
from backend.config import PROVIDER_DEFAULTS, PROVIDER_KEY_ENV, Settings, settings


def test_both_providers_are_known():
    assert set(PROVIDER_DEFAULTS) == {"gemini", "groq"}
    assert PROVIDER_KEY_ENV["groq"] == ("GROQ_API_KEY",)
    assert "GEMINI_API_KEY" in PROVIDER_KEY_ENV["gemini"]


def test_default_model_follows_the_provider():
    """A model id must never leak from one provider to the other."""
    assert PROVIDER_DEFAULTS["gemini"].startswith("gemini")
    assert "/" in PROVIDER_DEFAULTS["groq"]  # e.g. openai/gpt-oss-120b


def test_unknown_provider_falls_back_to_gemini(monkeypatch):
    monkeypatch.setenv("SOURCEWISE_PROVIDER", "anthropic")
    assert Settings().provider == "gemini"


def test_provider_name_is_case_insensitive(monkeypatch):
    monkeypatch.setenv("SOURCEWISE_PROVIDER", "Groq")
    assert Settings().provider == "groq"


def test_litellm_model_id_adds_the_prefix_once():
    assert (
        llm_models.litellm_model_id("groq", "openai/gpt-oss-120b")
        == "groq/openai/gpt-oss-120b"
    )
    # Already prefixed stays single-prefixed.
    assert (
        llm_models.litellm_model_id("groq", "groq/openai/gpt-oss-120b")
        == "groq/openai/gpt-oss-120b"
    )


def test_unsupported_provider_is_rejected_by_the_factory():
    with pytest.raises(llm_models.ProviderConfigurationError):
        llm_models.provider_prefix("cohere")


def test_gemini_returns_a_bare_model_id(monkeypatch):
    """Gemini's path must stay exactly as it was: a plain model string."""
    monkeypatch.setattr(settings, "provider", "gemini")
    monkeypatch.setattr(settings, "model_name", "gemini-2.5-flash")
    llm_models.reset_model_cache()

    assert llm_models.build_agent_model() == "gemini-2.5-flash"
    # Cached: a second call returns the same object without rebuilding.
    assert llm_models.build_agent_model() == "gemini-2.5-flash"
    llm_models.reset_model_cache()


def test_groq_returns_an_adk_litellm_model(monkeypatch):
    from google.adk.models.lite_llm import LiteLlm

    monkeypatch.setattr(settings, "provider", "groq")
    monkeypatch.setattr(settings, "model_name", "openai/gpt-oss-120b")
    llm_models.reset_model_cache()

    model = llm_models.build_agent_model()

    # The Groq path is LiteLlm with a token window attached; it must still be a
    # normal ADK model, not a bespoke client.
    assert isinstance(model, LiteLlm)
    assert model.model == "groq/openai/gpt-oss-120b"
    assert llm_models.window_for(model).tpm == settings.groq_tpm
    llm_models.reset_model_cache()


def test_token_window_blocks_a_request_that_would_exceed_tpm():
    import time

    window = llm_models.TokenWindow(tpm=8000, rpm=30, window_seconds=60)
    now = time.monotonic()
    assert window._wait_for(6400, now) == 0  # fits in an empty window
    window._events.append(llm_models._Event(now, 6400))

    wait = window._wait_for(6400, now + 1)
    assert wait > 50, "a second full-size call must wait out the window"
    assert window._wait_for(1000, now + 1) == 0, "a small call still fits"

    # After the window drains, the budget is usable again.
    assert window._wait_for(6400, now + 61) == 0


def test_token_window_handles_a_request_bigger_than_the_window():
    """Sent immediately when the window is empty, waited for when it is not."""
    import time

    window = llm_models.TokenWindow(tpm=8000, rpm=30)
    now = time.monotonic()
    assert window._wait_for(12_000, now) == 0

    window._events.append(llm_models._Event(now, 6400))
    assert window._wait_for(12_000, now + 1) > 50


def test_settle_grows_accounting_to_the_billed_size():
    window = llm_models.TokenWindow(tpm=8000, rpm=30)
    event = llm_models._Event(0.0, 3000)
    window._events.append(event)

    window.settle(event, 6423)

    assert event.tokens == 6423
    assert window.peak_actual == 6423
    # A smaller reported size never shrinks what was billed.
    window.settle(event, 100)
    assert event.tokens == 6423


def test_release_frees_a_failed_request():
    window = llm_models.TokenWindow(tpm=8000, rpm=30)
    event = llm_models._Event(0.0, 6400)
    window._events.append(event)

    window.release(event)

    assert window.used() == (0, 0)


def test_token_window_enforces_requests_per_minute():
    import time

    window = llm_models.TokenWindow(tpm=0, rpm=2, window_seconds=60)
    now = time.monotonic()
    window._events.append(llm_models._Event(now, 10))
    window._events.append(llm_models._Event(now + 0.1, 10))

    assert window._wait_for(10, now + 0.2) > 0


def test_token_window_is_disabled_when_limits_are_zero():
    import time

    window = llm_models.TokenWindow(tpm=0, rpm=0)
    assert window._wait_for(999_999, time.monotonic()) == 0


def test_transport_errors_are_classified_for_one_retry():
    """TLS resets after an idle wait are transport faults, not model faults."""

    class Boom(Exception):
        pass

    assert llm_models._is_transport_error(
        Boom("[Errno 1] [SSL: SSLV3_ALERT_BAD_RECORD_MAC] sslv3 alert bad record mac")
    )
    assert llm_models._is_transport_error(
        Boom("[WinError 10054] An existing connection was forcibly closed by the remote host")
    )
    # A real model/provider rejection must not be retried at this layer.
    assert not llm_models._is_transport_error(
        Boom("RateLimitError: Rate limit reached for model gpt-oss-120b")
    )


def test_estimate_tokens_is_a_sane_approximation():
    assert llm_models.estimate_tokens("") == 1
    assert llm_models.estimate_tokens("x" * 400) == 100


def test_all_agents_share_one_model_instance():
    """Six agents, one provider: they must not each build their own."""
    from agents.orchestrator_agent import orchestrator_agent
    from agents.supplier_agent import supplier_agent

    assert orchestrator_agent.model is supplier_agent.model


def test_provider_key_presence_is_reported_without_the_value(monkeypatch):
    monkeypatch.setattr(settings, "provider", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_value_not_a_real_key")
    assert settings.provider_key_present is True

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert settings.provider_key_present is False


def test_env_file_is_gitignored():
    """The real .env must never be committed."""
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    if not (root / ".env").exists():
        pytest.skip("no .env in this checkout")
    result = subprocess.run(
        ["git", "check-ignore", "-q", ".env"], cwd=root, capture_output=True
    )
    assert result.returncode == 0, ".env is not gitignored"


def test_startup_warns_when_the_provider_key_is_missing(monkeypatch, caplog):
    monkeypatch.setattr(settings, "provider", "groq")
    monkeypatch.setattr(settings, "llm_enabled", True)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with caplog.at_level(logging.WARNING, logger="sourcewise.config"):
        importlib.reload  # noqa: F841 - keep import explicit
        from backend.config import ensure_provider_env

        ensure_provider_env()

    assert any("GROQ_API_KEY" in record.message for record in caplog.records)
