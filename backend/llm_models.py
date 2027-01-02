"""
llm_models.py

The single place that turns ``SOURCEWISE_PROVIDER`` + ``SOURCEWISE_MODEL`` into
the object an ADK ``LlmAgent`` accepts as ``model=``.

ADK accepts either a model id string (resolved through ``LLMRegistry``) or a
``BaseLlm`` instance. Providers other than Gemini are reached through LiteLLM,
which ADK wraps in ``google.adk.models.lite_llm.LiteLlm``:

    gemini  ->  "gemini-2.5-flash"                       (plain string)
    groq    ->  LiteLlm(model="groq/openai/gpt-oss-120b")

Why a factory instead of six hard-coded model ids: all six agents (orchestrator
plus five specialists) must use the same provider, and a model id belonging to
one provider is invalid for the other. Resolving once here keeps the agents
declarative and makes the choice testable without a network call.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from typing import Any, AsyncGenerator, Optional

from backend.config import settings

logger = logging.getLogger("sourcewise.llm_models")

_VALID_PROVIDERS = ("gemini", "groq")

# A single shared instance per process: LiteLLM keeps a client pool, and ADK
# agents only read the model object, so one is enough.
_model: Optional[Any] = None

# Token window per LiteLlm instance (see ThrottledLiteLlm below).
_WINDOWS: dict[int, "TokenWindow"] = {}


def window_for(model: Any) -> "TokenWindow":
    """Return the token window pacing `model` (creating a default if absent)."""
    return _WINDOWS.setdefault(
        id(model), TokenWindow(tpm=settings.groq_tpm, rpm=settings.groq_rpm)
    )


class ProviderConfigurationError(RuntimeError):
    """Raised when the selected provider cannot be configured."""


def provider_prefix(provider: str | None = None) -> str:
    """LiteLLM provider prefix for a provider name."""
    name = provider or settings.provider
    if name not in _VALID_PROVIDERS:
        raise ProviderConfigurationError(
            f"Unsupported SOURCEWISE_PROVIDER '{name}'. "
            f"Choose one of: {', '.join(_VALID_PROVIDERS)}."
        )
    return name


def litellm_model_id(provider: str | None = None, model: str | None = None) -> str:
    """Fully qualified LiteLLM model id, e.g. ``groq/openai/gpt-oss-120b``.

    ``SOURCEWISE_MODEL`` is written the way the provider writes it, so the
    provider prefix is added exactly once even if someone already included it.
    """
    name = provider_prefix(provider)
    model_id = (model or settings.model_name).strip()
    prefix = f"{name}/"
    return model_id if model_id.startswith(prefix) else f"{prefix}{model_id}"


def build_agent_model(force_rebuild: bool = False):
    """Return the model object every agent should use.

    Gemini keeps returning the bare model id, so behaviour for the existing
    provider is byte-for-byte what it was before Groq support existed.
    """
    global _model
    if _model is not None and not force_rebuild:
        return _model

    provider = provider_prefix()
    if provider == "gemini":
        _model = settings.model_name
        return _model

    try:
        throttle_factory = _build_throttled_litellm()
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise ProviderConfigurationError(
            "Groq requires ADK's LiteLLM bridge: pip install litellm "
            "(google-adk[extensions] also installs it, but pulls in a much "
            "larger dependency tree)."
        ) from exc

    _model = throttle_factory(
        model=litellm_model_id(provider),
        tpm=settings.groq_tpm,
        rpm=settings.groq_rpm,
    )
    logger.info(
        "Using provider model %s (window: %s tokens/min, %s requests/min)",
        litellm_model_id(provider),
        settings.groq_tpm or "unlimited",
        settings.groq_rpm or "unlimited",
    )
    return _model


def reset_model_cache() -> None:
    """Drop the cached model. Used by tests that switch provider."""
    global _model
    _model = None


# ---------------------------------------------------------------------------
# Token-window throttling
# ---------------------------------------------------------------------------


def estimate_tokens(text: str) -> int:
    """Cheap upper-ish estimate used only for pacing requests.

    Four characters per token is the usual rule of thumb for English prose and
    JSON. Being approximate is fine here: it decides *when* to send, not what.
    """
    return max(1, len(text) // 4)


def estimate_request_tokens(llm_request: Any) -> int:
    """Estimate the tokens a whole model request will bill.

    ``llm_request.contents`` alone is misleading: for this app it holds only the
    user message (~300 tokens) while the system instruction and every tool
    declaration sit in ``llm_request.config`` and account for the remaining
    ~6,000. Serialising the whole request is what keeps the pacing honest — with
    the contents-only estimate the window never filled and Groq answered 429.
    """
    try:
        payload = llm_request.model_dump_json()
    except Exception:  # noqa: BLE001 - falls back to a crude but working estimate
        payload = f"{llm_request.contents}{getattr(llm_request, 'config', '')}"
    # Serialised pydantic JSON repeats field names, so it undercounts relative to
    # what the provider bills; 30% headroom absorbs that rather than discovering
    # it as a 429.
    return int(estimate_tokens(payload) * 1.3)


class _Event:
    """One model request inside the window: when it was sent and its size."""

    __slots__ = ("at", "tokens")

    def __init__(self, at: float, tokens: int) -> None:
        self.at = at
        self.tokens = tokens


class TokenWindow:
    """Sliding one-minute budget over (tokens, requests).

    Records what was actually billed in the last 60 seconds and returns how long
    the caller must wait before sending `tokens` more. Calls are serialised by
    ``acquire`` so two concurrent workflows cannot both decide there is room.

    Reservations start from an estimate and are corrected with the provider's
    reported prompt tokens via :meth:`settle`, so the window converges on what
    is really being billed instead of drifting on a character-count guess.
    """

    def __init__(self, tpm: int, rpm: int, window_seconds: float = 60.0) -> None:
        self.tpm = tpm
        self.rpm = rpm
        self.window_seconds = window_seconds
        self._events: deque[_Event] = deque()
        self._lock = asyncio.Lock()
        # Largest prompt size the provider has reported for this model.
        self._peak_actual = 0

    def _prune(self, now: float) -> None:
        cutoff = now - self.window_seconds
        while self._events and self._events[0].at <= cutoff:
            self._events.popleft()

    def _used(self) -> tuple[int, int]:
        return sum(e.tokens for e in self._events), len(self._events)

    def used(self) -> tuple[int, int]:
        """(tokens, requests) currently inside the window. For diagnostics."""
        self._prune(time.monotonic())
        return self._used()

    def _wait_for(self, tokens: int, now: float) -> float:
        """Seconds to sleep before this request fits, or 0 when it fits now."""
        if not self.tpm and not self.rpm:
            return 0.0
        self._prune(now)
        if self.rpm and len(self._events) >= self.rpm:
            # The oldest request has to age out of the window first.
            return max(0.0, self._events[0].at + self.window_seconds - now)
        if not self.tpm:
            return 0.0
        used, _ = self._used()
        if used + tokens <= self.tpm:
            return 0.0
        # Free enough budget by waiting for the oldest events to expire.
        need = used + tokens - self.tpm
        freed = 0
        for event in self._events:
            freed += event.tokens
            if freed >= need:
                return max(0.0, event.at + self.window_seconds - now) + 0.05
        # Nothing in the window can free enough room (the request is larger than
        # the whole budget): wait for the window to drain before trying.
        return (self._events[0].at + self.window_seconds - now) + 0.05 if self._events else 0.0

    async def acquire(self, tokens: int, *, sleep=asyncio.sleep) -> tuple[_Event, float]:
        """Block until `tokens` fit in the window.

        Returns the reservation (to be settled with the real usage) and the
        number of seconds spent waiting.
        """
        total_waited = 0.0
        async with self._lock:
            while True:
                now = time.monotonic()
                wait = self._wait_for(tokens, now)
                if wait <= 0:
                    event = _Event(now, tokens)
                    self._events.append(event)
                    return event, total_waited
                await sleep(wait)
                total_waited += wait

    def settle(self, event: _Event, actual_tokens: Optional[int]) -> None:
        """Replace a reservation with the provider's reported prompt size.

        Only ever grows the accounting (never under-counts what was billed), and
        remembers the peak so the next reservation starts from a realistic size.
        """
        if not actual_tokens or actual_tokens <= 0:
            return
        self._peak_actual = max(self._peak_actual, actual_tokens)
        if actual_tokens > event.tokens:
            event.tokens = actual_tokens

    def release(self, event: _Event) -> None:
        """Drop a reservation whose request failed before being billed."""
        try:
            self._events.remove(event)
        except ValueError:
            pass

    @property
    def peak_actual(self) -> int:
        return self._peak_actual


_TRANSPORT_MARKERS = (
    "bad record mac",
    "forcibly closed",
    "connection reset",
    "connection aborted",
    "connection error",
    "sslv3_alert",
    "eof occurred",
    "remote protocol error",
)


def _is_transport_error(exc: BaseException) -> bool:
    """True for connection/TLS failures that a fresh socket resolves."""
    text = f"{type(exc).__name__}: {exc}".lower()
    return any(marker in text for marker in _TRANSPORT_MARKERS)


def _build_throttled_litellm():
    """Return a LiteLlm subclass that paces calls through a TokenWindow.

    Kept as a factory so the class body can import LiteLlm at call time, which
    keeps Gemini-only installations (no litellm installed) importable.
    """
    from google.adk.models.lite_llm import LiteLlm

    class ThrottledLiteLlm(LiteLlm):
        """LiteLlm that never exceeds the provider's per-minute budget."""

        # LiteLlm is a pydantic model and rejects unknown attributes, so the
        # window lives in a module-level registry keyed by instance id.
        def __init__(self, *, tpm: int, rpm: int, **kwargs: Any) -> None:
            super().__init__(**kwargs)
            _WINDOWS[id(self)] = TokenWindow(tpm=tpm, rpm=rpm)

        async def generate_content_async(
            self, llm_request: Any, stream: bool = False
        ) -> AsyncGenerator[Any, None]:
            window = window_for(self)
            # Reserve at least what the provider billed for the previous call:
            # the character estimate alone under-counted by ~20% in practice.
            # A much smaller request (the AI summary) is not padded up to that
            # size, or it would wait a minute for room it does not need.
            estimate = estimate_request_tokens(llm_request)
            if estimate * 2 >= window.peak_actual:
                estimate = max(estimate, window.peak_actual)
            logger.info(
                "Model request: ~%d tokens (window holds %d tokens / %d requests)",
                estimate,
                *window.used(),
            )
            reservation, waited = await window.acquire(estimate)
            if waited > 0:
                logger.info(
                    "Provider token window full; waited %.1fs before the next model call",
                    waited,
                )
            # Long, deliberate waits between calls (the free tier makes them
            # unavoidable) let pooled keep-alive sockets die, and the provider
            # then answers with a TLS reset rather than an HTTP error. That is a
            # transport failure, not a model failure: one immediate reconnect
            # fixes it, so retry here instead of spending a whole workflow
            # attempt on it.
            yielded_any = False
            for transport_attempt in range(2):
                try:
                    async for response in super().generate_content_async(llm_request, stream):
                        # usage_metadata carries the tokens the provider actually
                        # billed, which is what the window should track.
                        usage = getattr(response, "usage_metadata", None)
                        prompt_tokens = (
                            getattr(usage, "prompt_token_count", None) if usage else None
                        )
                        if prompt_tokens:
                            window.settle(reservation, prompt_tokens)
                        yielded_any = True
                        yield response
                    return
                except Exception as exc:  # noqa: BLE001 - classified below
                    # Retrying after partial output would duplicate content, so
                    # only a request that produced nothing is re-sent.
                    if transport_attempt == 0 and not yielded_any and _is_transport_error(exc):
                        logger.warning(
                            "Provider connection dropped after an idle wait (%s); reconnecting once",
                            type(exc).__name__,
                        )
                        await asyncio.sleep(2.0)
                        continue
                    # A failed request was not billed; release its reservation so
                    # the next attempt is not blocked by a call that never
                    # happened.
                    window.release(reservation)
                    raise

    return ThrottledLiteLlm
