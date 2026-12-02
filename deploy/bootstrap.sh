#!/usr/bin/env bash
# One-shot VPS setup for the AI shopping agent (Ubuntu/Debian, run as root).
#   bash bootstrap.sh <git-repo-url>
# Re-running is safe: it pulls the latest code and restarts the stack.
set -euo pipefail

REPO_URL="${1:-https://github.com/rksp2511/my-shopping-agent.git}"
APP_DIR=/opt/shop

echo "==> Installing git, curl, Docker (if missing)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git curl ca-certificates >/dev/null
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
fi
systemctl enable --now docker >/dev/null 2>&1 || true

echo "==> Fetching code into $APP_DIR"
if [ -d "$APP_DIR/.git" ]; then
  git -C "$APP_DIR" pull --ff-only
else
  git clone "$REPO_URL" "$APP_DIR"
fi
cd "$APP_DIR"

if [ ! -f .env ]; then
  echo "==> Groq API key (input hidden)"
  read -rsp "GROQ_API_KEY: " GROQ_KEY; echo
  ( umask 077; printf 'GROQ_API_KEY=%s\n' "$GROQ_KEY" > .env )
  unset GROQ_KEY
fi

if [ ! -f Caddyfile ]; then
  IP="$(hostname -I | awk '{print $1}')"
  DOMAIN="${DOMAIN:-${IP//./-}.sslip.io}"
  echo "==> Choose a login for the site (protects your Groq credit)"
  read -rp  "Username: " WEB_USER
  read -rsp "Password: " WEB_PASS; echo
  HASH="$(docker run --rm caddy:2 caddy hash-password --plaintext "$WEB_PASS")"
  unset WEB_PASS
  cat > Caddyfile <<EOF
$DOMAIN {
    basic_auth {
        $WEB_USER $HASH
    }
    reverse_proxy shopping-agent:8501
}

http://$IP {
    redir https://$DOMAIN{uri}
}
EOF
  chmod 600 Caddyfile
fi

if command -v ufw >/dev/null 2>&1; then
  echo "==> Firewall: allowing SSH, HTTP, HTTPS"
  ufw allow OpenSSH >/dev/null; ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null
  ufw --force enable >/dev/null
fi

echo "==> Building and starting containers (first build takes a few minutes)"
docker compose -f docker-compose.prod.yml up -d --build

SITE="$(head -1 Caddyfile | awk '{print $1}')"
echo
echo "Done. Open: https://$SITE"
