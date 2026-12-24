# CHANGELOG

## [Unreleased]

### Changed
- **Breaking(운영)**: 관리자 계정을 여럿 두고 권한을 계정에서 읽는다(ADR-076). `KTG_ADMIN_SESSION_ROLES`는 없앴다. 지금의 계정이 첫
  관리자가 되고 비밀번호와 로그인해 둔 세션은 그대로다. 삭제, 설정, 키, 복원, 작업 기록은 관리자만 한다.
- 로그인 실패를 계정별로 세고 메모리에만 둔다. 화면 서버를 다시 시작하면 센 횟수가 비워진다.
- Common UI 1.6.0·`vworld-map-web` 1.1.0으로 올렸다. BFF route는 공용 `createBffHandler`로 돈다: 원천 작업만 30분,
  나머지 295초 응답 상한(504 problem), upstream 연결 실패는 502 problem, 허용 밖 경로 403, 내부 API 리디렉션은 같은
  origin일 때만 `/api/proxy/…` 위치로 전달한다. 로그인 감사는 공용 HTTP sink(요청 ID는 `x-request-id` 헤더)로 보낸다.
  좌표 지도는 공용 지도 안내 판(`MapStatusOverlay`, 15초 스타일 시간 초과·다시 시도)을 쓴다.
- 관리 UI 세션·로그인 실패 제한·Origin 검사·client IP·BFF 부품, 새로고침 버튼·마법사 단계·문제 목록·확인 문구 입력,
  `/api/metrics`·Web Vitals, VWorld 키·지도 상태 안내를 `@kor-travel/ui` 공용 구현으로 바꿨다(Common 임시 통합 pin,
  릴리스 뒤 재고정). 지표 이름(`ktg_ui_*`)과 세션 쿠키는 같다. 자리표시자 세션 비밀은 거부되고, 같은 버킷의 동시 로그인은
  429(재시도 1초)이며, 저장소를 읽을 수 없으면 503이다.
- 운영 화면을 kor-travel-common 공용 운영 콘솔(`@kor-travel/ui/ops`)로 바꿨다(T-329). `/admin/ops`는 운영 개요,
  `/admin/ops/dagster`(+ `jobs/[jobKey]`·`runs/[runId]`)는 Dagster 카탈로그·job·실행 상세(이벤트 로그 cursor·오류만·step 필터,
  백업 artifact 내려받기, "Dagster에서 열기"), `/admin/ops/failures`·`/admin/ops/schedules`·`/admin/ops/datasets`는 실패 알림·
  스케줄·센서·데이터셋 신선도다. 동작은 `POST /v1/ops/actions`(`Idempotency-Key`)로 보내고, 실시간 갱신은 API 공개 origin의
  WebSocket(`KTG_PUBLIC_API_URL`) 또는 BFF polling을 쓴다. 상단 바에 실시간 연결 배지가 있다. 기존 운영 이력·릴리스·스냅샷·
  유지보수 창은 `/admin/ops/x/history`로 옮겼다. 메뉴 "수집 파이프라인"은 "운영" 묶음으로 바뀌었다.
- **Breaking(운영)**: UI 세션이 API에 싣는 역할을 `KTG_ADMIN_SESSION_ROLES`로 정한다(ADR-076에서 없앰). 기본값은
  `source_file_viewer,source_file_manager,rebuild_operator`라 `destructive_admin`은 명시해야만 붙는다(예전에는 모든 역할을 실었다).
  `scheduler`·알 수 없는 역할이 있으면 BFF가 프록시 요청을 막는다.
- BFF 프록시가 `Idempotency-Key`를 넘기고, 브라우저 `Origin`은 `POST /v1/ops/live/ticket`에만 넘기며, 응답 헤더
  `Idempotency-Replayed`·`X-Request-ID`를 돌려준다.

### Removed
- 옛 `/admin/dagster`(Dagster iframe·legacy 프록시 패널)와 `/admin/logs`(load_jobs log tail) 화면. 두 경로는 `/admin/ops/dagster`로
  보낸다. `/api/runtime-config`의 `dagsterUrl`도 뺐다.
- API 오류 표시를 envelope 기반으로 바꿨다(T-309). `getErrorMessage`가 v2(`error.code/message/hint/field`),
  v1 비 VWorld·admin(`errorCode/errorMessage/hint`), VWorld(`error.code/text`) envelope를 해석해
  `DB 쿼리 시간 초과 [E0504]: … — 힌트: …` 형태로 보여 준다. `/debug/geocode`·`/debug/reverse`는 오류를
  알림으로 띄우고 JSON 패널에 HTTP status와 원본 envelope를 남긴다. 관리 홈 "서빙 릴리스" 카드는
  `/v1/readyz`의 서빙 MV 상태가 degraded면 `서빙 MV 준비 안 됨`을 먼저 보여 준다.
- Tailwind CSS를 v3 → v4로 전환했다. `@tailwindcss/postcss` 플러그인,
  `@import "tailwindcss"` + `@config "../tailwind.config.ts"`(기존 테마 설정 보존)로
  바꾸고 `autoprefixer`를 제거했다. 컴포넌트는 이미 v4 호환 idiom(`ring-3`,
  `shadow-[var(--shadow-*)]`, `outline-none`)을 써서 유틸리티 변경은 없다.

### Added
- 복원 위저드의 공용 DB instance 안내에 지원되는 복원 절차(cluster admin이 app role 소유의 빈 DB를 만든 뒤 `ktgctl restore create --target-dsn`)를 덧붙였다(T-321). 위저드는 DSN 자격증명을 받지 않는다 — job payload·Dagster run config에 그대로 남기 때문이다. hot-swap 안내에는 붙지 않는다.
- 백업/복원 화면이 `GET /v1/admin/db-capabilities`(T-312)를 읽어, 공용 DB instance처럼 DB 수명주기 기능을 지원하지 않으면 복원 제출과 hot-swap plan/실행/rollback을 비활성화하고 "공용 DB instance에서는 지원하지 않음 — 운영자가 manager ktdctl로 수행"을 표시한다. 개요의 복원 드릴·복원/Hot-swap 단계에도 같은 안내가 붙는다. capability를 못 읽으면 막지 않는다(backend `E0410`이 최종 방어선).
- live e2e 전용 admin proxy opt-in env(`KTG_LIVE_E2E_ADMIN_PROXY`, `KTG_LIVE_E2E_ADMIN_ACTOR`, `KTG_LIVE_E2E_ADMIN_ROLES`)를 추가했다. 기본 실행에서는 role header를 주입하지 않고, opt-in 상태에서만 source-files admin read를 검증한다.
- GitHub `digitie/maplibre-vworld-react` 기반 VWorld 지도 dependency와 Next.js 16 Turbopack/Vitest/TypeScript alias를 추가했다.
- StyleSeed 기반 운영 콘솔 디자인 규칙 문서(`docs/DESIGN-RULES.md`)를 추가했다.
- `/admin/source-files` 업로드 탭의 epost 카드에서 `epost 받기` 버튼을 활성화했다. 버튼은 `/v1/admin/source-files/epost-fetch`를 호출해 사서함/다량배달처 server-fetch 등록과 `pobox_load`/`bulk_load` enqueue 결과를 표시한다.
- Playwright e2e에 좌측 메뉴 반복 이동 회귀 테스트를 추가했다. 메뉴 15개를 4회 순회하며 Next 기본 전역 오류 화면, page error, 비정상 request failure, `_rsc` client routing 요청 부재를 확인한다.
- `/debug/geocode`에 반경 행정구역 디버거를 추가했다. POI 좌표, 반경 km, 행정구역 레벨을 React Hook Form/Zod로 검증하고, TanStack Query mutation으로 `/v2/regions/within-radius`를 호출하며, Zustand로 마지막 초안과 결과를 보존한다.
- shadcn/ui source components(`Button`, `Card`, `Checkbox`, `Field`, `Input`)와 `components.json`을 추가해 신규 디버그 폼을 구성한다.
- Playwright e2e에 실제 Python API `.env` VWorld 키를 사용해 MapLibre canvas와 VWorld WMTS 타일 응답을 확인하는 지도 로딩 테스트를 추가했다.
- `/debug/geocode` 지도에 v2 `geometry` overlay를 추가했다. `include_geometry` 옵션이 켜진 geocode 응답에서 point marker와 행정구역 polygon, 도로 line, 건물 polygon을 함께 표시한다.
- T-021~T-023/T-026: Next.js 기반 디버그·관리 UI 초안 추가.
- T-020 연계: `openapi.json` 기반 타입 생성 스크립트 추가.
- Playwright e2e 테스트를 추가해 `/debug/geocode`, `/debug/reverse`의 v2 REST 요청 body와 입력 검증을 브라우저에서 확인한다.
- Docker image 실행을 위한 `Dockerfile`과 `.dockerignore`를 추가한다.
- `/api/runtime-config`와 `/admin/settings`를 추가해 `.env`의 VWorld 인증키를 런타임에 읽고, 브라우저에서 저장·수정할 수 있게 한다.
- MapLibre GL JS + VWorld WMTS 기반 좌표 지도 컴포넌트와 key 미설정 fallback 프리뷰 추가.
- VWorld 지도 컴포넌트 dynamic import wrapper와 skeleton 테스트 추가.
- `digitie/maplibre-vworld-js` 연동 원칙 문서화: 패키징·타입·Next.js 호환 문제가 나오면 UI workaround만 두지 않고 upstream도 적극 수정한다.
- `/api/proxy/[...path]` Route Handler로 raw ZIP 업로드와 JSON API 호출을 같은 경로에서 프록시.
- Vitest 단위 테스트: 시도 추론, load workflow reducer, consistency severity, schema name generation, API path helper.

### Changed
- `maplibre-vworld-js`/`maplibre-vworld` 의존성을 제거하고, 디버그 지도 wrapper를 GitHub `maplibre-vworld-react` tarball SHA `a7cb0f8f41ec00b44b1d106664506730b87033bd` 기반 `VWorldMapView`/`Marker` 소비로 전환했다.
- 공통 UI token과 primitive에 단일 accent, 5단계 텍스트 토큰, 약한 shadow, 44px touch target, 상태 dot+text 규칙을 반영했다.
- 좌측 메뉴와 Consistency report 목록은 `DocumentNavLink`를 사용한다. `next/link`는 유지하되 `prefetch={false}`와 document navigation으로 이동해 내부 운영 UI에서 Next App Router client transition/RSC fetch 실패 화면을 피한다.
- `/api/runtime-config`는 Python API `.env` 또는 프로세스 환경의 `KTG_VWORLD_API_KEY`를 우선 읽고, 없을 때만 `NEXT_PUBLIC_VWORLD_API_KEY`를 사용한다.
- 프론트엔드 실행과 정적 검증은 WSL ext4 미러의 Linux Node/npm에서 수행하고, Playwright 실행과 브라우저만 Windows에서 수행하도록 문서화했다.
- `/admin/` 기본 진입 시 404 대신 `/debug/geocode`로 이동하도록 했다.
- 모든 프론트엔드 작업 뒤 React Doctor를 실행하고 경고를 수정한 뒤 재실행하는 검증 절차를 문서화했다.
- `maplibre-vworld`를 upstream `main` commit `2f8ef8c59f2ff6d6360a16db038841473ea1dc41`로 동기화하고, `CoordinateMap`이 직접 MapLibre lifecycle을 소유하지 않도록 upstream `VWorldMap`/`Marker`/hook 기반 domain wrapper로 전환한다.
- `/debug/geocode`와 `/debug/reverse`는 응답 JSON을 입력 패널 아래에 표시하고, 지도 패널을 더 크게 배치한다.
- `/debug/geocode`와 `/debug/reverse`는 `/v2/geocode`, `/v2/reverse` POST API를 사용한다. proxy는 `/v1/*`와 `/v2/*`를 모두 허용하고 non-versioned path는 기존처럼 `/v1`로 보낸다.
- `maplibre-vworld`를 upstream main commit `c91c9f304669ce3f5fc4915f21186b23731d5816`로 동기화한다. 최신 upstream redaction helper는 `redactVWorldUrl()`이며, UI 내부에서는 기존 import 계약을 유지하기 위해 `redactVWorldTileUrl` alias로 재수출한다.
- `maplibre-vworld`를 `git+https://github.com/digitie/maplibre-vworld-js.git#a5b3c65`로 고정하고, VWorld WMTS helper와 CSS를 upstream package에서 소비한다.
- `maplibre-vworld`를 upstream PR #9 commit `11321fe`로 동기화하고, VWorld tile error 분류와 URL redaction을 upstream helper로 공유한다.
- upstream zod v4 peer dependency에 맞춰 `zod ^4.4.3`을 직접 의존성으로 둔다.
- VWorld tile transient error는 즉시 fatal overlay로 고정하지 않고 redacted warning과 누적 임계치로 처리한다.
- VWorld `Hybrid`/`Satellite`는 z18, `Base`/`gray`/`midnight`는 z19 maxZoom을 적용한다.

### Fixed
- Next App Router segment/global error boundary를 추가해 기본 `This page couldn’t load`
  화면 대신 한국어 복구 패널을 보여 준다. chunk/RSC/network 계열 오류는 같은 경로에서 1회
  hard reload로 복구를 시도하고, `/admin/ops`의 상세 링크는 `DocumentNavLink`로 이동해 `_rsc`
  client routing 요청을 만들지 않는다.
- Chrome/Firefox에서 좌측 메뉴 이동 중 Next 기본 전역 오류 화면(`This page couldn’t load`, `Reload to try again, or go back.`)으로 떨어질 수 있던 문제를 수정했다.
- VWorld 타일 요청이 페이지 이동 중 정상 취소될 때(`ERR_ABORTED`, `NS_BINDING_ABORTED`) 지도 타일 불안정 overlay와 warning 카운트에 반영하지 않도록 했다.
