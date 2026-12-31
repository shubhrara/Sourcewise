# Verification results

Run on 31 December 2026 from a clean copy of the repo, with Python 3.11, and with
no API key set. The README has the setup steps.

| Check | Command | Result |
| --- | --- | --- |
| Lint | `ruff check .` | All checks passed |
| Tests | `pytest -q --cov=backend --cov=skills --cov=agents` | 232 passed, 1 skipped |
| Coverage | same command | 80% of `backend/`, `skills/` and `agents/` |
| Live API sweep | `python scripts/verify_live_api.py http://127.0.0.1:8000/api` | 12/12 checks passed |
| Front end | `cd frontend_v2 && npm ci && npm run build` | Build succeeded |

What these results do not show:

- The one skipped test checks that `.env` is ignored by git. It only runs on a
  computer that has a `.env` file.
- The API sweep ran with `SOURCEWISE_LLM_ENABLED=false`, so it checks the Python
  engines and not the AI path. In this mode `/api/chat` is expected to return `503`.
- No real AI model was called in any of these runs.
