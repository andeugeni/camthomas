#!/usr/bin/env bash
# Full backend refresh + frontend build (fixes CSS hash / JSON drift)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="${ROOT}/.tools/node/bin:${PATH}"
cd "${ROOT}"

BASE_YEAR="${BASE_YEAR:-2027}"
echo "==> Pipeline (BASE_YEAR=${BASE_YEAR})"
make fetch process publish BASE_YEAR="${BASE_YEAR}" FETCH_DELAY="${FETCH_DELAY:-4.0}"

echo "==> Frontend production build"
cd "${ROOT}/frontend"
rm -rf .next
npm run build

echo "==> Verify Jokić export"
python3 "${ROOT}/scripts/verify_projection_player.py" jokicni01 --base-year "${BASE_YEAR}"

echo ""
echo "Done. Start UI: scripts/serve-frontend.sh  (or: cd frontend && npm run start)"
echo "Open http://localhost:3005 and hard-refresh (Cmd+Shift+R)."