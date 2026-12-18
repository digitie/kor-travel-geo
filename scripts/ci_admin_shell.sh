#!/usr/bin/env bash
# Run against the completed Next build. Never use the live API or admin secrets.
set -euo pipefail
export PLAYWRIGHT_BASE_URL=http://127.0.0.1:19505 PLAYWRIGHT_MOCK_LOGIN=1
export KTG_UI_ADMIN_USERNAME=admin KTG_API_INTERNAL_URL=http://127.0.0.1:19506
KTG_UI_SESSION_SECRET=$(openssl rand -hex 32)
KTG_LIVE_E2E_ADMIN_PASSWORD=$(openssl rand -hex 24)
export KTG_UI_SESSION_SECRET KTG_LIVE_E2E_ADMIN_PASSWORD
KTG_UI_ADMIN_PASSWORD_HASH=$(node -e '
  const {randomBytes, pbkdf2Sync} = require("node:crypto");
  const salt = randomBytes(16);
  const key = pbkdf2Sync(process.env.KTG_LIVE_E2E_ADMIN_PASSWORD, salt, 310000, 32, "sha256");
  console.log(["pbkdf2_sha256", 310000, salt.toString("base64url"), key.toString("base64url")].join("$"));
')
export KTG_UI_ADMIN_PASSWORD_HASH
node -e 'require("node:http").createServer((_, res) => {
  res.writeHead(503, {"Content-Type":"application/json"});
  res.end(JSON.stringify({detail:"offline shell test"}));
}).listen(19506, "127.0.0.1")' &
api=$!
node_modules/.bin/next start -H 127.0.0.1 -p 19505 &
server=$!
trap 'kill "$server" "$api" 2>/dev/null || true' EXIT
curl --retry 10 --retry-connrefused --retry-delay 1 -sS -o /dev/null "$PLAYWRIGHT_BASE_URL/login"
kill -0 "$server" "$api"
node_modules/.bin/playwright test tests/e2e/admin-shell.spec.ts tests/e2e/ops-logs.spec.ts tests/e2e/ops-calls.spec.ts tests/e2e/settings-vworld.spec.ts --retries=0
