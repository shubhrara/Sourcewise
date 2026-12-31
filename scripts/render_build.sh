#!/usr/bin/env bash
# Render build step.
#
# 1. Python dependencies for the API, agents, MCP server and skills.
# 2. The production React bundle. backend.main serves it from frontend_v2/dist,
#    so the build has to happen before the process starts.
#
# Node and npm are part of every Render native runtime, so no extra toolchain is
# needed. `npm ci` installs the exact versions in frontend_v2/package-lock.json.
# `--include=dev` is required: vite and typescript are devDependencies, and npm
# skips those when NODE_ENV=production.
set -euo pipefail

python -m pip install --upgrade pip
pip install -r requirements.txt

cd frontend_v2
npm ci --include=dev --no-audit --no-fund
npm run build
