#!/usr/bin/env bash
# 관리 화면의 Dockerfile로 만든 이미지가 뜨고, 로그인 화면과 지도 worker 파일을 내보내는지 본다.
# 쓰기: ci_admin_image.sh <이미지>. 비밀값은 모두 이 시험에서 만든 것이다. 네트워크 없이 띄운다.
set -euo pipefail
image=$1 name=geo-admin-image-$$
trap '[ $? = 0 ] || docker logs --tail 20 "$name" || true; docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$name" --network none \
  -e KTG_API_INTERNAL_URL=http://127.0.0.1:1 -e KTG_UI_ADMIN_USERNAME=admin \
  -e KTG_UI_SESSION_SECRET="$(openssl rand -hex 32)" "$image" >/dev/null
get() { docker exec "$name" curl -sS -m 10 -o "$2" -w '%{http_code}' "http://127.0.0.1:12505$1"; }
for _ in $(seq 30); do
  code=$(get /login /tmp/login.html 2>/dev/null || true)
  if [ "$code" = 200 ]; then break; fi
  sleep 1
done
if [ "$code" != 200 ]; then echo "로그인 화면: $code" >&2; exit 1; fi
docker exec "$name" grep -q 'type="password"' /tmp/login.html
# 화면 코드가 부르는 이름 그대로 연다. 파일만 있고 주소가 어긋나는 것도 여기서 걸린다.
worker=$(docker exec "$name" sh -c \
  'grep -rhoE "static/media/maplibre-gl-worker\.[A-Za-z0-9_~-]+\.mjs" /app/.next/static/chunks | sort -u')
if [ "$(printf '%s\n' "$worker" | grep -c .)" != 1 ]; then echo "지도 worker 주소: ${worker:-없음}" >&2; exit 1; fi
code=$(get "/_next/$worker" /tmp/worker.mjs)
if [ "$code" != 200 ]; then echo "지도 worker: $code" >&2; exit 1; fi
docker exec "$name" node --check /tmp/worker.mjs
# 배포 도구가 이미지 안에서 부르는 모듈
docker exec "$name" node --input-type=module -e \
  'await import("@kor-travel/ui/admin-password-rotation"); await import("@kor-travel/ui/admin-password")'
echo "관리 화면 이미지 확인: 로그인 화면, 지도 worker, 비밀번호 모듈"
