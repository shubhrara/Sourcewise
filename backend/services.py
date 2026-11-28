"""
services.py

Process-wide ADK service singletons.

Kept in a dedicated module so that ``backend.llm_runner`` and the API layer share
one session service instead of each constructing their own.
"""

from __future__ import annotations

from google.adk.artifacts import InMemoryArtifactService
from google.adk.sessions import InMemorySessionService

# NOTE: InMemorySessionService is intentionally ephemeral - sessions do not
# survive a process restart. Persisted *results* live in backend.repository.
session_service = InMemorySessionService()
artifact_service = InMemoryArtifactService()
