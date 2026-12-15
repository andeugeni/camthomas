#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NODEVER="${NODEVER:-v20.18.1}"
ARCH="darwin-arm64"
[[ "$(uname -m)" == "x86_64" ]] && ARCH="darwin-x64"
mkdir -p "${ROOT}/.tools"
if [[ -x "${ROOT}/.tools/node/bin/node" ]]; then
  echo "Node already installed: $("${ROOT}/.tools/node/bin/node" -v)"
  exit 0
fi
TMP="$(mktemp)"
curl -fsSL "https://nodejs.org/dist/${NODEVER}/node-${NODEVER}-${ARCH}.tar.gz" -o "${TMP}"
tar -xzf "${TMP}" -C "${ROOT}/.tools"
rm -f "${TMP}"
mv "${ROOT}/.tools/node-${NODEVER}-${ARCH}" "${ROOT}/.tools/node"
echo "Installed $("${ROOT}/.tools/node/bin/node" -v) → ${ROOT}/.tools/node"