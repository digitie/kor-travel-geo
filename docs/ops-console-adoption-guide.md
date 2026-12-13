# 공용 운영 콘솔 채택 (T-329) — Codex 인계 안내

> 2026-12-12 소유자 결정으로 geo 운영 콘솔 채택(T-329)은 **Codex가 이어서 끝낸다**. 이 문서는 Claude가 멈춘 지점,
> 남은 일, 함정을 한곳에 모은다. 계약 정본은 kor-travel-common이다 — 설계
> [`docs/architecture/ops-console.md`](https://github.com/digitie/kor-travel-common/blob/main/docs/architecture/ops-console.md)
> (§13.1 채택 체크리스트 15항목), ADR-022(WS 실시간 채널·원장)·ADR-023(요청 ID·로그·호출 로그). geo 요약은
> `docs/architecture/architecture.md` "공용 운영 콘솔 채택" 절.

## 1. 머지된 것 (main)

| PR | merge | 내용 |
|---|---|---|
| #669 | `ac6e1d8` | 이벤트 원장·저장 표 — Alembic `0033_ops_console_ledger`(DDL을 파일 안에 얼려 sha256 시험으로 고정), `ops` 스키마, `ensure_ops_console_schema`(advisory `(0x4B4700B0,0)`), 복원 직후 `reset_ops_console_after_restore`(ledger_id 회전·singleton 재시드·ACL 재적용, `infra/backup.py`가 pg_restore 뒤 호출). common py **0.1.0.dev8**(`060ee844`) 핀, CI psycopg-policy ref `02d08af`. |
| #670 | `22a42d3` | 요청 ID(`RequestIdMiddleware`, 관리자 신뢰 프록시 CIDR만 `X-Request-ID` 신뢰)·`GeoOpsLogHandler`(StatementError의 SQL·bind 값 제거, geo 비밀 가림)·요청 로그(끊긴 요청 499)·호출 로그(httpx 7곳: external_api·rustfs×3·backup callback·Dagster×3, URL query 제거)·보존 삭제(표별 격리, `ops_action`은 done 행만). 설정 `KTG_OPS_SECRET`(32바이트 이상, 용도별 HMAC 키 파생). |
| #671 | `bbcf0b0` | `WS /v1/ops/live`(API origin 직결)·`POST /v1/ops/live/ticket`(30초 1회용, opaque sub)·`GET /v1/ops/capabilities`. `Origin` 허용 목록 `KT_OPS_LIVE_ALLOWED_ORIGINS`(비면 live 꺼짐 — 경로 404·WS 403). WS에도 GeoIP gate. ledger_id 감시(5초)로 복원·hot-swap 시 `bye{4000, ledger_changed}`. Dockerfile uvicorn `--ws-ping-interval 20 --ws-ping-timeout 20 --ws-max-size 16384`. |
| #672 | `8e603ca` | Dagster 브리지(leader 1개 — NullPool 전용 세션 advisory `(ns,2)`·epoch fencing), Alembic `0034_ops_console_bridge`(`ops_run_summary`·`ops_failure_signature`·`ops_failure_occurrence`·`ops_alert_delivery`), `FailureRecorder`(Dagster 장애 시 재시도, 한글 message 미저장, infra 서명 경보 억제), Telegram 경보 sender(`KT_OPS_TELEGRAM_*`). Dagster run에 `application_name=dagster-run:<id8>`. |
| #673 | `4457630` | `{ops}` REST·`POST /v1/ops/actions`(common `ActionStore`, `Idempotency-Key`=action_id, 결과 5종, tier 0~3). 옛 `/v1/ops/dagster/*`는 `/v1/ops/legacy-dagster/*`로 옮겨 관리 UI가 계속 쓴다. 동작: `run.force_terminate`(tier 3, 확인 문구 = run_id 앞 8자, `MARK_AS_CANCELED_IMMEDIATELY`), `run.reexecute`(tier 1), schedule/sensor start/stop(tier 1) — 모두 `destructive_admin`; `failure.ack/mute/unmute`(대상 종류 `failure_signature`). |
| #674 | `b13aacb` | 응답 모델을 common UI 파이프라인 계약(`packages/ui/src/ops-contract-pipeline.ts`)에 맞춤 — 카탈로그·job 상세·run 목록/상세(step 시도·정체 판정 §7.3)·실패 서명(muted 필터)·스케줄·데이터셋·개요. |

## 2. 열린 draft PR (머지하지 않음 — Codex가 이어받는다)

### #677 PR⑥b — 관리 UI 전환 + 옛 경로 제거 (브랜치 `claude/ops-console-ui`, `e563ffd`)
- 백엔드(커밋 `90c88c3`): `api/routers/dagster.py`·`dto/dagster.py`·`test_dagster_router.py` 삭제(=`/v1/ops/legacy-dagster/*` 제거),
  run 상세의 백업 산출물 링크를 `ops_rest._backup_artifact`로 이전, Dagster 실패 sensor(`failure_notifier`·`BACKUP_SENSORS`) 제거,
  `ops.run_failure_alerts` DTO·DDL(3곳) 제거 + Alembic `0035_drop_run_failure_alerts`, CI 왕복 검사.
- UI(프론트 에이전트, 진행 중 중단): common main(`1f1326a`) **임시 vendored tarball**로 `@kor-travel/ui` 0.2.10·tokens 0.1.11·
  toast 0.1.10 교체, `/admin/ops/*` 공용 화면, 옛 geo 운영 이력 → `/admin/ops/x/history`, `/admin/dagster`·`/admin/logs`는 새
  화면으로 redirect, Dagster iframe → "Dagster에서 열기" 링크, BFF proxy가 `Idempotency-Key`·ticket 발급 때만 브라우저 `Origin`·
  재생 헤더를 넘김, 세션 역할 `KTG_ADMIN_SESSION_ROLES`(기본 viewer·manager·rebuild_operator — **destructive_admin 없음**).
  로컬 컨테이너 검증: npm ci·lint·React Doctor·type-check·build·gen:types(diff 없음)·unit 332 통과. **미실행**: Playwright e2e
  (스펙 경로만 갱신), Python `tests/unit/test_api_app_contract.py`, journal·resume 갱신. `common-policy`/frontend guard는 릴리스
  catalog 재핀 전까지 실패가 예상된다(`common-artifacts.json` 그대로).
- common에 전달할 공백(UI 작업 중 발견): 실패 서명 상세 컴포넌트 없음(geo 자체 렌더), `RunEventLog` 서버 step 필터 없음,
  `RunDetail`·`JobDetail`이 `<h1>` 고정(셸과 h1 둘), `useOpsLive` polling 전용 모드 없음(`KTG_PUBLIC_API_URL` 없으면 ticket 실패
  3회 뒤 polling).
- **머지 전 필수**: common 합본 릴리스(py dev9 + ui ~0.2.11)로 재핀(아래 §4), OpenAPI 두 곳 재생성, admin e2e 실행.

### #676 — 동작 후속·DB 연결 예산 (브랜치 `claude/ops-actions-followup`, `7d988e1`)
적대 리뷰 2인(동작 의미·자원 수명) 반영까지 끝났고 로컬 ruff·mypy·unit 2168·ops 통합 시험 통과, CI 진행 중에 draft로 돌렸다.
- 재실행 멱등: 이미 대체 run(tag `kortravel/operator-source-run`)이 있으면 다른 action_id여도 `unchanged` + `effect.run_id`;
  run 상세 재실행 버튼 `ALREADY_REEXECUTED`.
- `GET /v1/ops/actions/{id}` `unknown` 재확인(읽기만·3초·같은 동작 5초 간격). **보낸 뒤 답 없음(`DAGSTER_UNKNOWN`)만** 확정
  — 사전 조회 실패(`DAGSTER_UNAVAILABLE`)·lease 만료는 확정하지 않음. 재실행은 대체 run 귀속 확인(생성 시각 ≥ 동작, 다른 동작이
  아직 확정 안 함). recover는 자기 대체 run이면 `accepted`, 남의 것이면 `unchanged`.
- 동작 전체 상한 50초(lease 60초 안), complete `LookupError` 처리.
- DB 연결 예산: 조회 pool(REST·live, `KTG_OPS_PG_POOL_SIZE` 3 + `KTG_OPS_PG_MAX_OVERFLOW` 2, 대기 `KTG_OPS_PG_POOL_TIMEOUT_MS`
  3초 → 503 `OPS_DB_BUSY`) + 기록 pool(telemetry·브리지 2+1) + leader 1 = 운영 몫 9(이전 15), 평시 최대 24.
- 남김: 재확인 확정이 audit에서 recover와 같은 모양(attempt 증가) — common
  `ActionStore`에 전용 확정 메서드가 생기면 바꾼다.

## 3. 적용 상태 (2026-12-13)

- #676·#677·#679를 머지했다. 정상 취소는 2단계 `run.cancel`, 강제 종료는 3단계 `run.force_terminate`다.
- Common #132에서 조작 불가 사유, 정체 기준과 조작 트리거의 한국어 표시를 추가했다.
- `0038_ops_failure_job_at`은 작업별 최근 실패 조회에 쓰는 색인이다. 작업에 명시한
  `dagster/max_retries`만 표시한다. 미설정과 명시한 0회를 구분한다.
- 기존 서빙 풀은 `ktg_pg_pool_*`을 사용한다. 운영 조회와 기록은 `ktg_ops_pg_pool_*`의
  `pool="ops"`, `pool="ops_writer"`로 구분한다. 수집 시 DB를 조회하지 않는다.
- **별도 runtime DB 역할**: Manager #700이 `kor_travel_geo_runtime`을 만들고, Geo의
   `0037_ops_runtime_grants`와 `KTG_OPS_PG_DSN`이 운영 콘솔 REST·실시간 연결을 그 역할로 전환한다.
   서빙·telemetry·브리지·보존 삭제·Dagster 정비는 별도 pool에서 소유 DSN을 쓴다. 이 경로의
   역할 분리는 full load·materialized view 갱신·복원 권한의 추가 검증이 필요하다.

## 4. common 핀

- Python `kor-travel-common` **0.1.0.dev12** (`60630ba77514cca51330f52975485543ae51abc1`). API는 `ops`,
  Dagster 코드 서버는 `dagster,grpc-health` extras를 사용한다.
- Common #133의 기록 큐 종료 제한을 포함한다. Geo는 자체 실패 서명·발생·Telegram 전달 표를 이미 사용한다.
  Common #134의 신규 설치 DDL은 같은 이름의 표에 다른 열을 요구하므로 실행하지 않는다.
  브리지에서 `failure_app_prefixes`를 지정하지 않고 기존 종료 콜백을 유지한다.
- Common #140은 브리지의 `logsForRun` 페이지 크기를 1~1,000 사이의 정수로 제한한다.
  Geo는 브리지 기본값 500건을 쓰고 종료 이벤트는 별도로 최대 1,000건을 조회한다.
- Common #144는 공용 경보 전송기가 같은 서명의 전달 결과와 발생 집계를 순서대로 처리하도록 한다.
  Geo의 `TelegramAlertSender`는 전달 행만 갱신하고 집계 이벤트를 발행하지 않아 이 변경의
  적용 대상이 아니다. dev12 전환에 추가 DB 마이그레이션은 없다.
- 프런트엔드 패키지와 정책 버전은 [정본 산출물 기록](../kor-travel-geo-ui/vendor/COMMON-RELEASE.md)을 따른다.

## 5. Manager env (`ktdctl ops-console env geo`가 렌더)

| 이름 | 용도 |
|---|---|
| `KT_OPS_APP` | 앱 이름(경보 첫 줄 `[geo]`, ticket aud) — 기본 `geo` |
| `KT_OPS_LIVE_ALLOWED_ORIGINS` | WS `Origin` 허용 목록(관리 UI origin, 쉼표). 비면 live 꺼짐 |
| `KT_OPS_PROMETHEUS_URL` | 지표(P3, geo는 아직 미사용) |
| `KT_OPS_TELEGRAM_BOT_TOKEN`·`KT_OPS_TELEGRAM_CHAT_ID` | 공용 운영 Telegram — 둘 다 있어야 경보 |

geo 자체 env: `KTG_OPS_SECRET`(32바이트 이상, **필수** — ticket·cursor 키 파생), `KTG_OPS_BRIDGE_ENABLED`(기본 true),
`KTG_OPS_PG_*`(#676), UI `KTG_ADMIN_SESSION_ROLES`(PR⑥b). geo `KT_OPS_*`는 `KTG_` 접두 alias도 받는다.

### 운영 콘솔 DB 역할 전환

1. Manager의 Geo runtime one-shot과 `ktdctl ops-monitor provision --target geo`를 먼저 실행한다.
2. Geo 소유 DSN으로 `alembic upgrade head`를 적용한다. 새 DB에서 `init-db` 후 head를 stamp하는
   경로는 역할 생성 뒤 `KTG_OPS_PG_DSN`을 설정한 상태에서 `init-db`를 실행한다.
   이미 head인 DB에 역할을 나중에 만들었으면 소유 DSN으로 `ktgctl ops-runtime-grants`를 실행한다.
3. Geo API의 `KTG_OPS_PG_DSN`에 같은 DB를 가리키는 runtime DSN을 넣고 API를 재생성한다.
   Manager root 환경에 저장된 runtime 비밀번호를 DSN에 쓴다. DSN을 명령줄이나 로그에 남기지 않는다.
   UI와 Dagster는 이 설정을 읽지 않는다.
4. 로그인 뒤 개요·실패·데이터셋 화면의 API 응답과 런타임 역할을 확인한다. 문제가 있으면 API에서
   `KTG_OPS_PG_DSN`을 제거하고 재생성한다. 권한까지 회수할 경우 API를 먼저 되돌린 뒤
   `alembic downgrade 0036_ops_action_requery`를 실행한다.

소유권 없는 런타임 역할은 원장에 `emit_event`로 기록한다. 원장 직접 쓰기·보존 삭제·감사 완료
행 삭제는 PostgreSQL이 거부한다. Role-neutral 복원 뒤 Geo가 운영 콘솔 권한을 다시 적용한다.

## 6. 배포 메모 (odroid — Codex 담당)

- 순서: Alembic `0033` → `0034`(머지됨, 배포 여부는 odroid에서 확인) → PR⑥b의 `0035`(`ops.run_failure_alerts` 삭제 — **되돌리면
  옛 ack 기록은 없다**). Common dev10의 `0036_ops_action_requery`까지 관리 DSN으로 `alembic upgrade head`를 먼저 적용한다.
- **PR⑥b는 API와 UI 이미지를 함께** 올린다(옛 `/v1/ops/legacy-dagster/*`가 사라지므로 옛 UI는 깨진다). 세 이미지를 한 번의 전환으로 교체하고 기존 탭은 새로고침한다. Dagster 코드 서버에서
  실패 sensor가 빠졌다(브리지가 대신).
- env: `ktdctl ops-console env geo` 줄 + `KTG_OPS_SECRET` + UI `KTG_ADMIN_SESSION_ROLES`. 소유자가 백업·복원·강제 종료를 계속
  하려면 `destructive_admin`을 넣어야 한다(기본값엔 없음 — 넣지 않으면 그 동작이 403).
- 롤백: #676은 이미지 교체만. PR⑥b는 API·UI·Dagster 이미지를 함께 이전으로 + `0034_ops_console_bridge`로 downgrade(이관된 미확인 알림을 옛 표로 돌려놓는다).

## 7. 반복된 리뷰 지적 (geo 6개 PR·다른 앱 채택에서) — 새 코드에서 먼저 확인할 것

- **가림 누락**: StatementError `str()`의 SQL·bind 값, httpx URL query, run tag의 DSN, 실패 message의 한글 자유 텍스트. 저장
  전·응답 직렬화 전 모두 `redact_*`.
- **신뢰 경계**: `X-Request-ID`는 신뢰 프록시만, WS도 GeoIP gate, `Origin` 정규화(null·`*`·경로 거부), ticket에 actor 원문 금지.
- **멱등·결과 의미**: `unknown`은 "보냈는지 모름"만 — 사전 조회 실패와 섞지 말 것. 다른 action_id의 결과를 내 것으로 확정 금지.
  막힘 이유는 `allowed_actions.disabled_reason`과 같은 코드. 다른 actor의 action_id는 404.
- **Dagster 범위**: 모든 조회·동작을 geo code location으로 한정(응답 위치 재확인). GraphQL 문서는 서버 상수만, 1.13.24 스키마로 검증
  (`tests/unit/test_ops_console_graphql.py`, dagster CI job).
- **원장·복원**: 복원 뒤 같은 ledger_id로 seq 재사용 금지(`reset_ops_console_after_restore`). `exec_driver_sql`의 `%` 함정 —
  `text()` 사용.
- **자원**: pool 공유 시 소유자만 dispose, pool 대기 초과를 서빙 지표·안내로 보내지 말 것, 동작 전체 시간 < lease.
- **시험**: topic·capability를 고정 목록으로 단언하지 말 것(늘어나면 깨짐), `time.monotonic` 전역 패치 금지(asyncio 시계),
  `.env`에 흔들리는 기본값 단언 금지.
- **UI(다른 앱 공통)**: KST 표기, 상태 레지스트리 기본 tone(모르는 상태를 초록으로 두지 말 것), `Idempotency-Key`·`Origin`을 BFF가
  넘기는지, 세션이 모든 관리자 역할을 받지 않는지, OpenAPI 타입 재생성.

## 8. 작업 환경 메모

- `F:\dev\kor-travel-geo`는 데이터 폴더(깃 아님). worktree는 `F:\dev\kor-travel-geo-fixes`에서 만든다. **`git worktree prune` 금지**
  (WSL/Windows 공유 — 반대쪽 worktree가 끊긴다).
- 로컬 시험: WSL Docker `--rm` 컨테이너, `--network host`(bridge 네트워크 고장), `pip install -e '.[api,dev]' -c
  docker/constraints-shared-python.txt`(common은 `api` extra에 있다), `ktgctl init-db` + `alembic stamp head` 뒤
  `KTG_TEST_PG_DSN`으로 opt-in 통합 시험. CI가 관문.

## 로그·요청 타임라인

- Common의 `OpsLogConsole`과 전용 스타일을 사용한다. 모니터링의 `/admin/ops/logs`는 서버의 `ops:logs` 범위가 필요하다. 적재 작업 로그와 운영 이력은 별도 경로로 유지한다.
- 기존 DB는 새 API 이미지의 `ktgctl ops-runtime-grants`를 소유자 연결로 먼저 실행한다. 런타임 역할에 로그·요청·호출의 지정 열만 조회하도록 허용한다. 실사용 전에 별도 런타임 연결에서 두 GET 응답과 비공개 열 거부를 확인한다.
- 원천은 시스템 로그, 실행 식별자가 있는 로그와 종료된 실행 요약, 동작 원장의 감사 요약, HTTP 요청 표본이다. 일반 조회는 10%를 수집한다. 오류·느린 요청·쓰기는 표본 추출에서 제외한다. 검색은 가린 필드에만 적용한다. 요청별 시간순 조회는 Geo가 저장한 이벤트 중 처음 500건까지다.
