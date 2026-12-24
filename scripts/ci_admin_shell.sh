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
# 배포 이미지와 같은 파일로 띄운다(Dockerfile의 runner 단계와 같은 배치).
# 저장소 밖에서 띄운다. 안에서 띄우면 빠진 모듈을 위쪽 node_modules에서 찾아 시험이 통과한다.
app=$(mktemp -d)
trap 'kill ${server:-} "$api" 2>/dev/null || true; rm -rf "$app"' EXIT
cp -a .next/standalone/. "$app"
cp -a .next/static "$app/.next/static"
for name in typescript eslint vite vitest playwright-core react-doctor @playwright @img; do
  if [ -e "$app/node_modules/$name" ]; then echo "이미지에 담지 않을 파일: $name" >&2; exit 1; fi
done
# 배포 도구가 이미지 안에서 부르는 비밀번호 모듈. 서버는 이 모듈이 빠져도 뜬다.
(cd "$app" && node --input-type=module -e '
  await import("@kor-travel/ui/admin-password-rotation");
  await import("@kor-travel/ui/admin-password");
')
# 계정 시험이 쓰는 비밀번호 저장소. 첫 계정은 환경 변수의 비밀번호로 시작한다.
export KTG_UI_PASSWORD_DB="$app/admin-password.sqlite"
(cd "$app" && node --input-type=module -e '
  const { initializePasswordStore } = await import("@kor-travel/ui/admin-password-rotation");
  initializePasswordStore(process.env.KTG_UI_PASSWORD_DB, process.env.KTG_UI_ADMIN_USERNAME);
')
(cd "$app" && HOSTNAME=127.0.0.1 PORT=19505 exec node server.js) &
server=$!
curl --retry 10 --retry-connrefused --retry-delay 1 -sS -o /dev/null "$PLAYWRIGHT_BASE_URL/login"
kill -0 "$server" "$api"
node_modules/.bin/playwright test tests/e2e/admin-shell.spec.ts tests/e2e/ops-logs.spec.ts tests/e2e/ops-calls.spec.ts tests/e2e/ops-collections.spec.ts tests/e2e/settings-vworld.spec.ts tests/e2e/accounts.spec.ts --retries=0
