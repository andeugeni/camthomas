#!/usr/bin/env bash
# Production-mode local server (after npm run build)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="${ROOT}/.tools/node/bin:${PATH}"
cd "${ROOT}/frontend"
if ! command -v node >/dev/null; then
  echo "Node not found. Run: scripts/install-node.sh"
  exit 1
fi
echo "Building production bundle (keeps HTML + CSS hashes in sync)…"
rm -rf .next
npm run build
if lsof -ti :3005 >/dev/null 2>&1; then
  echo "Stopping previous process on port 3005…"
  lsof -ti :3005 | xargs kill -9 2>/dev/null || true
  sleep 1
fi
echo "Serving at http://localhost:3005 (Ctrl+C to stop)"
npm run start