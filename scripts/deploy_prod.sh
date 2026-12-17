#!/usr/bin/env bash
# Deploy latest `main` to live production (https://shanaya.quietchat.in) via SSH (`shanaya-prod`),
# or inspect live production logs with `./scripts/deploy_prod.sh --logs`.
set -euo pipefail

SSH_HOST="${SHANAYA_PROD_SSH:-shanaya-prod}"
REMOTE_DIR="${SHANAYA_PROD_DIR:-/home/quietchat/app/shanaya-prototype}"

if [[ "${1:-}" == "--logs" ]]; then
  LINES="${2:-80}"
  exec ssh "$SSH_HOST" "export NVM_DIR=\"\$HOME/.nvm\" && [ -s \"\$NVM_DIR/nvm.sh\" ] && . \"\$NVM_DIR/nvm.sh\" && pm2 logs shanaya-api --nostream --lines $LINES"
fi

echo "Deploying latest main to $SSH_HOST ($REMOTE_DIR)..."
ssh "$SSH_HOST" bash -s -- "$REMOTE_DIR" <<'REMOTE'
set -euo pipefail
APP_DIR="$1"

export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"
source "$HOME/.local/bin/env" 2>/dev/null || true

cd "$APP_DIR"
git checkout -- next-env.d.ts 2>/dev/null || true
git pull origin main
npm ci
uv sync --project apps/api --locked
SHANAYA_ENV_FILE="$PWD/.env" uv run --project apps/api --locked alembic -c apps/api/alembic.ini upgrade head
npm run build
pm2 restart shanaya-api shanaya --update-env
sleep 3

echo "--- Readiness & Home Check ---"
curl -s http://127.0.0.1:8010/v1/ready && echo ""
curl -sI https://shanaya.quietchat.in/home | head -n 5
REMOTE
