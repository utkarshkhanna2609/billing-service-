#!/usr/bin/env bash
# Pulls the JWT public key from the local identity-service repo if available,
# otherwise from the running service via /.well-known/jwks.json.
set -euo pipefail
DEST="${1:-./keys/jwt.pub}"
mkdir -p "$(dirname "$DEST")"

if [[ -f "../identity-service/keys/jwt.pub" ]]; then
  cp "../identity-service/keys/jwt.pub" "$DEST"
  echo "copied from ../identity-service/keys/jwt.pub"
else
  URL="${IDENTITY_SERVICE_URL:-http://localhost:4001}/.well-known/jwks.json"
  echo "fetch JWKS manually from $URL and convert to PEM at $DEST"
  exit 1
fi
