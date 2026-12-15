#!/usr/bin/env bash
# Store a GitHub PAT in macOS Keychain for HTTPS git (+ optional gh CLI).
# Token is read interactively and never printed.
set -euo pipefail

export PATH="${HOME}/.local/bin:${PATH}"

echo "Git identity (global):"
git config --global user.name || true
git config --global user.email || true
echo ""

git config --global credential.helper osxkeychain 2>/dev/null || true

read -rsp "Paste GitHub PAT (input hidden, then Enter): " GITHUB_TOKEN
echo ""

if [[ -z "${GITHUB_TOKEN}" ]]; then
  echo "No token entered."
  exit 1
fi

printf "protocol=https\nhost=github.com\nusername=andeugeni-mck\npassword=%s\n" "${GITHUB_TOKEN}" \
  | git credential-osxkeychain store

if command -v gh >/dev/null 2>&1; then
  printf '%s' "${GITHUB_TOKEN}" | gh auth login --with-token
  gh auth setup-git
fi

unset GITHUB_TOKEN

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
echo "Testing HTTPS access to origin..."
if git -C "${REPO_ROOT}" ls-remote --exit-code origin HEAD >/dev/null 2>&1; then
  echo "OK — credentials saved. You can: git push origin main"
else
  echo "Saved to Keychain, but ls-remote failed."
  echo "Check: PAT scopes include repo, account is andeugeni-mck, token not expired."
  exit 1
fi