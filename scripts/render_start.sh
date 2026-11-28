#!/usr/bin/env bash
# Render start step.
#
# `backend/init_db.py` is idempotent: it creates the catalogue tables if they are
# missing, backfills trust scores, and only generates the 60 demo suppliers when
# fewer than 60 exist. With SOURCEWISE_DB_PATH on the persistent disk it is a
# no-op after the first boot, which is what keeps evaluation history intact.
#
# The run-history schema (evaluation_runs) is created lazily by
# backend.repository.ensure_schema() on first use, so no separate migration step
# is required and no existing row is ever dropped.
set -euo pipefail

python backend/init_db.py

exec uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8000}"
