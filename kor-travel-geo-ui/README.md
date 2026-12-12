# kor-travel-geo-ui

`kor-travel-geo-ui`는 `kor-travel-geo` 백엔드의 내부 운영 콘솔이다. 브라우저는 Next.js Route Handler 프록시(`/api/proxy/*`)만 호출하고, 실제 백엔드 URL은 서버 환경변수 `KTG_API_INTERNAL_URL`에만 둔다.

## 실행

```bash
npm install
npm run gen:types
npm run dev -- --port 12505
```

기본 진입점은 `/debug/geocode`이며 공식 로컬 UI 포트는 `12505`이다. `KTG_API_INTERNAL_URL`은 서버 사이드 프록시가 사용할 백엔드 주소이고, 브라우저는 `NEXT_PUBLIC_API_BASE_URL` 기본값인 `/api/proxy`만 호출한다. 지오코딩/역지오코딩 디버그 화면은 `/v2/geocode`, `/v2/reverse` REST API를 사용하며, 관리·정규화·EXPLAIN 화면은 아직 `/v1/admin/*` 운영 API를 사용한다.

Admin UI는 `/login` 단일 admin 로그인으로 보호된다. 실제 환경에서는 `KTG_UI_ADMIN_USERNAME`,
`KTG_UI_ADMIN_PASSWORD_HASH`, `KTG_UI_SESSION_SECRET`을 `kor-travel-geo-ui/.env.local`에 두고,
API와 UI 양쪽에 같은 `KTG_ADMIN_PROXY_SECRET`을 둔다. password 평문은 커밋하지 않고 PBKDF2-SHA256
hash만 env에 저장한다. 세션 cookie는 `httpOnly`/`SameSite=Strict`와 HMAC 서명을 사용하고,
로그아웃 시 현재 session id를 무효화한다. 로그인 시도·성공·실패·로그아웃은 backend
`ops.audit_events`에 저장되며 `/admin/settings`에서 최근 기록을 확인할 수 있다.

### 세션 역할(`KTG_ADMIN_SESSION_ROLES`)

BFF 프록시는 로그인 세션마다 API에 `X-KTG-Roles`를 싣는다. 이 역할 목록은 `KTG_ADMIN_SESSION_ROLES`(쉼표 구분)가
정하고, 값이 없으면 `source_file_viewer,source_file_manager,rebuild_operator`다. `destructive_admin`(run 강제 종료·재실행,
스케줄·센서 켜고 끄기, 복원·교체 등)은 운영자가 이 값에 명시해야만 붙는다. 값은 `source_file_viewer`·`source_file_manager`·
`rebuild_operator`·`destructive_admin`만 쓸 수 있고 `scheduler`(Dagster 시스템 경로 전용)는 언제나 거부한다. 알 수 없는 역할이
하나라도 있으면 권한을 추측하지 않고 모든 `/api/proxy/*` 요청을 500(`ADMIN_SESSION_ROLES_INVALID`)으로 막는다. 위험 동작 옆
"필요 역할" 안내는 현재 세션에 그 역할이 없으면 이 환경변수를 함께 알린다. 권한 판정 정본은 API다.

### 운영 콘솔(`/admin/ops/*`)

운영 화면은 kor-travel-common `@kor-travel/ui/ops` 공용 부품(운영 개요·Dagster 카탈로그·job/실행 상세·실패 알림·스케줄·센서·
데이터셋 신선도)을 쓰고 API `/v1/ops/*`를 BFF로 부른다. 동작은 `POST /v1/ops/actions`(헤더 `Idempotency-Key`)이며 BFF가 이
헤더와 응답 헤더 `Idempotency-Replayed`·`X-Request-ID`를 그대로 넘긴다. geo 운영 이력·릴리스·스냅샷·유지보수 창은 앱 확장 칸
`/admin/ops/x/history`로 옮겼고, 옛 `/admin/dagster`(iframe)와 `/admin/logs`는 `/admin/ops/dagster`로 보낸다 — 실행 로그는 실행
상세에서 본다. 외부 Dagster UI는 카탈로그·실행 상세의 "Dagster에서 열기" 링크(API가 주는 `dagster_url`)로 연다.

실시간 갱신은 ticket을 BFF(`POST /api/proxy/v1/ops/live/ticket`, 이 경로에만 브라우저 `Origin`을 넘긴다)에서 받고, 브라우저가
API 공개 origin의 `wss://<API 공개 origin>/v1/ops/live`에 직접 붙는다(하위 프로토콜 `kt-ops-live.v1` + ticket). 브라우저가 닿는 API
공개 URL은 `KTG_PUBLIC_API_URL`(예: `https://<geo-api-host>`, 환경변수 또는 루트 `.env`)로 준다. 값이 없거나 잘못되면 WebSocket을
쓰지 않고 BFF를 거친 polling(`GET /api/proxy/v1/ops/live/events`)으로만 갱신한다. API 쪽은 `KT_OPS_LIVE_ALLOWED_ORIGINS`에 이 UI의
공개 origin을 넣어야 한다(비면 실시간 채널이 꺼져 polling도 404다). 상단 바 오른쪽 배지가 연결 상태(실시간·재연결 중·주기 조회·
연결 끊김)를 보인다.

VWorld 키가 없으면 지도 대신 같은 크기의 좌표 프리뷰 UI를 보여 준다. MapLibre를 대체하는 별도 fallback 지도는 두지 않는다. 내부망/CI 환경에서 VWorld 도메인 등록이 끝나지 않아도 나머지 디버그 기능은 그대로 확인할 수 있다. 실행 중에는 `/api/runtime-config`가 Python API `.env`의 `KTG_VWORLD_API_KEY`를 우선 읽어 브라우저에 전달한다. 이 값이 없으면 `NEXT_PUBLIC_VWORLD_API_KEY`를 사용한다. `/admin/settings`에서 VWorld 인증키를 입력하면 브라우저 localStorage override로 저장되고, 기본값 버튼을 누르면 `.env` 기본값으로 되돌아간다.

같은 설정 화면에서 v1/v2 공개 REST API용 `key`를 랜덤 생성할 수 있다. 생성된 key는 DB에는 hash로만 저장되고 화면에는 한 번만 표시된다. 생성 직후 이 브라우저의 v2 디버그 요청 key로 저장되며, DB에 활성 key가 없을 때만 백엔드 `KTG_VWORLD_API_KEY`가 기본 `key`로 쓰인다. 로그인된 UI proxy 요청은 backend에서 trusted identity로 인정되어 key 검증을 우회한다.

지도는 MapLibre GL JS + VWorld WMTS를 사용한다. `maplibre-vworld-react` package는 현재 확인 SHA인 `a7cb0f8f41ec00b44b1d106664506730b87033bd`의 GitHub tarball로 고정한다. 2026-06-18 기준 npm registry에는 공개 package가 없어 HTTPS tarball URL을 유지한다. `CoordinateMap`은 upstream `VWorldMapView`, `Marker`, `useMap`, `useMapLoaded`, `redactVWorldUrl()`를 직접 소비하고, key 미설정 안내와 tile error overlay 임계치 같은 프로젝트 특화 UX만 감싼다. root tarball이 monorepo source를 포함하므로 TypeScript, Vitest, Next.js webpack, Next.js 16 Turbopack alias를 함께 유지한다.

## 검증

프론트엔드 실행과 정적 검증은 WSL ext4 작업 디렉토리에서 Linux Node/npm으로 수행한다. Windows `npm`은 UNC cleanup 오류를 낼 수 있어 검증 결과가 흔들릴 수 있다.

UI를 수정할 때는 [`docs/DESIGN-RULES.md`](docs/DESIGN-RULES.md)의 StyleSeed 기반 운영 콘솔 규칙을 먼저 확인한다. 새 색상과 컴포넌트를 늘리기 전에 `app/globals.css`와 `tailwind.config.ts`의 semantic token으로 표현할 수 있는지 본다.

```bash
npm run lint
npm run type-check
npm run test
npm run build
npx react-doctor@latest . --offline --verbose --json
```

모든 프론트엔드 작업 뒤에는 React Doctor를 실행하고, 새 경고가 나오면 수정한 뒤 같은 명령을 다시 실행해 경고가 남지 않았음을 확인한다.

브라우저 e2e는 Playwright로 수행하되 n150 Linux 환경에서 먼저 실행한다. PR 완료 전 e2e는 Chrome 기준 `chromium` project와 Firefox 기준 `firefox` project를 모두 실행한다. n150에서 실행할 수 없는 경우에만 Windows Playwright를 fallback으로 사용하고, fallback 사유와 실행 명령을 PR 설명 또는 `docs/journal.md`에 기록한다.

```bat
set PLAYWRIGHT_BASE_URL=http://<WSL_IP>:12505
npx playwright test --config playwright.config.ts --project chromium --workers 1
npx playwright test --config playwright.config.ts --project firefox --workers 1
```

현재 e2e는 `/debug/geocode`와 `/debug/reverse`가 `/api/proxy/v2/geocode`, `/api/proxy/v2/reverse`, `/api/proxy/v2/regions/within-radius`로 POST하는지, 도로명/지번/좌표/반경 입력이 v2 body로 변환되는지, geocode 도형 옵션이 `include_geometry`로 전달되는지, 잘못된 입력에서 요청을 보내지 않는지를 검증한다. `navigation.spec.ts`는 좌측 메뉴 반복 이동 중 Next 기본 오류 화면(`This page couldn’t load`)으로 떨어지지 않는지 확인한다. `vworld-map.spec.ts`는 mock 없이 Python API `.env`에서 읽은 VWorld 키로 MapLibre canvas와 VWorld WMTS 타일 응답을 확인한다.

## Docker 실행

저장소 루트의 `scripts/docker_app.sh`를 사용한다. 이 스크립트는 API/UI 이미지를 빌드하고, 컨테이너 실행 시 `KTG_ENV_FILE`(예: 루트 `.env.dev`), 루트 `.env`, `kor-travel-geo-ui/.env.local` 순서로 VWorld 키와 DB/RustFS 접속 설정을 읽어 환경변수로 주입한다. 키 값은 출력하지 않는다. PostgreSQL/PostGIS와 RustFS는 이 프로젝트에서 직접 구동하지 않고 이미 동작 중인 접속 대상을 사용한다.

```bash
scripts/docker_app.sh build-ui
scripts/docker_app.sh up-ui
```

API와 UI를 함께 띄우려면 `scripts/docker_app.sh build` 뒤 `scripts/docker_app.sh up`을 사용한다. 기본 dev 실행은 Docker host network를 사용하므로 API/UI/DB/RustFS가 모두 `127.0.0.1` 기준으로 동작하고, 브라우저 진입점은 `http://127.0.0.1:12505/debug/geocode`다. Docker Desktop 환경에서 host network 제약이 있으면 `KTG_DOCKER_NETWORK_MODE=bridge`를 명시한다. API 컨테이너는 `.env` 또는 `KTG_ENV_FILE`의 `KTG_PG_DSN`과 `KTG_RUSTFS_*` 접속 설정으로 이미 동작 중인 DB와 bucket에 붙는다.

저장소 루트의 `scripts/frontend_check.sh`는 Windows `npm`이 PATH에 잡힌 경우 즉시 실패하고, Linux Node/npm에서 `gen:types`, lint, type-check, unit test, build를 순서대로 실행한다. 의존성을 새로 받는 검증이면 `scripts/frontend_check.sh --install`을 사용한다.

Playwright와 실제 브라우저 렌더링 검증은 Windows Node/브라우저 환경에서만 수행한다. WSL headless Chromium은 공유 라이브러리 누락으로 반복 실패하므로 사용하지 않는다. PR에는 Windows에서 실행한 명령과 Chrome/Firefox 브라우저별 결과를 함께 남긴다.

Firefox 기준으로 지도 로딩을 재현할 때는 Windows 터미널에서 `PLAYWRIGHT_BROWSER=firefox`를 지정한다.

```bat
set PLAYWRIGHT_BASE_URL=http://localhost:12505
set PLAYWRIGHT_BROWSER=firefox
npx playwright test --config playwright.config.ts --grep "VWorld 지도" --workers 1
```

## 범위

- `/debug/geocode`, `/debug/reverse`, `/debug/normalize`, `/debug/explain`
- `/admin/load`, `/admin/tables`, `/admin/cache`, `/admin/consistency`
- `/admin/ops`(운영 개요), `/admin/ops/dagster`(카탈로그·job·실행 상세), `/admin/ops/failures`, `/admin/ops/schedules`, `/admin/ops/datasets`, `/admin/ops/x/history`
- OpenAPI 타입 생성: `../openapi.json` → `types/api.gen.ts`, `lib/schemas.gen.ts`
