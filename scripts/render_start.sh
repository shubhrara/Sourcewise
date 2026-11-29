#!/usr/bin/env bash
# Render start step.
#
# `backend/init_db.py` is idempotent: it creates the catalogue tables if they are
# missing, backfills trust scores, and seeds the 60-supplier catalogue when fewer
# than 60 exist. On the free plan the filesystem is ephemeral, so this runs on
# every boot: a fresh instance gets a freshly seeded SQLite file in `data/`.
#
# The run-history schema (evaluation_runs) is created lazily by
# backend.repository.ensure_schema() on first use, so no separate migration step
# is required and no existing row is ever dropped.
set -euo pipefail

python backend/init_db.py

exec uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8000}"
