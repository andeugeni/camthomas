#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="${ROOT}/.tools/node/bin:${PATH}"
# OneDrive + macOS often hits EMFILE without polling; dev then serves 404 for `/`.
export WATCHPACK_POLLING=true
cd "${ROOT}/frontend"
if ! command -v node >/dev/null; then
  echo "Node not found. Run: scripts/install-node.sh"
  exit 1
fi
if [[ ! -d node_modules ]]; then
  npm ci
fi
npm run dev