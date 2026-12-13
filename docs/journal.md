## 2026-12-13 — Geo API·Dagster Common Python dev12 적용

digitie/kor-travel-common#140 및 digitie/kor-travel-common#144 병합본을 반영한다. 종료 이벤트 조회 상한 1,000건과 실패 집계 재조회 동작을 확인한다. 기존 Geo 실패 원장과 운영 UI는 유지한다. 릴리스 검증은 digitie/kor-travel-common#145를 따른다.

## 2026-12-13 — 관리 메뉴 접근성 수정 채택

Common UI 0.2.14의 닫기 처리를 적용하고 Geo 임시 CSS를 제거했다. [제작 기록](../kor-travel-geo-ui/vendor/COMMON-RELEASE.md)

## 2026-12-13 — T-329 운영 콘솔 후속

작업 상세 API에 재시도 한도를 반영하고 0038 색인을 추가했다. 운영 조회·기록 풀 계측과 Common UI 0.2.13을 적용했다.

## 2026-12-13 — 관리 UI 표시 이름 통일 (by Codex)

- 로그인·탭 제목·관리 상단 바·메뉴 워드마크를 Geocoder Admin UI로 통일했다. 접힌 메뉴에는 GA를 표시하고 접근성 이름은 전체 이름을 쓴다.

## 2026-12-13 — T-329 운영 콘솔 DB 로그인 분리 (by Codex)

- #677을 Common dev10·UI 0.2.12로 머지했다. Odroid API·UI·Dagster를 함께 재배포하고 N150 Chromium에서 로그인과 운영 화면 다섯 개를 확인했다.
- Manager가 provision한 비소유 역할을 운영 콘솔 REST·WebSocket에서 선택할 수 있도록 `KTG_OPS_PG_DSN`과 Alembic `0037`을 추가했다. 실제 PostgreSQL에서 실패 확인, 동작 감사 원장, ticket, 직접 원장 변경 거부, 복원 후 ACL을 확인한다.

## 2026-12-12 — T-329 운영 콘솔 전환 사전 리뷰 반영 (by Codex)

- 결과 확인은 저장된 조작을 조회만 한다. 응답이 `unknown`이어도 복구 요청을 자동으로 보내지 않는다.
- 실패 목록·실행 로그 필터를 바꾼 뒤 이전 응답을 표시하는 동안 다음 페이지 커서를 숨긴다.
- WebSocket 허용 origin이 비어도 인증된 HTTP 폴링을 계속 제공한다.
- Alembic `0035`에서 브리지가 기록한 실행은 유지하고, 옛 목록에만 있는 미확인 실패는 실행별 서명으로 옮긴 뒤 옛 표를 지운다. CI에서 미확인·확인 완료·브리지 중복 세 경우를 확인한다.
- CodeGraph MCP가 WSL 인덱스를 찾지 못해 WSL CLI의 `sync`·`status`·`impact`를 사용했다.

## 2026-12-12 — Geo 관리 UI Common 0.2.10 적용 (by claude)

- Common #119가 ui 0.2.10·tokens 0.1.11·toast 0.1.10 catalog를 동결했다(main pack `060ee844`, artifact 16603492602). 그동안 프론트엔드 정책 검사(`ci.yml` frontend-consumer-guard `uses`·`common-ref`)는 0.2.10 미발행이라 dev6 기록 `e6f3d50f`에 머물렀다.
- `kor-travel-geo-ui/vendor`의 ui 0.2.9·tokens 0.1.10·toast 0.1.9 tgz를 0.2.10·0.1.11·0.1.10으로 바꾸고 `package.json`·잠금 파일 integrity·`common-artifacts.json`(Common `02d08af:frontend-artifacts.json`과 바이트 동일)·`vendor/COMMON-RELEASE.md`를 맞췄다. 내려받은 ZIP digest와 세 tgz의 SHA256·SRI가 Common 기록과 일치한다. 의존성 목록은 0.2.9와 같고 ui의 peer tokens만 0.1.11로 바뀌었다.
- 정책 검사 기준을 `02d08af`로 옮겼다. Python Common은 이미 `060ee844`(dev8)라 바꾸지 않았다.

## 2026-12-12 — memswap = 상한 + 1m: geo API·UI 렌더 원천 확인, ADR-070 D6 정정 (by claude)

- 계기: Docker 29 + runc systemd cgroup driver(odroid·n150)는 `memswap_limit == mem_limit`을 "swap 미지정"으로 다룬다. 생성 때 cgroup
  swap은 0이지만 systemd scope `MemorySwapMax`는 `infinity`로 남아 unit 재적용 뒤 swap이 무제한이 된다. 처방은 `memswap = 상한 + 1m`
  (Manager PR #690 `docs/memswap-systemd.md`). 운영 geo API·UI는 12-12 03:44 UTC `docker update`로 이미 1537m·513m(swap 1 MiB)다.
- **geo API·UI 렌더 원천은 이 저장소가 아니다**(odroid 읽기 전용 확인). 두 컨테이너(`kor-travel-geo-api-latest` 12-04 21:20 UTC·
  `kor-travel-geo-ui-latest` 12-04 01:49 UTC 생성)는 compose project `kor-travel-odroid`, `config_files=-`(stdin), 작업 폴더
  `/opt/kor-travel-odroid`다. 이는 Manager `ktdctl service-release`(geo 배포 경로 — `apply-component-ui geo` 등)가 Manager 등록
  (`config/docker-targets.yml` `service_releases.geo.groups.main`: `config_files: [compose.yml]`)의 호스트 `/opt/kor-travel-odroid/compose.yml`에
  release별 `images.yml`(image 키만 허용) overlay를 얹어 렌더한 것이다. `mem_limit`·`memswap_limit` 리터럴은 그 호스트 compose에만 있고
  (geo API 1536m, UI 512m), 이 저장소에는 compose·렌더 템플릿이 없다(`scripts/deploy_app.py`는 옛 `docker run` 경로 — 운영 미사용, 메모리 인자 없음).
- 호스트 compose는 Manager 쪽이 12-12 03:43 UTC에 `memswap_limit` 1537m·513m으로 바꿨다(백업 `compose.yml.bak-i1-memswap-20261212T034343Z`).
  다음 geo 배포는 이 파일을 렌더하므로 live 값을 되돌리지 않는다. Manager PR #690은 렌더 문서에서 `memswap == mem`·누락을 거부한다.
  위험(Manager 몫): Manager 저장소 `docker-compose.yml`의 geo API·UI 정의에는 메모리 상한이 없어, 호스트 compose를 저장소 판으로 다시 쓰면 상한이 사라진다.
- 이 저장소 변경: ADR-070 D6의 code-server `memswap_limit 2g`(== 상한) 문장을 `2049m`(상한 + 1m)으로 정정. 코드·시험 변경 없음(검사할 렌더가 없다).

## 2026-12-12 — T-329 PR⑥a `{ops}` 응답을 common UI 파이프라인 계약에 맞춤 (by claude)

- common #122(파이프라인 화면)·#120(로그·호출·타임라인)이 머지됐다. 화면 payload 정본은 common
  `packages/ui/src/ops-contract-pipeline.ts`(설계 §4.4~§4.8a의 snake_case 타입)라, PR⑤에서 설계 문서로만 맞춘 geo 응답을 그
  타입과 키·값 어휘까지 같게 바꿨다(공용 부품이 변환 없이 받게). `api/ops_models.py`가 TS 타입을 그대로 옮긴다.
  - 개요: `provided` 카드 목록(지표 원천 없는 `host_pressure`는 빼서 그리지 않게), 카드마다 `{count, items}`, `dependencies`
    (Dagster 상태), 최근 동작 `target{kind,id}` — 남의 `action_id`는 되돌릴 수 없는 대체 id.
  - 카탈로그: 최근 실행 띠 `OpsRunStripItem`, 위치 `error_code`·`updated_at`·`assets_stale`.
  - job 상세: `policy`(max_runtime·concurrency key·tag(가림)·schedules)·`duration_trend`·`failure_causes`+`failure_total`·
    `trigger_distribution`·`assets`(job에 걸린 asset).
  - 실행 목록: `trigger{kind,name}`·`signature`. 실행 상세: `run`(경과·max_runtime·트리거·`src_ver`) / step 상태 어휘
    (`SUCCESS`→`SUCCEEDED` 등)·시도 목록 / `stall` 요약 / `failure.chain`(run → step → exception, message는 `ops:logs`).
  - 이벤트: `log_id`·`event`. 스케줄: `code_location`·`holds`·`src_ver`, 상태는 RUNNING|STOPPED로(`DECLARED_IN_CODE` 등은 STOPPED).
    데이터셋: `flags{quarantined,cooldown,quota_exhausted}`·`policy.revision`·`actual.last_attempt_at`.
- 관리 UI 전환과 옛 경로 제거(PR⑥b)는 공용 화면 release catalog를 핀한 뒤에 머지한다.
- 적대 리뷰 2인 반영(소비자 계약·데이터 정확성 렌즈):
  - **실패 알림의 ack·mute가 늘 422였다** — common 부품은 대상 종류 `failure_signature`를 보내는데 geo는 `signature`를 받았다(재현).
    geo를 `failure_signature`로 맞췄다.
  - step 시도 `ended_at`이 늘 비어 끝난 run의 간트가 "경과 중"으로 그려졌다 → `attempts { startTime endTime }`, 마지막 시도가
    끝났는데 step이 진행 중이면 `RETRYING`.
  - `MANAGED` 상태 run 하나가 목록·상세를 400으로 깨던 것 → 계약 8종 밖은 `NOT_STARTED`, 필터에서 제외.
  - 실패 상태 필터에 `muted`(표시 상태)를 더하고 `open`·`acked`는 음소거 중인 서명을 뺀다.
  - 개요 "정체 의심"(updateTime 10분 — 상태가 바뀔 때만 움직여 정상 run도 걸림)과 실행 상세(`max_runtime`)가 반대였다 →
    한 함수(§7.3: STARTED이고 경과 > `max_runtime`, 없으면 600초).
  - 원인 사슬 message는 그 run이 서명의 마지막 발생일 때만(다른 run의 message를 이 run 것처럼 보이지 않게). 사람 취소는 개요·
    job 원인 분포·카탈로그 열린 서명에서도 뺀다. 최근 동작은 끝난 것만. 시각 없는 이벤트는 시각을 지어내지 않고 뺀다.
    트리거 `action`의 이름에 actor를 싣지 않는다. 7일 통계·트리거 분포 창은 `ended_at` 기준(재처리 upsert가 `recorded_at`을 갱신).
  - 남긴 것: `ops_failure_occurrence(job_key, at)` 색인(작은 표 — 다음 migration에), `policy.retry`(job tag에서), 서빙 데이터셋의
    정책 없는 `fresh`, geo 비활성 이유 코드의 common 라벨(`RUN_NOT_ACTIVE` 등)·`default_threshold` 라벨 — common에 알린다.

## 2026-12-12 — T-329 PR⑤ `{ops}` REST·`POST {ops}/actions` (by claude)

- `api/ops_rest.py`: `/v1/ops` 아래 `overview`·`dagster/catalog`·`dagster/jobs/{job_key}`·`dagster/runs`(서명 cursor)·
  `dagster/runs/{run_id}`(step 통계·실패 서명·같은 서명 30일 횟수·`allowed_actions`·백업 artifact 링크·"Dagster에서 열기" URL)·
  `dagster/runs/{run_id}/events`(step별 줄 수·ERROR 수, `min_level`·`step_key`·`errors_only`, `ops:logs`)·`dagster/schedules`
  (override·overdue 플래그)·`failures`(서명 cursor, `include_canceled`)·`failures/{signature}`·`datasets`(서빙 release·DB 백업
  신선도)·`actions`·`actions/{id}`·`actions/{id}/recover`. 모델은 `api/ops_models.py`(KST `Instant`).
- 동작: common `ActionStore`(멱등·감사·원장 `action` 이벤트) + tier 확인(`check_confirmation`). `run.cancel`(tier 2)·`run.reexecute`
  (tier 1, common `execute_run_action` — 저장소 재확인·원본당 재실행 1회)·`schedule.start/stop`·`sensor.start/stop`(tier 1)은
  `destructive_admin`, `failure.ack`(0)·`failure.mute`(2, 1~168시간)·`failure.unmute`(0)는 manager·rebuild_operator·destructive_admin.
  ack 메모는 저장 전 가림, 서명 상태 변경은 같은 transaction에서 `failure.signature` 이벤트.
- 자유 텍스트(표본 message·ack 메모·실패 message)는 `ops:logs`일 때만 응답에 싣는다. 실패는 problem+json(+`result`·`action_id`).
- 경로 충돌: 옛 `/v1/ops/dagster/runs/{run_id}`가 새 계약 경로를 가려(옛 router가 먼저 등록돼 이김 — 시험이 잡았다) 옛 router를
  `/v1/ops/legacy-dagster/*`로 옮기고 관리 UI `lib/dagster.ts`·시험 경로를 바꿨다. UI가 새 계약으로 옮기면(PR⑥) 지운다.
- GraphQL 문서는 Dagster 1.13.24 스키마로 검증했다(`dagster_graphql.schema`, graphql-core). 같은 검증을 dagster CI job의 단위
  시험(`test_ops_console_graphql.py`)으로 고정. 실행 상세 query에 재실행 판정 필드(mode·selection 등)가 빠져 늘 "재실행 불가"로
  나오던 것을 시험이 잡았다.
- 시험: 통합 4건(멱등 replay·mismatch·남의 action_id 404·역할·tier 2 사유·mute/ack·scope별 자유 텍스트, 서명 cursor 위조 422,
  다른 코드 위치 run 제외·KST·역할별 `allowed_actions`·로그 scope, capabilities).
- 적대 리뷰 2인 반영(동작 상태 기계·보안 렌즈):
  - `run.cancel`이 common `FORCE_CANCEL`(`MARK_AS_CANCELED_IMMEDIATELY`)을 tier 2로 쓰던 것 → 설계 §4.9의 `run.force_terminate`
    (tier 3, 확인 문구 = run_id 앞 8자). geo에는 정상 취소 프리미티브가 없다(common 후속 후보).
  - 스케줄·센서 mutation이 `UnauthorizedError`·`*NotFoundError`에도 `accepted`로 기록되던 것(재현) → 성공 typename만 accepted.
  - 동작의 GraphQL이 `bounded_request`·호출 로그를 우회하던 것 → 프로세스 수명 client + `bounded_request`(4 MiB·10초) + 전체
    40초 상한(lease 60초 안). 막힘 이유를 `disabled_reason`과 같은 코드로(먼저 실행 상세를 읽어 판정).
  - Dagster 불통 때 overview가 500이던 것(`sources.reason`에 예외 이름) → `DAGSTER_UNAVAILABLE`. events `page_size` 상한 200(공용
    `PageMeta`와 일치). run tag를 응답 전에 가림. 다른 actor의 `action_id`는 overview에서 숨김. 잘못된 `status` 필터는 422.
    409 problem에 `result`·`action_id`. `actor_var` 설정. 실행 목록은 `.dagster/repository` tag(coordinator 밖 run도 포함).
  - 받아들인 것·후속: 다른 `action_id`로 같은 실패 run을 다시 재실행하면 기존 대체 run을 `accepted`로 돌려준다(설계는 `unchanged`).
    `GET /actions/{id}`는 `unknown`의 상위 재조회를 하지 않는다(recover가 한다). 관리 UI 프록시가 `Idempotency-Key`를 넘기지
    않고 세션에 모든 역할을 준다 — PR⑥에서 고친다. 운영 콘솔 엔진 합계는 API 프로세스당 최대 +15 연결(공용 PG 예산에 기록 필요).

## 2026-12-12 — T-329 PR④ Dagster 브리지·run 요약·실패 서명·Telegram 경보 (by claude)

- API lifespan에 `OpsBridge`(`api/ops_bridge.py`): common `DagsterBridge`가 leader 선출(전용 NullPool 세션의 두 정수
  advisory 잠금 `(0x4B4700B0, 2)`, TCP keepalive 10초)·epoch fencing·겹쳐 읽기·`dagster.run`/`dagster.step` 원장 이벤트를
  맡고, geo 코드 위치(`dagster_repository_location_name`)만 본다. `dagster.run_log` 휘발 줄은 같은 프로세스의 live hub로.
- geo `on_run_finished`(같은 fenced transaction): `ops.ops_run_summary` 한 행(트리거 = run tag schedule·sensor·action·
  reexecution·manual), 실패면 §8 서명(`classify_signature` — infra 사유는 `infra:<reason>`, 상한 초과 취소는
  `CANCELED:max_runtime`, 사람 취소는 `CANCELED:manual`)·`ops_failure_occurrence`·경보 판정, 성공이면 그 job의 열린 서명을
  `resolved`. 원장 `failure.signature` 이벤트에는 식별자·상태만. 같은 run 재처리는 occurrence로 걸러 두 번 세지 않는다.
- 서명 구성 요소: Dagster wrapper(`DagsterExecutionStepExecutionError`)는 cause로 벗기고, 앱 frame은 원인 사슬 전체 stack을
  이어 찾는다(wrapper stack에는 앱 frame이 없다 — 시험이 잡았다). SQLSTATE는 원인 사슬의 `psycopg.errors.<Class>`에서.
  실패 사유는 run tag `dagster/failure_reason`.
- 경보: 새 서명·`resolved` 뒤 재발·음소거 만료 뒤이고 `acked`가 아니며 같은 서명 1시간 묶음 밖일 때, 같은 transaction에
  `ops_alert_delivery(pending)`. infra 서명과 사람 취소는 보내지 않는다. 전송은 commit 뒤 leader sweeper(5분 지난 pending·
  failed, backoff 5분→1시간, 5회 상한, 시도 수를 먼저 올려 중복 집기 방지, at-least-once). 공용 운영 bot
  `KT_OPS_TELEGRAM_BOT_TOKEN`·`KT_OPS_TELEGRAM_CHAT_ID`(Manager #691), 첫 줄 `[geo] <job> · <서명>`.
- migration `0034_ops_console_bridge`: `ops_run_summary`·`ops_failure_signature`·`ops_failure_occurrence`·
  `ops_alert_delivery`(geo 소유 DDL — SCHEMA_SQL·`001_schema.sql`·`indexes.sql` 3곳). 보존: 요약·발생·전달 90일, 서명 마지막
  발생 뒤 180일. CI는 0032까지 내렸다 올린다.
- Dagster `client` 자원 엔진에 `application_name = dagster-run:<run_id 앞 8자>`(§7.2·§13.1-8).
- capabilities·구독 허용 topic에 `dagster.run`·`dagster.step`·`dagster.run_log`·`failure.signature`를 더했다.
- 기존 실패 sensor·`ops.run_failure_alerts`·`/v1/ops/dagster/*` 실패 경로는 그대로 둔다(failure_notifier 기본 없음이라 경보
  중복 없음) — `{ops}` REST PR이 함께 지운다.
- 시험: 통합 2건(서명 생애 — 생성·재처리·1시간 묶음·해소·재발 경보, Telegram 전송·`sent`, infra 서명은 경보 없음), dagster
  `application_name` 단위 1건, 단위 전체 통과.
- 적대 리뷰 2인 반영(상태 기계·운영 안전 렌즈):
  - Telegram 재시도가 backoff를 무시했다(`status='failed'`면 매 주기 다시 집음 — 429면 25초 안에 5회 소진, 재현) → `attempts = 0
    OR next_attempt_at <= now()`만. sweep은 Dagster 조회 성공과 무관하게 leader면 돈다, 한 번에 5건·5초 timeout.
  - Dagster를 못 읽은 채 형식 없는 서명으로 기록하던 것(잘못된 묶음이 영영 고쳐지지 않음) → 주기 전체를 되돌려 다시 처리, 같은 run이
    3번 연속이면 사실 없이 기록하고 넘어간다(한 run이 브리지를 멈추지 않게). 그 밖의 오류는 그 run만 savepoint로 되돌리고 ERROR.
  - `eventConnection`은 오래된 이벤트부터라 긴 run의 실패 이벤트(끝쪽)를 놓쳤다 → `logsForRun`을 브리지가 아는 마지막 cursor에서
    2000개 되감아 끝부분만 읽는다. 응답의 코드 위치가 다르면 기록하지 않는다.
  - 표본 message에 주소가 남았다(common 가림은 주소를 모름, T-158) → 한글이 섞인 message는 저장하지 않고 형식 이름만.
  - infra 서명: 보내지 않되 `suppressed` 전달 행으로 남김(§8 "등급을 낮춘다"), 한 job 성공으로 resolved하지 않음.
  - Dagster URL 설정 오류가 API 기동을 막던 것 → 브리지만 끄고 경고. 브리지는 telemetry의 기록 엔진을 함께 쓴다(연결 +3 → 0).
  - 받아들인 것: Dagster 1.13의 run monitoring 상한 초과는 CANCELED가 아니라 FAILURE로 끝나 `CANCELED:max_runtime` 대신 일반 v1
    서명이 된다(경보는 감). 작업 실패를 보내는 sensor는 이번에는 그대로.

## 2026-12-12 — T-329 PR③ 운영 콘솔 실시간 채널 `WS /v1/ops/live` (by claude)

- common `build_live_router`를 `/v1/ops`에 붙였다: `WS /v1/ops/live`, `POST /v1/ops/live/ticket`, `GET /v1/ops/live/events`
  (polling 대체), 그리고 geo `GET /v1/ops/capabilities`. geo가 주는 것은 인증(관리자 신뢰 프록시 → `Principal`)·scope 정책·
  `Origin` 허용 목록·ticket 키뿐이다.
- scope(설계 §10.1의 앱 정책): `source_file_viewer` → `ops:read`, `source_file_manager`·`rebuild_operator`·`destructive_admin` →
  `ops:read`·`ops:logs`·`ops:metrics`. `scheduler`(시스템 on-ramp)는 없다.
- `Origin` 허용 목록은 Manager가 다섯 앱 공통 이름으로 렌더하는 `KT_OPS_LIVE_ALLOWED_ORIGINS`(ADR-73, `KTG_` 접두 없음), `aud`는
  `KT_OPS_APP`(기본 `geo`) + `-ops-live`. 목록이 비면 실시간 채널은 꺼진 것(WS·ticket 403, capabilities에서 `live` 빠짐).
  경로는 설정과 무관하게 늘 있다 — 처음엔 비밀이 없으면 라우터를 안 붙였는데 그러면 OpenAPI export가 환경마다 달라진다.
- ticket 키는 `KTG_OPS_SECRET` 파생(없으면 프로세스 무작위 — 단일 프로세스 API라 동작하지만 다중 프로세스면 필수).
  ticket 발급은 세션을 가진 관리 UI(Next) 서버가 신뢰 프록시 헤더 + 브라우저 `Origin`을 실어 API에서 받아 가는 구조(UI PR).
- live hub는 telemetry와 같은 전용 작은 엔진 크기(2+1)를 따로 쓴다 — ticket claim·hello·재전송·tailer가 요청 pool을 잡지 않는다.
- uvicorn에 `--ws-ping-interval 20 --ws-ping-timeout 20 --ws-max-size 16384`(설계 §5.8). WS는 HTTP 미들웨어(GeoIP gate·admission)를
  지나지 않는다 — 경계는 `Origin` 허용 목록 + 30초 1회용 ticket이다.
- 시험: 통합 3건(허용 밖 `Origin`은 accept 전 HTTP 403, 같은 ticket 재사용 4401, hello `ledger_id`·scope별 `topics_allowed`,
  `since` 구독 뒤 commit된 원장 이벤트 수신), 이미지 CMD 시험 2건 갱신. OpenAPI·UI 타입 재생성.
- 적대 리뷰 2인 반영(프로토콜·보안 렌즈):
  - **복원·hot-swap 중 열린 연결이 이벤트를 조용히 놓쳤다** — common hub는 `ledger_id`를 hello에서만 알리고, 구독이 있는 동안
    tailer high_water를 다시 읽지 않는다(복원 뒤 seq가 뒤로 가면 새 이벤트가 옛 high_water에 걸린다). geo `OpsLive`가 연결이 있을
    때 5초마다 `ledger_id`를 보고 바뀌면 모든 연결을 `bye{4000, ledger_changed}`로 닫는다(구독이 끝나 tailer가 멈추고, 재연결이
    새 hello를 받는다). common hub에 넣을 만한 일이라 후속으로 알린다.
  - **WS가 대한민국 IP 경계(ADR-037)를 우회했다** — `@app.middleware("http")`는 WebSocket scope를 지나친다. 순수 ASGI
    `_WebSocketGeoIpGate`가 accept 전에 403으로 거절한다.
  - `Origin` 허용 목록을 브라우저 직렬화 꼴로 정규화(소문자·기본 포트 제거·끝 슬래시), `null`·`*`·경로·http(s) 밖은 설정 오류.
  - capabilities와 구독 허용 topic을 geo가 실제로 내는 것만으로(`log.tail` — 브리지·동작 PR이 더한다).
  - `{ops}` 인증 실패는 geo 공개 envelope가 아니라 problem+json(403), 실시간 채널이 꺼졌으면 live 경로 404(설계 §4.1).
  - ticket·연결 상한 주체 `sub`를 관리자 로그인 이름이 아니라 앱 비밀 HMAC(`u_…`) — ticket payload는 base64라 proxy 로그에 보인다.
  - 접두 없는 `OPS_APP` 같은 env가 읽히던 것(AliasChoices의 필드 이름이 env 이름으로도 쓰임) → `KT_OPS_*`·`KTG_OPS_*`만,
    `populate_by_name`으로 코드에서는 필드 이름. `KT_OPS_APP` 형식 검증.
  - live pool 3+2, 재전송 동시 실행 2(pool보다 작게).
  - 받아들인 것: uvicorn은 lifespan 종료 전에 WS를 1012로 닫아 common의 `bye{1001}`+jitter가 클라이언트에 가지 않는다(배포 때
    동시 재연결) — `useOpsLive`가 1012도 jitter 재연결로 다루게 common에 알린다. polling 대체는 관리자 전용이라 속도 제한을 두지
    않았다. ticket 발급은 관리 UI 서버가 브라우저 `Origin`을 실어 부르는 구조라 UI PR에서 BFF 경로를 만든다.

## 2026-12-12 — T-329 PR② 요청 ID·system 로그·요청 로그·호출 로그·보존 삭제 (by claude)

- `api/ops_console.py`가 common 훅을 붙인다(로깅 설정은 그대로 geo 소유). `RequestIdMiddleware`를 가장 바깥에 두고(마지막에
  `add_middleware`) 관리자 신뢰 프록시 CIDR에서 온 `X-Request-ID`만 재사용, 아니면 서버 발급. `RequestContext.request_id`도
  헤더 원문이 아니라 미들웨어 값이다. 그 안쪽 `RequestLogMiddleware` → `ops.ops_request_log`(오류·1초 이상·쓰기 전부, GET 10%).
- `OpsLogHandler`(WARNING 이상)를 root와 `uvicorn.error`(root로 전파 안 됨)에 붙여 `ops.ops_log` + 같은 transaction의 원장
  `log.tail`. `get_request_context`를 async로 바꿔 `actor_var`가 endpoint와 같은 task에 남게 했다(sync 의존성은 threadpool 사본
  context라 되돌아오지 않는다). 요청 로그는 `request.state.actor`를 읽는다.
- 호출 로그: `infra/ops_calllog.py`의 프로세스 전역 싱크. API lifespan이 `QueueCallSink`(→ `ops.ops_call_log`)를 건다.
  httpx client 생성 자리(외부 지오코딩 API·RustFS 3곳·백업 callback·Dagster GraphQL 3곳)는 `**call_log_client_kwargs(target)` —
  싱크가 없으면 빈 dict라 생성 인자가 예전과 같다(가짜 client를 쓰는 기존 시험이 그대로 돈다). transport 래퍼라 응답 없는 실패도
  남고, URL은 common 가림(S3 presign 서명·serviceKey). `/v1/ops/dagster/*` 라우터 client는 PR⑤가 지우므로 건드리지 않았다.
  Dagster code-server 프로세스는 아직 기록하지 않는다(싱크 없음 — PR④에서 run_id 상관과 함께).
- 보존 삭제: lifespan task가 1시간마다 원장(24시간, seq 기준)·`ops_log` 14일·`ops_request_log` 7일·`ops_call_log` 30일·
  `ops_action` 400일을 표마다 30초 예산으로 지운다. geo는 API 쪽 prune 선례(slow observability)가 있어 Dagster job 대신 이렇게 했다.
- 앱 비밀 `KTG_OPS_SECRET`(선택, 32바이트 이상) 하나에서 용도별 키를 HMAC으로 파생한다(이 PR은 요청 로그 client HMAC만 쓴다;
  없으면 프로세스마다 무작위 — client 해시가 재시작을 넘어 같지 않다). ticket·cursor·동작 지문은 PR③·⑤에서 이 비밀을 필수로 쓴다.
- 시험: 통합 2건(신뢰 peer의 요청 ID 재사용·비신뢰 peer 위조 무시, 405 쓰기 요청 로그, WARNING 로그 가림·`log.tail` 이벤트,
  호출 로그 가림, 만료 행만 삭제), 단위 4건, 단위 전체 통과.
- 적대 리뷰 2인 반영(런타임·보안 렌즈):
  - root에 handler를 붙이면 Python last-resort stderr가 꺼져 geo WARNING이 docker logs에서 사라졌다(재현) → root에 handler가
    없으면 `logging.lastResort`를 명시로 붙인다(ops 기록은 손실 허용이라 유일한 기록이면 안 된다).
  - 클라이언트가 끊은 요청(geo 취소 미들웨어가 응답 없이 반환)이 500으로 기록됐다 → `GeoRequestLogMiddleware`: 응답 없이 정상
    반환은 499, 예외는 500.
  - 처리되지 않은 예외의 500에 `X-Request-ID`가 없었다(ServerErrorMiddleware가 더 바깥) → `build_middleware_stack`을 감싸
    요청 ID 미들웨어가 전체 스택 바깥에 선다.
  - SQLAlchemy `StatementError`의 `str()`이 `[SQL] [parameters]`(주소·좌표 bind 값)를 ops_log·`log.tail`로 내보냈다(T-158 위반)
    → `GeoOpsLogHandler`는 그 예외를 형식 이름만 남기고, common 규칙 뒤 geo 접근 로그 규칙(`…key` 이름 query)도 더한다.
  - 외부 지오코딩 호출 URL의 query에 주소가 실린다(VWorld `address`, juso `keyword`·`admCd`·`rnMgtSn`·`buldMnnm` — common 규칙이
    모르는 이름) → 호출 로그 URL은 query를 통째로 `?[REDACTED]`로 바꾼다.
  - 요청 ID 신뢰를 관리자 프록시 CIDR로만(GeoIP 신뢰 프록시로 넓히면 공개 요청이 자기 ID를 고른다).
  - `ops_action` 진행 중 행 하나가 보존 삭제 묶음을 매시 rollback시켰다 → 완료 행만 지우고, 표마다 실패를 격리.
  - 두 번째 lifespan에서 handler 재시작 실패 → start마다 handler·엔진을 새로 만든다. 종료 flush는 싱크마다 10초 상한.
  - 기록·보존 삭제는 요청 pool(admission 밖)과 다투지 않게 전용 작은 엔진(2+1). 기록 시작을 lifespan 맨 앞으로(reconcile 경고도 남게).
  - `KTG_OPS_SECRET` 32바이트 하한 검증.
  - 받아들인 것: actor는 geo 관리 UI 로그인 이름(`ADMIN_USERNAME`, 기본 `admin`)이다 — 설계 §10의 "불투명 id"가 아니며 이메일을
    로그인 이름으로 쓰면 저장된다. geo 기존 `ops.audit_events.actor_id`와 같은 값이라 그대로 두고 운영 규칙(이메일 금지)으로 둔다.

## 2026-12-12 — T-329 PR① 운영 콘솔 원장·저장 표 migration 0033 (by claude)

- 소유자가 geo 채택을 P2에서 P1으로 올렸다. 첫 PR은 백엔드 바닥: common py 핀 `8216eeb`(dev5) → `060ee844`(dev8, Common #116, `[ops]`
  extra — api extra만; code-server는 같은 커밋 `[dagster,grpc-health]`). CI psycopg-policy ref는 dev8 기록이 있는 `02d08af`.
- DDL은 common 생성기(`ledger_upgrade_sql`·`store_upgrade_sql`) 출력을 `src/kortravelgeo/infra/ops_console_sql.py`에 얼렸다. 이미 적용된
  migration이 common 핀 상승으로 소급해 달라지지 않게 하려는 것이다. `scripts/gen_ops_console_sql.py --check`와 단위 drift 시험이 핀한
  생성기 출력과 같은지 본다. alembic `0033`과 `ktgctl init-db`·scratch DB(`ensure_ops_console_schema`, `ops.ops_event` 존재로 판정, 한
  transaction)가 같은 상수를 쓴다. `sql/ddl/001_schema.sql`에는 포인터만 두었다(생성 DDL을 손으로 옮기지 않는다).
- 함정: plpgsql 본문의 `RAISE ... '%'`. `exec_driver_sql`(psycopg)은 `%`를 자리표시로 해석해 `incomplete placeholder`로 깨진다.
  `op.execute`/`text()`는 SQLAlchemy가 `%%`로 바꿔 넘긴다. 문장에 `:name` bind 표식이 없다는 것을 단위 시험이 확인한다.
- geo 값: 스키마 `ops`, advisory 두 정수 키 `(0x4B4700B0, 1)` 원장·`(…, 2)` 브리지. **runtime 역할 = 소유 역할**(앱 역할
  `kor_travel_geo_app` 하나가 migration·runtime 모두) — 설계 §5.7 "원장 우회는 권한으로 막는다"는 아직 강제되지 않는다. 별도 runtime
  역할은 Manager 외부 선행(앱에 CREATEROLE 없음)이고, 생기면 `OPS_CONSOLE_RUNTIME_ROLES`와 grant migration을 더한다.
- 시험(postgis 18 + psycopg, WSL Docker): init-db → stamp head → downgrade -1 → upgrade head 통과. 통합 4건 — commit 시점 seq 부여·
  rollback 시 이벤트 없음·저장 전 가림, `dedupe_key` 재생 흡수, `ActionStore` 왕복(가림·replay·원장 `action` 이벤트·guard trigger가
  감사 열 변경 거부), `purge_ledger`가 최근 행 보존. 단위 2150 통과.
- 적대 리뷰 2인 반영: ① 0033이 현재 DDL 모듈을 import하면 생성기 출력이 바뀔 때 0033이 소급해 달라진다 →
  0033은 자기 문장을 파일 안에 얼리고(sha256 시험), `infra/ops_console_sql.py`는 fresh init용 **현재** DDL로만 둔다.
  ② 복원(`pg_restore`)은 원장 seq를 백업 시점으로 되돌리면서 `ledger_id`를 그대로 둔다(재현: 원본·복원 DB가 같은
  ledger_id 아래 seq 2를 다른 이벤트로 가짐) → 복원 직후 `reset_ops_console_after_restore`가 `ledger_id` 재발급·singleton
  재심기(partial restore)·role-neutral 복원이 버린 `REVOKE … FROM PUBLIC` 재적용. ③ `ensure_ops_console_schema` 동시 호출
  경합 → advisory xact 잠금 `(ns, 0)`. ④ 소유자=runtime이 뜻하는 감사 변조 가능성(guard 소유자 예외·TRUNCATE·DISABLE
  TRIGGER)과 "migration은 앱 역할로"를 명시. ⑤ CI가 init-db 경로 원장도 확인(emit 1건).
- 남은 것(문서화): `replace_current` 복원은 `ops_action`·로그·원장도 백업 시점으로 되돌린다(기존 `ops.audit_events`와 같은
  성질 — T-296은 복원 준비 중 쓴 행만 보존). init-db를 기존 0032 DB에 다시 돌린 뒤 upgrade하면 0033이 DuplicateTable(0031·0032와
  같은 비지원 흐름).

## 2026-12-12 — Common 핀 py 0.1.0.dev7로 재핀(H1 B)

- kor-travel-common 핀 `cda3c1a`(dev6) → `088fa9450471b5317580f0c23139633115a1728e`(py-v0.1.0.dev7, Common PR115 병합 — PR114 포함). dev7의 `heartbeat check`는 파일 BOOTTIME이 PID 1 시작보다 앞서거나(앞 컨테이너 실행 — `/tmp`가 재시작을 넘어 남고 `init: true` 아래 writer PID가 매번 같다) 지금보다 앞서면(앞 부팅) escalation하지 않는다(H1 적대 리뷰 P1 재시작 고리). policy ref는 dev7 릴리스 기록 병합 커밋.

## 2026-12-12 — Common heartbeat 고정 (H1-B, by claude)

- code-server 상태 점검을 heartbeat 파일 방식으로 옮기기 위해 kor-travel-common 고정을 Common PR py-v0.1.0.dev6 `cda3c1a`(py 0.1.0.dev6, `kortravelcommon.heartbeat`·`dagster_heartbeat` 추가)로 올렸다. #663(dev5, `8216eeb`) 머지 뒤 main 기준이며 `cda3c1a`는 `8216eeb`보다 6커밋 앞선 직계 후손이다.
- **Common #111은 아직 머지 전이다.** 머지되면 그 머지 커밋으로 다시 고정한 뒤 이 PR을 머지한다.
- code-server 실행 정의(command·healthcheck)는 이 저장소가 아니라 Manager Compose에 있다. 운영 형태는 `python -m kortravelcommon.heartbeat run --file /tmp/kt-heartbeat --grpc-port 12503 -- dagster code-server start …` + healthcheck `find /tmp/kt-heartbeat -mmin +2 -exec python -I -m kortravelcommon.heartbeat check --max-age 120 --escalate-after 600 --escalate-never-healthy-after 1800 --hold-while-run-workers --escalate-ceiling 7200 --file {} +`(파일이 낡았을 때만 check가 뜨고, 오래 낡으면 writer를 SIGKILL)이며 Manager PR이 바꾼다. 이 저장소의 entrypoint는 `exec "$@"`라 래퍼를 그대로 통과시킨다.
- 시험: 설치된 Common 커밋과 heartbeat 모듈 존재, `find -mmin +2` 판정(신선 0·3분 묵음 1·없음 1)과 `heartbeat check --max-age 120`의 일치. WSL에서 관련 시험 19개 통과.

## 2026-12-12 — 공용 운영 콘솔(common ops console) 채택 포인터·T-329 등록, 문서만 (by claude)

- kor-travel-common이 운영 콘솔 설계를 accepted로 머지했다(common PR #112 — `docs/architecture/ops-console.md`, ADR-022, ADR-023).
  `docs/architecture/architecture.md`에 geo 관점 요약 절(채택 화면, 대체될 `/v1/ops/dagster/*`·문자열 `allowed_actions`·run 단위
  `ops.run_failure_alerts` ack·실패 sensor, `{ops}` 계약, WS API origin 직결 + `Origin` 허용 목록 + 30초 1회용 ticket, 같은 transaction
  원장·commit 순서 seq·두 번 미루는 deferred trigger, Dagster 브리지 leader, Prometheus 지표(odroid → n150 질의 경로는 Manager 선행),
  공용 Telegram 운영 그룹, 가림·보존)을 더했다. 계약은 링크만.
- `T-329`(P2 — 나중, 다른 에이전트)를 `tasks.md` 대기에 열었다. Map·PinVi가 P1이다. SSE 진행 채널은 옮기지 않는다(설계 Q12).

## 2026-12-12 — T-328 db_backup 디스크 preflight 과대 추정으로 하루 63회 실패 (by claude)

- 계기: 운영 Dagster(127.0.0.1:11002) 최근 14일 `db_backup` 실패 63·성공 13.
- 사실(읽기 전용): 실패 63건은 **모두 2026-12-03 하루(run 시작 04:07~22:17 UTC)**에 몰려 있고 전부 같은 오류다 — `insufficient disk space for backup (db=48,957,126,335B x factor 1.3; free temp=56.7GB dest=56.7GB; same_fs=False)`(여유는 시점마다 52.4~62.0GB). 15분 onramp가 실패 artifact를 due-check에서 빼므로 매 회 다시 enqueue해 1건의 공백이 63건이 됐다. 22:45 시도부터 성공했고 그 뒤 매일 성공이다. 실패 run의 op 본문은 1초 이내(실행 p50 42초는 Dagster 프로세스 기동), pg_dump까지 가지 않았다. 호스트 부하·OOM·잠금·RustFS·pg_dump 버전과 무관하다.
- 원인 1(추정식): preflight가 dump·archive를 각각 `pg_database_size × 1.3` = 63.6GB로 잡았다. 실제 `serving-ready` 아카이브는 4.76GB(db 크기의 0.0973; 7~12월 40건 0.096~0.134) — 인덱스·MV 저장공간은 dump에 없고 `--format=directory`가 테이블 데이터를 gzip한다. 13배 과대 추정이라 NVMe 여유가 52~62GB이던 12-03에 정상 백업을 막았다(2026-12-12 여유 198.9GB = 185 GiB).
- 원인 2(같은 FS 판정): 코드 서버의 temp(`/tmp/kor-travel-geo-backup`, overlay 루트)와 destination(bind mount)은 같은 NVMe인데 `st_dev`가 달라 `same_fs=False`였다. 그래서 dump+archive 합산 대신 각각 비교했다(설계보다 느슨).
- 수정(적대 리뷰 2인 반영 후):
  - 예상 아카이브 = max(같은 profile·MV 선택의 최근 완료 백업 `size_bytes` × db 증가율(≥1), `db 크기 × backup_space_min_archive_ratio`(기본 0.2)). 바닥 0.2는 관측 최대 0.134의 1.5배로, 기준이 없을 때(첫 백업)와 기준이 데이터를 대표하지 못할 때(빈 bootstrap DB의 기준, bloat·VACUUM FULL 전후)를 덮는다. 리뷰 재현: 9MB DB의 60KB 기준을 48.9GB로 키우면 0.33GB(실제 4.76GB)였다.
  - 직전 정착 백업이 preflight를 지나 실패했으면(ENOSPC일 수 있음) 성공할 때까지 `pg_database_size` 전체를 예상치로 쓴다. 실패 artifact의 manifest에 `failure_stage`(`preflight`/`execution`)를 남긴다. 운영자 취소는 신호로 보지 않는다.
  - dump·archive 뒤에도 남아야 할 여유 `max(backup_space_min_free_reserve_bytes=20GiB, total × backup_space_min_free_reserve_ratio=0.02)` — 백업 디스크가 공용 PostgreSQL 데이터 디렉터리와 같다.
  - `disk_usage` total이 같고 free 차이 ≤1GiB면 `st_dev`가 달라도 같은 FS로 합산한다(같은 크기 디스크 둘도 하나로 보지만 더 엄격해질 뿐이다).
  - scheduled 재시도 backoff: 연속 실패 1·2·3회 이상 뒤 15분·1시간·4시간(`reason="backoff"`, `consecutive_failures` 노출). 12-03 같은 하루면 시도가 63회 → 7회 이하. **이전 판단 정정**: 첫 판에서는 "15분 재시도는 일시 오류 회복용이라 그대로 둔다"고 했으나, preflight를 지난 실패(ENOSPC)라면 15분마다 전체 dump를 반복하게 되므로 backoff를 넣었다.
  - 기준 조회·실패 조회 오류는 백업을 실패시키지 않는다(경고 로그 뒤 바닥 비율/“실패 없음”).
- 12-03 수치 적용: 필요 = 2 × (48.96GB × 0.2 × 1.3) ≈ 25.5GB + 남길 여유 21.5GB ≈ 47.0GB ≤ 그날 최소 여유 52.4GB → 통과. 종전 63.6GB(각각, 실제로는 합산 안 됨) 대비.
- 기준 없는 첫 백업: 종전 db × 1.3 = 63.6GB(오판으로 각각) → db × 0.2 × 1.3 × 2 + 여유 ≈ 47GB. 첫 백업이 실제로 0.2를 넘어 디스크가 차면 dump가 실패하고, 다음 시도는 db 전체 기준 + backoff로 막힌다.
- 측정(운영, 읽기 전용, 9회): 기준 조회 p50 3.6ms·p95 15ms(Seq Scan 127행), 기존 `pg_database_size` p50 9.8ms. 실패 조회·실패 횟수 조회도 같은 작은 표 1회씩. 백업/run-due 1회당 실행.
- 시험: 단위 — 12-03 실측값(옛 식 실패, 기본값 통과·최소 여유일에도 통과), 여유 부족 차단, 비율 여유, 다른 FS 각자 여유, 실패 후 db 전체, 기준 비율이 바닥보다 클 때, 증가율, 빈 기준+큰 증가, 줄었다 다시 큰 경우, 기준 없음/0, 허용오차 안 두 free 중 작은 값, FS 판정 5경우, 조회 오류 폴백, dump 압축 유지, backoff 단계·12-03 폭주 상한. 통합(postgis 18) — 기준 선택, 실패 단계 판정(creating·preflight·취소 무시, 성공이 해제), 실패 횟수 집계.
- 남은 것: 실제 디스크 부족은 여전히 실패한다 — NVMe 여유 감시는 운영 몫.
## 2026-12-12 — 상태 점검을 interpreter 대신 curl로 (H1, by claude)

- 1 MiB 상한은 curl ≥ 8.4이거나 응답에 Content-Length가 있을 때만 걸린다 — Debian bookworm curl 7.88은 chunked 본문에 --max-filesize를 적용하지 않아 그때 상한은 --max-time뿐이다(H1 리뷰).
- 계기: Docker 상태 점검이 매번 새 Python/Node interpreter를 띄운다. odroid(ARM 4코어)·n150이 바쁠 때 점검 자체가 시간 초과해 건강한 서비스를 unhealthy로 표시했다. 로컬 x86 점검 1회 CPU(30회 평균): `python -I -m kortravelcommon.http_health` 25.8 ms, `node -e` 29.5 ms, curl 5.9 ms.
- API 이미지 HEALTHCHECK를 Common `http_health`에서 curl로 바꿨다. 인자는 transport #372와 같다: 2xx만 통과, redirect는 실패(`--location --max-redirs 0` → exit 47), 응답 1 MiB 상한, 전체 4초, 프록시 환경 무시, 출력 없음. interval 30s·timeout 5s·retries 12·start-period 30s는 그대로다. API 이미지는 이미 apt로 curl을 설치하므로 크기 변화가 없다.
- 포트는 CMD와 같은 `${PORT:-12501}`을 따른다. 이 값을 펼치려고 `sh -c "exec curl …"`을 남겼다. dash는 변수만 펼친 뒤 curl로 대체되며, python:3.13 컨테이너에서 30회 평균 점검 CPU는 curl 직접 10.2 ms, `sh -c exec curl` 12.1 ms, 기존 Manager의 `python -c urllib` 90.9 ms였다. 운영 Manager는 PORT를 `KOR_TRAVEL_GEO_API_CONTAINER_PORT`로 바꿀 수 있어 고정 포트 exec는 그 설정에서 오판한다.
- UI 이미지 runtime 단계에 curl을 설치한다. Common frontend guard가 Node Dockerfile RUN에 npm·정적 script만 허용하므로 `kor-travel-geo-ui/docker/install-healthcheck-curl.sh`(`apk add --no-cache curl` + `curl --version`)를 COPY해 `sh`로 실행하고 지운다. UI 상태 점검 정본은 Manager Compose(`/login`, node 프로브)이며 Manager 쪽 전환은 별도다.
- 시험: `tests/unit/test_image_curl_healthcheck.py`가 선언된 argv를 그대로 host curl로 실행한다 — 200/204/299 → 0, 302 → 47, 503 → 22, 잘린 본문 → 18, 1 MiB 초과 → 63, 정지 서버 → 28(5초 안), 닫힌 포트 → 7, stdout·stderr 비어 있음. 두 이미지의 runtime 단계 curl 설치도 확인한다. 옛 `http_health` 계약 시험 두 개는 지웠다.
- 로컬 docker(`--network host`, `init: true`, PORT=14321): 선언된 HEALTHCHECK로 healthy, 서버 SIGSTOP → unhealthy(약 10초), SIGCONT → healthy, 서버 kill → tini와 함께 컨테이너 종료(137), `depends_on: service_healthy` 대기 동작 확인.

## 2026-12-12 — 15분 백업 예약 onramp를 in-process executor로, Common py 0.1.0.dev5

운영 Dagster(읽기 전용, 14일)에서 geo run 1,067개 중 975개가 15분 예약 onramp `scheduled_backup_run_due`(API run-due 호출 한 번)였다.
표본 82개(14일에 고르게)의 이벤트 구간 p50/p90: run 시작 → step 자식 기동 시작 0.9/2.0초, step 자식 기동 16.7/22.9초,
step 자식 기동 → step 시작(code location 재import·resource) 10.1/14.4초, op 본문 1.5/3.4초, step 성공 → run 성공 4.6/6.7초,
run 시작 → 성공 34.0/45.3초. run마다 step 자식 프로세스 하나가 code location을 다시 import하는 데 약 27초를 썼다.
이 job만 `kortravelcommon.dagster_runtime.SINGLE_PROCESS_EXECUTOR`로 돌린다(`recovery.SINGLE_PROCESS_JOBS`). RetryPolicy가 없어
재시도 대기로 종료 요청이 막히는 경우가 없다. 백업·복원·적재·MV 교체·검증·복사·janitor는 실행 시간에 비해 기동 비용이 작고
pg_dump 같은 자식 프로세스를 다루므로 기존 직렬 multiprocess를 유지한다.

나머지 공용화 항목의 판단: 앱 소스 bytecode는 이미 있다 — 이미지가 non-editable `pip install --prefix`로 설치해 pip가 site-packages의
`kortravelgeo`·`kortravelgeo_dagster`·`kortravelcommon`을 모두 컴파일했고(운영 컨테이너 .py 170·15·21개 = pyc 수, `definitions` pyc의 mtime·
크기가 소스와 같다), stdlib은 `build_bytecode --stdlib`이 준비한다. Dagster code location은 Prometheus multiprocess를 쓰지 않는다
(metrics는 API 단일 프로세스), 그래서 `prometheus_multiprocess`·`process_role`은 해당이 없다. Common 핀은 `py-v0.1.0.dev5`(#109 병합 커밋 `8216eeb`)다.

## 2026-12-04 — Geo 관리 UI Common 0.2.9 적용

관리 UI에 Common UI 0.2.9, tokens 0.1.10, toast 0.1.9 정본을 적용했다. 수집 파이프라인의 ‘오류 로그만 보기’ 버튼은 켜짐 상태를 밝은 테마와 어두운 테마 모두에서 표시한다. 자세한 출처는 [정본 산출물 채택](../kor-travel-geo-ui/vendor/COMMON-RELEASE.md)에 기록했다.

## 2026-11-28 — Dagster 실행과 서비스 제어

Geo 관리자 화면의 수집 파이프라인 메뉴와 Dagster 조작 화면을 Common UI로 구성한다. 데몬 하트비트와 단계별 오류 로그를 확인하고, 실행의 즉시 취소를 요청하거나 실패한 실행을 처음부터 재실행할 수 있다. 적재와 복원 상태를 보유한 실행의 재실행은 해당 작업 화면에서 처리한다.
서비스 상태·로그·강제 종료·재시작은 Manager 로그인 후 관리한다. Geo UI에 `KTG_DOCKER_MANAGER_UI_URL`을 지정하면 코드 서버와 공용 데몬 상세 화면을 바로 열 수 있다.

WSL ext4에서 Geo 백엔드 테스트 2,117개와 UI 테스트 304개를 통과했다. n150 Chromium에서 격리된 UI로 데몬 상태, 오류 필터, 로그 페이지 이동, 대상 확인 후 재실행 요청을 검증했다.

## 2026-11-28 — Geo 관리 UI Common 0.2.7 적용

관리 UI는 Common 카탈로그의 UI 0.2.7, tokens 0.1.8, toast 0.1.7로 갱신했다. 넓은 내용이 포함된 대화상자의 가로 넘침 수정이 포함된다. Python 패키지는 정본 0.1.0.dev2를 사용한다.

## 2026-11-24 — 백업 카탈로그와 실제 파일 정합성(janitor), 운영 백업 정지 원인 조사 (by claude)

- 계기: Map 저장소 수집 실패 감사(2026-11-23) §4 #18 — 운영 장비에서 `scheduled_backup`·`backup_restore_drill_daily`가 STOPPED이고 마지막 `db_backup` 성공이 10-29였다.
- 정지 원인(읽기 전용 확인): 코드 결함이 아니라 ADR-070 D5·소유자 §14-7의 "운영 장비에서 geo 백업·drill off" 결정이다. 코드 기본값은 `scheduled_backup` RUNNING·drill STOPPED이며, 이전 때(10-15) 만든 instigator 행이 STOPPED로 남았다. API의 `KTG_BACKUP_SCHEDULE_ENABLED`도 `false`라 schedule만 켜면 run-due가 `disabled`로 no-op이다. 10-29 백업은 적재 전 UI 수동 백업이다.
- 새로 찾은 결함 1: 10-29 백업 artifact는 `available`인데 파일이 없다. 백업 디렉터리는 비어 있고 수정 시각이 디스크 가득 사건(11-17) 직후다 — 앱 밖에서 지워졌다. 카탈로그가 실제와 어긋나면 janitor의 `keep_min`이 없는 파일을 보호해 실제 보관본이 하나 줄고, restore drill은 가장 새 `available`을 골라 실패한다.
- 새로 찾은 결함 2: 10-12 scheduled 백업 job은 reconciler가 `failed`로 수렴시켰지만 artifact는 `creating`으로 남았다(작업 자신의 실패 경로를 타지 않음). due-check는 `failed`만 제외하므로 이 좀비 행이 "마지막 scheduled 백업"으로 읽힌다.
- 수정: 매일 도는 retention janitor가 정책 적용 전에 카탈로그를 디스크와 맞춘다. (1) 허용 백업 루트 아래의 `available` local-file 백업인데 파일이 없으면 `deleted` + 감사 `db_backup.archive_missing`. 루트 디렉터리 자체가 없거나, 확인한 후보가 둘 이상인데 전부 없으면(빈 자동 생성 bind 등 마운트 이상 의심) 건드리지 않고 오류 로그만 남긴다. (2) 소유 job이 `failed`/`cancelled`인 `creating` 백업은 `failed` + 감사 `db_backup.orphan_settled`(파일은 건드리지 않음). dry run은 보고만 한다. 관리 API의 janitor 감사 이벤트에도 두 건수를 싣는다(적대 리뷰 반영). `BackupRetentionResult`에 `missing_*`·`orphaned_*`를 더했고 Dagster op 메타데이터·경고 로그에도 싣는다.
- 운영 재가동(소유자 결정, 운영 변경은 Codex 몫)은 env(`KOR_TRAVEL_GEO_BACKUP_SCHEDULE_ENABLED=true`, 보존 TTL 축소) → API·코드 서버 재생성 → schedule 시작 순서다. 현재 TTL 30일·24시간 주기면 보관본 약 30개(약 135 GB)가 PG와 같은 디스크에 쌓이므로 TTL을 먼저 줄여야 한다.

## 2026-11-23 — 관리 UI Common 0.2.5 정본 적용

- Common main 빌드의 UI 0.2.5·tokens 0.1.6·toast 0.1.5 팩을 가져오고 패키지 잠금과 CI 정책을 해당 카탈로그에 맞췄다. 공용 입력과 선택 컨트롤에 적용되던 Geo의 포커스 재정의를 걷었다.

## 2026-11-21 — 관리 UI 실행 이미지의 의존성 레이어 재사용

- 잠금 파일과 vendor 산출물로 설치한 런타임 의존성을 Dockerfile의 deps 단계에서 복사하고, 바뀌는 Next.js 산출물보다 앞에 둔다.
- 실제 관리 UI를 native amd64에서 두 번 빌드했다. 두 번째 빌드에서 CSS만 바꾸자 런타임 의존성 복사가 `CACHED`였고 BuildKit의 레이어 내보내기는 23.1초에서 1.2초로 줄었다. 두 이미지에서 Node 26.13.1·Next 16.4.6, SWC·Tailwind oxide·sharp와 로그인 HTTP 200을 검사했다. CSS 변경도 새 산출물에 들어갔다.
- 이 비교는 로컬 amd64 빌드다. Odroid ARM의 첫 신규 레이어 빌드 시간과 다음 빌드의 캐시 재사용은 모두 별도로 기록한다.

## 2026-11-20 — 관리 UI "지오 - 페이지" 제목과 버튼 테두리(FS-7.8) 정리 (#645 잔여분)

- #645(Codex)가 AdminShell·drawer·0.2.3 vendor를 채택한 위에 남은 소유자 요구만 반영했다. 상단 바 h1은
  모든 화면에서 `area="지오"`로 "지오 - 페이지" 한 줄이고 탭 제목도 `지오 - %s`다. 제목·설명 정본은
  `lib/admin-pages.ts`(조회·진단 `DEBUG_PAGES` 추가, `/admin/load`처럼 메뉴 밖 경로도 서버 첫 렌더 제목을 갖는다).
  셸 브랜드의 앱 설명("Geocoder Admin UI"/"GA")은 영역 이름 "지오"로 바꿨다.
- FS-7.8: `globals.css`의 unlayered `[data-slot="button"]`·`.button`·`.icon-button` 상태 규칙(hover translateY(-1px)·
  active translateY(1px)·focus glow·font-weight 720)을 지웠다. 전역 focus outline은 `@layer base`의
  `:where(a, button, [role=button])`로 옮기고, 입력·탭·체크박스 계열의 기존 focus 규칙은 유지했다(FS-7.8 #6).
  조회 화면 제출 버튼 `.button`은 공통 `Button size="lg"`(36px)로 바꿨다. 공통 Button 반경은 이제 8px(rounded-lg)다.
- 검증(n150 gate-slot, node 26.13.1/npm 12.0.1 컨테이너): lint·react-doctor·type-check·unit 304·build·
  check:dependencies 통과. Playwright chromium mock: 새 `admin-shell.spec`(전 페이지 제목 PC1280·모바일390,
  버튼 7변형 rest/hover/focus/active, 셸 조작 요소 focus) 통과, 상태별 스크린샷 확인. `settings-vworld` 2건과
  `vworld-map` 1건은 실패 — 결과는 아래 기준선 비교로 판정한다.
- 적대 리뷰 1회: drawer 애니메이션 중 측정, `overflow-x: clip` 때문에 항상 통과하던 넘침 검사, 셸 안 오류 패널
  h1 중복, 브랜드 aria-current 중복을 고쳤다.
- 배포 없음(geo UI 배포는 Codex, odroid).

## 2026-11-20 — 실제 사용 앱 백엔드 선택 버전 정렬 후보

## 2026-11-20 앱 의존성 wheel cache를 API·CS 정규 빌드에 연결

GDAL 전용 RUN 뒤의 앱 설치는 PIP_NO_CACHE_DIR=1을 그대로 상속해 Fiona 등 native wheel을 소스 변경마다 다시 컴파일했다. API의 editable 앱 설치와 CS의 constraints/prefix 설치에도 기존 geo-gdal-py312 locked mount를 연결하고, 해당 pip 명령에서만 NO_CACHE를 제거한다. 앱 cache 하위 경로는 실제 container Python SOABI·libc 이름/버전·libgdal 버전으로 나눠 같은 조합의 API·CS만 공유한다. source revision을 cache key로 쓰지 않으므로 앱 소스 변경 뒤에도 재사용할 수 있다.

기존 GDAL 직렬 컴파일 RUN·정확한 시스템 libgdal pin·CS local GDAL wheel/constraints·최종 binding 검증·stdlib 준비·health/CMD는 유지한다. 의존성 선언/버전·앱 Python·UI·공용 daemon은 변경하지 않는다. cache mount는 최종 이미지 payload에 복사하지 않으며 cache 정리나 native 바이너리 재포장도 하지 않는다.

원본31ad4 Dockerfile에 새 회귀를 적용하면9개 시험의 관련 단언7건이 실패했고, 수정 뒤 image/cache/constraints 계약46건·subtest8건 PASS, Ruff PASS. mount 누락/잘못된 공유ID/lock 누락/NO_CACHE 상속/명시적 no-cache 옵션/native context 누락/libgdal 누락의 API·CS14개 변형을 실제 shell 환경 또는 mount 단언에서 모두 거부했다. 이전 음성 시험 실행기의 regex 오류와 pytest plugin 설정 경고는 원본 증거에 보존했다. 별도로 진행 중인31ad4 정규 빌드·운영 컨트롤러·동결 입력은 바꾸지 않았다.

새 앱 cache의 최초 정상 빌드는 여전히 한 번의 wheel 생성이 필요할 수 있다. 이전31ad4의 GDAL 최초 wheel 생성은 확인됐지만 Fiona의 지속 cache 적중은 확인되지 않았다. 이 소스 변경의 실제 cache hit·성능·새 이미지 수용은 병합 뒤 정규 빌드에서 별도로 확인한다. CI 순서 점검은 시작하지 않았다.


root/API·CS의 SQLAlchemy2.1.9·Pydantic2.14.4/core2.50.5/settings2.16.3·FastAPI0.165.0(API만)·Alembic1.20.1·httpx0.28.1·uvicorn0.54.0을 맞춘다. psycopg339·Dagster/psycopg2와 외부 daemon pool은 유지하고 Common Python은 실제 병합67efe의 같은 package tree를 사용한다. 앱/쿼리/DTO/migration/GDAL/UI 입력은 동일하다. [범위·검증·한계](shared-backend-application-alignment.md)에 source와 실제 설치/운영 증거를 구분했다. 최종 Common profile guard의 실제 병합 SHA·정확 CI·ARM/native/운영 수용은 후속이며 보고서644와 활성 배포 source를 편집하지 않았다.

## 2026-11-20 — GDAL 컴파일 캐시 경계 분리

- 후속으로 두 GDAL RUN에 동일한 BuildKit cache mount `geo-gdal-py312`(`/root/.cache/pip`, `sharing=locked`)를 연결했다. 같은 builder 안에서 pip의 버전·Python ABI·플랫폼 tag가 맞는 wheel을 역할 간 재사용할 수 있다. GDAL 명령에만 `env -u PIP_NO_CACHE_DIR`와 명시 `PIP_CACHE_DIR`를 적용하고 직렬 컴파일용 HOME을 유지한다. pip 자체 갱신·앱 의존성 설치는 기존 cache 비활성 상태다. pip는 `PIP_NO_CACHE_DIR=off`도 cache를 끄므로 사용하지 않았다(공식 pip 구현과 로컬 bundled pip26.1.2의 무설치·무네트워크 설정 검사로 확인).
- 후속 집중16건·6subtest/Ruff가 통과했고 cache mount만 추가/false 값 사용/명시 cache 경로 누락/lock 누락/ID 불일치 변이5건을 거부했다. 서로 다른 builder의 cache 공유나 첫 컴파일 횟수는 보장하지 않는다. 실제 정상 빌드의 `CACHED` 또는 `Using cached`와 ARM native 버전 검증 전에는 재사용을 수용하지 않는다.
- root pyproject나 앱 소스 변경이 GDAL 재컴파일까지 무효화하던 두 정상 Dockerfile을 분리했다. API는 기존 GDAL 설치를 모든 프로젝트 COPY 앞으로 옮겼다. CS는 같은 Python·libgdal에서 정확한 GDAL wheel 하나를 먼저 만들고, 프로젝트 COPY 뒤 기존 constraints·prefix 설치에 그 로컬 wheel과 정확한 libgdal pin을 함께 전달한다. `--only-binary=gdal`로 이 앱 설치 단계의 sdist 재컴파일을 막는다.
- 기존 직렬 컴파일 설정·임시 설정 제거·GDAL 버전 일치 검사·base·런타임 명령은 유지했다. 다른 앱의 uv cache나 기존 이미지의 설치 파일을 새 이미지에 덧씌우지 않는다.
- 기존 Geo API의 한 번뿐인 읽기 전용 메타데이터 확인에서 Python3.12.16/aarch64·GDAL/libgdal3.10.3이 일치했지만 pip cache 경로와 재사용 wheel은 없었다. CS builder 전체 cache는 조사하지 않았으므로 부재를 단정하지 않는다. 이 변경 후 첫 정상 빌드가 새 GDAL 레이어를 컴파일할 수 있으며, 기존 컴파일 산출물 재사용이나 빌드 시간 개선은 아직 증명하지 않았다.
- 새 집중 시험5건은 기존 Dockerfile에서 실패하고 수정 후 통과했다. 실제 shell 명령을 대역 pip로 실행해 직렬 설정·wheel 전달·정리·실패 전파를 확인했다. 기존 이미지 계약을 포함한14건·2subtest, wheel 누락/병렬 설정 변경/COPY 선행 변이3건의 거부, Ruff·diff 검사가 통과했다. 실제 Docker build·GDAL 컴파일·운영 변경은 실행하지 않았다.

## 2026-11-20 — psycopg core·binary 3.3.9 정렬

- root의 `psycopg[binary,pool]`을3.3.9로 정확 고정하고 Dagster image constraints의 core·binary도3.3.9로 맞췄다. pool3.3.3·다른 패키지·Dockerfile·UI 입력은 바꾸지 않았다.
- 공식 PyPI 최신3.3.9·11/12 배포·비철회와 테스트용 wheel SHA256을 확인했다. 공유 venv를 수정하지 않는 Linux x86_64/Python3.13 overlay에서 core/binary3.3.9·pool3.3.3·pq 구현 binary를 확인했다.
- 기존 이미지 제약5건·선택 driver 설치 버전3건·DB 단위98건이 통과했다. 실제 DB 접속·ARM 정상/native 이미지·SDK 적용·운영 성능 검증은 하지 않았고 CI/배포는 후속이다. 기존 Geo644 단일 보고서의 미커밋 HOLD와 CI-LAST 미시작은 유지한다.

Common73의 고정 후보 e2899128f78c9622ec3ef79674cff8d1c3aec6f9를 별도 필수 psycopg-policy job에 연결한다. consumer/Common을 형제 checkout으로 분리하고 root discovery·명시 Dagster constraints로 정확 선언을 검사한다. frontend guard/catalogd644·producer0e2·정본 UI pack은 유지한다. Common73 실제 병합·후보의 main ancestor 확인 전에는 이 소비자를 병합하지 않는다.

## 2026-11-19 — Common AdminShell과 정본 세 패키지 채택

- Common main producer `0e2a3f5aa16323df0d009360802661c9bc496dc6`의 실제 artifact14500111373을 사용해 UI0.2.3·tokens0.1.4·실제 소비 toast0.1.3을 함께 갱신했다. catalog/policy와 모든 frontend guard 호출·입력은 `d644632ea9eaf2f6b6baa49305d65fae5bbc0bd4`다. ZIP·SOURCE_SHA·SRI·내장 정책과 fresh npm ci 설치 파일129개(UI96/tokens25/toast8)의 실제 바이트를 대조했다.
- 자체 rail·모바일 가로 메뉴를 Common AdminShell의 데스크톱 세로 rail·모바일 drawer로 교체했다. 기존 경로·전체 문서 이동·로그인 제외·로그아웃 처리·접힘 저장 키를 유지한다. PageHeader의 제목·설명·동작은 Common AdminPageTitle에 연결하고 본문 메타는 유지한다.
- 같은 새 회귀는 이전 Geo 셸에서3 FAIL/6 PASS, 새 연결에서9 PASS였다. 전체 unit298 PASS, lint·type-check PASS, React Doctor272파일0진단과 bundled/canonical guard를 확인했다. lock 변경은 세 Common 패키지와 루트 선언뿐이다.
- 브라우저 회귀는 공통 단일 상단 바·모바일 drawer·문서 이동·Escape/포커스·1024px 포함 너비를 검사하도록 갱신했다. 실제 브라우저·정확 CI·새 native 이미지/운영 수용은 아직 후속이며 이전 UI 수용을 재사용하지 않는다. 다른 앱의 SDK/성능 작업과 운영 버전은 바꾸지 않았다.
- 최종 통합 보고서는 기존 [단일 보고서](kor-travel-common-library-review.md)를 유지한다. 그 보고서 PR644와 CI 순서 감사는 아직 최종 대기다.

## 2026-11-19 — 호환 전이 의존성 정렬

- PostCSS override를 8.5.32로 고정해 Next 중첩 8.5.23을 제거했다; MapLibre GL6.17의 geojson-vt를 호환 범위 안의 6.3.1로 고정하고 기존 Concierge와 registry SRI를 맞췄다. 직접 라이브러리 버전·Common 산출물·RN exact style-spec은 유지한다.
- Node26.13.1/npm12.0.1 lock-only와 고정 Common canonical/toolchain guard를 확인했다. 전체 설치·빌드·운영 적용은 하지 않았고 정확 PR CI는 별도다.

## 2026-11-18 — Common 표 너비 수정 정본 채택과 빌드 캐시 후속

- [Common PR68](https://github.com/digitie/kor-travel-common/pull/68)의 모바일 표 min-width 수정이 포함된 UI0.2.2·tokens0.1.3을 채택한다. Geo는 toast0.1.2도 같은 producer 산출물로 맞춘다. 각 앱이 기존에 쓰던 Common 패키지를 갱신했다.
- 실제 main-push producer `706aaa7821588dfca72f660c9161f56be2d0445f` / [CI44313659808](https://github.com/digitie/kor-travel-common/actions/runs/44313659808)의 artifact14430019630 원본을 사용했다. ZIP SHA256 `f6f8d7832426a6b5a76c6a300583550fe56fb6be7d8d6738397c4fbf29322700`, SOURCE_SHA·각 pack SHA256/SRI·내장 policy를 대조했다. vendor 출처는 각 `vendor/COMMON-RELEASE.md`와 `common-artifacts.json`에 연결한다.
- guard/catalog는 불변 candidate `5c1b3857e9af060d30ec776157760fb9e9c13ded`로 맞췄다. 이 catalog의 main 편입 확인 전에는 소비자 merge·배포를 진행하지 않는다. package/lock은 Node26.13.1/npm12.0.1로 갱신했고 실제 canonical dependency guard가 통과했다. lock-only 작업의 ignore-scripts는 설치·실행 검증을 대신하지 않는다.
- Geo는 실제 eebafbe9 UI 이미지에서 Node 26.13.1·지도 타일 디코드·로그아웃 후 보호 API 401 검증을 완료했다. 모바일 표 너비 수용은 새 Common 이미지 배포 뒤 다시 검증한다.
- npm 다운로드 캐시 `kor-travel-web-npm-v2`와 앱별 Next 캐시 mount를 정상 Dockerfile build RUN에 추가했다. `--prefer-offline`·engine-strict를 사용하고 설치 lifecycle을 실행한다. Geo의 실제 ARM 무네트워크509개 설치·495개 해시·전용 Next24개 검증은 완료됐고, 이 소비자 커밋의 실제 이미지/native 검증은 다음 단계다. 다른 앱의 빈 Next 캐시는 첫 빌드부터 자체 결과를 축적한다.
- 다음 검증: 정확한 PR CI, 정상 캐시 이미지 빌드·native 검사, SDK 배포, 실제 모바일/PC 표 너비·수평 스크롤·지도·인증 수용. 이번 소스 채택만으로 새 이미지 적용 완료를 표시하지 않는다.

## 2026-11-18 — Node 26.13.1 전환(common T-029)

- 소유자 결정(2026-11-17)에 따라 프론트 toolchain을 Node 26.13.1(최신 LTS)/npm 12.0.1로 올렸다. common T-029 채택 커밋
  `0dec9543`(kor-travel-common #65)을 따른다.
- `.nvmrc`, `kor-travel-geo-ui/package.json` `engines.node`, CI `setup-node`를 26.13.1로, lock은 npm 12.0.1/Node 26.13.1로
  `--package-lock-only` 재생성(root engines 한 줄만 변경). CI guard `uses`/`common-ref` → `0dec9543`.
- UI Dockerfile 3개 stage는 기존 Alpine 변형을 유지해 `node:26.13.1-alpine@sha256:6bd9ab43…`(공식 multi-arch index,
  amd64·arm64)로 바꾸고 stage마다 npm 12.0.1 설치를 그대로 둔다(Node 26 번들 npm은 11.20.0).
- 과거 기록(journal·보고서·리뷰 원문)의 Node 22 표기는 역사로 남긴다. 배포 없음 — 운영 UI 이미지(odroid)는 다음 정규
  배포 때 새 base로 빌드된다.

## 2026-11-17 — 공통 후보12 재vendor(ui 0.2.1·tokens 0.1.2·toast 0.1.1·vworld-map-web 1.0.4)

- common main(#57 `938d1db`, #58 `97f8ed98`)이 정본을 올려, common main의 `versions.json`·`frontend-dependencies.json`·
  `frontend-artifacts.json`을 읽는 소비자 guard가 "산출물 원장 버전 불일치"로 실패하던 상태를 푼다. 배포물 영향 없음.
- vendor tgz 4개 교체(sha512를 common `frontend-artifacts.json`과 대조), `common-artifacts.json`은 common 97f8ed9 정본
  사본, `package.json` file spec, lock은 npm 12.0.1 `--package-lock-only`로 재생성(네 패키지 항목만 변경),
  CI guard `uses`/`common-ref` → `97f8ed98`. `vendor/PROVENANCE.md`에 현재 정본 표를 더했다.
- 로컬에서 중앙 checker(`--policy`/`--canonical` = common main)와 toolchain 검사 PASS. 앱 소스 변경 0 — geo UI는
  `fitBounds` padding·`VWorldMapHandle`을 쓰지 않는다. n150 작업·배포 없음.

## 2026-11-13 — B-GEOBUILD-P2-01의 lint warning0 연결

- 실제 lint에 --max-warnings 0만 추가했다. 기존 설정 진단7개와 rules/severity/ignore는 그대로다.
- 동일 warning-only TSX는 실제 ESLint10.14.0에서 errors0/warnings1이며 기존 CLI exit0·새 인자 exit1이다. 현재 전체 앱 npm run lint도 exit0이다.
- 로컬 기존 읽기 전용 모듈·Node22.22.2/npm11.19.1로 실행한 source lint이며 선택된 Node22.23.1/npm12의 최종 cloud CI를 대체하지 않는다. 설치·새 이미지·UI 수정0이다.
- 원55c와 B 조건부 원문은 보존한다. 원 두 리뷰의 source2 재확인·최종 exact CI·새 non-root 이미지 수용은 아직 미완이다.

## 2026-11-13 — 실제 병합된 Common toolchain guard 연결

- reusable uses/common-ref를 실제 merge36e4d285ea926b9d8c20da4221ade86ebf74c04d로 고정했다. 기존 frontend matrix의 private anchor와 생산 Node Dockerfile 경로를 JSON으로 연결하며 추가 설치 anchor는 없다.
- 기능 CI의 pull_request는 경로 필터가 없어 공통 guard 파일 변경도 기존 app CI를 실행한다. trigger/step 상대 순서·needs·fail-fast는 변경하지 않았다.
- 앞선 후보·old r1 앱 소스 QA는 보존한다. 이 ref 연결은 새 USER node 이미지의 런타임 수용이나 최종 exact CI 성공을 뜻하지 않는다. 원2 재검토·새 이미지·merged source 수용/배포는 아직 미완이며 설치·빌드·운영 변경0이다.

## 2026-11-13 — CI-33의 웹 runner non-root 소스 후보

최종 runner를 USER node로 고정하고 .next와 이미지 내부 cache의 소유권만 조정했다.
전체 node_modules와 기존 npm start/Compose 명령을 유지하며 next.config.mjs를 명시 복사한다.
public 자산/worker는 기존 빌드 산출물을 그대로 보존한다. host chmod·root ENV·backend UID·UI/라이브러리 변경0이다.
이는 소스 후보이며 실제 새 이미지의 uid/config/cache/worker/start·로그인fixture·SSR/health QA는 미실행이다.
기존 native QA를 새 image profile 수용으로 소급하지 않는다. 실제 Common guard ref/새 이미지 QA/원2리뷰 뒤 최종 merged source에서 한 번 배포한다.
## 2026-11-13 — Node/npm 도구 선택과 검증 진입점 정렬 후보

- 실제 main 8ddfea6d에서 별도 branch agent/build-rules-geo-20261113을 만들었다. 앞선 e63 branch와 C11 산출물·공통 라이브러리 종합 보고서는 보존한다.
- private UI anchor에 Node22.23.1/npm12.0.1과 packageManager를 선언하고 .nvmrc·engine-strict 설정을 추가했다. lock은 root engines metadata만 갱신하며 의존성 그래프·버전·SRI는 변경하지 않는다.
- 기존 CI step 상대 순서를 유지한 채 설치 step에서 npm12를 전역 선택하고 strict ci를 사용한다. Alpine UI Docker 3개 stage는 공식 registry에서 검산한 같은 Node22.23.1 multi-arch digest와 npm12를 사용한다. 새 base ARG·label·운영 입력은 추가하지 않는다.
- 로컬 frontend helper에 같은 도구 버전 확인·의존성 guard·Doctor를 추가하고 문서의 unbounded latest 명령을 잠긴 npm run doctor로 맞춘다. 기존 full/blocking warning 기준을 유지한다.
- Python T-440의 lock·pre-commit·GDAL ABI·Dagster constraints는 별도 읽기 전용 검토로 남기며 이 후보에서 Python/DB/runtime을 바꾸지 않는다.
- 로컬 설치·full build·원격 heavy 검증은 실행하지 않았다. 공통 새 checker/reusable guard의 실제 code ref와 지원 input이 아직 미제공이므로 현재55 ref를 임의 교체하거나 push하지 않는다. 정적 diff·구문/metadata 확인과 영향별 후속 검증 계획만 먼저 준비한다.

## 2026-11-12 — C11 정본 채택·공통 머지와 최종 UI 검증

공통 PR49는 원 A/B COMMON7 PASS·정확 CI 성공 후 e8ed3ae로 머지했다. Geo는 단일 C11 UI/tokens 및 원본에서 수정·머지한 FocusScope fix.2를 채택했다. actual263파일·설치/외부 정본 guard·단위294·type/lint·Doctor273파일0진단을 확인했다. 공통 Button source43c4a7f의 기존 회귀5개도 통과한다. 단일 통합 보고서에 모든10개 표면의 실행/개발/peer/선택 의존성 비교를 갱신했다. 다음은 C11 production build·Chromium27/Firefox27, 정확 PR631 CI·최종 두 독립 리뷰·merged SHA 새 UI 이미지와 실제 화면 수용이다. 현재 운영 신규 배포는 없다.

## 2026-11-12 — 독립 리뷰의 Button 공통 위임 누락 수정

- A-CONS-P2-03의 지역 Button/전체 CVA 소유를 제거하고 공통 Button·서버 호출 가능한 순수 button-variants를 직접 소비한다. CodeGraph MCP 미노출로 Linux CLI sync→status→impact를 실행했고, graph가 두 자기 노드만 반환하여23개 import 경로와7개 명시적 submit 호출을 검색으로 추가 확인했다.
- 같은 회귀5개에서 수정 전3 FAIL/2 PASS, 수정 후5 PASS를 확인했다. 진행 중 활성화 차단·비활성화 이유·기본 폼 동작·asChild 링크·React19 ref와 Radix trigger의 Escape/포커스 복귀를 검사했다. 전체294·타입·lint·Doctor0을 통과했다.
- 작업 트리의 후보10 설치 bytes/guard와 source 수정 검증을 구분한다. Scope의 후속 disabled-fieldset 원본 수정2차와 최종 공통 후보·두 리뷰·새 브라우저/CI/merge/deploy는 후속이다. 원 리뷰어 재확인 전 finding을 임의 닫지 않는다.

## 2026-11-11 — 공통 UI 소비와 Geo 호환 계약 검증

- 공통 부품은 재export, 표는 공통 VirtualTable의 도메인 열 변환으로 연결했다. 세부 범위와 전체 라이브러리 비교는 [통합 보고서](kor-travel-common-library-review.md)를 따른다.
- CodeGraph MCP가 노출되지 않아 Linux CLI sync/status/impact를 사용했다. VirtualTable 영향 그래프가 자기 심벌/파일만 반환해 호출자 검색으로 BackupsPanel·ConsistencyPanel·ReconcileTab을 추가 확인했다.
- 기존 fr 열 너비 무시와 헤더 입력 remount/포커스 손실을 실제 회귀2개로 먼저 실패시켰다. 열 비율을 공통 크기 모델에 연결하고 고정 헤더 컴포넌트가 현재 meta를 읽게 변경한 뒤 해당13개·전체289개가 통과했다. lint·타입·Doctor 전체 진단0도 확인했다.
- 옛 private root-source alias에서 webpack 빌드가 실제 모듈 해석 오류로 실패했다. 공개 core/web 배포물 진입점으로 정리한 뒤 webpack·Turbopack 빌드가 모두 통과했다. 사용하지 않는 설치 후 source 변경 스크립트와 이전 vendor 파일을 제거했다.
- 최종 소비는 단일 후보9 UI0.2.0/tokens0.1.1·VWorld core1.0.1/web1.0.3·Lightning CSS fix.4다. 실제 vendor/설치/lock/원장/SRI와 외부 정본 guard가 일치한다. 후보8→9는 checker 두 파일만 달라 runtime117파일의 실제 byte 동등성을 확인했다.
- n150 clean npm ci/peer tree와 두 production builder, Chromium27·Firefox27을 통과했다. 병렬 Firefox 최초 지도 준비 시간 초과는 보존하고 동일 assertion 순차 전체27 PASS와 구분한다. 최종 검증 source는 eee413d이며 이후 통합 보고서·중앙 CI pin·진척 문서만 갱신한다. 독립2리뷰·정확 CI·PR·운영 배포는 후속 gate다.

## 2026-11-10 — geocode 504: 행정구역 후보 SQL 비용 제거(#629)

- Map MOIS 숙박 적재 run 1ce7feec·33d88d25가 geo `/v2/geocode` 504로 끝났다. 원인은 도로·지번 미발견 → 행정구역 후보 SQL이 시도~리 약 2만 행마다 대표점·공백 제거(regexp 최대 4회)를 계산해 성공 시에도 2.3~4.9초였고, odroid CPU 포화(load 11~21, 온도 정상) 때 statement_timeout 5초를 넘긴 것이다. 같은 주소는 재시도해도 같은 504였다(PG 취소 시각 = 504 시각).
- 대표점은 LIMIT 뒤 LATERAL, title 공백 제거는 행마다 1회, regexp 전 길이 하한으로 바꿨다. 운영 DB에서 18개 입력×2페이지 결과가 행·순서·좌표·total까지 같았고 전체 주소 입력은 1.1~3.8초 → 0.4~1.2초다. 새 통합 suite `test_district_search_sql.py`를 CI 목록에 넣었다.
- odroid 배포 완료(2026-11-10 08:23Z): e0a18fd 기반 API 단독 thin 이미지(`rel-e0a18fd72a14`, rel-5c4f84247056 + search_repo.py 한 파일)를 Manager 잠금 안에서 `up --no-deps kor-travel-geo-api` → adopt/verify healthy. 코드 서버·UI·공용 서비스 무변경, 롤백 태그 `kor-travel-geo-api:rollback-before-district-e0a18fd`. 배포 뒤 Map 컨테이너 실측: 미발견 주소 단건 p50 2.76 s/p95 4.59 s, 동시 4 p50 3.25 s/p95 4.28 s, 504 0건(배포 전 단건 40%·동시 4 80% 504).

## 2026-11-07 — 성능 개선 운영 배포·실제 UI·Wiki 완료

- #626·#628을 포함한 5c4f842가 공식 Manager 잠금 해제 뒤 20:50:03 KST에 마이그레이션→코드 서버→API 순서로 반영됐다. 공식 상태는 healthy이며 UI·PostgreSQL·RustFS·공용 Dagster는 보존했다.
- 실행 중 API 171개·코드 서버 187개 소스가 일치했다. 스키마 0032·유효 인덱스·정상 서빙 릴리스와 원천 건수 기록, 주소 MV 6,424,765건을 재확인했다. 실제 요청 3개 로그 마스킹·기존 VWorld 키도 보존했다. 원천 재적재·MV 재생성은 없다.
- Chromium→Firefox 순서로 주소 14개·인증 2개 흐름, 반복 조회 내용 동일·새 query_id, 실제 지도 타일·worker·좌표 없는 주소의 이전 마커 제거를 통과했다. 실제 API의 메모리 적중은 20회 늘었고 확인 시 컨테이너 사용량은 127.3MiB/1.5GiB였다. 최고 부하의 RSS로 해석하지 않는다.
- UI 프록시 HTTP 4종·각 20개 표본의 전체 응답은 query_id를 제외하고 같았으며 오류 0이다. p50은 도형 geocode 207.263→141.756ms, 일반 reverse 132.488→151.733ms, 도형 reverse 304.415→142.543ms, search 410.760→160.332ms다. 일반 reverse의 악화도 보존하며 공유 장비의 시간차 비교 한계를 기록한다.
- 검증기가 주소 없는 SPPN 보조 후보까지 법정동 코드로 검사한 문제와 Firefox 세션을 Chromium에서 재사용한 401을 각 단계에서 수정했다. 주소 10개·SPPN 1개를 구분해 두 브라우저를 재검증했고, 브라우저 식별 보호를 유지한 새 로그인으로 HTTP 측정만 재개했다. 운영 이미지를 다시 만들지 않았다.
- 수정하지 않은 원본 32개를 모두 확인하고 기존 본문·원본 138개·DB 전체 로드 85시간 11분 29초를 보존해 Wiki 끝의 9절에 게시했다. Wiki a777ff7의 실제 페이지·원문·이미지 32개 해시가 일치했다. 개인 세션 파일 2개도 소유 시각을 확인해 정리했다. 정본은 docs/reviews/current-hardware-performance-three-cycles.json이다.

## 2026-11-07 — bbox 보완 병합·새 성능 이미지 준비

- #628의 최종 a1bc731에서 CI 5개·10분 리뷰 창·대화/리뷰/인라인 3면을 재확인하고 5c4f842로 병합했다. 두 트리는 같으며 세 회차 성능 개선과 bbox 매핑·비유한 값 호환성을 포함한다.
- 새 ARM 이미지의 본체 171개·코드 서버 합계 187개 파일, 의존성 보존·요청 공유·응답 격리·bbox·실제 시작 명령·가짜 키 401·마스킹이 통과했다. 이미지별 생성·검증은 52.289초·50.063초다. 이전 3e3 이미지는 배포하지 않았다.
- 정상 데이터셋·유효 인덱스·유휴 상태를 재확인하고 공식 Manager 잠금 대기를 재개했다. 운영 마이그레이션·이미지 교체와 새 브라우저 화면·Wiki는 아직 완료하지 않았다. 다른 작업의 잠금은 변경하지 않는다.

## 2026-11-07 — 배포 전 bbox 캐시 호환성 회귀 수정

- 공용 잠금 대기 중 추가 검사에서 기존 SDK가 허용하는 NaN·무한값 bbox가 새 결과 캐시의 JSON 왕복에서 null로 바뀌어 ValidationError가 발생하는 회귀를 재현했다. 캐시를 끈 경로는 기존 응답을 반환했다.
- 소유 PID·명령·기존 컨테이너 ID와 배포 미시작을 확인한 뒤 내 대기 프로세스만 취소했다. 다른 작업의 잠금·프로세스는 건드리지 않았으며 운영 이미지는 바뀌지 않았다.
- geocode·search의 비유한 bbox만 최종 응답 메모리 캐시를 우회한다. 입력 DTO·기존 응답과 하위 v1 캐시, 유한 bbox의 성능 경로는 유지한다. 기존 병합 소스에서 회귀 4개 실패·수정 후 집중 26개 통과를 확인했다.
- WSL 전체 pytest 2,076개·Ruff·엄격 mypy 171개·의존 방향·OpenAPI 검사가 통과했다. DTO·OpenAPI와 DB 스키마는 바뀌지 않는다.
- 딕셔너리 bbox와 조회 중 입력 변경도 확인했다. 입력 모델이 정규화한 bbox를 키·판정·실제 조회에 공유해 기존 딕셔너리 입력과 응답 echo를 보존했다. 앞선 수정에서 매핑·스냅샷 6개가 실패했고 보완 뒤 집중 32개가 통과했다.
- 보완 후 전체 pytest 2,082개·Ruff·엄격 mypy·의존 방향·OpenAPI 검사를 다시 통과했다.

## 2026-11-07 — 성능 개선 병합·ARM 이미지 준비·공용 잠금 대기

- #626의 정확 HEAD a204ccc에서 CI 5개·10분 리뷰 창·의견 3면을 확인하고 3e3da65로 병합했다. 병합 전후 소스 트리는 같았다.
- API 171개·코드 서버 187개 소스가 검증된 새 ARM 이미지를 만들었다. 의존성·게시 계약·캐시 요청 공유·응답 격리·실제 API 시작 명령과 가짜 키 401·마스킹 검사가 통과했다. 현재는 다른 작업의 공식 Manager 공용 잠금을 기다리며 운영 교체·배포 뒤 실제 UI·Wiki는 완료하지 않았다.
- 기다리는 동안 기존 운영 API의 UI 프록시 HTTP 기준값 4종·각 20개 표본을 확보했다. 오류 0이며 도형 포함 geocode p50 207.263ms, 일반 reverse 132.488ms, geometry reverse 304.415ms, search 410.760ms다. 신규 인덱스는 이미 존재하며 브라우저 렌더링을 제외한 값이다.
- 소유 표식·연결 부재를 확인한 독립 테스트 DB를 정리하고 전용 SSH 터널·DSN 파일과 임시 검증 코드 3개도 정리했다. DB 삭제 확인의 첫 20초 접속 대기는 실제 삭제 뒤 시간 초과였으며 존재 여부 재확인부터 이어갔다. 운영 DB·PostgreSQL/RustFS 서비스는 재시작하지 않았다.
- 기존 전체 DB 로드 시간은 85시간 11분 29초로 유지한다. 인덱스의 최종 성공 생성 187.296초는 실패·원인 분석·대기와 구분한다.

## 2026-11-07 — 현재 장비 조회 성능 3회 반복 개선

- 사용자 요청에 따라 검토 뒤 원인 발굴·개선·검증을 세 차례 반복한다. 현재 ARM 4코어·약 7.5GiB RAM, API 1.5GiB·공용 PostgreSQL 3GiB 한도에서 비교한다. 계획은 docs/execplan/geo-readonly-performance-three-cycles.md다.
- 1회차는 지역 조건 reverse의 후보 반경을 조기에 적용했다. 조건 없는 조회는 기존 SQL을 보존했다. 같은 장비의 8사례·각 변형 16개 표본에서 결과 불일치·오류 0이며 실제 PostGIS 경계·지역·동률 검사 4개와 단위 7개를 통과했다.
- 대표 custom plan의 서버 실행은 424.002→11.923ms, buffer hit는 665→120이다. 소표본·공용 장비의 이상치와 강제 generic plan의 기존 경로 timeout도 기록했다. source와 schema를 다시 적재하지 않았다. 세 회차의 정본 기록은 docs/reviews/current-hardware-performance-three-cycles.json이다.
- 후보 검증의 20초 상한에 Python 모델 초기화·접속이 포함된 문제를 진단했다. 검증 구간을 분리했고 잔여 probe는 없었다. 실제 PostGIS 검사용 독립 DB와 소유 확인 가능한 SSH 연결을 사용하며 운영 원천을 테스트 fixture로 덮어쓰지 않는다.
- 2회차는 64MiB 메모리 결과 캐시·동일 키 요청 공유를 적용했다. ARM의 8종·변형별 24개 표본에서 내용 불일치·오류 0이며, 반복 v2 geocode p50은 53.808→1.656ms, geometry reverse는 282.536→2.821ms다. 초기화·HTTP 인증·전송은 제외했다. 고유 요청의 지연 개선은 주장하지 않는다.
- 전체 pytest 2,070개·Ruff·엄격 mypy 및 실제 PostGIS 릴리스 전환 검사 3개를 통과했다. 실측에서 query_id 재사용과 직렬화 버퍼의 과다 보관을 발견해 수정했다. 마지막 버퍼 수정 뒤 집중 20개를 재검증했고 5만 결과 최고 RSS는 약 148MiB였다. ADR-075와 정본 수치에 제한·관측 의미를 함께 기록했다.
- 3회차는 정확 도로명주소의 text_pattern_ops 복합 인덱스를 적용했다. 실제 14종의 내용·좌표·total이 같고 대표 서버 실행은 12.225→0.452ms, 버퍼 접근은 400→5다. 약 278.5MiB 인덱스 생성은 187.296초였으며 MV 물리 식별자를 보존했다. MV 사전 잠금·느린 로케일 정렬·검증기의 통계 비교 실패는 각 원인을 수정해 인덱스 단계부터 재개했다.
- 최종 WSL pytest 2,071개·Ruff·엄격 mypy 171개·의존 계약·OpenAPI 검사, 실제 PostGIS 쿼리·인덱스 16개와 릴리스 3개, 마이그레이션 왕복이 통과했다. CodeGraph도 최신이다. 전용 security-review 스킬 미설치로 직접 보안 검토했고 실제 키의 스테이징·추적 파일 일치는 0이었다. CI·리뷰 창·최종 이미지 검증은 별도 확인한다.
- 추가 MV·비정규화·인덱스 정리·pool·예열·파티션의 판단과 남은 첫 broad 검색 비용을 docs/reviews/current-hardware-read-performance.md에 기록했다. 세 회차를 수행했으며 최종 병합·이미지 검증을 진행한다.

## 2026-11-06 — Wiki에 사람이 따라 하는 운영 절차 추가

- 기존 DB 업데이트 매뉴얼 끝에 8.1–8.10의 로그인·백업·원천 업로드·매칭 세트·실행·진행 관찰·주소 검증·완료 판정·실패 재개·작업 기록표를 추가했다. 완료 상태 확인과 새 갱신, 실패 재개의 시작 위치를 구분한다.
- 실제 원본 화면과 UI 소스의 버튼·입력란을 대조했다. UI에 없는 백업 무결성 실행·시도별 유실분 복구는 담당 운영자에게 확인하도록 안내하며, 정합성 재개의 전제와 이전 전체 배치 ID 입력 위치를 설명한다.
- 기존 본문과 원본 이미지 138개, 전체 DB 실측을 보존했다. 이번 작업은 문서 보완이며 운영 DB·이미지·설정 변경이나 재적재는 실행하지 않는다.
- 기존 본문 접두부·이미지 해시 보존, 화면 링크 7개, UI 버튼 이름과 Markdown 10개 절·4개 표의 해석을 확인했다. WSL ext4의 전체 pytest·Ruff·엄격 mypy·의존 방향·OpenAPI 검사도 통과했다. 문서 변경이므로 새 운영 UI 실행 성공을 주장하지 않는다.
- 같은 내용을 기존 GitHub Wiki의 끝에 게시했다. Wiki 커밋 a5c9392의 원격 일치와 깨끗한 상태를 확인했으며, Home·목차·기존 본문·이미지는 보존했다.

## 2026-11-06 — #621 최종 리뷰·운영 이미지·실제 UI·Wiki 완료

- #621을 최신 main의 #622·#623과 통합했다. 시작 명령·예외·인코딩 경계를 직접 보안 검토했고 추가 코드 결함은 없었다. 전용 security-review 스킬은 설치돼 있지 않아 직접 소스 검토와 실제 회귀 시험을 사용했다.
- WSL ext4 전체 백엔드 2,050개 통과·229개 조건부 생략, 로그 42개·Ruff·엄격 mypy 170개 파일·의존 방향·OpenAPI 검사와 원격 CI 5개가 통과했다. 기존 main의 실제 uvicorn 시작 명령은 가짜 키 노출 단언에서 실패했다.
- 정확한 리뷰 HEAD 003ea6c와 대화·리뷰·인라인 의견 3면을 재확인했다. CI 통과 확인 후 10분 리뷰 창을 지키고 ea67c5c로 병합했다. 추적 파일·스테이징·전체 Git 이력의 실제 운영 키 일치는 0건이었다.
- 새 ARM 이미지의 소스·의존성·권한·게시 계약과 실제 API CMD를 확인했다. 코드 서버 검증기의 API 전용 FastAPI 요구는 검증기만 고치고 완성된 이미지의 검증부터 재개했다. 공용 잠금 30분 한도 뒤에도 사용자 지시대로 같은 이미지에서 공식 잠금 대기를 이어갔다.
- 2026-11-06 14:18:51 KST 공식 Manager 건강 상태 확인을 통과했다. 코드 서버→API 순서로 교체하고 실행 중인 소스 API 170개·코드 서버 186개도 Git과 대조했다. UI와 공유 서비스 컨테이너·스키마·정상 서빙 릴리스·데이터·키 설정을 보존했다. 원천 재적재는 없다.
- 운영 요청 3개는 모두 401이며 접근 로그의 키는 별표로 가려졌다. 원문 로그를 외부로 내보내지 않았다. 기존 로그 삭제·키 교체·업로드 세션 오류 문자열 저장은 별도 후속 범위다.
- 실제 Linux의 Chromium→Firefox에서 주소 14개·인증 2개, 정식명·약칭·없는 번호의 실제 검색 6회를 통과했다. 지도 타일·worker·기존 Geo 전용 키와 좌표 없는 주소의 이전 마커 제거를 확인했다. 데이터 버전·내용 토큰은 유지됐고 원천 작업 변경 요청은 0개다.
- 검증 호스트의 브라우저 실행 파일 누락을 설치로 해결했다. 검증기에서 v2 필수 full 주소와 현재 로그인 폼 입력란을 사용하도록 고치고 실제 두 브라우저를 재검증했다. 문서 초안 CI의 OS 패키지 다운로드 시간 초과도 실패한 PostGIS 검사만 재실행해 통과했다.
- 실제 UI 최종 완료는 2026-11-06 14:37:37 KST다. 원본 32개를 모두 시각적으로 확인하고 내용·시간대를 수정하지 않은 동일 사본을 기존 Wiki에 게시했다. Home·목차와 기존 이미지, 전체 DB 로드 실측 85시간 11분 29초를 보존했다. 공개 기록은 docs/reviews/pr621-deployment.json과 docs/wiki/Geo-DB-업데이트.md다.

## 2026-11-05 — Pinvi650 공식 원천 재현·검증 범위 확정

- Geo 런타임은d46dfa1 그대로다. 테스트1a4c99f에서202605 공식67행 원문/26자리ID·hash를 보존하고 실제COPY/generated/MV/SQL/인증v2HTTP를 연결했다. 최신 코드의 약칭/정식40은각1행, 40-1/68분리·없는번호/지하/잘못된지역·hint거부·좌표NULL보존을 확인했다.
- 이전622 전 repository·부번무시·좌표NULL후보제거 세 component대조가 각각실패했다. 전체pytest2008pass229skip(선택DB/live는성공으로세지않음), 실제PG12pass0skip, mypy169/ruff/import1/OpenAPIcheck가 통과했다.
- 실제Geo/Pinvi API/production build UI는Chromium/Firefox 각각4흐름·5검색·pageerror0이다. Pinvi검토21e1/병합6f47의전체tree동일성을 근거로 썼다. 가짜좌표·외부Map/weather·VWorld타일·지도선택은검증하지않았다. 소유스택종료.
- 이 결과로 운영650이해결됐다고보지않는다. docs/runbooks/pinvi-650-read-only-diagnosis.md와 docs/reviews/pinvi-650-official-source-replay.json에 코드/DB/MV/실제요청 대조와범위를남겼다. 운영최종확인은Claude담당이고이번에접근/배포/시험은없다.
- 초안623→자주push를유지했다. 두최종전문리뷰·정확HEAD CI후테스트/진단보완PR을merge하고650은실운영원인확인까지열어둔다.

## 2026-11-05 — Pinvi650 공식 원천 재현 착수

- Pinvi684/PR687을6f47dad로 병합한 뒤 최신650 운영 댓글을 반영했다. Geo 직접 호출도 약칭/정식명 모두40주소0건, 도로명만67건이다.
- Geo d46dfa1의 파서와 로컬202605 공식 원천40행의 구조 조건은 일치한다. 합성 fixture의 성공을 운영 증거로 삼지 않고 실제 원천→loader/MV/SQL/HTTP를 대조한다.
- 계획: docs/execplan/pinvi-650-official-source-replay.md. 초안→자주push→WSL/UI→두전문적대리뷰→정확CI→merge 순서다. 운영 접근/배포/시험은 없고 최종prod는Claude담당이다.

# JOURNAL — 작업 일지

## 2026-11-04 — Pinvi #650 주소 검색·독립 리뷰 보완 검증

- 전체 주소는 기존 파서로 시도 약칭을 정규화해 MV의 지역·도로명·본번·부번·지하 구분과 대조한다. 정확한 도로·건물명은 먼저 조회해 서울로7017 같은 숫자 이름을 보존한다.
- 두 독립 적대적 리뷰에서 확인한 상세 지하층, 숫자 도로명, 빈 마지막 페이지의 전체 건수를 보완했다. 도로명 번호 앞의 지하와 번호 뒤 상세층을 구분하고 올림픽로35가길을 중간 번호에서 끊지 않는다.
- WSL 수정 전 재현 6개 실패·2개 통과, 리뷰 전 코드의 추가 회귀 4개 실패를 실제 PostGIS에서 확인했다. 읍면·본번·지하 조건을 각각 제거한 오구현도 단언 실패하며 환경 오류는 0개다. 중간 임시 DB 연결 중단 실행은 통과 증거에서 제외했다.
- 최종 코드의 전체 백엔드 2,004개 통과·228개 조건부 생략, CI 동일 실제 PostGIS 123개 통과·생략 0개, Ruff·엄격 mypy·의존 방향 검사를 통과했다. 새 주소 회귀 11개는 CI의 실제 DB 필수 실행 하한으로 고정했다.
- Geo·Pinvi의 실제 앱과 정상 인증, 독립 DB, Chromium으로 로그인·약칭/정식 주소 행·존재하지 않는 번호·Pinvi API 경유 5항목을 통과했다. HTTP mock·인증 우회는 없으며 운영 검증은 아니다. 안전한 결과와 제품 파일 객체 지문은 docs/reviews/pinvi-650-local-live.json에 기록한다. 테스트 서버를 종료했다.
- 최종 SHA 재리뷰와 CI 확인 후 병합한다. 사용자 지시대로 운영 접속·배포·검증은 수행하지 않는다。


## 2026-11-04 — Pinvi #650 전체 도로명 주소 검색 수정 착수

- Pinvi 통합 검색의 전체 주소가 Geo의 도로명·건물명 문자열 검색에서 탈락하는 경로를 조사한다. 기존 주소 파서의 시도 약칭 정규화를 재사용하고 건물 본번·부번을 지키는 검색을 검증한다.
- 초안 PR을 먼저 만들고 구현·테스트를 나누어 원격에 기록한다. 사용자 지시에 따라 WSL 테스트 미러에서만 검증하고 운영 접속·배포는 하지 않는다. 최종 두 독립 리뷰와 CI 통과 후 병합한다.



## 2026-11-03 — API 접근 로그의 공개 API 키 마스킹

- 읽기 전용 로그 점검에서 odroid geo API가 이미지 CMD(`uvicorn kortravelgeo.api.app:app --port 12501`)의 기본 access log로 `/v2/geocode?key=`·`/v2/reverse?key=` 요청의 소비자 키를 평문 기록함을 확인했다. 컨테이너 로그는 회전 없는 json-file이다.
- `kortravelgeo.api.log_redaction` 필터를 `create_app()`에서 `uvicorn.access`·`uvicorn.error`·`httpx` logger에 붙인다. 이름이 key·token·secret·password(passwd)로 끝나는 쿼리 값은 대소문자·`-`/`_`·percent-encoding과 무관하게 `***`로 가리고 클라이언트 주소·경로·이름·상태 코드는 남긴다(소비자 peer 집계 유지). httpx·httpcore logger는 WARNING이다.
- uvicorn은 CLI·`uvicorn.run` 모두 logging 설정을 적용한 뒤 앱을 import하고, `dictConfig`는 logger filter를 지우지 않으므로 이미지 CMD 변경 없이 적용된다. 이미지 CMD를 실제 uvicorn CLI로 띄우는 시험을 수정보다 먼저 커밋해 평문 키 실패를 확인했다.
- 적대 리뷰 반영: Starlette은 `&`로만 나누므로 `?key=AB;CD`·탭 포함 값의 꼬리가 남던 경로를 두 단계 마스킹으로 막고, 가린 traceback은 `exc_info`를 비워 JSON류 formatter가 원문을 다시 만들지 않게 했다. httpx·httpcore 레벨은 운영자가 정하지 않았을 때만 WARNING으로 둔다.
- 별도 후속(이 PR 밖): epost 서버 가져오기가 실패하면 `str(HTTPStatusError)`(URL의 `serviceKey` 포함)를 업로드 세션 `error_message`로 DB에 저장한다. 로그가 아니라 이번 범위에서 제외했다.
- 배포·기존 로그 정리·노출 키 교체는 geo 소유자 판단으로 남긴다. `--log-level trace`의 ASGI scope 덤프는 헤더 키까지 남기므로 운영에서 쓰지 않는다.

## 2026-11-03 — 전체 DB 정상 게시와 원천 보존·최종 UI 검증 완료

- DB는 2026-11-02 19:41:58 KST 완료, 최초 시작부터 85시간 11분 29초·복구 배치 48시간 35분 3초다. 정상 게이트 ERROR 0·강제 승격 없음, MV 6,424,765건·건물 10,684,220건과 144개 레이어 전수 일치, 완료 원천 6종 재사용을 확인했다.
- 격리 좌표 11,302건이 실제 MV의 검증 대체·NULL과 전부 일치하며 원본을 보존했다. 대체 4,568·미확보 6,734, 전체 C3 미제공 18,692건을 구분한다. WARN과 원천 정정 대기는 Wiki에 보존했다.
- 병합 f0ae1c9의 세 ARM 이미지를 유휴·정식 잠금 절차로 배포하고 설치 소스 169개·185개를 대조했다. 이후 Geo 전용 키를 비공개 설정에 적용하고 실제 백엔드 VWorld 응답·두 브라우저의 새 키 타일을 확인했다. 다른 환경·공유 서비스는 보존하며 키 값은 Git에 넣지 않았다.
- 실제 Linux Chromium→Firefox 주소 14개·통계 4개를 통과했고 수정하지 않은 최종 원본 화면 34개(신규 32개)와 실측 표를 연결했다. 검증 연결 장애는 서버 결과 보존과 읽기 전용 검증만 재개해 해결했다. 최종 CI·리뷰·병합 상태는 [#604](https://github.com/digitie/kor-travel-geo/pull/604)에서 추적한다.

## 2026-11-02 — DB 정상 완료·전수 대조와 최종 실측

- DB는 19:41:58 KST 완료, 같은 배치 DONE·Dagster SUCCESS다. 최초 시작부터 85시간 11분 29초·유실분 복구 배치 48시간 35분 3초이며 원천 6종은 재사용했다. MV 6,424,765건·건물 10,684,220건과 실제 원천 7종·144개 레이어 전수 일치를 확인했다.
- 격리 좌표 11,302건 전부가 제공 좌표의 검증 대체·NULL과 일치했고 주요 이상 좌표 3건의 원본 보존·대체와 16개 시도 반경 자료도 통과했다. 새 릴리스·변경된 데이터 지문을 확인했다.
- 검증 결과 회수 연결 장애는 서버 파일에 출력·진척·종료 코드를 보존하고 읽기 전용 검증만 재개해 해결했다. 큰 출력·오류·잘못된 JSON·시간 초과 검증을 통과했다. 원천 재적재는 없었다.
- API·Dagster ARM 이미지 검증을 통과했다. UI 이미지 전송 뒤 타 서비스의 공용 잠금이 사용 중이라 재전송 없이 수신 적용부터 기다린다. 다음은 유휴 배포·Geo 전용 키와 실제 서버 요청·두 브라우저 18개 시나리오·최종 Wiki·#604 마무리다. 키 값은 Git 밖에 보관한다.

## 2026-11-02 — 전체 정합성 정상 통과와 실제 보고서 UI 검증

- 현재 보고서는 WARN 8개·INFO 1개·OK 1개·ERROR 0개로 저장됐다. 정합성 자식의 16:09:27.511384 KST 종료와 MV 자식의 16:09:27.653179 KST 시작을 대조해 강제 승격 없는 정상 게이트 통과를 확인했다. 정합성 전체는 139,707.917541초, 38시간 48분 28초다. MV는 같은 완료 품질 판정 식별자를 재사용한다.
- 지정 Linux의 실제 Firefox에서 저장된 보고서 열 개 탭·등급·건수, 원래 배치·품질 판정·완료 자식을 대조했다. 실제 원본 화면 3개와 기존 실행의 MV 전환 목록·상세 2개를 보존했다. 새 전체 검사·표본 승인·워크플로 변경 요청은 0개다. 원천과 현재 MV 생성은 유지했다.
- Wiki에 사례별 건수와 C3 전체 NULL 18,692건·격리 대체 미확보 6,734건의 구분, C10 원천 테이블 단위, 중복 집계 주의를 기록한다. C8 약 48분 7초·C10 약 4분 20초와 C9 완료 로그 간격 81초를 구분하며 SQL 시작을 관찰하지 못한 C9의 정확한 시간을 만들지 않는다.
- 부모 진행률이 MV에서도 이전 원천 값으로 남는 표시 한계를 문서화했다. 과거 15:47 시작은 취소 배치이며 현재 복구 시작 19:06의 기록과 분리했다. 새 MV·릴리스·전수 대조·유휴 이미지 배포·새 키 검증·최종 실제 UI·전체 시간과 초안 #604는 후속 단계다.

## 2026-11-02 — C7 실측·C8 전환과 전체 DB 완료 시각 검증

- C7 실제 시작 14:06:48.220146 KST와 완료 로그 15:15:35 KST를 대조했다. 약 1시간 8분 47초, 원시 차이 4,126.779854초는 완료 로그 기준 근사값이다. C8 실제 SQL은 15:15:35.884584 KST 시작했다. 전체 보고서의 건수·등급은 아직 미확정이다.
- 릴리스 기록의 activated_at이 now()를 사용하고 같은 트랜잭션에서 통계·지문 계산을 먼저 수행함을 확인했다. 최종 실측 도구는 이 참고 시각과 릴리스 커밋 뒤 MV 자식 완료를 구분한다. 전체 DB 시간은 최초 시작부터 mv_refresh.finished_at까지이며 복구 배치 마무리·재사용·실패·취소는 별도다.
- 실제 도구의 계산식과 표 생성기를 가상 15분 차이로 검증해 누락 없이 포함함을 확인했고 잘못된 종료 기준 세 가지를 거부했다. 운영 코드·실행 중 SQL·원천을 바꾸지 않았으며 실제 전체 완료 표도 생성하지 않았다. 기존 67개 원본 화면과 실제 UI 관찰을 유지한다.

## 2026-11-02 — C6 실측과 같은 실행의 C7 전환

- C6 실제 시작 12:24:44.449900 KST와 완료 로그 14:06:47 KST를 대조했다. 완료 로그 기준 약 1시간 42분 3초, 원시 차이 6,122.5501초다. C7 실제 SQL은 14:06:48.220146 KST 시작했다. 사례별 위반 건수·등급은 전체 보고서 저장 뒤 확인한다.
- 같은 복구 실행·원천 manifest 7개·건물 10,684,220건을 보존한다. 실제 UI 관찰과 72시간 한도를 유지하며 정상 게이트·새 게시 전에는 운영 키를 적용하지 않는다. 기존 67개 원본 화면을 그대로 보존하며 C6 실측 행을 추가한다.
- 새 키 검증은 설치된 백엔드 어댑터의 실제 요청·응답과 두 브라우저의 런타임·WMTS 요청 키 지문을 대조하도록 준비했다. 타일 경로 분리와 검증 도구의 입력 가정을 가상 응답으로 교정했고 미완료 상태에서 네트워크 호출 전에 차단됨을 확인했다. 실제 새 키 호출과 최종 E2E는 후속 단계다.

## 2026-11-02 — 48시간 자동 만료 예방과 같은 실행의 관찰 인계

- 현재 복구 배치의 실제 Dagster 시작은 10월 31일 19:06:18.808812 KST다. 11월 2일 19:06 자동 만료 전에 설치된 1.13.24의 제한 판정 9개·임시 저장소 태그 변경을 검증하고, 13:02:34 KST 공식 add_run_tags로 현재 실행 하나만 72시간 한도로 연장했다. ID·시작·상태·다른 태그의 해시가 일치했고 새 제출·DB 프로세스 제어·강제 승격은 없었다.
- 이전 관찰의 고정 48시간 검증이 새 태그를 감지해 연결을 정리한 뒤 동일 실행의 실제 Firefox 관찰을 이어갔다. 소유 PID·명령·부팅·시작 정보를 대조했고 새 관찰은 인증 복구·72시간 태그·동일 배치·변경 요청 0개를 통과했다. C6 SQL·원천 manifest 7개도 유지했다. 원본 화면 4개 중 두 장을 추가한다.
- 키 적용은 전체 DB 완료·정상 게시·유휴·최신 이미지 배포 후에만 허용하도록 준비했다. 실제 미완료 상태와 잘못된 완료 근거 7개를 거부했고, 가상 설정의 줄바꿈·중복 항목·다른 서비스 설정 보존을 검증했다. 이 준비는 네트워크 호출·실제 설정 변경·키 적용 없이 수행했으며 실제 API·지도 검증은 후속 단계다.

## 2026-11-02 — C5 실측과 C6 전환·운영 설정 적용 순서 확인

- C5의 07:40:21 KST 시작과 12:24:44 KST 완료 로그를 대조했다. 약 4시간 44분 23초, 원시 차이 17,062.901124초는 완료 로그 기준 근사값이다. C6 실제 SQL은 12:24:44 KST 시작했다. C1–C5의 사례별 건수·등급과 정상 게이트는 아직 미확정이다.
- 사용자 지시대로 불량 좌표 격리·검증된 대체·정상 게이트를 유지한다. 원천은 보존하며 대체가 없는 격리 좌표는 제공 좌표 NULL 판정이다. 같은 실행에서 후속 검사를 이어간다.
- 새 VWorld 키는 Git 밖 사용자 전용 파일에 비공개 보관했고 소스·Wiki의 추적 파일·스테이징·전체 Git 이력에서 해당 값이 없음을 검사했다. 운영 설정은 변경하지 않았으며 현재 전체 DB 작업 완료 뒤 적용·실제 API와 지도 검증을 수행한다. 키 값은 이 문서와 코드에 기록하지 않는다.
- C5 실측과 C6 시작을 Wiki에 반영한다. 정상 게시·유휴 배포·전수 대조·최종 실제 UI와 전체 DB 시간, 초안 #604는 후속 단계로 남아 있다.

## 2026-11-02 — C4 실측 저장과 C5 전환 확인

- 완료 로그와 DB 시작 시각을 대조해 C4의 11월 1일 23:47:17 KST–11월 2일 07:40:20 KST, 약 7시간 53분 2초를 확인했다. 원시 차이 28,382.402726초는 초 단위 완료 로그 기준 근사값이다. C5 실제 SQL은 07:40:21 KST 시작했다. C1–C4 위반 건수·등급과 전체 게이트 결과는 아직 미확정이다.
- 관찰 연결은 소유권·부팅·시작 시각과 실제 원천 상태를 검증한 뒤 07:10 KST 인계했다. 같은 DB 검사·시작 시각과 원천 테이블 7개 기록 일치를 대조했다. 이전 로컬 관찰의 예정 종료와 DB 실패를 구분하며 DB 작업 재제출·제어는 없었다.
- Wiki 최신 관찰과 C3·C4 시간 표를 갱신한다. 기존 원천 6종과 전자지도 완료를 보존하며 C5–C10·정상 게이트·새 게시, 유휴 배포·전수 대조·최종 실제 UI·전체 시간과 초안 #604를 이어간다.

## 2026-11-02 — C3 완료 기록과 C4 진행 진단

- C3는 11월 1일 23:02:29 KST 시작·23:47:17 KST 완료 로그 기준 약 44분 48초다. C4 실제 SQL은 23:47:17 KST 시작했고 03:46:29 KST 조회에서 같은 실행·잠금 차단 없음·원천 manifest 7개 보존을 확인했다. C1–C3 위반 건수·등급은 전체 보고서 저장 뒤 확정한다.
- 기존 C4 SQL 접두부·소스와 현재 통계의 재계획을 대조해 주소 인덱스 두 개를 사용하는 건물 후보 경로를 확인했다. 실제 실행 계획을 직접 읽은 것은 아니고 EXPLAIN ANALYZE나 전체 검사 재실행도 없다. 같은 프로세스의 30.64초 CPU·읽기 증가를 처리 활동의 근거로만 기록한다. 정상 실행·원천은 유지했다.
- Wiki의 최신 관찰을 갱신하고 이전 관찰은 당시 상태로 보존한다. 전체 정합성·정상 게이트·새 게시와 이미지 배포·최종 실제 UI·전체 시간은 아직이다. 최종 시간 표는 검증된 완료 기록만 받으며 최초 시작→게시와 복구 배치 시작→종료를 구분한다.

## 2026-11-01 — C2 완료·C3 전환과 기존 실행의 SQL 버전 대조

- C2 완료 로그는 23:02:28 KST이며 시작 21:45:37 KST부터 약 1시간 16분 51초다. C3 실제 SQL은 23:02:29 KST 시작했다. 원천 7종 manifest는 유지되며 최종 건수·등급은 전체 보고서 저장 뒤 확인한다.
- 23:35:21 KST 실제 C3 SQL 접두부와 새 프로세스의 C3 SQL을 읽기 전용으로 대조했다. 현재 실행에는 기존 NAVI 전량 선택이 남아 있고 새 프로세스는 #619의 좌표 누락 주소만 조회한다. 파일 교체가 기존 프로세스의 SQL 상수를 갱신하지 않음을 확인했으며 이번 전국 실행 시간을 수정 후 개선 실적으로 쓰지 않는다. 정상 검사를 재시작하거나 원천을 다시 적재하지 않았다.
- 최종 시간 표는 완료·정상 게이트·144개 레이어 대조를 통과한 복구 배치만 입력받도록 준비했다. 과거 실패 배치 결과를 넣으면 표 생성 전에 거부하는 보호를 확인했고 실제 최종 표는 아직 생성하지 않았다. 최초 DB 시작→최종 게시와 복구 배치 시작→종료, 재사용·실패·취소 구간을 구분한다.

## 2026-11-01 — C1 완료·C2 전환과 최소 파일 적용의 실제 UI 확인

- C1은 기존 쿼리로 21:45:36 KST 완료 로그를 남겼고 C2 실제 SQL은 21:45:37 KST에 시작했다. C1 시작 19:00:49 KST부터 완료 로그까지 약 2시간 44분 47초이며, 최종 건수·등급은 전체 보고서 저장 뒤 대조한다. 원천·검사를 다시 실행하지 않았다.
- PR #620 최종 CI 5개·실제 PostGIS 112개(새 3개, 실패·생략 0개)와 10분 리뷰를 통과해 f0ae1c9로 병합했다. 21:58:50 KST API·코드 서버의 C1 파일만 백업·원자 교체했고 새 프로세스의 두 모드·후보 비교량 검사가 양쪽에서 통과했다. 컨테이너 5개·manifest 7개·진행 중 C2를 보존했다.
- 실제 Chromium→Firefox의 인증 복구·동일 배치·완료 원천 보존·워크플로 변경 0개를 확인했다. 첫 비전용 터미널 실행은 로그인 전 차단됐고 에코 차단 전용 터미널에서 재실행해 통과했다. 원본 8개 중 두 장을 Wiki에 추가한다.
- 최신 UI ARM 이미지 로컬 빌드는 22:01:27 KST, 58초에 끝났고 wheel 소스 185개를 대조했다. 소유 빌더 한도는 복원했으며 실제 활성 배치가 운영 이미지 변경을 차단함을 확인했다. 새 운영 이미지·정상 게이트·MV·최종 UI·전체 실측은 남았다. 시간 표의 전자지도 완료 행을 갱신하고 최초 DB 시작→최종 게시와 복구 배치 시작→종료의 경계를 명시했다.

## 2026-11-01 — C1의 같은 법정동 전체 도로 비교 제거

- 실제 C1 실행 계획에서 법정동만 해시 연결하고 도로·건물번호를 후속 비교하는 경로를 확인했다. 두 관리번호 열의 NOT NULL 조건을 확인한 뒤 도로 코드별 NOT EXISTS 두 개로 바꿔 기존 두 코드 중 하나의 일치 판정을 보존한다. 건물구분·본번·부번의 NULL 안전 비교와 법정동의 일반 등호, 표본 필드는 유지한다.
- 원천을 읽지 않는 실제 PostgreSQL 생성 주소 1,500개·건물 1,588개의 독립 예상 위반 633건이 수정 전후 일치했다. 교차 순서로 두 번씩 측정해 기존 연결 필터 탈락 1,796,657건과 수정 후 0건을 재현했다. 전체 운영 검사 시간의 개선 폭으로 환산하지 않는다.
- 두 입력 모드의 의미 검증과 비교량 회귀 3개를 추가하고 실제 PostGIS CI의 실행 목록·모듈별 생략 금지 하한에 등록했다. WSL ext4 전체 백엔드 2,000개 통과·217개 조건부 생략, Dagster 152개, Ruff·엄격 mypy 168파일·의존 방향 검사가 통과했다. 첫 CI 5개와 실제 PostGIS 112개(새 회귀 3개, 생략·실패 0개)도 통과했다. 최종 CI·리뷰·병합을 이어간다. 현재 C1 SQL·원천·실행 컨테이너는 유지하며 이미 실행 중인 쿼리에 이 변경이 반영됐다고 가정하지 않는다.

## 2026-11-01 — 좌표 품질 판정 저장 완료와 C1 전환

- 품질 판정 `0d1dc7aa-3f89-40f6-bf8d-8b9e8fa83dca`는 03:04:05–19:00:48 KST, 57,403.642213초에 저장 완료됐다. 실제 현재 입력 판정 행·원인별 집계·임계 주소 3개를 읽기 전용으로 대조했다. C1 조회 전환을 실제 SQL과 소스로 확인했으며 전체 정합성·MV·새 릴리스는 아직이다.
- 좌표 11,302건 중 검증된 NAVI 대체는 4,568건, 미확보는 6,734건이다. 건물 도형 375건도 격리 기록됐다. 원인별 집계는 중복이며 고유 건수로 합산하지 않는다. 임계 주소 세 건의 격리 원본 값은 종전과 같고 같은 월 NAVI 대체를 확인했다. 실제 서빙 반영은 새 MV 뒤 검증한다.
- 추가 공간 조회의 PostGIS 확장 경로 누락은 읽기 전용 트랜잭션의 검색 경로를 보완해 조회 단계부터 재검증했다. 최초 진단은 비공개로 보존했고 원천 재적재·작업 제어는 없다.
- 후보 추출과 별도로 건물 도형 격리 SELECT의 계획만 확인했다. 주소 표 인덱스·Hash Anti Join과 인덱스 28개 유효를 확인했으며 실제 쿼리 재실행·EXPLAIN ANALYZE 실행·제품 변경은 없다. 계획 추정치를 실제 처리 건수나 종료 시각으로 쓰지 않는다.
- 전체 DB 로드 시간은 C1–C10·정상 게이트·MV·새 게시 이후 확정한다. 기존 원천·전자지도 완료를 보존하며 최신 이미지 유휴 배포·전수 대조·실제 Chromium→Firefox 최종 E2E·Wiki·초안 #604를 이어간다.

## 2026-11-01 — 대표 좌표 처리 통과와 건물 도형 격리 단계 전환

- 17:28:15 KST 읽기 전용 조회에서 같은 품질 검사 프로세스가 17:22:07 KST 시작한 건물 도형 격리 SQL을 실행 중임을 확인했다. 호출 순서와 실제 SQL을 대조해 앞선 대표 좌표 후보 추출·좌표 격리 기록 단계를 통과했음을 확인했다. 판정 전체는 한 트랜잭션이므로 아직 저장 확정 전이며 격리·대체 건수를 완료값으로 기록하지 않는다.
- 앞선 후보 추출은 17:19:53 KST까지 실행 중으로 관찰됐다. 15:57:35 KST의 같은 SQL 재측정은 30.66초간 읽기 39.63 MiB·CPU 4.06초 증가였다. 관찰 시각과 정확한 SQL 종료 시각을 구분하며, 원천 manifest 7개·기존 완료 6종과 실행 작업을 보존했다.
- 최신 병합 소스의 UI ARM 이미지 로컬 빌드·번들·아카이브 검증은 14:20:14 KST 완료이며 Python wheel 소스 185개도 대조됐다. 빌드 시간 13분 40초는 DB 적재 시간에 합산하지 않는다. API·코드 서버 새 이미지·운영 ARM 검증·유휴 배포·최종 E2E·정상 게시·전체 실측은 남아 있다.
- 완료 검증기의 전체 경과는 최초 적재 시작→새 릴리스의 실제 게시 시각으로 계산하고, 배치 종료까지의 경과도 따로 보존하도록 구분했다. 구문 검사를 통과했으며 실제 완료 기록 대조는 배치 종료 뒤 수행한다.

## 2026-11-01 — NAVI 지연 조회 병합과 단일 파일 적용·검증 복구

- PR #619는 최종 CI 5개·실제 PostGIS 109개(생략 0개), 실제 Chromium→Firefox 인증 복구·동일 배치 보존과 리뷰를 통과해 병합됐다. 소스는 `87992c5a09942fd85c5553565f82993a895eacaf`다.
- 14:06:00 KST API·코드 서버의 SQL 상수 한 파일 적용과 새 프로세스 생성 입력 대조·불필요한 NAVI 읽기 0행 검증을 마쳤다. 보조 검증의 MV 공유 가정 오류는 파일 해시·실제 호출자를 대조해 고쳤고 API 재검증→코드 서버 적용부터 재개했다. MV의 건물명 보강 SQL은 변경 대상이 아니다.
- 컨테이너 5개·원천 manifest 7개·기존 활성 SQL을 보존했다. 2026-11-01 14:14:06 KST 같은 정합성은 계속 실행 중이며 기존 쿼리 계획은 바뀌지 않는다. 원천을 재적재하지 않았다.
- 원본 UI 화면 8개를 수집·해시 대조했고 두 장을 매뉴얼에 추가했다. 새 이미지와 전체 전수·최종 E2E·실측·정상 승격은 아직이다. 소스 병합은 양쪽 일지를 보존해 매뉴얼 브랜치에 합쳤고 CodeGraph sync→status를 확인했다.

## 2026-11-01 — 대표 좌표가 있는 주소의 불필요한 NAVI 정렬·연결 제거

- 실제 복구 배치의 좌표 품질 SQL이 장시간 실행돼 설치된 코드와 읽기 전용 계획을 검토했다. 대표 출입구 좌표가 있어도 NAVI 전량을 정렬·연결하는 경로를 확인했다. 현재 배치·원천·실행 중 SQL은 유지한다.
- 출입구 좌표가 NULL인 주소만 NAVI를 조회하도록 최소 변경했다. 같은 주소키와 읍면동의 가장 작은 원천 ID를 선택하며, NULL 주소키·빈 좌표·우선 원천의 NULL 좌표·첫 NAVI의 NULL 좌표·기준월 판정은 보존한다. MV와 정합성이 같은 선택 규칙을 사용한다.
- 운영 원천을 읽지 않는 실제 PostGIS 생성 입력 500개 주소로 독립적인 우선순위 예상값을 대조했다. 수정 전에는 불필요한 NAVI 1,000행 읽기를 재현했고, 수정 후 같은 두 입력 모드의 결과 일치와 NAVI 읽기 0행을 확인했다. 생성 입력의 개선 폭을 전체 적재 시간으로 환산하지 않는다.
- WSL ext4 미러의 백엔드 2,000개 통과·214개 조건부 생략, Dagster 152개, Ruff·엄격 mypy·의존 방향 검사가 통과했다. 첫 CI 5개와 실제 PostGIS 109개(새 회귀 3개 포함, 생략·실패 0개)도 통과했다. 새 회귀는 CI 실행 목록과 생략 없는 하한에 포함한다.
- 지정 Linux의 실제 Chromium→Firefox 순차 검증에서 새 로그인·로그아웃 뒤 인증 복구·동일 배치·전자지도 DONE·워크플로 변경 요청 0개를 확인했다. 원본 화면을 보존했다. 실행 중인 검사 관찰 결과이며 SQL 수정의 운영 적용·전체 DB 게시 성공과 구분한다. 리뷰·병합과 최소 운영 적용 검증은 다음 단계다.
- Linux CodeGraph sync→status·영향 조회를 마쳤다. 운영 전자지도는 DONE·건물 manifest 10,684,220건이며 기존 완료 원천 6종을 보존한다. 이 변경으로 이미 실행 중인 SQL의 계획이 바뀌지는 않는다.

## 2026-11-01 — 장시간 좌표 품질 검사의 실제 처리 활동 확인

- 2026-11-01 11:38:11 KST 같은 `serving_quality` SQL의 프로세스·서버 시작 시각과 포트를 대조했다. 30.59초 동안 디스크 읽기 87.52 MiB·CPU 9.4초가 증가했고 잠금 대기는 없었다. 진행률이나 완료 예정 시각으로 환산하지 않는다.
- 누적 통계만으로 활동을 판단할 수 없어 정확한 DB 컨테이너·프로세스 대응부터 확인했다. 주소의 CIDR 표기와 PID 네임스페이스를 구분하고, 프로세스 소유 사용자로 읽어 권한을 확대하지 않았다. 보조 조회의 초기화 시간 상한은 실제 지연에 맞춰 조정했다. 동일 SQL 전후 대조와 양수 읽기·CPU 증가 검증이 통과했다.
- 프로세스 제어·워크플로 변경은 0개다. 원천 10,684,220건과 기존 6종을 유지하며 같은 정합성→정상 게이트→MV·릴리스를 이어간다. 실제 Firefox 관찰과 최종 전수·E2E 검증은 계속 남아 있다.

## 2026-11-01 — WSL 관찰 환경 재시작 복구, 원격 배치 유지

- 10:12 KST 무렵 WSL 가동 시간·부팅 식별자 변경과 두 대상 호스트 경로 소실을 확인했다. 현재 기본 경로와 잘못 선택된 브리지를 대조하고 대상 경로만 복구했다. 공유 Docker 네트워크와 원격 서비스를 재시작하지 않았다.
- 복구 후 같은 배치·정합성 ID와 시작 시각·활성 SQL PID, 전자지도 포함 원천 manifest 7개가 이전과 같음을 확인했다. 2026-11-01 10:20:19 KST 현재 정합성은 `serving_quality` 실행 중이다. 원천 재적재·새 배치 제출은 0개다.
- 실제 Firefox 관찰은 10:16:01 KST 재로그인·동일 실행 복구 통과다. 원천 DONE·정합성 실행·실제 48시간 상한·워크플로 변경 0개를 대조했다. 종료된 관찰만 재개하고 원본 한 장을 SHA256 그대로 매뉴얼에 추가했다. 새 관찰은 로그를 비공개 파일에도 보존하고 읽은 API 응답 버퍼를 해제한다.
- 지정 주소 5개의 후보 조회만 제한해 기존·비교 조건의 집합 일치를 확인했다. 재비교에서 일관된 성능 개선이 입증되지 않아 제품 코드를 변경하거나 현재 검사를 취소하지 않았다. 전체 판정 쿼리는 중복 실행하지 않았다. 호스트 PID 대응이 확인되지 않은 추가 진단도 보호 조건에서 중단했고 프로세스 제어는 수행하지 않았다.

## 2026-11-01 — 정합성 좌표 판정의 실행 계획 확인과 관찰 인계

- 2026-11-01 07:12:04 KST 같은 정합성 자식은 `serving_quality`를 실행 중이며 건물 manifest 10,684,220건·기존 원천 6종은 유지된다. 주소 연결은 위치정보요약→내비게이션 출입구 순으로 끝났고 현재 좌표 품질 후보 추출이다. 전체 성공·MV·새 릴리스로 기록하지 않는다.
- 실제 설치된 판정 SQL과 활성 SQL 접두사를 대조하고 SELECT의 `EXPLAIN`만 실행했다. 인덱스 28개 유효·두 건물 연결 인덱스 사용을 확인했다. 활성 SQL의 줄바꿈과 관측 문자열 길이 제한, 진단 세션의 확장 스키마를 보정해 계획 조회를 마쳤으며 원래 판정 쿼리 재실행·`EXPLAIN ANALYZE`·DB 변경은 0개다.
- 기존 12시간 메타데이터 관찰의 만료 전에 같은 실행을 조회해 새 관찰로 인계했다. 이전 관찰 프로세스만 식별·중지하고 기존 로그를 보존했다. WSL 유지 세션도 소유 프로세스 확인 후 연장했으며 DB·RustFS·공용 서비스와 실제 Firefox UI 관찰은 유지한다.
- 진행률 33.33%가 새 SHP·정합성·MV 세 단계의 비율임을 Wiki에 명시했다. 최종 전수 대조·판정·게시·새 이미지 유휴 배포·실제 E2E와 전체 실측은 계속 남아 있다.

## 2026-11-01 — 유실 전자지도 복구 완료와 정합성 단계 진입

- SHP 자식 `job_8fb1c7ec804944d39616b494649467b4`는 2026-10-31 19:06:56.566645–2026-11-01 01:20:59.041884 KST, 22,442.475239초에 DONE으로 끝났다. 14개 시도 적재·전체 도형 보정·공간 검색용 분할 도형 후처리를 포함하며 보존 두 시도와 기존 6종을 재사용한 복구 실측이다. 전량 신규 적재 또는 전체 DB 갱신 완료 시간으로 표시하지 않는다.
- 00:45:47 KST 충북 621,210건까지 건물 manifest 10,684,220건을 확인했다. 정합성 `job_a59e744afb9344d3bfd49612dbb6759e`는 01:20:59.593843 KST 시작이며 주소 연결 단계다. 같은 복구 루트·Dagster는 실행 중이고 새 원천 자식은 SHP 하나뿐이다. 기존 6개 완료 ID·부모·시각을 다시 대조했다.
- 실제 UI의 같은 실행 관찰이 원천 DONE·정합성 실행을 확인했고 변경 요청은 0개다. 해당 단계 원본 화면 두 개를 SHA256 그대로 매뉴얼에 보존했다. 화면 상세 `OK`는 조회 성공이며 전체 배치 완료로 사용하지 않는다. 새 이미지 유휴 배포·정합성 판정·MV·새 릴리스·최종 E2E와 전체 실측은 남았다.

## 2026-11-01 — 충남까지 복구 반영, 마지막 충북 진행

- 00:18:18 KST 건물 manifest는 충남까지 10,063,010건·원본 10,684,220건의 약 94.2%였다. 증가분 886,527건은 충남 DBF와 일치하며 마지막 충북 621,210건은 아직 반영 전이다. 같은 배치·SHP 자식의 실행과 충북 도로 레이어 SQL, 대기 잠금 없음·다른 완료 6종 manifest 보존을 확인했다.
- Wiki에 서울·세종·울산·인천·전남광주·전북·제주·충남의 실제 반영 관찰을 추가하고 날짜를 모두 표기해 자정 이후 기록을 구분했다. 준비 COPY나 통계 추정치, manifest의 트랜잭션 시작 시각을 정확한 적재 종료 시각으로 사용하지 않는다.
- 다음은 같은 원천의 완료·정합성·정상 게이트·MV·새 릴리스와 실측 검증이다. 새 이미지는 유휴 시점 검증·정식 배포가 남았으며 원천을 다시 제출하거나 실행 중 컨테이너를 교체하지 않는다.

## 2026-10-31 — 로컬 ARM UI 이미지 준비와 검증 단계 복구

- 운영 원천 복구와 분리해 병합 소스 `e719f0751d95c3a75cfaa8837fe64001888a2a5d`의 정식 Dockerfile을 WSL ext4·Linux BuildKit에서 빌드했다. 표시 플랫폼 목록만으로 ARM 빌드 불가라고 판단했던 부분은 실제 ARM Node 22.23.1 스모크 통과로 정정했다. 호스트의 binfmt 설정·운영 컨테이너는 변경하지 않았다.
- UI 컴파일·타입 검사·이미지 생성은 성공했으나 후속 검증의 `FROM`이 로컬 태그를 외부 레지스트리에서 조회해 실패했다. 생성된 이미지를 보존하고 새로 만든 정지 상태 검증 컨테이너에서 번들·패키지 파일을 읽어 재개 메뉴와 통계 추정 표시, Git 원본 일치를 확인했다. 이미지·UI 재빌드 없이 검증부터 재개했고 실패 로그를 보존했다.
- 281,143,808바이트 이미지 아카이브의 SHA256과 설정·파일시스템 레이어 해시를 기록했다. 이 결과는 실제 운영 호스트에서의 ARM 실행 검증·배포 완료가 아니다. 유휴 확인 뒤 정식 Manager 잠금으로 수신하고 운영 ARM 실행·컨테이너 보존을 검증한 다음 배포한다. 로컬 빌더 한도는 임시 조정 후 원래 2GiB·2코어로 복원했으며 ID·시작 시각은 유지됐다.
- 21:03:24 KST 대전 139,251건까지 누적 5,352,411건, 21:19:31 KST 부산 379,224건까지 누적 5,731,635건을 확인했다. 이후 다음 건물의 준비 COPY가 이어지며 다른 완료 6종은 유지된다. 같은 복구 배치를 계속 관찰한다.

## 2026-10-31 — 대구 복구 반영과 재사용 원천의 시간 기록 기준

- 20:53:39 KST 대구 건물 290,964건까지 반영돼 manifest 누적 5,213,160건·원본 대비 약 48.8%였다. 다른 6종은 그대로이고 다음 도로 구간 COPY·대기 잠금 없음·동일 배치 실행을 확인했다. Wiki에는 확인 시각별 반영 건수 표를 두며 지역의 정확한 종료 시각과 구분한다.
- 복구 배치가 기존 완료 원천과 보존 지역을 재사용하므로 복구 실행 시간을 전량 신규 적재 시간으로 오인하지 않도록 실측 규칙을 명시했다. 최초 시작부터 최종 게시까지의 전체 경과, 복구 배치, 재사용 완료 작업, 이전 실패·취소·수정 대기를 구분하고 종료 전 예상치로 채우지 않는다.
- 병합 소스 `e719f0751d95c3a75cfaa8837fe64001888a2a5d`의 배포 wheel을 로컬 ext4에서 준비하고 Python 169개·Dagster 16개 파일의 소스 해시를 대조했다. 운영 호스트의 이미지 빌드·교체는 실행하지 않았다.

## 2026-10-31 — 경북 복구 반영과 통계 표시 수정 병합

- 20:42:45 KST 건물 manifest는 4,922,196건·마지막 원천 경북으로 전이했다. 추가 1,409,550건은 경북 원본 DBF 건수와 일치하며 다른 6종의 건수·월·갱신 시각은 그대로다. 다음 지역 도로 레이어의 실제 INSERT와 같은 배치의 heartbeat를 확인했다. 건물 원본 대비 약 46.1%이며 전체 단계 완료율로 사용하지 않는다.
- 통계 표시 #618은 최종 CI 5개·변경 검토와 10분 리뷰 대기, 대화·리뷰·인라인 의견 확인 뒤 `e719f0751d95c3a75cfaa8837fe64001888a2a5d`로 병합됐다. UI 단위 286개와 격리 후보 Chromium→Firefox 순차 6개 통과를 보존한다. 실제 운영 화면 적용과 별개이며 #617과 함께 새 이미지 검증·유휴 배포가 남았다.
- 적재 호스트의 높은 부하를 확인해 추가 이미지 빌드는 원천 적재 후로 미뤘다. 유휴 점검은 활동 중 배치를 감지해 배포하지 않았고 컨테이너는 유지됐다. 최종 실제 통계 E2E·성공 원본 촬영과 새 이미지의 복구 구성 재개 계약 검사 절차는 구문 검증만 마쳤다. 실제 DB 완료·최종 검증을 실행한 것으로 세지 않는다.
- Wiki의 보존 지역 18개 레이어 표·기존 원본 58개를 유지하고, 실제 GitHub 본문에 삽입한 48개 화면이 모두 정상 표시되는 것을 확인했다. 다음은 같은 복구 배치의 원천 완료·정합성·정상 게이트·MV·새 릴리스와 전체 실측 시간 검증이다.

## 2026-10-31 — 유실된 전자지도만 복구하고 보존 지역 18개 레이어 대조

- 20:24:05 KST 실제 manifest에서 마지막 건물 원천이 경남이며 누적 3,512,646건임을 확인했다. 강원·경기 보존분 외 1,265,419건이 추가돼 원본 경남 DBF 건수와 일치했고 다음 건물 준비 COPY를 관찰했다. 다른 6종의 건수·월·갱신 시각은 유지됐다. 통계 화면의 추정 수치와 통계 유지관리 시각은 실제 완료·로드 시간으로 사용하지 않는다.
- 복구 원천 구성 재개 #617은 최종 CI 5개·실제 PostGIS 106개(재개 26개, 생략 0개)와 리뷰 10분·대화/리뷰/인라인 의견 점검 후 `da6be3f1c3034d6b5f33578d654410f405494f5b`로 병합됐다. 새 이미지 검증·유휴 배포는 남았고 운영 실행은 유지했다.
- SHP 헤더 수정 #616은 CI 5개·실제 PostGIS 94개(생략 0개)와 리뷰 10분 대기·대화/리뷰/인라인 의견 확인 후 `220b9eefc328e9ba65693e80112e75fbbc292ece`로 병합됐다. 실행 중인 복구 배치는 유지했고 추가 이미지 교체·컨테이너 재시작은 없었다. Wiki 원본 58개와 실제 DB 시작 시각·18개 레이어 대조를 게시했다. 실제 GitHub 화면에서 시간 범위의 `~`가 취소선으로 표시되는 문제도 구분자로 수정해 취소선 0개를 확인했다.
- 실제 DB 배치는 19:06:55 KST, 전자지도 자식은 19:06:56 KST 시작으로 전이했다. 운영 화면의 Chromium→Firefox 각 4항목(취소 상태·같은 복구 실행 진행·변경 원천/미완료 배치 재개 거부)이 순차 통과했다. 실제 409 응답과 검증 전후 원천·배치 식별자 동일성·새 원천 0개를 확인했다. 원본 화면 8개를 SHA256 그대로 매뉴얼에 추가하며 실제 DB 재개 성공과 구분했다.
- 완료 복구점 경로를 묻는 질문에 사용자가 유실 데이터의 신속한 적재를 승인했다. 이미 완료한 다른 원천 6종은 재적재하지 않고, 전자지도만 무결성 확인·파일 준비를 했다. 강원·경기를 제외한 14개 시도의 126개 레이어를 `append`로 정상 전체 배치에 연결했다. 새 원천 자식은 1개이며 정합성·ERROR 차단·MV·릴리스의 표준 순서를 유지한다. 강제 승격은 껐다.
- 새 배치 `batch_50b8d72d98244f9092c6df21584dd46d`와 Dagster `10a6ec78-c4dc-47fc-9cef-5a6da0301590`은 19:03:07 KST 접수됐다. 접수 당시 대기 상태였으므로 DB 로드 시작으로 기록하지 않는다. Dagster 대기는 정상 daemon heartbeat·오류 0개와 STARTING 전이를 읽기 전용으로 대조했다.
- 사용자의 부분 적재 우려를 받아 19:05:07 KST 강원·경기의 9개 레이어씩 총 18개를 실제 DB와 원본 DBF로 다시 대조해 전부 같은 건수를 확인했다. 건물은 각각 595,196건과 1,652,031건이다. 취소 시점에 경남의 도로폭이 99,999건·건물이 0건으로 중단돼 있었다. 미완성 레이어는 별도 백업 표에 복사·건수 검증 후 같은 트랜잭션에서 정리했고, 보존 두 지역과 완료 원천 6종은 유지했다. 사전 검사 조회의 기본 제한 시간 초과는 데이터 변경 전에 발생했으며 해당 트랜잭션의 제한 시간만 늘린 뒤 검사를 통과했다.
- #615의 API·코드 서버·UI를 정식 배포하고 18:26:44 KST Manager healthy·실제 소스 185개 파일·재개 계약을 확인했다. 공용 Dagster·DB·RustFS 수명주기는 유지했다. 운영의 실제 재개 성공과 새 DB 완료는 아직 아니다.
- 대형 SHP 헤더가 파일 전체를 읽는 문제를 회귀 테스트로 실패 재현한 뒤 100바이트 읽기로 수정했다. 전체 백엔드 1,999개 통과·199개 조건부 생략과 Ruff·mypy·의존 방향 검사가 통과했다. 코드 서버의 해당 파일만 원자적으로 교체하고 새 프로세스에서도 제한 읽기를 검증했다. 컨테이너 재시작 없이 적용했으며 소스 PR 반영과 실제 복구 실행 관찰을 이어간다.

## 2026-10-31 — 사용자 지시로 원천 재적재 중지

- 사용자는 새 적재 없이 재개 기능 추가 후 이어가도록 명시했다. 현재 전체 배치 `batch_b2792a89775c40ab80bd3ceca24f19ed`를 관리 API와 동일한 취소 처리로 중지하고 감사 이력을 남겼다. 루트·대기 6개는 17:51:27 KST, 전자지도 자식은 17:53:52 KST 취소됐고 Dagster CANCELED·실행 중 DB 쿼리 0개를 대조했다. 이후 새 원천 적재 요청은 0개다.
- 관리 UI 세션을 재로그인으로 복구했다. 원천 취소 버튼 부재, 외부 Dagster 인증 실패와 내부 콘솔 연결 거부로 정식 취소 처리에 한해 UI 외 경로를 사용했다. 실제 UI의 같은 실행이 취소됨으로 표시되는 것을 확인했다. 취소 요청과 실제 워커 종료 시각을 구분한다.
- 건물 도형 manifest는 부분 적재 2,247,227건·전체 완료 시각 없음으로 바뀌었다. 원래 완료 10,684,220건의 이력만으로 재개하지 않는다. 나머지 완료 원천 6종을 보존하며 기존 적재 후 백업·체크포인트를 조사한다. 등록된 최신 백업은 10월 29일 적재 전 것이고 WAL 아카이브는 꺼져 있으며 현재 클러스터의 Geo DB는 하나다.
- WSL 재시작 뒤 두 호스트의 /32 경로가 사라져 SSH가 실패했다. 현재 기본 경로와 브리지 오선택을 재검증하고 대상 두 경로만 복구했다. Docker 네트워크·공유 서비스는 유지하고 조회를 재실행했다. 다음은 새 UI 이미지 검증·유휴 상태에서 재개 기능 배포와 원천 복구점 확인이다.

## 2026-10-31 — 정합성 재개 기능 병합과 운영 적재 보존

- PR #615는 최신 CI 5개와 10분 리뷰 대기·대화 댓글/리뷰 본문/인라인 의견 확인 뒤 병합됐다. 소스는 `e62ecd52c39f95312c29ac0953ff925b58cdea28`이다. 최신 백엔드 CI 1,997개 통과·200개 조건부 생략과 별도 실제 PostgreSQL 94개 통과·생략 0개(재개 14개)를 구분한다. WSL 관련 43개와 정적 검사, 기존 전체 백엔드 1,998개·Dagster 152개·UI 단위 283개 및 Chromium→Firefox 모의 화면 회귀 14개도 통과했다.
- 먼저 시작해 원천 적재 도중 끝나는 다른 쓰기의 판정 누락을 실제 PostgreSQL 읽기 전용 CTE로 재현하고 종료 시각 대조 뒤 차단을 확인했다. 설치된 이전 API·코드 서버도 새 재개 계약을 실행 전에 거부해 버전 혼재 시 전체 적재를 잘못 시작하지 않음을 확인했다. 읽기 전용 후보 검사에서 옛 실패 배치·현재 실행 배치의 재개를 거부했다.
- 병합 소스로 새 API→코드 서버→UI ARM 이미지를 순서대로 준비한다. API의 소스 169개 파일·의존성·게시 호출·재개 계약 검증이 통과했으며 나머지 이미지는 준비 중이다. 현재 전체 배치가 실행 중이어서 유휴 점검은 배포 대기로 종료했고, 컨테이너 ID·시작 시각은 모두 유지됐다. 기능은 아직 운영 배포 전이다.
- PR #604에 최신 main을 통합하며 일지·재개 가이드·반복 실패 패턴 3개 문서의 양쪽 기록을 모두 보존했다. 기존 원본 화면 50개와 실패·준비·실제 원천 작업 이력을 유지한다. 다음은 이미지 검증·Wiki 적용 상태 갱신과 같은 배치 관찰이다. 원천이 완성되기 전 적재를 취소하거나 코드 서버를 교체하지 않는다.

## 2026-10-31 — 테이블 통계의 추정 건수와 갱신 시각 표시 수정

- 실제 전자지도 복구에서 manifest 건수와 통계 화면 숫자가 다른 것을 확인했다. API 계약은 `row_count_estimated=false`도 확정치가 아니라고 명시하지만, 화면은 이 분기의 추정 표시를 생략했다. 원본·실제 DB 행 수로 강원·경기를 검증한 결과와 통계 추정치를 구분한다.
- 회귀 검사에서 기존 화면의 false·누락 플래그 2개가 실패하고 true 1개가 통과함을 재현했다. 모든 통계 건수를 추정치로 표시하고 통계 갱신과 적재 완료 시각을 구분한 뒤 3개가 통과했다. API 조회·플래그 의미·스키마는 유지했다.
- WSL ext4 UI 단위 286개·lint·타입 검사·빌드를 통과했다. lint의 기존 다른 파일 경고 3개와 React Doctor의 기존 경고 14개는 별도이며 오류 0개·변경 컴포넌트 진단 0개다. 지정 Linux 환경의 격리 후보에서 Chromium→Firefox 순차 6개가 통과했고 생략·실패·운영 변경 요청은 0개였다. CI·리뷰를 이어가며 운영 적재·컨테이너는 유지한다.
- CodeGraph MCP는 Linux 경로의 인덱스를 찾지 못했다. 재초기화하지 않고 Linux CLI sync→status→context→impact로 TableStatsPanel과 관리 테이블 페이지의 영향 범위를 먼저 확인했다.

## 2026-10-31 — 완료 원천과 전자지도 복구 작업으로 구성된 배치의 재개 검증

- 유실 전자지도만 복구한 배치는 원래 완료 원천 6개와 새 SHP 자식 1개가 서로 다른 배치에 속한다. 기존 재개 검사는 원래 배치의 자식만 조회해 새 SHP 완료를 재사용하지 못한다. 복구 배치 ID를 별도로 보존하고 원래 완료 원천·실제 새 복구 작업을 대조하도록 확장했다. 이전 실패·취소 상태와 자식의 부모·실행 ID를 바꾸거나 가짜 완료 작업을 만들지 않는다.
- 동일 매칭·파일·해시·월, 완료 원천의 명시적 재사용 ID, 복구 전 취소 배치와 실제 SHP 실행 시간, 다른 원천 자식의 미실행, 보존·복구 시도 목록의 중복·누락을 확인한다. 원래 첫 원천 시작 이후 다른 쓰기 차단은 유지하고 검증한 원래 작업·취소 작업·새 복구 작업만 이력 대조에서 제외한다. manifest 검증과 SOURCE_STATE 배타 잠금·정상 승격 게이트는 유지한다.
- 실제 PostgreSQL 회귀 12개를 추가해 재개 검사 하한을 26개로 높였다. WSL ext4 전체 백엔드 1,999개·Dagster 152개·Ruff·mypy·의존 방향 검사가 통과했다. 로컬의 조건부 생략 211개에는 새 PostgreSQL 검사 12개도 포함된다. 별도 CI 5개와 실제 PostGIS 106개(재개 26개, 생략 0개)가 통과해 새 검증을 확인했다. 운영 원천 복구 배치는 유지하고 이 변경은 아직 배포하지 않는다.

## 2026-10-31 — SHP 헤더 읽기의 불필요한 전체 파일 I/O 제거

- 전자지도 유실분을 복구하는 과정에서 헤더 판독이 `read_bytes()[:100]`으로 큰 SHP 전체를 읽는 것을 확인했다. 4KiB 입력에서도 무제한 읽기를 거부하는 회귀 테스트로 실패를 재현하고 고정 헤더 100바이트만 읽도록 수정했다. 파일 크기·버전·도형 종류·경계 상자의 기존 해석을 함께 검증한다.
- 수정 후 회귀 1개와 전체 백엔드 1,999개가 통과했고 199개는 환경 조건에 따라 생략됐다. Ruff·mypy·의존 방향 검사도 통과했다. 실제 PostgreSQL 검증의 생략 없는 결과와 CI는 별도로 확인한다.
- 사용자가 허용한 작은 수정으로 코드 서버의 해당 모듈만 원자적으로 교체하고 새 프로세스에서 100바이트 읽기를 검증했다. 컨테이너 ID·시작 시각은 유지했다. 원천 복구 실행과 원본 화면·실측 시간은 PR #604의 운영 매뉴얼에서 이어서 기록한다.

## 2026-10-31 — 완료 원천 재사용과 정합성 단계 재개 기능

- 최종 검토에서 대상 배치보다 먼저 시작해 원천 적재 도중 종료한 다른 쓰기가 시작 시각 비교만으로 누락됨을 실제 PostgreSQL의 읽기 전용 CTE로 재현했다. 종료 시각도 첫 원천 시작과 대조하도록 최소 수정하고 실제 DB 회귀의 두 시작 구간을 매개변수화했다. 필수 재개 검사 하한은 14개다. 직전 소스의 CI 5개·실제 PostgreSQL 93개(생략 0개)는 통과했으며 수정 후 다시 확인한다.
- 리뷰 중 첫 원천과 마지막 원천 사이에 다른 쓰기가 끼어든 경우도 거부하도록 검사 구간을 넓혔다. 실패한 도형 부분 변경이 manifest를 남기지 않았어도 이력으로 차단한다. 실제 DB 회귀를 추가해 재개 검사 하한은 13개다. 별도 Linux UI 후보의 Chromium·Firefox 14개는 순차 통과했으며 backend를 격리한 모의 API 검증으로 운영 DB 완료와 구분한다.
- 첫 실제 PostGIS CI는 91개 중 90개 통과·1개 실패·생략 0개였다. 새 테스트의 JSON 리터럴 `:true`를 SQLAlchemy가 바인드 변수로 해석한 문제를 JSONB 매개변수로 수정했다. 새 이력 조회의 부모 인덱스 EXPLAIN 검증도 추가해 재개 검사 하한을 12개로 올린다. 실패한 CI를 보존하고 수정 후 실제 DB 검증을 다시 통과해야 머지한다.
- 사용자 요청으로 전체 배치의 정합성 재개를 구현했다. 새 요청 필드와 UI 실행 방식, 완료 원천의 식별자·해시·기준월·작업 상태·manifest 대조, 실행 직전 재검증과 새 정합성·MV 배치를 연결했다. 과거 실패·원천 자식은 보존하고 재개와 원천 배치 ID를 별도로 기록한다. 원천 적재 자식을 새로 만들거나 가짜 완료 자식으로 복제하지 않는다.
- 표준 API·CLI 원천 쓰기는 SOURCE_STATE 공유 잠금을, 재개는 정합성부터 게시까지 배타 잠금을 사용한다. 기존 원천별 병렬 잠금을 보존하고, 이후 원천 작업·부분 적재·동시 실행·강제 승격이 있는 재개를 거부한다. 실제 전자지도 재적재가 테이블을 비우는 점을 확인했으므로 현재 적재를 중지해 이전 완료 이력만 재사용하지 않는다.
- CodeGraph MCP가 Linux 인덱스를 찾지 못해 Linux CLI sync/status/context/impact로 영향도를 확인했다. 관련 백엔드 92개·UI 단위 13개, mypy 169파일·의존 방향 검사가 통과했다. 공통 실행 본문을 옮겨 깨진 기존 소스 검사 2개는 새 공통 본문을 검사하도록 수정했다. 실제 PostgreSQL의 재사용·부분/변경 원천 거부·반복 재개 이력·잠금 검사 11개를 필수 CI 목록과 생략 금지 하한에 추가했다.
- ADR-074·운영 런북·변경 기록과 OpenAPI/생성 타입을 갱신한다. 전체 게이트·실제 두 브라우저 UI·CI·머지·새 이미지 배포는 검증 중이다. 실행 중인 운영 코드 서버와 DB/RustFS 수명주기는 변경하지 않았다.

## 2026-10-31 — 재구축 준비 완료·새 전체 적재 시작과 로그인 복구 검증

- 원천 재적재 이유를 코드로 재확인했다. 전체 배치는 원천→정합성→MV를 한 실행 본문에서 처리하고 완료 자식의 재인수를 거부한다. 개별 정합성 UI는 기존 실패 배치 식별자를 전달하지 않으며 독립 MV API는 기본적으로 manual_rebuild를 기록한다. 기존 원천에 격리 정책을 적용하는 것은 가능하지만 실패한 전체 배치의 정합성 게이트·매칭·게시를 이어가는 UI 재개 경로가 없어 사용자 지시의 처음부터 재실행을 사용했다. 이 제약과 약 20시간의 원천 반복 비용을 매뉴얼에 명시했다.
- 새 준비 `job_78d60f36940645ee8fe6eec7964edcc0`은 15:20:38~15:45:10 KST에 완료됐다. DB 원시 시각 차는 1,471.901845초이며 매뉴얼에는 24분 32초로 기록했다. Dagster 실행도 SUCCESS다.
- 새 전체 배치 `batch_b2792a89775c40ab80bd3ceca24f19ed`, Dagster `dacf5c3b-28bd-4a24-bcd6-6d8153e35a52`의 DB 시작은 15:47:51 KST다. 첫 전자지도는 15:47:52부터 실행 중이고 나머지 6개는 대기다. 실행의 실제 48시간 상한을 확인했으며 전체 성공 시간은 종료 전 미확정으로 유지한다.
- 실제 UI 로그아웃·재로그인 뒤 같은 배치와 실행으로 복구하는 검증을 통과했다. 관찰 전용 전환 전후 적재와 heartbeat가 유지됐고 워크플로 변경 요청은 0개다. 원본 실행 목록·상세 2개를 SHA256 동일성 확인 후 매뉴얼에 추가했다. 준비·새 DB 배치·과거 실패 시간을 구분하고 UI의 Dagster 시작과 DB 워커 시작 차이도 설명했다.
- 다음은 동일 배치의 순차 원천·정합성·판정 이력·MV·새 릴리스·최종 실제 UI와 전체 소요 시간 검증이다. 실행 중 코드 서버를 재생성하거나 재구축을 중복 제출하지 않는다. PR #604는 초안으로 유지한다.

## 2026-10-31 — 격리 이미지 배포·두 브라우저 검증 뒤 같은 원천 재실행

- 새 준비의 DB 기록상 실제 시작은 15:20:38 KST이며 원천 무결성 검증 `rebuild_integrity_gate`가 진행 중이다. 요청 대기·준비와 아직 생성 전인 하위 DB 적재를 구분해 시간 표에 기록했다.
- 전역 잠금 해제 뒤 전체 사전 점검을 다시 통과하고 정식 잠금 안에서 0030 주소 인덱스와 0031 판정 이력을 적용했다. 새 API·코드 서버를 교체한 뒤 14:59:30 KST Manager 검증은 healthy였다. UI·공용 Dagster 웹서버·daemon의 ID·시작 시각은 보존됐고 DB/RustFS 수명주기는 변경하지 않았다. 실행 중인 두 컨테이너에서도 병합 소스 169개+16개 파일·의존성·게시 호출·캐시 권한을 검증했다.
- 지정 Linux 환경에서 Chromium의 새 로그인·잘못된 로그인 차단·보호 조회와 실제 Geocode/Reverse·건물 도형·지도 worker·VWorld 타일을 통과했다. Firefox는 WebGL2 미지원 환경으로 처음 실패했으나 Xvfb·Mesa 렌더러에서 기능 검증 후 Firefox 단계만 재실행해 통과했다. 성공 4개·실패 1개 원본 화면을 보존했다. 이 결과는 기존 서빙 버전에서의 코드 회귀이며 전체 DB 갱신 완료가 아니다.
- UI 세션의 브라우저 식별 검증 때문에 Firefox 세션을 Chromium에서 재사용한 첫 제출 준비 조회가 401이었다. 브라우저별 상태를 구분하고 같은 Firefox로 이어갔다. 제품 인증을 완화하거나 식별값을 위조하지 않았으며, 이 실패에는 DB 재구축 요청이 없었다.
- 새 준비 `job_78d60f36940645ee8fe6eec7964edcc0`은 15:17 KST 실제 UI에서 같은 매칭 세트로 접수됐고 `forced_promotion=false`다. Dagster `7e8e871e-c002-47d6-8c2e-4f5bbfce3151`의 시작·진행도 실제 UI에서 확인했다. 원천 업로드·첫 실패 이력을 보존하며 중간 적재 재개 미지원으로 준비·적재부터 새로 실행한다. 요청 접수 원본 2개도 추가했다.
- 다음 작업은 같은 준비와 하위 새 배치를 중복 제출 없이 관찰하고 정합성·실제 격리/대체/좌표 미제공·MV·새 릴리스·새 버전 실제 UI·전체 DB 실측 시간까지 검증하는 것이다. 새 준비와 새 DB 적재 시간은 이전 실패 27시간 49분 5초와 구분한다. PR #604는 최종 검증까지 초안으로 유지한다.

## 2026-10-31 — 격리 이미지 검증과 배포 잠금 대기

- #614는 CI 5개·실제 PostGIS 80개 통과, 리뷰 대기와 세 의견 표면 점검 뒤 머지됐다. 병합 소스 `991068d7225b68a233e840d9a996904836f28719`의 새 ARM API·코드 서버 이미지에서 소스 169개+16개 파일 해시, 불변 기반 레이어·의존성 버전, Common 고정 커밋과 Dagster 17개 핀, 게시 호출 계약·48시간 상한·캐시 쓰기를 검증했다. 변경 없는 의존성은 검증된 런타임을 보존하고 병합 소스 wheel을 새 이미지에 설치했다.
- 배포는 다른 Manager 변경 작업의 전역 잠금 때문에 아무것도 변경하기 전에 종료됐다. 첫 실패 로그를 보존하고, 이 잠금 실패에만 재시도하며 실제 변경 전 전체 사전 점검과 정식 잠금을 다시 획득하는 대기를 시작했다. 다른 배포 실패나 부분 마이그레이션을 자동 재실행하지 않는다. 새 이미지 운영 교체·0030/0031·새 배치·서빙 승격은 아직 미실행이다.
- 약 179~181km 원천 오류 3개 주소의 NAVI 후보 4개가 같은 주소·기준월이며 건물·기대 우편구역·읍면동 경계 안에 있음을 읽기 전용으로 확인했다. 전체 판정·실제 서빙 대체와 구분해 매뉴얼에 기록했다.
- WSL Docker 브리지의 실제 LAN 대역 중복이 SSH 경로 오류의 원인이었다. 원래 기본 게이트웨이를 검증하고 작업 대상 두 호스트에만 /32 경로를 추가해 운영·지정 Linux E2E 접속을 복구했다. Docker 네트워크와 다른 서비스는 변경하지 않았다. Windows fallback 로그인 화면 사전 점검은 두 브라우저에서 통과했지만 Linux 접속이 복구돼 배포 E2E는 Linux에서 진행한다. 사전 점검 명령은 `node artifacts/202610-live-ui/windows_browser_preflight.mjs`였으며 전체 배포 회귀 통과로 세지 않는다.
- 이전 소스의 불필요해진 이미지 빌드는 소유 프로세스 그룹과 자식 명령을 확인한 뒤 해당 그룹에만 SIGINT를 보내 정리했다. 사용 중인 API 기반 이미지와 실제 운영·공유 컨테이너는 보존했다. 후속 실제 UI·재구축·전체 DB 소요 시간·Wiki 정산이 남았다.

## 2026-10-31 — 좌표 판정 ID의 MV·릴리스 호출 경계 수정

- 좌표 격리 PR #613은 CI 5개와 실제 PostGIS 80개(새 정책 13개 포함, 건너뜀 0개)를 통과해 머지했다. 운영 배포 전 호출 계약을 다시 확인하다가 `serving_quality_run_id`가 지원하지 않는 릴리스 기록 함수까지 전달되는 오류를 발견했다. 운영 컨테이너와 DB에는 아직 새 코드를 적용하지 않았다.
- 실제 `AdminRepository` 메서드 시그니처를 적용한 회귀에서 판정 ID가 있는 경우 `TypeError`를 재현했다. ID는 MV 생성에만 전달하고 게시 소유권 검사는 두 단계에 모두 전달하도록 최소 수정한다. 판정 ID가 없는 기존 경로도 함께 검증한다.
- 수정 전 회귀는 1개 실패·1개 통과였고, 수정 후 관련 21개와 전체 백엔드 1,990개가 통과했다(185개 건너뜀). Ruff·mypy 169파일·의존 방향·OpenAPI 검사도 통과했다.
- 지정 Linux 브라우저 호스트 SSH가 `No route to host`로 접속되지 않았다. 실제 UI 제어 연결은 세션 초기화 후 복구했다. 두 브라우저 배포 회귀는 지정 Linux 환경 재확인 후 불가능하면 ADR-065의 Windows Playwright fallback 사유와 명령을 기록하고 진행한다.

## 2026-10-31 — 확정된 격리 방침과 원천 행 수 대조를 Wiki에 반영

- 사용자의 1번 선택으로 원천 보존·서빙 격리·검증된 대체 후 정상 승격 방침이 확정됐다. 정정 원천·운영 예외 회신 대기 문구를 현재 상태에서 제거하고, 대체 조건과 좌표 미제공·원천 위반·서빙 오류의 구분을 매뉴얼에 기록한다. 실제 대체·격리 건수와 신규 승격은 미확정으로 남긴다.
- 위치정보요약 원본 전수 집계의 물리 입력 6,424,765행·좌표 누락 14,079행·처리 6,410,686행·중복 자연키 3행·실제 저장 6,410,683행을 구분했다. 기존 실패 보고서 C10도 집계 대상 7개 테이블과 적재 작업 7종을 구분했다.
- 원본 스크린샷 41개와 실패 시도 실측 27시간 49분 5초, 원천 7개 19시간 53분 9초를 보존한다. #613의 실제 DB CI 통과와 운영 배포 전 발견한 게시 호출 오류의 #614 검증을 현재 상태에 반영한다.

## 2026-10-31 — 원천 좌표 보존·서빙 격리와 검증된 대체 좌표

- 두 번째 CI는 스키마 왕복 뒤 실제 DB 회귀 80개를 실행해 69개 통과·11개 실패였다. 새 회귀의 NAVI INSERT에서 부번 값 하나가 빠졌고, MV 정의를 SELECT로 추출할 때 `WITH DATA`가 남은 테스트 입력·실행문 문제를 수정해 재실행한다. 기존 회귀와 원본 보존·미격리 차단을 검증한 새 회귀 2개는 통과했다.
- 첫 CI는 백엔드·프론트·Dagster·OpenAPI 4개가 통과했으나 실제 DB 테스트 전 스키마 downgrade에서 격리 테이블을 참조하는 MV 의존성으로 실패했다. 0031의 downgrade를 서빙 MV와 판정 이력을 남기는 비파괴 방식으로 수정한다. 미실행 회귀를 통과로 기록하지 않는다.
- 사용자는 상세 선택지 중 1번인 불량 좌표 격리·검증된 대체 좌표 적용 후 정상 승격을 선택했다. 예외 승격을 허용한 것이 아니며 `forced_promotion`은 사용하지 않는다. 기존 원천 7개 완료·정합성 ERROR·MV 미실행 이력은 그대로 보존한다.
- 원천 좌표·파일·기준월·식별자를 보존하고, 판정별 격리·대체 출처를 저장하는 두 테이블과 마이그레이션 0031을 추가했다. 원천 우선순위로 선택될 좌표를 검사하며 검증된 같은 주소·월의 NAVI 중심점이 없으면 해당 주소의 서빙 좌표는 NULL로 둔다. 입력 manifest 변경 시 재판정하고 이전 이력을 보존한다. ADR-073에 범위와 한계를 기록했다.
- 정합성 C4·C6·C7은 실제 서빙과 같은 격리·대체 좌표를 검사한다. 원본 위반은 WARN과 격리·대체·좌표 미제공 수로 남기고 미격리 서빙 오류는 계속 ERROR다. 정본에 연결되지 않는 원천 도형은 보존하고 일반 건물 도형 조회에서 제외하며 C2의 미격리 오류는 차단한다. 거리 50m/500m와 경계 포함 기준은 바꾸지 않는다.
- 실제 PostGIS 회귀 13개를 필수 CI에 추가했다. 수정 전 약 181km 원본 선택을 재현하고 검증된 대체·대체 부재·다른 월/주소/법정동·도형 밖·경계 포함·원천 보존·재판정·미격리 오류 차단을 확인한다. 로컬 전체 백엔드는 1,988개 통과·185개 건너뜀이고 Ruff·mypy 169파일·의존 방향·OpenAPI 검사는 통과했다. 로컬에 폐기 가능한 PostgreSQL 접속이 없어 실 DB 회귀는 CI 확인이 남아 있다.
- CodeGraph MCP는 Windows 측에서 Linux 정본 경로를 찾지 못해 Linux CLI의 sync→status→context/impact로 먼저 영향 범위를 확인했다. Dagster 검증 가상환경의 editable 경로가 이전 테스트 미러를 가리키는 것을 확인해 현재 미러의 두 src 경로를 명시한 재실행에서 Dagster 150개를 통과했다. 이 경로 문제를 제품 코드 변경으로 처리하지 않는다.
- 배포 전 필수인 Manager #575의 코드 서버 공용 Dagster 주소 선언을 13:10:15 KST에 정본 2개 파일과 호스트 Compose에 반영했다. Manager 전역 변경 잠금·원본 해시·해석된 설정의 URL 한 항목 차이·실행 중 컨테이너 ID/시작 시각 보존을 검증했다. Geo 코드 이미지 교체·0030/0031 마이그레이션·새 전체 적재·정상 승격은 아직 실행하지 않았다.
- 다음 작업은 실 DB CI와 리뷰를 마치고 수정 이미지를 배포해 실제 UI 회귀를 검증한 뒤, 지원되는 UI 재개 경로에서 전체 적재·정합성·MV·새 릴리스·실측 시간·GitHub Wiki를 완료하는 것이다.

## 2026-10-31 — 원천 오류 대조와 정식 이미지 준비

- PR #611·#612는 CI 5개와 리뷰 대기·세 표면 점검 후 머지됐다. #611은 운영 코드 서버 3개 파일에 반영·새 import·컨테이너 및 이미지 보존을 검증했다. #612는 머지 커밋 202c1c3bbc80c9b82b8f3bf4297ca51917cc2d3e의 정식 ARM API→코드 서버 직렬 빌드 중이며 아직 교체·마이그레이션을 실행하지 않았다.
- 실제 DB의 마이그레이션 버전은 0029_t325a_data_fingerprint다. 새 인덱스 0030과 이미지의 소스·버전·권한 검증, 실제 두 브라우저 주소·도형·로그인 회귀를 준비했다. 현재 배치는 여전히 정합성 ERROR 종료 상태이며 새 서빙 릴리스는 없다.
- 원본 좌표 대조 5표본은 모두 DB와 같고 그중 3개는 건물 도형에서 약 179~181km 떨어져 있다. 같은 주소·월의 내비게이션 중심점 4개는 모두 대응 건물 도형 내부이나 보정에 사용하지 않았다. 원천 품질 오류의 정정 또는 운영 예외 기준을 확정하기 전 신규 승격하지 않는다.
- 공용 Manager 잠금은 다른 Transport UI 빌드가 보유 중이다. 잠금을 해제하거나 해당 작업을 중단하지 않았다. Geo 작업자의 공용 주소는 내부 설정 파일에만 있어, 머지된 Manager #575 선언과 실제 호스트 Compose의 명시 설정을 검증·반영한 뒤 이미지 교체한다. 원천 7개 완료·실패한 전체 시도 27시간 49분 5초·정합성 7시간 55분 54초와 원본 화면은 Wiki에 보존한다.

## 2026-10-31 — 건물 도형의 소재지 시군구 주소 연결

- 원천 7개는 완료됐으나 batch_977f870ebfd54b68a4199b96a07523eb는 10:19:33 KST 정합성 ERROR로 종료됐다. MV·새 릴리스는 미실행이며 실패한 시도 실측은 27시간 49분 5초다. 문서 PR #604와 실제 GitHub Wiki에 실패 이력·정합성 결과·원본 화면·시간을 반영했다.
- 주소 연결 선행·읍면동 비교·위치정보요약 재적재의 이전 연결 제거는 PR #611로 머지했다. CI 5개와 리뷰 대기 뒤 11:11:57 KST에 운영 코드 서버 3개 파일을 적용하고 원본 해시·새 import·이미지 및 컨테이너 보존을 검증했다. 실행 중인 Geo 작업·Dagster 실행은 없었다.
- C2 실제 표본에서 한글 도로 코드 112004103113과 도형의 111404103113을 확인했다. 원본 한글 ZIP도 같은 값을 제공한다. 기존 도로 코드 일치에 소재지 sig_cd와 rn_cd 조합 일치를 추가하고 법정동 10자리·건물구분·번호 조건은 보존한다. C1·C2·C4·C5, 품질 CSV와 건물 도형 조회를 같은 기준으로 맞춘다. 기존 원본 코드·물리 관리번호·조회도 보존한다.
- ADR-072와 인덱스 마이그레이션 0030을 추가했다. 소재지 코드 식의 B-tree 인덱스는 쓰기가 없는 유지보수 구간에 만들고 API 읽기를 유지한다. 기존 인덱스는 제거하지 않는다. 회귀는 수정 전 실패·수정 후 관련 5개 통과이며 전체 백엔드 1,977개 통과·172개 건너뜀, mypy 168파일·의존 방향 검사를 통과했다. 실제 PostgreSQL의 원본 코드 보존·양쪽 코드 조회·다른 법정동 제외·C2 CSV 정합성은 CI에서 필수 실행한다.
- 원본 자체의 큰 좌표 이상치 3건은 ZIP과 DB 좌표가 일치한다. 같은 주소·기준월 내비게이션 중심점은 모두 해당 건물 도형 안에 있으나 대체 적용하지 않았다. 우편번호·읍면동 경계 위반 표본은 경계에서 약 0.26~10.16m였다. 품질 임계값을 완화하거나 강제 승격하지 않았다.
- 다음 작업은 PostgreSQL CI와 리뷰 후 도형 연결 수정을 정식 이미지로 반영하고, 원천 품질 문제를 해결해 정합성부터 가능한 재개 경로로 실제 UI 검증을 이어가는 것이다. 현재 전체 DB 갱신은 미완료다.

## 2026-10-31 — 정합성 전 주소 연결과 읍면동 코드 해소 수정

- 실제 전국 배치의 C3 미해소 표본 5개에서 도로·건물번호·우편번호가 같지만 위치정보요약의 읍면동 끝 00과 한글 주소의 상세 리 코드가 달라 전체 10자리 비교로 연결을 놓치는 문제를 확인했다. 원본 10자리는 유지하고 후처리의 읍면동 앞 8자리 비교를 위치정보요약·내비게이션 출입구에 적용했다. NULL 건물번호 비교와 우편번호 조건은 유지한다.
- 배치 경로는 연결 해소를 MV 단계에만 호출해 정합성 검사 시점에 연결이 빠졌다. 검사 직전에 연결을 수행하고 실패하면 보고서를 만들지 않는다. 순서·오류 전파 회귀 2개는 수정 전 실패했고 수정 후 관련 22개가 통과했다. 위치정보요약 upsert는 원본에 없는 이전 파생 관리번호를 비운다.
- WSL ext4 전체 백엔드 1,975개 통과·171개 건너뜀, Ruff·mypy 168파일·의존 방향 검사 통과다. 실제 PostgreSQL의 임시 테이블 주소 연결 회귀와 기존 전체분 upsert 회귀를 CI에서 필수 실행하며 로컬에는 별도 테스트 DB가 없어 실 DB 회귀는 아직 미검증이다. 운영 원천 데이터는 이 변경으로 아직 갱신하지 않았다.
- 다음 작업은 PostgreSQL CI·Dagster 검사·리뷰 후 반영하고, C2 도로 코드 차이와 원본 자체의 큰 좌표 이상치를 해결한 뒤 재개하는 것이다. 원천 7개 완료와 전체 배치 실패 이력을 보존하고 강제 승격하지 않는다.

## 2026-10-31 — 정합성 ERROR로 배치 종료, 원천 완료 기록 보존

- 원천 7개 완료 뒤 정합성 10개 실행이 끝났으나 최종 ERROR로 10:19:33 KST에 전체 배치가 실패했다. MV·새 릴리스는 미실행이다. 정합성 작업 실측 7시간 55분 54초, 실패한 전체 시도 27시간 49분 5초를 성공한 갱신 시간과 구분해 기록했다. 실제 오류 화면 원본 3개를 추가했다.
- 읍면동/리 코드 일치 조건의 미연결과 정합성 전 주소 연결 누락을 재현했다. C2 표본 도로 코드 앞자리 차이와 C4 약 181km 거리 표본은 추가 원천 대조 대상이다. 아직 수정·재검증 완료가 아니다.
- 다음 작업은 원인별 수정·회귀 검증 후 완료된 원천을 보존하는 후속 재개 경로를 확인하고 실제 UI로 이어가는 것이다. 오류를 강제 승격하지 않고 실패 이력을 보존한다. PR #604는 최종 결과까지 초안으로 유지한다.

## 2026-10-31 — 24시간 경과 뒤 동일 실행 유지 검증

- 06:30:57 KST의 공식 Dagster 조회에서 같은 실행의 경과 86,458초·STARTED·48시간 상한을 확인했고 06:31:26 KST 실제 UI 원본에서도 같은 배치·24시간 경과·상한을 대조했다. 원격·로컬·문서 복사의 SHA256이 일치하며 이미지를 수정하지 않았다.
- 매뉴얼에 대표 출입구의 같은 기준월 조건과 실측 시간 표시·반올림 차이를 명시했다. 원천 7개는 완료됐고 C5가 계속 실행 중이다. 정합성 판정·MV·새 릴리스·최종 실제 UI·전체 시간 확정은 아직 남아 있다.

## 2026-10-31 — 실행 상한 성공 화면과 Wiki 절차 갱신

- 전국 전체분 48시간 상한의 재발 방지 [PR #610](https://github.com/digitie/kor-travel-geo/pull/610)은 CI 5개·10분 리뷰 확인 뒤 머지됐다. 문서 브랜치에 main을 합치며 양쪽 원천 진행 기록을 모두 보존했다. 실제 태그 값과 진행 상태가 표시된 원본 화면을 캡처·시각 확인했고 동일 SHA256 원본으로 매뉴얼에 추가했다.
- 자동 종료 상한과 실제 DB 소요 시간을 구분하고 같은 실행의 상태·시작 시각 보존 검증과 다음 이미지에 필요한 수정 범위를 기록했다. 현재 원천 7개는 완료됐고 정합성 후속 검사는 진행 중이며 전체 완료 검증·MV·최종 실제 UI와 전체 시간 확정은 계속 남아 있다.

## 2026-10-31 — 전국 전체분 48시간 상한과 같은 실행 유지

- 이번 원천 7개·핵심 파일 51개는 19시간 53분에 적재됐고 정합성 공간 검사까지 이어져 전체 배치가 22시간에 가까워졌다. 24시간 자동 종료로 정상 작업을 잃지 않도록 04:31:50 KST에 현재 Dagster 실행 `89859e48-4871-4af6-81d9-9b73d9484f14`의 `dagster/max_runtime`만 86,400초에서 172,800초로 늘렸다. 공식 instance API 결과·GraphQL·실제 UI에서 같은 실행·시작 시각·다른 태그·진행 상태 보존을 확인했고 원본 성공 화면을 보관했다.
- 적용 전 실제 Dagster 1.13.24의 인메모리 경계 5건과 독립 임시 instance의 STARTED 상태·다른 태그 보존 검증을 통과했다. 공유 서비스·이미지·데이터 적재 실행을 재시작하지 않은 설정 보정이다. 재발 방지는 최종 태그를 결정하는 `policy_for_job`에서 전국 전체분만 48시간으로 반영했고 개별 원천·복원 24시간과 비멱등 작업의 재시도 금지를 보존했다.
- 올바른 고정 SDK·전용 Linux 환경에서 기존 24시간 정의의 회귀 실패를 확인한 뒤 정책 수정으로 관련 2개와 Dagster 전체 150개가 통과했다. 백엔드 1,973개 통과·170개 건너뜀, Ruff·백엔드 mypy 168파일·의존 방향 검사도 통과했다. 추가 Dagster strict 검사의 13개 미타입 진단은 main 원본과 동일하며 새 진단은 0개다. 기존 SDK·decorator 타입 보강은 이 실행 상한 변경에 섞지 않았다.
- 정합성 C4는 실행을 마치고 후속 검사가 진행 중이다. 전체 정합성 판정·MV·새 릴리스·최종 실제 UI와 전체 DB 실측 시간 확정은 아직 남았으며 원천 완료를 전체 배치 완료로 세지 않는다.

## 2026-10-31 — 원천 7개 완료와 정합성 검사 시작

- 마지막 구역 도형은 02:15:23.377575~02:23:38.906949 KST, 495.529374초(약 8분 16초)에 완료됐다. 적재 기록 24,204건·202610은 원본 16개 DBF 헤더의 전수 합계와 일치했다. 원천 적재 7개·핵심 파일 51개 처리가 끝났으며 정합성 `job_81f5fbef2eeb4e16841b3911c346f7f6`는 02:23:39.424842 KST에 시작됐다.
- 실제 UI도 원천 7개 완료·정합성 실행을 확인했다. 원본 실행 목록을 시각 확인하고 같은 SHA256으로 보존해 실측 표·현재 상태와 함께 매뉴얼에 추가했다. 정합성·MV·새 릴리스·최종 실제 UI 검증·전체 시간 확정은 아직 남았다. 원천 완료를 전체 배치 완료로 세지 않는다.

## 2026-10-31 — 관련 지번 완료와 마지막 구역 도형 적재

- 관련 지번은 01:34:18.973122~02:15:22.678041 KST, 2,463.704919초(약 41분 4초)에 완료됐다. 적재 기록은 1,770,572건·202609다. 구역 도형은 02:15:23.377575 KST에 이어서 시작했다.
- 실제 UI도 원천 6개 완료·구역 도형 실행을 확인했다. 원본 실행 목록을 시각 검수하고 동일 SHA256으로 보존해 매뉴얼에 추가했다. 한글 ZIP의 두 작업이 끝나 핵심 51개 중 35개를 처리했고 구역 ZIP 16개가 남았다. 정합성·MV·새 릴리스·최종 실제 UI와 전체 시간 확정은 계속 진행한다.

## 2026-10-31 — 한글 주소 완료와 관련 지번 적재 전환

- 한글 주소는 2026-10-30 21:56:18.107406~2026-10-31 01:34:18.784520 KST, 13,080.677114초(약 3시간 38분 1초)에 완료됐다. 적재 기록은 6,424,765건·202609다. 같은 한글 ZIP의 관련 지번은 01:34:18.973122 KST에 이어서 시작됐다.
- 실제 UI도 원천 5개 완료·관련 지번 실행을 확인했다. 원본 실행 목록을 시각 검수하고 복사 전후 SHA256 일치를 확인해 매뉴얼에 추가했다. 파일 재사용과 작업 수를 구분하고 실측 표·현재 상태를 갱신했다. 구역 도형·정합성·MV·새 릴리스·최종 실제 UI 검증과 전체 시간 확정은 아직 남았다.

## 2026-10-30 — 출입구 완료와 한글 주소 적재 전환

- 출입구는 19:58:34.967862~21:56:17.733476 KST, 1시간 57분 43초에 완료됐다. 원본 물리 입력 6,422,987행과 구분해 처리·반영 기록이 모두 6,411,242행·202610임을 확인했다. 한글 주소는 같은 배치에서 21:56:18.107406 KST에 시작됐다.
- 실제 UI 관찰에서도 원천 4개 완료·한글 주소 실행을 확인했다. 원본 실행 목록을 시각 확인하고 같은 SHA256으로 보존했으며, 매뉴얼의 현재 상태·34개 완료/17개 잔여와 실측 표를 갱신했다. 한글 ZIP은 주소·관련 지번 두 작업에서 재사용한다. 전체 배치·후속 원천·정합성·MV·최종 서빙 검증은 진행 중이다.
- 출입구 원본의 좌표 조건을 다시 전수 집계해 좌표 누락 11,745행을 제외한 유효 6,411,242행이 처리·반영 기록과 일치함을 확인했다. 원본 파일과 DB는 이 대조 과정에서 변경하지 않았다.

## 2026-10-30 — 출입구 원본 입력 행수 확인

- 네 번째 원천인 출입구 16개 ZIP의 RNENTDATA TXT를 읽기 전용으로 전수 집계해 물리 입력 6,422,987행을 확인했다. 좌표 제외와 키 중복 정리 전 입력 수치임을 매뉴얼에 명시했다. 본 테이블 반영이 진행 중이므로 최종 DB 행 수와 종료 시간은 완료 후 대조한다.

## 2026-10-30 — 내비게이션 완료와 출입구 적재 전환

- 내비게이션은 15:28:20.710218~19:58:34.789571 KST, 4시간 30분 14초에 완료됐다. 중심점 적재 기록은 10,683,827건·202609이며 중심점과 내비게이션 출입구를 같은 트랜잭션에서 반영했다. 도로명주소 출입구는 19:58:34.967862 KST에 이어서 시작됐다.
- 실제 UI 관찰도 원천 3개 완료·출입구 실행을 확인했다. 원본 실행 목록 화면을 시각 확인하고 동일 SHA256으로 보존했으며 매뉴얼의 현재 상태·18개 완료/33개 잔여·실측 표를 갱신했다. 전체 DB 배치·후속 원천·정합성·MV·새 서빙 검증은 계속 진행 중이다.

## 2026-10-30 — GitHub Wiki 실제 게시와 원천 적재 유지

- 사용자가 Wiki Home을 초기화한 뒤 기존 내용을 보존하고 [202610 원천 갱신 매뉴얼](https://github.com/digitie/kor-travel-geo/wiki/202610-Geo-DB-%EC%97%85%EB%8D%B0%EC%9D%B4%ED%8A%B8)과 탐색 메뉴를 게시했다. 원본 스크린샷 31개는 복사 전후 SHA256이 모두 같고 전체 스테이징 변경·비밀값 검사를 통과했다. 실제 GitHub Wiki에서 본문·메뉴와 삽입 이미지 27개의 정상 로딩을 확인했다. 직접 열기 링크의 원본도 같은 Wiki 저장소에 보존했다.
- 첫머리의 오래된 파일 준비 안내를 18:35 KST의 실제 원천 2/7 완료·내비게이션 중심점 반영 중으로 바로잡았다. DB의 같은 배치와 정상 작업 신호를 유지하며 잠금 대기 없이 반영 중임을 확인했다. Wiki 게시 완료를 DB 적재 완료로 세지 않는다. 전체 실측 시간·새 릴리스·최종 UI 검증은 배치 종료 후 갱신한다.

## 2026-10-30 — 위치정보요약 완료와 내비게이션 전환

- 위치정보요약은 13:34:26.955603~15:28:20.517058 KST, 1시간 53분 54초에 완료됐다. 적재 기록은 6,410,686건·202609이며 COPY·이전 키 정리·본 테이블 반영을 마쳤다. 내비게이션 `job_08af2a85066d4b99847bc4dbf1de2a3b`는 15:28:20.710218 KST에 시작됐다. 실제 UI 관찰 기록도 원천 2개 완료와 다음 원천 실행을 확인했고, 원본 화면·실측 표·진행 상태를 Wiki에 반영했다. 전체 DB 배치·정합성·MV·최종 서빙 검증은 계속 진행 중이다.

## 2026-10-30 — 전자지도 첫 원천 완료와 위치정보요약 전환

- 전자지도 `job_b394d22f53cd4cfea0faf6553b0a013e`가 06:30:29.480092~13:34:26.786165 KST에 완료됐다. 실측은 7시간 3분 57초이고 건물 10,684,220건은 16개 DBF 헤더와 일치한다. 같은 배치의 위치정보요약은 13:34:26.955603 KST에 시작했다. 실제 대기 payload도 원천 7개 모두 전체분 교체와 행 수 제한 없음으로 확인했다. Wiki의 단계 상태·실측 표와 원본 실행 목록을 갱신했다. 전체 DB 배치·정합성·MV·새 서빙 검증은 아직 남았다.

## 2026-10-30 — 같은 실행의 실제 UI 복구와 두 브라우저 시간 대조

- 장시간 관찰 연결과 별개로 같은 Dagster 실행을 실제 UI에서 열고 로그아웃·재로그인 뒤 배치·원천 자식 7개를 재확인했다. 이 복구 브라우저에서는 적재·취소 요청이 0개였다. 원본 실행 목록 화면과 복구 절차를 Wiki 초안에 추가했다.
- 이벤트 시간 PR #609는 Linux 후보 UI의 chromium·firefox 두 프로젝트에서 실제 운영 응답과 UTC 표시를 대조한 E2E 2개, CI 5개·10분 리뷰 대기 뒤 머지됐다. 후보 API 직접 연결의 신뢰 프록시 거부는 기존 로컬 터널 경로로 바로잡았고, 중복 날짜가 있는 시작 시각은 해당 필드를 명확히 지정해 검증했다. 후보 프로세스는 검증 뒤 경로를 확인하고 종료했다.
- 머지 소스로 정식 UI 이미지 `525cd2215230bdf841d768b2d780fef037cdc47df782ba92e1b40c391dd3d2a5`를 빌드·배포하고 Manager 등록·검증을 통과했다. API·코드 서버 ID·시작 시각이 유지됐고 새 로그인·로그아웃·비인증 차단·인증 프록시 200·동일 실행의 2026년 UTC 날짜를 확인했다. 원본 성공 화면을 Wiki에 추가했다. 현재 첫 원천 배치는 계속 실행 중이며 최종 원천·정합성·MV·새 버전 검증을 이어간다.

## 2026-10-30 — 실제 Dagster 이벤트의 밀리초 표시 수정

- 진행 중인 전체분 적재를 실제 UI에서 다시 열자 이벤트 날짜가 58797년으로 표시됐다. 보호된 읽기 전용 응답의 이벤트 `timestamp`는 밀리초 문자열이고 실행 메타데이터는 초 숫자임을 대조했다. 기존 테스트의 초 문자열·ISO fixture를 실제 응답 형식으로 고쳐 기존 코드에서 실패를 재현했다.
- 이벤트 전용 변환에서 밀리초를 처리하고 실행 시간의 초 단위 처리는 유지한다. 상세 시작·갱신·이벤트 열에 UTC를 명시했다. API 응답 계약과 실제 DB 시간은 바꾸지 않는다.
- 수정 전 관련 회귀 1개 실패·3개 통과, 수정 후 4개와 프론트 전체 282개 통과다. Linux ext4에서 lint·type-check·build가 통과했고 React Doctor는 오류 0·기존 경고 14개다. CodeGraph MCP가 Linux 인덱스를 찾지 못해 Linux CLI sync·status·context·impact로 호출자와 테스트 표면을 확인했다.
- 네 번째 준비는 06:05:15~06:29:11 KST에 완료됐고 본 배치는 06:30:29부터 원천 도형을 적재 중이다. 실제 UI 로그아웃·재로그인 뒤 같은 배치와 실행을 다시 선택하는 관찰 복구를 검증했다. 적재 재제출은 하지 않았다. 머지 후 정식 UI 이미지 교체와 실제 이벤트 날짜 재검증이 남았다.

## 2026-10-30 — 전체 DB 로드 시간 기록과 모니터링 연결 복구

- 사용자 요청에 따라 Wiki 매뉴얼에 전체 DB 배치와 원천 7개·정합성·MV 구간의 시작·종료·실측 소요 시간 표를 추가했다. 현재 배치의 DB 기록상 시작은 06:30:29 KST이며 종료는 미확정이다. 네 번째 파일 준비는 06:05:15~06:29:11 KST, 23분 55초로 별도 기록한다.
- 현재 전자지도는 경상북도 건물 도형 복사 중이다. 반영된 건물 도형 기록은 3,512,646건이며, 원천 16개 DBF 헤더의 총 10,684,220건 중 약 33%다. 건물 도형 비율과 전체 배치 진행률을 구분하고 전체 원천 완료로 세지 않는다.
- 화면 모니터링 SSH 연결이 끊겼지만 기존 브라우저 프로세스와 같은 배치의 체크포인트는 유지됐다. 연결 유지 설정을 둔 읽기 전용 관찰 경로로 복구했고 재구축 요청은 추가하지 않았다. 완료 후 검증용 PostGIS 함수의 실제 스키마 조회도 읽기 전용으로 통과했다.

## 2026-10-30 — 정식 지도 UI 이미지 배포와 운영 확인

- PR #608의 병합 소스로 ARM UI 이미지를 빌드·반영했다. 기존 Manager 변경 잠금과 자식 잠금 상속 안에서 UI 하나만 교체하고 현재 릴리스를 등록·검증했다. UI 이미지 `2e05edaeb43dd483be5db537738d249d8b673454b45fa94864d8e5b6727f7c71`와 선언이 일치하며 API·코드 서버 ID·시작 시각은 유지됐다.
- 새 Linux 브라우저의 로그인·로그아웃·보호 화면 차단·인증 프록시 200·매칭 생성 UI 확인이 통과했다. 실제 운영 Geocode/Reverse에서 worker 각 1개·실제 VWorld 타일 각 16개·좌표 표시도 확인했다. 성공 원본 화면은 Wiki 매뉴얼에 보존했다.
- 현재 전자지도 적재는 계속 실행 중이다. 운영 UI의 worker·지도 표시 검증을 새 DB 완료로 세지 않으며, 건물 도형과 새 데이터 버전은 원천 7개·정합성·MV 갱신 뒤 최종 확인한다. 후보 UI에서 확인한 건물 도형 표시와 적재 중 운영 결과를 구분한다.

## 2026-10-30 — 실제 원천 배치 시작과 실패 캐시 정리

- 네 번째 준비가 완료되고 `batch_977f870ebfd54b68a4199b96a07523eb`와 Dagster `89859e48-4871-4af6-81d9-9b73d9484f14`가 실행됐다. 첫 전자지도 `shp_polygons_load`가 시작됐고 나머지 6개는 순서를 기다린다. 실제 DB COPY 처리도 읽기 전용 관측으로 확인했다.
- 실패한 이전 배치 두 개의 종료와 미실행 자식을 대조하고, 각 배치의 고유 임시 경로가 현재 배치와 다름을 확인했다. 재생성 가능한 해제 파일 목록을 보존한 뒤 그 두 경로만 정리해 45,180,270,242바이트를 회수했다. 현재 배치의 디렉터리와 원본·등록 원천은 유지했다.
- 지도 worker PR #608도 CI와 리뷰 대기 뒤 머지됐다. 정식 UI 이미지의 빌드가 진행 중이며, 현재 코드 서버·API와 공유 제어 평면은 유지한다. 원천 7개·정합성·MV·새 서빙 릴리스의 완료와 실제 최종 UI 검증은 아직 남아 있다.

## 2026-10-30 — 실제 지도 worker 경로 복구

- 운영 Geocode API는 정상 응답했으나 지도는 worker 로딩 실패로 남았다. 실제 브라우저의 worker 생성 인수를 관찰해 빈 주소로 현재 HTML 페이지를 읽으려는 것을 확인했다. 번들러가 바꾼 MapLibre의 `import.meta.url`에서 기본 주소를 얻지 못한 경우다.
- `setWorkerUrl`에 설치된 MapLibre worker 파일의 정적 URL을 명시했다. Next.js 빌드가 같은 버전의 worker를 해시된 자산으로 포함하며 외부 CDN이나 별도 worker 버전을 추가하지 않는다. E2E는 실제 worker 시작·오류 안내 없음도 확인하도록 보강했다.
- Linux ext4의 프론트 282개·타입·린트·빌드를 통과했다. React Doctor는 오류 0·기존 경고 14개다. CodeGraph MCP가 Linux 경로의 인덱스를 찾지 못해 Linux CLI의 sync·status·context·impact로 호출자와 검증 표면을 확인했다.
- 빌드한 후보 UI를 Linux 브라우저에서 실행해 실제 Geocode/Reverse 200, worker 각 1개와 실제 VWorld 타일 각각 6개·20개를 확인했다. 초기 후보의 지도 인증키 누락은 기존 운영 키를 보호된 후보 환경에 제공해 바로잡았으며 키 값·쿠키는 공개 문서에 넣지 않는다. 소스 머지 뒤 정식 UI 이미지 배포와 운영 재검증이 남았다.

## 2026-10-30 — 네 번째 준비와 성공 화면 보존

- 실제 UI에서 네 번째 준비 `job_a67da58095c94e318d423a69794f9d06`을 제출했다. Dagster `2d68ea1b-6d78-42a5-86ed-5f406c53d9bd`는 무결성 게이트를 통과해 파일 준비를 진행 중이다. 등록 원천·매칭과 모든 실패 기록은 보존했다.
- 배치 자식 선택 PR #607은 실제 PostgreSQL 회귀를 포함한 CI·10분 리뷰 대기 뒤 머지됐다. 준비 완료와 하위 배치 연결, 네 번째 제출 성공 원본 화면을 Wiki 매뉴얼에 추가했고 준비 완료와 DB 갱신 완료를 구분했다.
- 실제 지도 worker의 빈 주소 오류도 재현했다. 빌드 후보의 worker·타일·Geocode/Reverse 화면까지 확인한 수정은 PR #608에서 CI·머지 뒤 정식 UI 이미지로 반영한다. 현재 DB 원천 적재와 새 서빙 릴리스 완료는 아직 확인 전이다.

## 2026-10-30 — 전체분 배치의 준비 작업 오선택 수정

- 세 번째 준비 작업은 원천 파일 준비와 공용 Dagster 하위 제출을 완료했다. 하위 `batch_6cc24f4a45f944f289d7952048b34a85`는 `load_batch_id`로 연결된 완료 준비 작업까지 원천 자식으로 조회해 즉시 실패했다. 원천 자식 7개는 모두 시작 전 취소됐으며 원천 DB 변경은 없었다.
- 같은 관계를 실제 SQL로 만든 회귀에서 기존 코드가 준비 작업까지 선택하는 실패를 재현했다. 조회에 실제 부모 배치 조건 한 줄을 추가해 원래 순서의 자식만 선택한다. PostgreSQL 회귀를 필수 CI에 명시하고 건너뜀 방지 집계에도 추가했다.
- 관련 9개와 전체 1973개 통과·170개 건너뜀, Ruff·mypy 167파일·의존 방향 검사가 통과했다. DB·Dagster 활성 Geo 작업 0개와 백업 성공을 확인한 뒤 코드 서버의 해당 파일 한 줄만 반영했다. 실제 DB의 읽기 전용 조회에서 수정 전 8개·수정 후 원천 7개를 대조했고 이미지·컨테이너는 유지했다.
- 공용 Dagster 접속 선언의 재발 방지는 [Manager PR #575](https://github.com/digitie/kor-travel-docker-manager/pull/575)로 CI·10분 리뷰 대기 뒤 머지됐다. Manager 호스트 설치와 공유 제어 평면 재시작은 하지 않았다. 완료한 원천은 보존하고 UI에서 준비부터 재시도한다.

## 2026-10-30 — 준비 worker의 Dagster 주소 보정 후 재시도

- 두 번째 준비 작업 `job_eab457d8d3d445298557594e7d828573`는 원천 파일 준비를 끝냈으나 하위 배치 제출이 연결 오류로 실패했다. 배치 `batch_c85811e1188d40f1b211d456d2db5c3d`의 원천 자식 7개는 모두 취소됐으며 실제 원천 적재는 시작하지 않았다.
- API에는 공용 Dagster 주소가 설정돼 있으나 코드 서버에는 누락돼 퇴역한 개별 기본 주소로 접속했다. worker의 보호된 로컬 설정에 API의 유효 접속 주소를 보정하고, 같은 설정 경로에서 연결 실패와 수정 뒤 버전·하위 작업 정의 조회 성공을 대조했다. 실행 사용자·인증·허용 호스트와 이미지 ID는 유지했으며 컨테이너를 재생성하지 않았다.
- 실패 작업과 Dagster 실행 종료를 확인한 뒤 동일 원천·매칭 세트로 정식 UI에서 세 번째 준비 작업 `job_a3a7722ffc50461187dd15e8c37f25fe`를 제출했다. 원천 무결성을 통과해 파일 준비 중이다. 완료한 업로드는 재전송하지 않았다.
- 재발 방지 구성은 Manager의 Compose·registry에 코드 서버 소비자를 추가해 검증 중이다. 운영의 임시 설정은 컨테이너 재생성 시 사라지므로 이후 재생성에는 PR #606 반영 이미지와 이 Manager 정본 구성을 함께 사용한다. 현재 적재 중에는 코드 서버를 재생성하지 않는다.

## 2026-10-30 — 재구축 원천 캐시 디렉터리 권한 복구

- 첫 재구축 준비는 원천 6개 그룹의 무결성 확인 뒤 `/app/data/rustfs` 생성 권한 오류로 실패했다. 하위 적재 배치는 생성되지 않았고, 실행 계정은 UID/GID 999의 `appuser`, 백업 바인드의 부모 `/app/data`는 `root` 소유였다.
- 운영 컨테이너에서 필요한 원천 캐시 디렉터리 두 곳만 준비하고 같은 실행 사용자로 하위 디렉터리 생성·파일 쓰기·동기화·읽기·정리를 검증했다. 이미지 ID와 패키지 코드는 유지했다. Dockerfile은 기존 소유권 설정 전에 `/app/data`를 미리 생성하도록 한 줄 수정했다.
- 백업 바인드를 붙인 새 컨테이너에서 기존 이미지의 같은 `PermissionError`를 재현했다. 동일 기반 이미지에 디렉터리 초기화 명령만 적용한 격리 시험 컨테이너에서는 같은 UID 999의 쓰기 검증이 통과했다. 백엔드 1972개 통과·169개 건너뜀, Ruff·mypy 167파일·의존 방향 검사도 통과했다. 추가 이미지 제약 검사에서는 API용 검증 환경과 Dagster 고정 버전을 구분했고, 실제 코드 서버의 고정 제약 17개는 모두 일치했다.
- 기존 실패 작업·Dagster 실행 종료와 활성 Geo 작업 0개를 확인한 뒤 정식 UI에서 같은 매칭 세트의 준비 작업 `job_eab457d8d3d445298557594e7d828573`를 재제출했다. 등록 원천 11종·86개와 실패 기록을 보존했다. 하위 적재·정합성·새 서빙 릴리스 완료는 아직 확인 전이다.
- PR #606은 CI 5개와 리뷰 대기 뒤 머지됐다. 올바른 Dagster 고정 제약 CI의 주 라이브러리 1988개·패키지 150개도 통과했다. 재시도는 무결성 게이트와 이전 권한 실패 지점을 지나 원천 파일 준비 단계로 진행했다.

## 2026-10-30 — 정식 UI 배포 확인과 재구축 준비 시작

- 정식 UI 이미지 배포·헬스체크·관리 도구의 세 앱 이미지 일치 검증을 통과했다. 새 Linux 브라우저의 로그인·로그아웃·보호 화면 재접속·인증 프록시 200·매칭 생성 UI 확인도 통과했다.
- 추가 원천의 사용 직전 무결성 검증은 실패 0·격리 0, 실행 가능 5·원천 부재에 따른 건너뜀 2였다. 보강 지표 계산 완료와 구분한다. 등록 86개·8,223,492,364바이트의 DB 기록도 원본 크기·전체 SHA256과 재대조했고 모두 `available`이다.
- 백업 `done`·Dagster `SUCCESS`와 실행 중 Geo 작업 0개를 확인한 뒤 정식 UI에서 `force_promotion: false`로 재구축을 제출했다. 준비 작업 `job_f20aa6c94bb1407ca6210f9afc2f1b6a`, Dagster `de6758d2-b725-42e0-a591-faa9aea43996`는 현재 원천 무결성 게이트를 실행 중이다. 하위 배치·정합성·새 릴리스까지 완료를 확인하기 전 갱신 완료로 세지 않는다.

## 2026-10-30 — 지원 원천 11종·86개 파일 등록 완료

- 참조용 건물 도형·건물군 내 동 도형·주소DB·상세주소DB·건물DB를 실제 UI에서 한 종류씩 등록하고 각 원본의 크기·전체 SHA256과 대조했다. 지원 원천 11종·86개 파일이 모두 일치하며, 건물 도형의 승격 보류와 나머지 검증·기능 후보 분류를 유지한다.
- 운영 API에 연결한 검증 UI에서 11개 원천 그룹과 실제 기준월을 지정해 권장 매칭 세트를 생성하고 검증을 통과했다. 정식 UI 이미지는 빌드·내보내기 중이며 실제 DB 재구축은 아직 시작하지 않았다. 새 버전 확인을 위한 갱신 전 활성 릴리스·스냅샷·주요 행 수도 기록했다.

## 2026-10-30 — 서빙 원천 6종 등록과 코드 서버 배포 확인

- 전자지도 16개는 기존 완료 파일을 재전송하지 않고 사전 점검부터 재개해 등록했다. 이어 출입구·구역을 순차 등록했으며 서빙 원천 6종·51개 파일의 등록 크기와 전체 SHA256이 원본과 모두 일치했다. 도형의 선택 `.prj` 누락은 `EPSG:5179` 경고로 확인했다.
- 정식 코드 서버 이미지는 전체분 교체 수정까지 포함한 병합 소스로 배포했다. 헬스체크·관리 도구의 이미지 대조와 패키지 168개 파일 해시 일치를 확인했다. 공유 DB·객체 저장소·Dagster 실행 평면은 재시작하지 않았다.
- 성공 화면과 16개 파일 보존·재점검 사례를 Wiki 형식 매뉴얼에 추가했다. 참조 원천 5종과 정식 UI 이미지는 진행 중이며, DB 재구축·서빙 데이터 갱신은 아직 시작하지 않았다.

## 2026-10-30 — 대용량 원천 점검의 응답 대기 제한 보완

- 전자지도 16개 파일 4,572,487,429바이트를 실제 UI에서 모두 수신했지만, 전체 압축파일을 점검하는 동안 Node fetch의 헤더 대기 제한으로 `UND_ERR_HEADERS_TIMEOUT`이 발생했다. 파일별 체크포인트와 원천 객체는 보존됐다.
- 원천 업로드의 사전 점검·등록, 그룹 재검증, 매칭 세트 검증 실행 POST에만 30분 헤더 대기를 적용한다. Node 기본 fetch와 Undici 8은 공식 `Dispatcher1Wrapper`로 연결한다. 이미 설치하던 같은 버전 `undici`를 직접 실행 의존성으로 명시했다.
- 새 회귀 4개가 기존 코드에서 실패한 뒤 프록시 회귀 12개와 전체 프론트 282개가 통과했다. 실제 지연 HTTP의 짧은 제한 실패·전용 설정 응답·사용자 취소, 인증 거부와 일반 요청의 기본 dispatcher 유지도 확인했다. lint·type-check·build·Linux 환경의 두 브라우저 E2E 10개가 통과했고 React Doctor는 오류 0·기존 경고 14개다. 백엔드 1972개 통과·169개 건너뜀과 Ruff·mypy·의존 방향 확인도 통과했다.
- 종료된 이전 점검 요청을 확인한 뒤 수정 UI에서 16개 파일을 재전송하지 않고 보존해 사전 점검만 재실행 중이다. DB 재구축은 아직 시작하지 않았다.

## 2026-10-30 — 단일 원천 3종 등록과 원본 대조 완료

- 실제 UI에서 기존 실패 세션의 위치정보요약 파일을 교체하고 한글 전체분·내비게이션 7z를 차례로 전송·사전 점검·등록했다. 각 그룹은 `available`이며 등록된 전체 파일의 크기·SHA256이 보존한 원본과 모두 같았다. DB 재구축은 아직 시작하지 않았다.
- PR #603은 CI 5개 통과와 리뷰 대기 후 머지됐다. 운영 API에 연결한 같은 수정 UI로 실제 파일을 처리하며, 정식 코드 서버와 최종 UI 이미지는 병합 소스에서 순서대로 빌드한다. 백업 완료·깊은 검증과 성공 화면을 Wiki 형식 매뉴얼에 추가했다.
- 전자지도는 16개 슬롯으로 열렸고 서울 파일을 완료한 뒤 나머지 시도를 순차 전송 중이다. 원천 11개 카테고리 등록과 매칭·재구축·정합성·서빙 검증이 남아 있다.

## 2026-10-30 — 실제 중복 업로드 응답으로 세션 재개 수정

- 라이브 UI의 위치정보요약 재업로드가 파일 전송 전에 실패했다. 실제 409 응답은 요약 필드와 전체 `existing_session`을 함께 반환하지만 UI는 존재하지 않는 `session` 필드를 찾고 요약을 전체 세션으로 읽었다. 정본 필드와 슬롯 배열을 확인하도록 최소 수정했다.
- 기존 단위·브라우저 회귀의 409 mock도 실제 응답 형식으로 고쳤다. 기존 코드에서 단위 1개와 Chromium 재개 E2E가 실패하는 것을 먼저 확인했다. CodeGraph CLI 영향 분석을 수행했다. 수정 후 프론트 274개·lint·type-check·build, n150의 Chromium·Firefox 업로드·매칭 생성 E2E 10개 통과다. React Doctor는 오류 0·기존 경고 14개다.
- 새 백업은 `available`, 실제 Dagster 실행 `SUCCESS`이며 깊은 검증의 아카이브·내부 체크섬·manifest 항목이 모두 통과했다. API 이미지 배포와 관리 도구의 릴리스 대조도 통과했다. 원천 적재는 아직 시작하지 않았다.
- E2E 브라우저가 바뀌며 저장 쿠키가 거부된 경우는 같은 버전에서 UI 로그인 후 새 context의 쿠키 재사용으로 해결했다. 운영 API를 연결한 후보 UI의 업로드·매칭 컴포넌트 해시도 병합 소스와 일치했다. 계정·쿠키·내부 접속 정보는 공개 문서에 넣지 않았다.

## 2026-10-30 — 전체분 재구축에서 사라진 텍스트 원천 키 정리

- 재구축 전 적재 경로를 확인하니 한글·위치·내비게이션은 추가·갱신만 해서 이전 전체분에만 있던 키가 남았다. 레지스트리의 전체분 재구축 payload에 `replace`를 명시하고, 각 적재기의 임시 COPY가 끝난 뒤 새 키 집합에 없는 기존 행을 같은 트랜잭션에서 제거한다. 일반 적재의 기존 기본값은 유지한다.
- 빈 입력과 `limit_per_file`이 있는 부분 적재는 교체 모드에서 거절한다. 내비게이션 건물·출입구는 한 트랜잭션으로 처리해 두 번째 파일을 읽다 실패해도 건물·출입구와 manifest가 함께 롤백된다. 한글에서 사라진 건물의 지번 링크는 기존 FK의 삭제 전파를 따른다.
- 회귀 4개가 기존 코드에서 실패한 뒤 통과했고 관련 35개와 백엔드 전체 1972개 통과, 로컬 PostGIS 미설정에 따른 건너뜀을 구분했다. Ruff·mypy 167파일·의존 방향 확인 통과다. 실제 PostGIS에서 신규/동일 기준월 교체·기존 추가 갱신·빈 입력·중간 읽기 실패·FK 전파를 확인하는 회귀 6개를 CI의 필수 무건너뜀 게이트에 추가했다. CI 결과 확인 전 머지하지 않는다.
- 첫 PostGIS CI는 62개 통과·2개 실패였다. 새 내비게이션 fixture가 정규화된 `kind` 대신 원천 숫자 코드를 넣은 오류를 고치고 재검증한다. 운영 파서의 변환은 정상이며 제약은 유지한다. 새 회귀 6개가 수집되지 않으면 CI가 실패하도록 모듈별 최소 실행 수도 고정했다.
- PR #601은 CI 5개와 후보 Chromium·Firefox E2E 10개 통과 뒤 머지됐다. 기존 Geocode도 외부 폴백 없이 정상 조회돼 비교 기준을 보존했다. 백업·이미지 빌드가 진행 중이며, 실제 원천 적재는 아직 하지 않았다. 코드 서버는 이 교체 보완까지 포함한 최종 소스로 빌드한다.

## 2026-10-29 — 매칭 세트 생성 UI 연결

- 실제 운영의 빈 매칭 세트 화면에는 조회·검증·재구축만 있고 생성 입력이 없었다. 서버의 기존 생성 API에 이름·구성 프로파일·카테고리별 등록 그룹을 지정하는 폼을 연결했다. 생성 결과는 초안으로 선택하며 검증·활성화·재구축을 자동 실행하지 않는다.
- 미등록 업로드는 선택지에서 제외하고, 필수 원천 선택 전에는 제출할 수 없다. 카테고리별 실제 기준월을 생성 요청에 보존하고 서로 다른 기준월을 선택했으면 확인을 요구한다. 생성 실패는 폼에 표시해 다시 시도할 수 있다.
- 새 실제 브라우저 회귀가 기존 UI에서 생성 버튼 부재로 실패했다. 수정 후보의 Chromium·Firefox에서 생성·그룹 지정·혼합 기준월 확인과 업로드를 포함한 E2E 10개 통과, 프론트 전체 274개·lint·type-check·build 통과다. 추가 접근성·복잡도 진단은 라벨 지정과 데이터 조회·폼 분리로 해결했고 React Doctor는 오류 0·기존 경고 14개다. CodeGraph CLI sync→status와 호출 영향 분석을 수행했다.
- 원본과 브라우저 실행 환경의 원천 90개·8,506,649,940바이트가 SHA-256까지 일치했다. 추가 건물DB도 202609 기준 구조 검증을 통과했다. 지원 원천은 11개 카테고리이며, 남은 도로명·사물주소·상세주소 표시·상세주소 동 표시는 기존 UI 카탈로그에 없어 원본을 보존한다.
- PR #600은 CI 5개 통과와 리뷰 창 뒤 머지됐다. API·Dagster 빌드와 새 백업은 계속 진행 중이며, UI 이미지는 이 생성 화면까지 포함한 최종 머지 소스로 빌드한다. 운영 환경 대조에서 로그인 값·볼륨·네트워크·실행 명령이 같음을 확인했다.

## 2026-10-29 — 시도별 업로드와 실패 세션 재개 보완

- 다음 원천의 UI 경로를 확인하다 마법사가 `file_slots[0]`만 전송하고 시도별 나머지 파일을 받지 않는 문제를 발견했다. 서버가 제공하는 슬롯마다 파일 입력과 완료 상태를 표시하고, 전송 완료한 다른 슬롯은 보존한다. 손상·중단 슬롯을 다시 선택하면 기존 기록을 교체하고 해당 파일부터 재시작한다.
- 같은 카테고리·기준월의 409 응답이 반환한 재개 가능 세션을 이어 쓴다. 기준월이나 카테고리를 바꾸면 이전 세션·점검 결과를 지우며, 필수 멤버 사전 점검 실패 상태에서는 등록 단계로 넘어가지 않는다.
- 신규 단위 회귀 2개가 기존 코드에서 실패한 뒤 통과했고 전체 프론트 274개 테스트·lint·type-check·build도 통과했다. 후보 UI에서 시도별 재개 E2E의 기존 코드 실패와 수정 뒤 Chromium·Firefox 업로드 8개 통과를 확인했다. 화면 분리로 새 React Doctor 크기 경고를 해소하고 기존 진단 14개·오류 0 상태를 유지했다. CodeGraph MCP의 Linux 접근 제한은 CLI 영향 분석으로 보완했다.
- 선행 수정 [PR #599](https://github.com/digitie/kor-travel-geo/pull/599)는 CI 5개 통과와 리뷰 창 뒤 머지됐다. 해당 소스로 API·Dagster 이미지를 순서대로 빌드 중이며, 실제 UI로 제출한 적재 전 백업은 덤프 단계다. 아직 DB 재구축·서빙 데이터 변경은 하지 않았다.

## 2026-10-29 — 202610 원천 live UI 업데이트 준비와 업로드 오류 수정

- 사용자 지정 원천 폴더를 확인했으며, 추가된 한글 전체분까지 총 90개 파일이다. 주소·위치·내비게이션 텍스트는 `202609`, 출입구·도형은 `202610`으로 구분한다. 운영 DB 적재는 아직 시작하지 않았다.
- Linux 실제 브라우저에서 관리자 로그인과 원천 업로드 마법사를 실행했다. 위치정보요약 ZIP의 업로드 완료 표시 뒤 사전 점검이 실패했고, 서버 로그에서 64MiB 파트가 Next.js 기본 10MB 한도에서 잘리는 현상을 확인했다. 실패 세션과 원본 스크린샷을 보존했다.
- 파트를 8MiB씩 직렬 전송하고 수신 크기를 대조한다. 프론트 회귀 3개는 기존 코드에서 각각 크기·동시성·거절 단언으로 실패한 뒤 수정본에서 통과했다. 서버의 마지막 파트 바이트 중복 집계와 마지막 파트 해시를 전체 파일 해시로 쓰던 오류도 각각 실패를 확인한 뒤 수정했다.
- 실제 원천의 16개 시도 구성을 기존 고정 17개 검증이 거부하는 것도 재현했다. 기준월을 세션 생성·재개·등록·재검증에 전달한다. 새 회귀 21개 통과, 고의로 이전 시도 목록으로 되돌리면 8개 실패·13개 통과, 복원 후 21개 통과다. 전체 백엔드 1968 통과·163 건너뜀, Ruff·mypy 168파일·의존 방향·OpenAPI 확인 통과다.
- 내비게이션 7z는 원본 확장자 없이도 멤버를 조회하고, API·Dagster 이미지에 `7zip`을 설치한다. 실제 작은 7z 회귀가 기존 코드에서 실패하고 수정 뒤 통과했다. 제공된 10개 지원 카테고리를 직접 구조 검증해 텍스트·출입구 통과, 도형은 필수 레이어 결손 없이 선택 sidecar 경고만 확인했다.
- 프론트엔드 전체 테스트·lint·type-check·build 통과. lint 경고 3개와 React Doctor의 기존 컴포넌트 진단 14개(오류 0, 점수 90)는 변경 파일 밖에 있어 이 수정에 섞지 않는다. CodeGraph MCP가 Linux 인덱스를 읽지 못해 Linux CLI sync→status→`impact uploadSlotFile`로 두 업로드 화면의 영향을 확인했다.
- Linux 후보 UI에서 Chromium·Firefox 업로드 E2E 6개 통과다. 20MiB 파일의 8+8+4MiB 직렬 전송과 등록을 확인했다. 최초 실행의 브라우저 미설치와 기존 목의 고정 기준월 오류는 각각 공식 브라우저 설치·요청 기준월 반영으로 해결한 뒤 재실행했다.
- 고정 worktree는 과거 Git metadata를 잃었고 폴더 이동도 운영체제 잠금으로 거절됐다. 원본은 보존하고 별도 Linux worktree `kor-travel-geo-codex-202610`에서 최신 main 기반으로 수정·검증했다. 첫 검증의 오래된 공용 의존성 환경 실패 3개는 격리 venv 설치 뒤 해결했으며, local 저장소 등록 경로도 보존했다.
- 다음 단계: PR CI·머지 → API·코드 서버·UI 이미지 빌드와 배포 → 실패한 원천 파일부터 UI 재업로드 → 매칭·재구축·정합성·서빙 확인. [Wiki 매뉴얼 초안](wiki/Geo-DB-업데이트.md)은 실제 성공 화면으로 단계별 갱신한다.

## 2026-10-24 — 여섯 프로젝트 npm 보안·버전 정합

- 이 저장소의 기존 프론트엔드/공용 테스트 269개와 타입·린트·빌드 PASS. [버전·예외·검증 범위](npm-security-alignment-2026-10-24.md).
- CI 설치 실패를 재현하고 토큰 tarball의 이전 잠금 해시를 새 바이트에 맞춰 재생성했다. 기존 VWorld 고정 커밋을 로컬 상류에서 archive하여 vendor로 소비하며 원격 패키지 차단은 유지한다. 신규 install·ci·audit 0건과 vendor 3파일의 실제 SHA512/lock 일치를 확인했다.
- 직접/전이 npm 의존성과 잠금 파일을 갱신하고 여섯 프로젝트의 공통 버전을 맞췄다.
- 호환성 예외·미수정 상류 권고·검증 범위는 [정합 기록](npm-security-alignment-2026-10-24.md)을 따른다.
- 소스·잠금 파일 정합과 WSL 검증을 완료했다. 최종 CI·두 독립 확인·N150 후보 UI 게이트와 머지 상태는 [PR](https://github.com/digitie/kor-travel-geo/pull/596)에서 정산하며 통과 확인 전 머지하지 않는다.

## 2026-10-24 — Next.js 16.4.3 보안 의존성 갱신

- Next.js 16.2.12에서 `16.4.3`으로 정확히 고정하고 잠금 파일을 재생성했다. 사용하는 `eslint-config-next`도 `16.4.3`으로 맞췄다.
- 기존 Next.js 16 설정·React 19.3.0·지도 패키지 SHA와 postinstall 패치를 유지했다. lint는 기존 전체 문서 복구/로그아웃 이동 경고 3건과 종료 코드 0이다.
- WSL Linux Node 22.22.2에서 프론트엔드 기존 테스트 269건과 lint·type-check·build PASS. 빌드가 생성한 타입 선언과 필요한 JSX 설정을 반영했다.
- React Doctor 0.9.18 offline 검사: 오류 0·경고 14·점수 90. 앱 소스가 바뀌지 않은 기존 진단은 이번 의존성 갱신에 섞지 않으며 전체 경고 해소로 보고하지 않는다. CodeGraph 초기 색인·sync·status도 확인했다.
- 같은 시점 `npm audit` 전체 보고: 총 16→12건, critical 1→0건. `next` 항목은 제거됐지만 다른 패키지 취약점은 남아 있다. 강제 자동 수정이나 요청 외 major 의존성 갱신은 하지 않았다.
- James(프론트/UI)·Popper(빌드/운영) 독립 사전 리뷰에서 이 저장소의 추가 P0/P1은 없었다. 실제 서비스 UI와 CI 이후 머지 게이트를 대체하지 않는다.
- 기존 작업 트리는 보존하고 Linux 격리 작업 공간의 `codex/next-16.4.3-security`에서 변경했다. CI·운영 배포·실제 서비스 UI 수용은 아직 별도이며, 이 기록을 운영 반영 완료로 세지 않는다.

## 2026-10-20 — G-01 후속 a2: region_radius_parts `_next` 재생성 + 짧은 교체(소스)

- `refresh_region_radius_parts`는 한 transaction에서 `region_radius_parts_next`를 채운 뒤에만 라이브 표
  ACCESS EXCLUSIVE를 2 s·savepoint 재시도로 잡아 DROP→RENAME→이름 복원한다. 배타 보유는 교체뿐이다.
- 중간 실패·backend 강제 종료는 전체 rollback이라 라이브 불변·`_next` 잔존 0, 재실행 PASS(격리 PostGIS 통합).
  소유자·권한·저장 옵션·인덱스/제약 정의가 새 표와 다르거나 트리거·규칙·정책·확장 통계·일반 의존(뷰·FK)이 있으면 교체를 거부한다(첫 격리 실행에서 자기 CHECK 제약의 `n` 의존 오탐을 잡아 제외).
  guard는 교체 뒤 commit 직전 한 번. 마이그레이션 0015 SQL은 그대로다. 운영 배포 전 읽기 전용 카탈로그 확인 필요.
- 운영 배포·DDL·rebuild는 하지 않았다. daemon OFF·schedule/sensor 끔 유지.

## 2026-10-19 — Track 수용 검증 진행

- 릴리스 UI는 n150 Chromium/Firefox × 데스크톱/모바일 총24건 PASS다. 실제 preview와
  response fixture로 재현한 지문 동일/누락·503을 구분하고 초기 도움말 조작 실패도 보존했다.
- 소유 격리 PostGIS에서 지문/캐시 관련33건 PASS, 새 원자성2건의 clear 제거 반례2FAIL,
  복원2PASS/Ruff PASS다. 운영 활성화나 DDL은 하지 않았다.
- [증거와 한계](audits/2026-10-19-geo-track-acceptance.md)를 따른다. 과거 backfill 직후
  캐시0행 로그가 없다는 사실과 현재 코드의 transaction 회귀 검증은 다르다.
- [a2 잠금 보유 후속](audits/2026-10-19-radius-lock-hold-followup.md)은 설계 조사만 했다.
  실제 n150 소비자 reverse200/200 PASS(p50 109.042ms, p95 218.966ms)다.
- n150 Geo API/UI/CS는 이미24시간 이상 정지했고 Manager의 로컬 기동 계획·소비자 계약44건 PASS다.
  정지 전24시간 peer0과 과거 base 성능 비교는 미입증으로 구분한다. daemon OFF·D4=21600 유지.


## 2026-10-18 — #589·590·591 공식 이미지 운영 배포

- source d3dedb47 공식 API·CS ARM64 빌드와 격리검사 PASS, root 두이미지 rollout4df684f4 PASS. daemon OFF·기존큐 전후동일·D4=21600을 보존했다.
- API SQLAlchemy2.1.5와 CS2.1.1을 구분하고 Fiona/GDAL 실제 빌드시간, 잘못된 CS selector의 prepare 선행차단·수정 이력을 [배포 기록](audits/2026-10-18-geo-deployment.md)에 남긴다.
- root 공식 STORE227.521초 PASS, n150 같은8표/token MATCH·DB/API 재조회 PASS다. Admin 예제의 원 WebGL2 환경 FAIL과 별도 navigation 준비실패를 보존하고, n150 렌더링 옵션 정정 후 원 canvas 기준 두모드 PASS를 구분한다. 제품수정·Windowsfallback0이며 전체 Track/CPU·RSS 완료를 주장하지 않는다.
- 문서 전용이며 사용자 지시로 CI 없이 처리한다. 코드·schema·설정·daemon 상태 변경0이다.

## 2026-10-18 — #590 최종 제품 검증

제품fa3a779의 CI 5개 성공과 독립 두 리뷰 OPEN0을 확인했다.
[원문과 CI 근거](reviews/2026-10-18-radius-lock-closure/README.md)를 보존한다.
실제 운영 배포와 측정은 다음 단계이며 daemon은 중지 상태를 유지한다.


## 2026-10-18 — #590 연결 지연 예산 및 기존 잠금 정책 복원

추가 독립 경계 검증에서 relation/GUC 조회 await도 예산을 넘길 수 있어 실제
LOCK execute 직전까지 동일 deadline과 원 오류를 전달했다. 세 준비 단계의
정상·경계·초과 회귀는 직전 코드에서 6 FAIL/15 PASS, 수정 후 관련 37 PASS
(0.65초)다. 이 검사는 새 잠금 요청의 재시도 예산이며 실행 중인 SQL 취소나
전체 재구축 시간 상한을 새로 보장하지 않는다.

두 번째 독립 리뷰에서 연결 풀/transaction 준비 중 예산 초과와 기존 비영
lock_timeout을 0으로 덮어쓰는 반례를 확인했다. 연결 준비 뒤 재시도 예산을
재확인하고, 획득 전에 current_setting을 읽어 성공 뒤 transaction-local
set_config 바인딩으로 원값을 복원한다. 실패 transaction은 기존 rollback 경로를 따른다.

연결/설정 경계 회귀는 수정 전 4 FAIL/5 PASS, 수정 후 관련 25 PASS였다.
기존 timeout 0·250ms·15s 복원 회귀는 수정 전 2 FAIL/10 PASS, 수정 후
12 PASS이며 합친 관련 검증 28 PASS(0.61초), 변경 파일 Ruff PASS다.
D4=21600, lock 2초·재시도 30초·예산 3600초와 daemon 중지는 유지한다.
실제 PG·운영 배포는 아직 미실행이며 최종 두 리뷰와 새 커밋 CI가 남아 있다.


## 2026-10-18 — #590 재시도 예산 입구 재검사

독립 P2에서 첫 lock55P03 뒤 sleep의 실제 재개가 3600초 예산을 넘겨도
새 transaction/rebuild가 가능함을 확인했다. 원 지적 fixture는1 FAIL/5 PASS,
새 집중 회귀는 예산 경계3600·초과4002초에서2 FAIL/정상32초1 PASS였다.
마지막 lock 오류를 보존하고 재시도 loop 입구에서 deadline을 다시 확인하는 최소수정으로
원 오류를 반환하며 새 transaction/LOCK/재생성·publication guard 실행을 막는다.
개별 lock2초·delay30초·예산3600초·재생성 보유 시간·다른 SQL예외 정책은 바꾸지 않았다.
수정 후 집중+관련14 PASS(1.23초), 지적 fixture6 PASS(1.16초), 전체 Dagster149 PASS
(7.67초)·Ruff PASS. 실제 PG/운영 검증은 NOT_RUN이며 원 실패/초기 freeze는 보존한다.
독립 post-fix2리뷰와 정확 새 head CI는 별도다.


## 2026-10-18 — #590 main 정합(Codex 인계)

사용자 takeover 위임으로 기존54a65ff에 main535e26b를 일반 merge했다.
docs/tasks.md 충돌 한 곳은 main의 D4=21600 확정·Daemon OFF와 #590의 lock 획득 대기
보강/a2 보유 시간 잔여를 함께 보존했다. lock/재시도 제품·기존 회귀는 원54a65ff와 같다.
격리 ext4 미러에서 관련 unit11 PASS(1.12초)·Ruff PASS. 기존 head5CI SUCCESS와
새 통합 head의 CI·독립2리뷰를 구분한다. 실제 PG lock 통합·배포·운영 수용은 이번에
실행하지 않았으며 source merge 정합을 운영 완료로 표시하지 않는다.
## 2026-10-18 — #591 제품 검증 정산

제품78ea197의 CI 5개 성공과 독립 두 리뷰의 P2 해소를 확인했다. CHANGELOG에
유지보수 연결 검사 10초의 범위와 한계를 추가했다. 배포/실제 운영 수용은 남아 있다.
[원문과 CI 근거](reviews/2026-10-18-worker-connection-closure/README.md)를 보존한다.


## 2026-10-18 — #591 통합시험 child의 DSN argv 제거

독립 P2에 따라 dead-client 통합시험의 password-bearing DSN을 child argv에서
제거했다. child는 기존 상속 KTG_TEST_PG_DSN 환경에서 읽고 app/interval 인자만 받는다.
표준 실행/개별 SQL·제품 engine/GUC·실제 kill 효과 검증은 그대로다.
소유 inert subprocess/Settings·engine 대역 회귀는 원본2 FAIL→수정2 PASS,
관련 engine회귀까지11 PASS(1.12초), 전체 Dagster150 PASS(7.90초)·Ruff PASS다.
회귀에서 실제 DB/OS signal/자식 process는 실행하지 않았다. env는 권한 소유자가
읽을 수 있으므로 새 비밀 저장소나 process env 완전 비공개 보장으로 확대하지 않는다.
원 argv 노출/CI 실패/앞선 smoke 수명 보강을 보존하며 정확 새 head CI와 두 독립
post-fix 판정은 별도다. 운영·provider·worker/Daemon은 실행하지 않았다.


## 2026-10-18 — #591 CI 정의 등록 smoke의 instance 수명 격리

사용자 takeover 위임으로 d8f7f0f에 main535e26b를 일반 merge했다.
기존 CI39093261411의 weakref 오류는 job 미등록 assertion이 아니라
DefinitionsLoadContext가 소멸한 instance의 defs-state 저장소를 읽던 경로였다.
새 sterile3.12.13/정확 image constraints에서 원본 단독1·관련 순서22·전체150은 PASS라
원 CI의 선행 오염 주체는 특정하지 않았다. actual SDK local-temp 저장소만 남긴
소유 fixture에서는 같은 오류가 RED였고 구조 smoke에 명시 ephemeral instance 범위를
두자 GREEN이었다. 제품 job/정의·설정·SDK pin은 바꾸지 않았다.

수정 뒤 단독1 PASS(2.61초), 순서22 PASS(2.83초), 전체 Dagster150 PASS(7.54초,
기존 BetaWarning10)·Ruff PASS. 첫 소유 반례 준비는 ephemeral instance의 저장소가
None이라 AttributeError였고 local_temp로 fixture만 정정했다. 원 실패/원본150 PASS와
보강후 결과를 구분해 보존한다. 새 CI·독립2리뷰·운영 수용은 별도이며 실제 PG/provider/
worker/Daemon은 실행하지 않았다. G-01의 실제 worker 사망 취소 수용을 대신하지 않는다.


새 항목은 항상 파일 맨 위에 추가(역시간순). 기존 항목은 절대 수정하지 않는다 — 잘못된 결정조차 기록으로 남는 것이 가치다.

## 2026-10-18 — #589 소스 머지·독립 두 리뷰 원문 보존 (Codex)

- source head a6a9fcdf, 머지 047536dc. 두 FULL SOURCE PASS/열린 P0–P2=0과 원격 CI5 SUCCESS, 순수 회귀의 옛 소스 RED/최종 GREEN·mutant 거절을 [최종 기록](reviews/2026-10-18-fingerprint-final.md)에 보존했다.
- 초기 분기점 혼동·존재하지 않는 경로의 준비 오류와 실제 Git 성공 조회 정정을 원문 그대로 보존한다. 실제 D4 네 문서는 머지 전 main과 예상 결과 bytes 동일, 기존 21600 유지다.
- 비차단 P3에 따라 CHANGELOG의 호스트·매 실행 단정을 관측과 추정으로 정정했다. 기존 journal 이력은 수정하지 않는다.
- 문서 전용 후속이며 CI 없이 처리한다. 실제 배포·fingerprint-active 재계산·소비자 기준선·live UI·Track 완료·CPU/RSS 개선은 이 기록에서 미실행이다. daemon OFF, 센서 활성화 없음.
- 원 작성자의 Git 포인터/WIP 보존을 위해 별도 Linux clone을 문서 브랜치 정본으로 사용했다. Linux standalone CodeGraph 0.9.5 초기화→sync→status 모두 exit0, index up to date를 확인했다.

## 2026-10-18 — ADR-070 D4 닫음: mv_refresh 21600 s 유지(소유자 결정, by claude)

- 실측 2,157 s(odroid standalone, Dagster run `2bd07f07…`), n150 이력 최대 5,760 s, 부하 시 한 문장 >30 min 사례, 중간 끊김 시 옛
  `data_token`으로 서빙될 위험 → 산식값 3,235 s(#586)를 채택하지 않고 21600 s 유지. 코드 변경 없음(`recovery.py`·테스트 기대값 21600).
  #586은 닫았다. ADR-070 D4 결정 절에 근거를 남겼다.

## 2026-10-18 — #585(지문 30 min) odroid geo CS 배포·D4 draft(by claude)

- #585 머지(`1aa18f0`, CI 5/5) 뒤 같은 방식(얇은 layer, `pip --no-index --no-deps --force-reinstall`)으로 geo code-server만 교체:
  base `claude-local/geo-g01-cs:d8370d0ff61c`(=`48799d51`) → `28f324e6…`(label revision `1aa18f0`), compose CS `image:` 한 줄
  (백업 `compose.yml.bak-fp30-20261018T015158Z`), 01:53Z healthy·restart 0, 설치 파일이 `1aa18f0`과 전부 일치, 컨테이너 안
  `DATA_FINGERPRINT_STATEMENT_TIMEOUT == '30min'` 확인. **API는 그대로**(`ed8b2b1`, 지문 10 min) — API 프로세스 안 활성화 경로
  (rollback 등)는 다음 API 이미지 교체 때 반영된다. geo schedule/sensor 상태 불변, daemon OFF.
- D4 `mv_refresh` 3235 s는 #586 **draft**(소유자 재확인 대기 — 운영 이력보다 짧음, MV/릴리스 절단 창). 머지·배포하지 않았다.

## 2026-10-18 — G-01 standalone mv_refresh 실측·D4 상한, 지문 30 min, G-06/G-07 live(by claude)

**실행 방식과 이유.** 소유자 결정(2026-10-18): queue·daemon을 거치지 않고 geo code-server 안에서 1회. 공용 instance가
`QueuedRunCoordinator`이고 daemon OFF라 API `refresh-mv`(GraphQL launchRun)는 QUEUED에 머문다. 그래서 API 런처
(`_launch_control_job`)와 **같은 함수**로 load_jobs 행을 만들고(`AdminRepository.insert_load_job(kind="mv_refresh",
payload={"strategy":"concurrent"}, executor="dagster")`, 감사 `mv_refresh.submit`도 같은 형식), 같은 run config
(`ops.run_mv_refresh.config = {job_id, payload}`)·같은 tag(`kor_travel_geo.job_id`)로 `dagster job execute -m
kortravelgeo_dagster.definitions -j mv_refresh`를 실행했다. 이 CLI는 정의된 job을 그대로 쓰므로 `geo_job`의 recovery 정책
tag(`dagster/max_runtime`, `max_retries 0`, `kortravelcommon/*`)와 multiprocess executor(max 1)가 그대로 붙고(run 기록에서 확인),
op 본문(`execute_load_job` → `run_mv_refresh` → `record_mv_refresh_release` → 지문)이 정식 경로와 동일하다. 다른 점은 run
coordinator를 안 탄다는 것(`dagster/code_location` tag 없음 → 다른 tenant QUEUED run 3건과 무관, CS 헬스체크의 고아 reaper
대상도 아님)뿐이다. `execute_job` 직접 호출 대신 CLI를 고른 것은 같은 instance·reconstructable job 해석을 코드 없이 쓰기 때문.

**결과(Dagster run `2bd07f07…`, load_jobs `job_89e919f6…`, 2026-10-18 00:18~00:54Z, odroid 조용한 창).** SUCCESS, Dagster run
wall **2156.9 s**(load_jobs 2134 s; CLI 프로세스 2178.5 s). 단계: 링크 해소 UPDATE 2개+ANALYZE 194 s, `REFRESH MATERIALIZED VIEW
CONCURRENTLY` 2개 1623 s(이전 30분 문장 상한이었다면 이 단계가 위험했다), 릴리스 기록(row count·지문·`region_radius_parts`) 317 s.
새 active 릴리스 `9a6b5f13…`(snapshot `d422bb24…`), `mv_geocode_target` 6,416,637(불변), locsum NULL 3,498,719·navi NULL 1,409(불변).
**G-08**(cgroup v2, 10 s 샘플 208개): geo CS memory.current 최대 0.544 GiB·anon 최대 **0.508 GiB**·memory.peak 0.553 GiB·oom_kill 0;
공용 PG anon 최대 **0.343 GiB**·shmem 0.791 GiB·memory.current가 상한 3 GiB에 붙음(memory.events `max` 67,991 — page cache reclaim)·
oom_kill 0·swap peak 3.8 MiB. 온도 최고 **73.3 °C**(시작 52.5), CPU 1.416→0.816 GHz까지 내려감(thermal guard), load 최대 5.67.
D4: 21600 s 미만 → 지시된 산식 (ⅱ)이면 `mv_refresh` 3235 s(round(2156.9 × 1.5)) — **draft PR로 보류**: 독립 리뷰가 이 값이
기록된 모든 운영 `mv_refresh`보다 짧다고 지적했다(n150 concurrent 96 min=5760 s·swap 73 min=4380 s, Dagster 1.22 h·load_jobs
1.59 h; 2026-10-15 odroid 경합 시 한 문장 >30 min). 이번 표본은 n=1·조용한 창·concurrent·원천 무변경(최선에 가까움)이고 swap은
odroid에서 잰 적이 없다. 상한은 daemon ON일 때만 집행되므로(지금 OFF) 소유자 재확인 뒤 머지한다. 또 3235 s와 지문 30 min이
겹치면 MV commit 뒤·릴리스 기록 전에 run이 끊겨 새 MV가 옛 `data_token` 아래 서빙되는 창이 생긴다(리뷰 M1).

**data_token이 바뀌었다(9fd1432f → 54ba1bc6, sha256 앞 8).** 원천은 그대로다. 같은 지문 SQL을 n150 옛 geo DB(같은 dump 원본,
release `e0db4ff8`)에 읽기 전용으로 돌리면 옛 토큰과 같은 값(sha `9fd1432fd257`)이 나오고, 표별로 odroid 현재와 비교하면 9개 중
**`region_radius_parts`만 다르다**(`mv_geocode_target` 포함 나머지 8개 동일). concurrent refresh도 `refresh_region_radius_parts`로
그 표를 `ST_Subdivide`로 다시 만들고, 지문은 그 도형 요약(점 수·Box2D)을 해시하므로 PostGIS/GEOS·아키텍처(n150 3.5.2 x86 → odroid
3.5.3 arm64) 차이가 토큰을 바꾼 것으로 **추정**한다(같은 호스트 재실행 결정성·GEOS 버전은 아직 확인 안 함). 소비자 영향은 지금 0이다(Map 기준선 행 0·concierge 커서 없음 — 2026-10-18 G-02 관측). 처리는
소유자 결정(tasks G-01 후속 d).

**지문 상한 10 min → 30 min**(소유자 결정, `DATA_FINGERPRINT_STATEMENT_TIMEOUT`, ADR-069 D5 개정, 이 PR). 이번 run 안 지문은
포함 317 s 단계, 단독 측정 245.6 s. 일부러 빨갛게: 상수를 `10min`으로 되돌리면 unit 2건 FAIL.

**G-06/G-07 live UI**(odroid `12505`, 관리자 로그인 — 비밀번호는 env로만 주입, 실행 로그·결과물에서 문자열 0건 확인 뒤 결과물
삭제). 실행 위치: n150은 npm 12 기본 정책(`allow-remote = none`, GitHub tarball 의존 거부)이라 우회하지 않고 **로컬 Windows**
(Node 25.9/npm 11, Playwright 1.61 chromium, AGENTS.md의 Windows fallback)에서 새 clone `main f338017` + `npm ci`. 기존 읽기 전용 live
스펙 7개(dataset-version·admin-browser-readonly·viewport-overflow·drawer-focus·browser-flows·admin-api-readonly·api-correctness):
**80 passed / 3 skipped**(키 생성 mutation 1건은 env 미설정으로 skip, match-set·reconcile 데이터 없음 2건). 기존 스펙에 data_token
UI·geometry timeout 화면이 없어 커밋하지 않은 임시 읽기 전용 스펙 4개를 데스크톱·모바일(390×844)에서 각각 **4/4 PASS**: releases
표의 `data_token`(active `dd1-…`)·superseded 행 "지문 없음" 배지와 사유 도움말·상세 대화상자 live preview; releases 조회 503을
page.route로 주입 → "일부 ops 데이터 로드 실패" 경고 → 재조회 복구; `/debug/geocode`에서 live 응답에 `geometry_error:
statement_timeout`을 주입 → "도형 조회 경고"+좌표 유지·오류 alert 없음 → 다음 실행 복구; 지연시킨 live 요청을 취소 → "요청을
취소했습니다"·늦은 응답 무시 → 재실행. "데이터 동일" 배지는 연속 같은 토큰이 없어(당시) live 재현 불가 — 단위 테스트(CI frontend)로
갈음. 실행 시점은 mv_refresh 전(관리자 비밀번호는 저장된 해시와 일치해 변경 없음).

## 2026-10-18 — G-01 배포(odroid geo CS)와 G-06/G-07 확인 범위(by claude)

- #583 머지(`d8370d0`, CI 5/5 green — integration-postgis가 새 모듈 3건 포함 skipped=0) 뒤 odroid geo code-server만
  얇은 layer로 교체했다: 기존 `codex-local/geo-health-merged-cs:ed8b2b116f29-…`(=`fff8396e`) 위에 n150에서 `pip wheel --no-deps`로
  만든 `kor_travel_geo`(sha256 `5e0bc46a…`)·`kortravelgeo_dagster`(`5fe2d907…`) wheel을 `--no-index --no-deps --force-reinstall`
  → 이미지 `48799d51…`(`claude-local/geo-g01-cs:d8370d0ff61c`, label revision `d8370d0`). `/opt/kor-travel-odroid/compose.yml`의
  CS `image:` 한 줄만 바꾸고(백업 `compose.yml.bak-g01-20261017T172041Z`) `compose up -d --no-deps geo-dagster-code-server`,
  17:22Z healthy·restart 0. 설치 파일 sha256 `kortravelgeo` 167·`kortravelgeo_dagster` 15가 `d8370d0`과 전부 일치, stdlib
  pyc·Common은 손대지 않았다. **API/UI는 바꾸지 않았다**(API 이미지 `ed8b2b1` 유지 — 바뀐 코드 경로는 CS의 유지보수 run만
  쓴다). 부작용: compose가 같은 서비스 라벨을 가진 Exited 백업 컨테이너 3개(`…-before-pool-queue-f5ffe3e1`·`…-before-geo580-1818a346`·
  `…-before-health-85124e73`)를 지웠다 — 이미지는 남아 있다. 롤백 = compose 백업 복원 후 같은 명령. geo schedule/sensor 상태는
  배포 전후 동일, daemon OFF 유지.
- **standalone `mv_refresh` 실측은 아직 못 했다.** 공용 instance의 run coordinator가 `QueuedRunCoordinator`이고 daemon이
  꺼져 있어 admin `refresh-mv`가 만든 run은 QUEUED에 머문다(그 사이 다른 tenant QUEUED run 3건 — transport 2·weather 1).
  daemon을 켜면 그 run들과 다른 tenant의 RUNNING schedule도 함께 돈다 → 소유자 결정 대기. load_jobs에 영구 queued 행을 남기지
  않으려고 호출하지 않았다.
- G-06(T-325 관리 UI): live 로그인용 관리자 비밀번호가 없어(odroid에는 해시만) 브라우저 live E2E는 실행하지 못했다. 같은 데이터의
  백엔드 쪽은 읽기 전용으로 확인 — `/v1/admin/ops/releases`(trusted proxy, `source_file_viewer`) 4행: active(2026-09-28
  `manual_rebuild`)만 `data_token` 있음, superseded `daily_delta`·pending restore 2건은 없음 → "지문 없음"은 live 재현 가능,
  "데이터 동일"(연속 같은 토큰)은 토큰이 1개뿐이라 live 재현 불가 — UI 단위/mock(`ops-data-token`·`dataset-version-detail-dialog`·
  `dataset-token`)은 main CI frontend job(이번 #583 run 포함 PASS)이 갈음한다. n150에서 vitest 재실행은 n150 npm 정책
  (`EALLOWREMOTE`, GitHub tarball 의존)으로 설치가 막혀 하지 않았다.
- G-07(geometry timeout 부분 성공·취소·재실행 live): 같은 이유로 live 미실행; `geocode-resilience.test.tsx`가 CI frontend에서 PASS.

## 2026-10-18 — G-01 mv_refresh 30분 취소 원인과 유지보수 SQL 상한 6h, 읽기 전용 실측(by claude)

**원인.** odroid 첫 standalone `mv_refresh`(`job_fb535a34…`, 2026-10-15 09:10Z 시작, 09:40Z 실패)는 링크 해소
UPDATE(`POSTLOAD_SQL`의 `tl_locsum_entrc`)에서 정확히 30분에 `QueryCanceled`로 끝났다. 30분은 앱/롤/DB 설정이 아니라
리프의 `SET LOCAL statement_timeout`이다 — `resolve_text_geometry_links(statement_timeout_ms=1_800_000)`와
`postload.py`·`record_mv_refresh_release`의 `'30min'`(2026-10-05 8a83980이 `0`→`'30min'`, ADR-068). Dagster
유지보수 엔진의 세션 값은 `0`인데 이것이 30분으로 **낮췄다**. 확인: 앱 롤 `rolconfig` NULL, 공용 PG 서버 기본값
`statement_timeout` 0(서버 cmd에 없음), geo API DSN 세션은 5 s(서빙). n150에서는 같은 문장이 30분 안에 끝났다
(n150 x86; 2026-08-26 concurrent 전체 96분·2026-09-28 swap 73분, 문장 단위로는 취소 없음).

**odroid 읽기 전용 실측(2026-10-17 15:5x~16:2xZ, load 1.8~4, 51~69 °C, CPU 캡 1.1~1.4 GHz).** 실패한 UPDATE를
그대로 `EXPLAIN (ANALYZE, BUFFERS)`(트랜잭션 rollback, 일치 0행, lock_timeout 5 s) — **120.0 s**(Merge Join, juso 6.4M
외부 정렬 546 MB). `tl_locsum_entrc` 6,405,091행 중 `bd_mgt_sn IS NULL` 3,498,719행(매 refresh마다 다시 조인되고 0행
일치 — 원천상 짝이 없는 출입구). `mv_geocode_target` 정의 쿼리 count **509.6 s**, `mv_geocode_text_search` 9.5 s,
`DATA_FINGERPRINT_SQL` **240.1 s**(상한 10 min). 따라서 평시엔 30분 안이고 2026-10-15 실패는 호스트 경합(당시 load
≈20) 중 한 문장이 30분을 넘은 것으로 본다(당시 PG 로그 없음, 같은 시간대 다른 geo job·잠금 없음 — 사후 확정 불가).
비교로 시험한 인덱스 친화 재작성(`COALESCE` 동치 키 추가)은 오히려 느려(155 s vs 82 s, SELECT 형태) 채택하지 않았다.

**수정(PR, 이 브랜치).** `MAINTENANCE_STATEMENT_TIMEOUT = '6h'`(`infra/engine.py`, = `mv_refresh` run 상한 21600 s)
하나로 6곳 + `record_mv_refresh_release`를 바꿨다. 첫 안(하한 helper — 0을 유지)은 독립 적대 리뷰 2인이 `statement_timeout_ms=0`
의미 변경(t177 harness)·daemon OFF/worker 사망 시 DB 쪽 상한 소멸·ADR-068 미개정을 지적해 버렸다. ADR-068 개정, ADR-069
D5 괄호, `resources.py` docstring 정정. 효과 결박: 통합 테스트가 실제 트랜잭션 안 `current_setting`을 DO 블록으로 검사
(Dagster 세션 0 → `6h`, `0` 인자 → `0`), Dagster 테스트가 `상한 ≥ mv_refresh run 상한`을 검사 — 일부러 빨갛게(상수를
`30min`/1,800,000으로) 해 실패를 확인했다.

**같은 세션의 다른 읽기 전용 확인.** G-09: n150 Map 컨테이너 → odroid `POST /v2/reverse`(Map의 발급 키, 서울 40점 순환,
warm-up 10 제외) N=240 전부 200, **p50 51.7 ms·p95 132.4 ms·p99 212.2 ms**(최소 41.8·최대 224.9, 단일 클라이언트 순차,
2026-10-17 16:07Z, odroid load 1.8~2.0·62 °C). 스탬프 경로 비용은 기존 ≈2.5 µs/요청(2026-10-13) — 소유자 결정(2026-10-18)으로
reverse p50 회귀 <5% 수용은 이 경로 비용 측정으로 갈음한다. G-04: odroid API/CS 컨테이너의 설치 `kortravelgeo` 167·
`kortravelgeo_dagster` 15 파일 sha256이 git `ed8b2b1`(#579)·현재 main과 **전부 일치**(#580은 `docker/api.Dockerfile`만),
`kortravelcommon` 10 파일이 Common `344d91c`(pyproject 핀)·`c4859588`(이미지 라벨)과 일치, wheel `direct_url`은
`/tmp/geo579-wheels`; stdlib pyc 686/686 checked-hash(API 3.12.15·CS 3.12.14), site-packages는 timestamp pyc; API HC는
`kortravelcommon.http_health`, CS HC는 Manager 정본의 legacy 인라인 probe(`os.kill(1, 15)` 경로 포함, 운영 override).
G-11: geo API/CS 마운트는 `/data`(ro, `app-data`)·`/app/data/backups`뿐 — `/app/data/source`·materialized 공유 bind 없음,
NVMe `/mnt/media`(PGDATA·docker 모두 NVMe). G-02/G-03: Map `ops.kor_travel_geo_releases` 0행·items 0(기준선 미기록 —
Map 센서 기본 STOPPED), concierge `kor_travel_geo_data_token` 커서 없음·`travel_places` 1,233행 토큰 NULL(기준선 미기록);
geo 현재 `data_token` `dd1-…`(sha256 앞 12 `9fd1432fd257`), 활성 릴리스 1(2026-09-28 14:20Z), 비종결 load_jobs 0,
advisory lock 0, geo 활성 Dagster run 0, active 키 3. G-10: n150 geo-api 컨테이너 로그 24 h(정지 15:50:17Z 직전까지)
peer는 loopback healthz 8,399건뿐 — 소비자 peer 0(`docker logs --since 24h … | grep -oE '<ip>:<port> - "<method> <path>'`
집계).

## 2026-10-17 — Geo 잔여 작업과 최신 운영 부분 수용 정산(Codex C)

- 최신 main cae24c6와 OPEN PR0, main CI/OpenAPI SUCCESS를 읽기 전용으로 확인했다.
  #573–580의 머지·기존 구현과 문서의 예전 준비/미머지 문구를 구분했다.
- 운영자 공개 요약11:58:07 UTC 기준 전체77/실행16(14 healthy·2 noHC),
  Geo API/UI/CS healthy·restart0/OOM false·간격30/30/90초, daemon OFF·YAML463c8326 유지다.
  image revision label을 whole-module/metadata/pyc 검증으로 확대하지 않았다.
- 이전 root 증거의 cadence 실제 적용·동일 Admin 주소 예제/지도 PASS·idle90초×3 관측을 정산했다.
  idle host9.0395→6.3629%는 통제되지 않은 관측이며 수집/실부하/RSS 개선 보장이 아니다.
- 남은 것은 standalone mv_refresh 실측/상한, 소비자 Track1 기준선/동일/변경/재개,
  T-325 전체 UI/성능·실작업 메모리·n150 은퇴·artifact/재적재 bind 확인 등이다.
  tasks 전체 미완료 체크와 과거 journal 원문은 유지했다. 상세는
  [잔여 작업 감사](audits/2026-10-17-remaining-work.md)에 근거·선행/다음 행동으로 묶었다.
- 이번 변경은 문서4개뿐이다. 비밀/환경파일·운영 SSH/SDK/DB/Docker·브라우저 실행0,
  새 CPU 측정·서비스/config/test 변경0. 사용자 지시로 [skip ci]를 사용하고
  full suite/이미지 build/live 재실행 없이 diff-check·문서 링크·사실만 검증한다.

## 2026-10-16 — 상태 점검 실행 간격 3배(Codex)

- 사용자 지시로 API 이미지 기본 interval10→30초와 실제 운영 API/CS/UI의 interval 전용
  Compose override(30/90/30초)를 추가했다. Test·timeout·retries·start-period·수집/복구/튜닝은
  유지하며 실패 감지가 늦어질 수 있음을 운영 안내에 기록했다.
- 실제 배포·재측정은 독립 리뷰와 머지 후 별도로 수행한다. 여기서는 운영을 변경하지 않았다.

## 2026-10-16 — 최종 이미지 stdlib cache와 API 생존 확인(Codex D)

- Geo578 위 별도 ext4 작업 트리에서 Common37 source344d91c를 API extra core-only와
  Dagster 기존 extra에 고정했다. 최종 runtime Python/root로 --stdlib를 실행한 뒤 CS appuser를
  보존한다. API VCS 의존성 설치에 필요한 git만 빌드 의존 목록에 추가했다.
- API 이미지 기본 health는 /v1/healthz·PORT를 쓰고 원 배포 수치를 유지한다. Common header-only
  2xx와 기존 urllib full-body 차이, 실제 Compose override 별도 정산을
  [안내](runbooks/image-health-bytecode.md)에 기록했다.
- 새 이미지 계약 회귀를 구 source에서 실행해5 FAIL을 보존했다. 수정 후 실행 argv/종료코드·
  default/override port·설치 의존성·실제 quiet loopback 2xx/redirect/503을 확인했다.
- CodeGraph MCP가 현재 도구에 없어 CLI init/status/context/impact를 사용했다.
  Python1915 PASS/141 SKIP, Dagster148 PASS, 설치 wheel/관련16 PASS,
  Ruff/mypy168파일·계층167파일·OpenAPI 통과. skip은 DB 실제 검증으로 세지 않는다.
  첫 별도 환경의 Geo 패키지 미설치 실패는 설치 후 재검증했고 Docker 이미지는 실행하지 않았다.
  원본/다른 작업자 변경과 운영은 건드리지 않았다. 실제 Docker build·ARM·배포/성능은 NOT_RUN.


## 2026-10-16 — 명시 origin 기반 Common native 복구 센서 채택(Codex)

- Common d1aa4bb로 Dagster 의존성만 갱신하고 선택적 native incarnation 복구 센서를
  연결했다. origin 미설정/빈값/잘못된 값은 센서 미등록으로 기존 Definitions를 보존한다.
  올바른 형식으로 명시한 경우에도 기본 STOPPED이며 운영값은 저장소에 넣지 않는다.
- 기존 backup_verify의 인프라 재시도만 유지하며 다른 jobs·schedules·executor·태그·
  튜닝·API·UI를 바꾸지 않는다. DefaultRunLauncher와 per-run origin/전송 태그·PID1/시계
  판정은 공통 모듈이 소유한다.
- 신규 회귀를 기존 소스에서 실행해 16 FAIL/3 PASS를 확인했고, 구현 후 관련 33 PASS를
  확인했다. 별도 실제 Common VCS 설치 환경에서는 Dagster 전체 148 PASS/10 warnings,
  Ruff·mypy(168파일)·계층 계약 통과를 확인했다. 실제 운영 설치/환경 설정/활성화/복구/E2E는
  수행하지 않았다. 초기 core 미설치의 1 FAIL/147 PASS, 생성 build 폴더를 포함한 Ruff 오류,
  own venv에 없는 lint-imports script 호출 실패는 보존 후 환경을 교정했다.
- 사용자가 승인한 별도 ext4 작업 트리에서 작업했다. 첫 reference clone은 linked checkout
  제한으로 실패했고 plain clone으로 준비했다. 기존 worktree·운영 자료는 변경하지 않았다.

## 2026-10-16 — Common 순수 gRPC 상태 조회 소비 준비(Codex)

- Dagster 패키지의 Common pin을 ad988a5로 갱신하고 grpc-health 선택 extra를 명시했다.
  Geo 본체/API에는 Common·Dagster·gRPC를 새로 강제하지 않는다. 이 저장소에 CS healthcheck
  선언이 없어 실제 선언 소유 Manager #486의 소비 이미지 선행 설치 조건을 문서화했다.
- 기존 Common 73e3의 세 runtime 파일은 byte 동일하다. constraints·수집·DB·복구·주기·
  GDAL 직렬 빌드·Next worker2·UI/NPM 설정은 유지했다. 새 상태 조회에는 kill/DB reaper가 없다.
- OLD 선언/설치본 2 FAIL→신규 실제 설치 회귀 8 PASS, Python 전체 1907 PASS/141 SKIP,
  Dagster 129 PASS, Ruff/mypy/실제 lint-imports PASS. frontend gen/lint/type/269 tests/build PASS.
  DB 미제공 skip과 초기 PATH·Ruff 오류/무동작 lint-imports 호출은 로컬 원문으로 보존했다.
- 작성자 검증만 수행했다. 독립 2인 리뷰·실제 이미지/CLI 검증·운영 배포·성능 비교는 후속이며,
  liveness 성공을 정의/worker/DB readiness 또는 장애 복구 성공으로 표시하지 않는다.
  상세 경계는 [Common 상태 조회 채택](common-grpc-health-adoption.md)을 따른다.

## 2026-10-15 — 종료 회귀 대역의 준비 marker 원자 게시(Codex)

- exec 회귀 대역의 준비 JSON을 임시 파일 작성 후 replace로 게시한다. reader가 파일 생성과
  본문 쓰기 사이의 빈 내용을 읽는 시험 자체의 경합을 방지한다. 실제 제품/API CMD는 2099와 같다.
- 종료 계약/기존 배포 회귀 8 PASS, 해당 시험 ruff·diff PASS. 운영 호출은 없다.

## 2026-10-15 — API shell의 종료 신호 전달 경계 보강(Codex)

- 실제 Dockerfile CMD를 본인 Linux 임시 session에서 실행해 shell 아래 별도 API 대역 PID를
  확인했다. 기본/명시 host·port 두 회귀가 OLD 2 FAIL이었고 exec 추가 후 직접 PID/SIGTERM
  handler·exit0과 인수 보존을 확인했다. 다른 Docker·운영 프로세스에 신호를 보내지 않았다.
- API CMD의 exec 한 단어만 추가했다. pip/의존성/환경/timeout/동시성 튜닝은 바꾸지 않는다.
  초기 신규 시험 ruff의 import 순서/suppress 제안은 수정했다. 실제 Uvicorn 운영 drain과
  새 이미지 배포 검증은 후속이며 로컬 대역 시험을 운영 성공으로 세지 않는다.
- 실행 중인 c324 ARM64 context는 변경하지 않았다. 새 HEAD API와 CS/UI 최종 label을
  순차 export/검증하며 두 독립 reviewer가 이 종료 계약 delta를 다시 검토한다.
- 새 종료 회귀+기존 deploy_app 8 PASS, backend unit 전체 1,903 PASS/41.47초, 전체 ruff PASS.
  PG DSN 없이 unit만 실행했으므로 실제 PG integration은 NOT_RUN이다.

## 2026-10-15 — ARM64 GDAL 컴파일의 실제 OOM과 빌드 동시성 제한(Codex)

- UI 최종 8614 재빌드는 CPU2·2GiB에서 270.843초에 완료했고 worker2를 확인했다.
  샘플 cgroup 최대는 여전히 2GiB이므로 전체 peak 메모리 감소로 표시하지 않는다.
- API는 GDAL C++ 병렬 컴파일 중 cc1plus Killed와 cgroup oom/oom_kill 각1로 실패했다.
  원래 실패 로그를 보존했다. 공식 GDAL의 parallel=True 기본과 setuptools 사용자 설정
  덮어쓰기를 확인하고 실제 소형 extension 2개에서 compiler 동시2→1·양쪽 성공을 검증했다.
- API/CS의 해당 pip 빌드 동안만 임시 HOME에서 parallel=1을 사용하고 같은 RUN에서 제거한다.
  버전/constraints/base/런타임 동작은 보존한다. 새 SHA ARM64 빌드·검증·독립 리뷰가 남았고
  운영 변경은 하지 않았다. [관측과 범위](reviews/2026-10-15-local-arm64-build-budget.md).

## 2026-10-15 — 로컬 ARM64 UI 빌드의 worker 예산 제한(Codex)

- CPU2·2GiB BuildKit에서 Next가 page data worker 15개를 만들고 메모리 1.988~1.991GiB에
  닿는 것을 관측했다. 오래된 7eef build의 본인 CLI 하나만 SIGINT로 종료했고 exit130·
  elapsed627.889초를 보존했다. OOM이나 성공으로 분류하지 않는다.
- 설치 Next16.2.12의 공식 config type/schema/default 소스를 확인하고 experimental.cpus=2를
  설정했다. 실제 production config loader가 2를 읽으며 기존 strict mode·alias/fallback은 유지한다.
  API/Dagster 튜닝이나 Dockerfile·의존성 변경은 없다. 최적값 확정 대신 관측 예산에 맞춘 제한이다.
- 최종 SHA에서 같은 자원 한도의 ARM64 재빌드와 worker/메모리 실측을 진행한다.
  [근거와 한계](reviews/2026-10-15-local-arm64-build-budget.md)에 RSS/cgroup 구분을 기록했다.

## 2026-10-15 — 적대 리뷰의 모호한 DB 진단 분류 경계 보강(Codex)

- 구조화된 driver primary 메시지가 없을 때 str(orig)의 무관한 DETAIL 문구를 statement
  timeout으로 오인하는 반례를 재현했다. SQLSTATE 57014도 사용자 취소와 공유하므로 primary가
  없거나 비문자열이면 원 DB 오류를 전파한다. 확인된 primary statement timeout만 기존처럼
  point·typed geometry_error로 격리하며, 사용자 취소·ProgrammingError는 성공으로 바꾸지 않는다.
- 기존 7eef geometry source에 새 회귀를 적용해 10 FAIL/4 PASS를 확인했다. 세 보조 조회와
  diag 누락·primary 누락/비문자열·사용자 취소 primary, client의 모호한 오류 전파를 포함한다.
  변경 뒤 관련 188 PASS, 전체 ruff·mypy 167파일 PASS. DTO·OpenAPI·SQL·timeout·튜닝 변경은 없다.
- 최종 backend unit 전체 1,901 PASS(36.84초). PG DSN 없이 실행했으며 실제 PG integration은
  NOT_RUN이다. 검증 때문에 운영·보존 DB를 변경하지 않았다.
- 이전 SHA의 로컬 ARM64 UI 빌드는 최종 배포 증거로 사용하지 않는다. 최종 SHA로 API/CS와
  UI를 다시 빌드하며 운영 build/load/restart는 아직 실행하지 않았다.

## 2026-10-15 — Dagster 상세·콘솔의 명시 조회와 종료 실행 polling 중단(Codex)

- Common DagsterOperations의 기존 controlled selection을 사용하며 첫 run의 상세를 자동
  선택하지 않는다. 내장 콘솔도 열기 버튼으로 시작하고 닫으면 iframe을 제거한다.
- 성공·실패·취소가 확정된 상세는 자동 polling을 멈추고 수동 갱신은 유지한다. 활성·미확인
  상세는 기존 15초, 요약·실패 목록은 기존 30초에 다시 조회한다. 장애 직후의 자동 retry를
  제거해 겹친 요청을 줄이고 다음 주기·수동 갱신으로 복구한다. 기존 시간·본문 상한은 유지한다.
- 기존 코드에 새 회귀를 적용해 7 FAIL/7 PASS를 확인했다. 초기 선택 검증의 effect 대기를
  보강한 별도 OLD 재현도 1 FAIL/3 PASS였다. 변경 후 관련 14 PASS, 해당 atom 전체 frontend
  261 PASS, type/lint PASS다. 지오코딩 UI atom과 최종 통합 검증·live E2E는 별도로 수행한다.
- 실제 상태 조회의 단발 timeout과 tick 필드 분리, 3쌍 교차 비교를 수행했다. exhaustive
  status 필터를 제거하면 현재 데이터에서는 빨랐지만 Dagster bulk 경로의 전체 이력 rank
  비용과 timestamp 동률의 상한 차이가 있어 채택하지 않았다. 기존 3건 제한 조회를 유지한다.
- CodeGraph MCP가 WSL 프로젝트 경로를 읽지 못해 Linux CLI sync → status → context로
  호출자·Common 연결·상세 hook·콘솔의 영향을 확인했다. 제품 DB/스키마·query·timeout 변경은 없다.
- 상세와 제한은 [검증 기록](reviews/2026-10-15-dagster-monitor-demand.md)에 적었다.

## 2026-10-15 — 관리 지오코딩 부분 실패 표시와 요청 취소(Codex)

- typed geometry_error는 응답 JSON뿐 아니라 주소 요약의 경고로 표시한다. 주소 문자열이
  없는 후보도 경고를 숨기지 않으며 확인된 좌표와 확보한 도형은 유지한다. 다음 실행의 정상
  응답에는 경고가 사라진다. primary HTTP 오류는 기존 오류로 표시하고 부분 성공으로 바꾸지 않는다.
- geocode 실행은 caller AbortSignal을 기존 공개 JSON helper/BFF/API 경계에 전달한다.
  취소 버튼·새 제출·화면 이탈이 이전 요청을 취소하고 버전을 무효화한다. 취소를 무시한 늦은
  응답·실패·finally가 다음 실행 결과나 loading 상태를 덮지 않는다. 자동 재시도는 추가하지 않는다.
- OLD의 새 UI 회귀는 5 FAIL/1 PASS였고 NEW 관련 26 PASS·전체 261 PASS였다.
  최초 테스트 hook이 mock 함수를 반환해 생긴 부수 timeout은 hook 반환을 제거한 뒤 제외했다.
  경고·signal 전달·stale guard·unmount abort 삭제의 돌연변이 4종도 모두 거부했다.
- type/lint·기본 Turbopack production build PASS. 최초 build는 외부 node_modules symlink의
  filesystem root 제약으로 실패했고, 본인 ext4 검증 디렉터리에 동일 lock의 의존성을 복사해
  통과했다. 공유 의존성이나 제품 설정은 바꾸지 않았다. react-doctor offline은 오류 0·기존
  경고 14·score 90이며 baseline과 경고 파일/rule/fingerprint가 전부 같다. 새 경고는 없다.
- backend unit 전체 1,887 PASS(47.74초). 테스트 PG DSN 없이 실행했으며 실제 PostgreSQL
  integration은 이번 실행 범위에서 NOT_RUN이다. 운영 DB나 보존 DB를 시험에 사용하지 않았다.
- 이 기록은 운영 배포·독립 리뷰 두 건·live E2E 통과를 뜻하지 않는다. 같은 Admin 예제의
  배포 전후 실측과 사용자 취소·부분 실패·재실행 검증은 후속 게이트다.

## 2026-10-15 — 좌표 성공과 보조 geometry statement timeout 격리(Codex)

- 확인된 geometry SQL statement timeout만 GeometryTimeoutError로 구별한다. 유효 point가 이미
  있으면 v2 geometry_error를 명시하고 point·주소·confidence를 보존한다. primary 실패·사용자 취소·
  lock/connect·programming 오류는 성공으로 바꾸지 않는다. 기존 supplemental road의 broad catch도 좁혔다.
- 같은 요청의 timeout도 중복 재조회하지 않고 다음 요청은 새로 조회한다. 실제 ASGI 회귀로 부분
  응답·원문 오류 비노출·다음 요청의 복구를 검증했다. OpenAPI와 TypeScript를 함께 재생성했다.
- OLD 회귀는 보조 처리 5 FAIL/24 PASS였다. 초안의 road fake engine에 begin이 없어 생긴 별도
  실패는 테스트 대역을 보완한 뒤 제외했다. 광범위 catch·point guard 삭제·사용자 취소 오분류·
  관측 누락·경고 누락·raw label의 돌연변이 6종도 각각 다른 회귀로 거부했다.
- geometry checkout+SQL 경계 histogram을 추가해 유한 kind/outcome만 기록한다. SQL timer와 달리
  connection 획득도 포함하며 CPU/lock/I/O 시간을 분해한 것으로 해석하지 않는다.
- 운영 비교 기준에서는 같은 Admin 예제가 geometry off 200/1169ms, on 504/E0504/6239ms였다.
  단발 관측이며 E0504만으로 SQL 원인을 단정하지 않는다. 운영 제품은 아직 이 변경으로 배포하지 않았다.
  관리 UI 경고·취소/stale 격리와 두 독립 리뷰/live E2E는 후속 단계다.

## 2026-10-15 — geometry 보조 조회의 요청 내부 중복 제거(Codex)

- 같은 building lookup 인자 네 개가 같은 후보는 요청 안에서 결과와 miss를 공유한다. 다음 요청에
  남기는 전역 cache는 없으며 이미 확보한 geometry는 다시 읽지 않는다. 엔진·pool·SQL·튜닝값은 유지한다.
- 새 회귀를 원본에 실행해 중복 조회/기존 geometry 재조회 3 FAIL을 확인했고, 수정 후 관련 v2와
  요청 수명 회귀 146 PASS를 확인했다. 서로 다른 lookup 인자·요청 간 비공유·geometry 미선택도 검사했다.
- 운영 속도 개선률을 측정한 것은 아니다. 같은 Admin 예제의 비교 측정과 geometry timeout 격리,
  요청 취소 UI, 독립 리뷰·live E2E·배포는 후속 단계다.

## 2026-10-15 — ADR-070 accepted + Track 1 기준선 규칙 + GeoIP off(소유자 결정, 문서만, by claude)

같은 날 소유자 결정을 PR #575에 반영했다(코드 변경 없음).

- **ADR-070 accepted**: §14-8 = n150 dump 수동 복원(지름길 (a))으로 갈음, 풀로드는 다음 재적재 때; §14-12 = odroid 이전 확정,
  0.95 GiB anon 게이트 대신 사후 메모리 관찰; §14-21 = 소비자별 공개 키 — active 라벨 `kor-travel-map`·`pinvi-api`·
  `kor-travel-concierge`(concierge 키는 ≈09:00Z 발급; 그 전 concierge는 VWorld 형식 키로 odroid geo 401 — DB에 키가 있어 폴백이 꺼진
  ADR-070 D2 함정 그대로, 지금은 정상).
- **Track 1 기준선 규칙**: 저장된 `data_token`이 없던 소비자가 처음 받은 토큰(n150은 0028이라 토큰이 없었다 → odroid 첫 토큰)은
  기준선으로 저장만 하고 재해석하지 않는다 — 재해석은 저장값과 새 값이 둘 다 있고 다를 때만. 열 제약 odroid의 재지오코딩 폭주
  방지. ADR-069 D8 amendment, ADR-070 실행 기록 8, `api-reference/v2/dataset-version.md`·`llm-summary.md`. 소비자 구현은 Map
  ADR-109·concierge.
- **GeoIP gate**: 운영(n150·odroid) `off` 유지 — `.env.prod.example`을 `strict`→`off`(날짜 주석), ADR-037에 운영 메모(supersede 아님).
- **T-326b 다음 한 걸음**: schedule 재가동 전 운영자가 odroid standalone `mv_refresh` 1회를 돌려 소요를 전달 → D4 상한 코드.

## 2026-10-15 — T-324·T-325 원장 정리, T-326 실행 상태 기록(복원 경로), 문서만, by claude

odroid 이전(2026-10-14~15, 운영자 수행)과 #573·#574 머지 뒤 백로그를 실제 상태에 맞췄다. **코드 변경 없음.** 근거는 운영자
확인 사실 + 2026-10-15 08:2xZ 읽기 전용 재확인(odroid·n150 각각 geo-api 컨테이너 안에서 DSN으로 SELECT만; env는 비밀이 아닌 키만
출력, 키 값은 "비어 있지 않음"만).

**재확인 수치.** odroid: Alembic `0029_t325a_data_fingerprint`; 활성 릴리스 `e0db4ff8…`(2026-09-28 `manual_rebuild`, n150 것 그대로)
지문 비NULL; `geo_cache` 2행(최초 2026-10-14 21:17Z); `ops.public_api_keys` active 2건(`kor-travel-map` 08-08, `pinvi-api` 10-14);
`count(*)` `mv_geocode_target` 6,416,637(27.6 s)·`tl_juso_text` 6,416,637(83.9 s); DB 31 GB; load ≈24. 이미지: geo code-server
`linux/arm64`·dagster 1.13.24·dagster-postgres 0.29.24·sqlalchemy 2.1.1·GDAL 3.10.3, 공용 plane daemon·webserver dagster 1.13.24.
env: trusted CIDR loopback만, 백업 스케줄 false, VWorld 키 있음, `KTG_DAGSTER_URL=…:11002`, 공개 URL `dagster-sub.`. 상태:
plane daemon·webserver `unhealthy`, geo-ui `unhealthy`(healthcheck 5 s timeout, UI는 307 응답). access log 2 h peer: loopback 592·
`.14` 1. n150: geo DB Alembic 0028(지문 열 없음), geo-api·geo-ui Up, code-server Exited.

**원장.** T-324(마지막 항목을 odroid 이미지 버전으로 효과 확인)·T-325a+b+c를 `tasks-done.md`로. T-325는 실행되지 않은 수용 기준만
"T-325 잔여 검증"으로 남김(UI live·reverse p50·backfill 직후 캐시 0행 기록). T-326a~c에 2026-10-15 상태 블록: 적재는 풀로드가
아니라 지름길 (a) 복원 — T-326b 수용 기준의 (a) 분기(rc=0 + count)로 적재 몫 충족, 남은 것은 standalone `mv_refresh` 실측 → D4
상한 코드(schedule을 켜기 **전**), 복원 소요 기록, ADR 상태 줄. T-326c는 구체 점검 6개.

**발견.** (1) D2·T-326a·런북의 `WHERE active`는 존재하지 않는 열 — `WHERE state = 'active'`로 정정. (2) ADR-070 D8 "복원이면 재계획
0"은 양쪽 토큰 존재를 가정했는데 n150에는 `data_token`이 없었다(NULL → 첫 토큰) — 소비자 규칙에 따라 0 또는 1건, T-326c에서 측정.
(3) n150 geo-api가 아직 떠 있어 T-326c의 "n150 stop 상태" 전제가 서지 않았다. (4) GeoIP gate는 odroid·n150 둘 다 `off`
(`.env.prod.example`은 `strict`) — 이전으로 생긴 차이는 아님, 기록만.

**문서.** ADR-070 상태 줄 갱신(여전히 proposed) + "실행 기록" 절; ADR 색인; `.env.prod.example`(CIDR·Dagster URL·VWorld 폴백·
소스 경로 주석)·`docs/ports.md` 12502 행을 공용 plane 사실로 정정; CLAUDE.md ADR 범위 070.

## 2026-10-14 — Odroid 장애로 운영 E2E 미실행, 사용자 지시에 따른 머지

- 사용자 보고로 운영 Odroid 중단을 확인했다. live E2E·UI E2E는 실행하지 못했으며 PASS로 표시하지 않는다. 사용자가 현재 PR의 E2E 선행 조건을 명시적으로 유예하고 머지 후 남은 작업을 계속하도록 지시했다.
- 이번 예외와 복구 뒤 검증은 [운영 E2E 미실행 기록](reviews/2026-10-14-odroid-e2e-deferred.md)에 남긴다. 운영 배포와 후속 검증은 실제 결과까지 미완료로 남긴다.


## 2026-10-14 — T-325c 데이터 지문 관리 UI 구현 중

- data_token 동등성·없으면 판정 불가·version_token 관측용 규약을 관리 UI와 API 문서에 반영했다. 행 순서 대신 previous_serving_release_id로 실제 이전 활성화를 찾고 누락된 이력에서는 동일성·연속 실패를 추측하지 않는다. 데이터 동일/지문 없음 배지·실패 사유 도움말·두 활성화 누락 경고·실제 미리보기의 지문을 표시한다.
- 최초 집중 19 PASS·전체 UI 249 PASS 뒤 리뷰 회귀 4건을 추가했다. 집중 상세 11 PASS·전체 UI 253 PASS·최종 lint/type/build PASS다. 원래 상세 컴포넌트는 새 의미 회귀 2건에서 실패했으며 원문을 보존한다. ops 표 회귀 3 PASS. 리뷰에서 확인한 재조회 실패 뒤의 오래된 동일성 표시를 제거하고 정상 status/available/current 토큰만 비교한다. ReactDoctor가 지적한 상세 화면 복잡도는 미리보기 결과 분리로 해소했다(기존 범위의 경고 14건은 남는다). 두 독립 적대 리뷰 재검토는 소스 PASS·OPEN 0이다. 후속 live UI 검증은 미수행이며 운영 배포/backfill 완료로 표시하지 않는다. CodeGraph MCP가 ext4 인덱스를 읽지 못해 Linux CLI context/status로 영향도를 확인했다.


## 2026-10-13 (T-325 #573 적대 리뷰 1·2차 반영 + prod 재실측 + 소유자 결정, by claude)

PR #573(draft)에 리뷰 두 차례를 반영했다(정본은 ADR-069 구현 기록 9~18). 위 T-325a+b 항목의 "50% 기준 통과"는 조용할 때 측정
기준이며, 아래 재실측으로 경합 시에는 넘는다.

**1차(head `b559d3e`, HIGH 3).** H1 — 스캔 snapshot이 lock보다 이르므로 스캔 전 활성 release를 읽고 lock 뒤 바뀌었으면 NULL +
`superseded_during_scan`(NULL을 받는 쪽은 앞선 활성화를 대체하는 늦은 활성화 자신; 다음 활성화·backfill이 고침). H2 — `geo_cache`
키에 `version_token`; 스탬프를 라우터에서 `AsyncAddressClient`로 옮겨 키와 응답 `dataset`이 같은 값(활성화 DELETE는 최적화가 됨).
H3 — `record_mv_refresh_release`가 `publication_guard`(load_jobs FOR UPDATE + lock_timeout 5s) 전에 스캔. M1 — v1 전용
`zip_repo` 표 둘을 빼 9표, lint가 `infra/*_repo.py` 전부 스캔. M2 — 스캔 전 `pg_attribute` 대조(`schema_drift:<표>`). M3' — 0029
이전 DB 읽기·쓰기 내성(`schema_missing`), hot-swap Alembic revision preflight. M5 — 스탬프 조회 실패 1초 캐시. M6 — CI
`integration-postgis`(postgis 16-3.5 서비스, 37건, skip 0 강제).

**2차(head `4a8d7f03`, HIGH 없음).** M4 개정 — hot-swap·rollback은 restore DB(또는 이전 DB)의 활성 snapshot 지문을 **상속**하고,
없을 때만 HOT_SWAP lock 안·rename 전에 2분 예산으로 스캔(대개 fail-open + backfill). Alembic preflight 우회 플래그를
`allow_schema_revision_mismatch`로 분리. 스탬프 없으면 결과 캐시 읽기·쓰기 생략. lint의 v2 메서드 집합을 네 진입점에서 AST로 유도.
fail-open 경고 로그 + `ktg_data_fingerprint_failures_total{reason}`. CI는 파일별 하한 + `alembic downgrade -1 && upgrade head`.
빈틈 테스트: 실제 클라이언트 search·regions 스탬프, geocode 한 번 읽기(키=스탬프), 상속/스캔 위치/fail-open(hot-swap 왕복),
0029 이전 repository 읽기. 라이브 hot-swap 왕복이 pre-rename 엔진의 `search_path` 누락(`UndefinedFunction`)을 잡았다.

**재실측(9표 + 열 대조, 13:47Z).** 485.8 s 성공, drift 없음 — 단 n150 load 10~20·IO pressure 70~95%(다른 세션 작업). 조용할 때
57/103 s. **소유자 결정**: 경합 시 fail-open 수용, 지렛대 추가 없음(활성화가 90일 2회로 드묾, 600 s 초과만 fail-open, NULL 비용은
지연뿐, 남은 지렛대는 감지력을 깎음). 운영 규칙·재검토 조건은 ADR-069 "재실측" 문단.

**검증.** n150 unit 전체·ruff·mypy·lint-imports·OpenAPI check 초록; throwaway PostGIS 통합 35 + hot-swap 왕복 3(API 이미지
컨테이너, pg_dump 16.15); 일부러 빨갛게 — 1차 21개 변형 + 2차 M4 3개(상속 무시·rename 뒤 스캔·rollback 시도 미전달)와 M3' 엄격
읽기, 스탬프 단위 2개 전부 빨강. CI 5 job 초록.

## 2026-10-13 (T-325a+b 구현 — 데이터셋 `data_token` + v2 `dataset` 필드, ADR-069 accepted, by claude)

소유자가 ADR-069 추천안 4개를 모두 승인(서빙 내용 지문·fail-open·geometry 요약 지문·활성화마다 `geo_cache` 전체 삭제)해
상태를 `accepted`로 바꾸고 PR-1(T-325a+b)을 구현했다. branch `feat/t325-data-token`(origin/main `3ee05ee`에서), draft PR #573.

**구현.** `infra/data_fingerprint.py`(신규) — `DATA_FINGERPRINT_TABLE_SPECS` 11표, `DATA_FINGERPRINT_SQL` 한 상수(표마다
`sum(hashtextextended(행 입력, 0)::numeric)` → `md5(string_agg(t:h ORDER BY t))`), `compute_data_fingerprint(conn)`(savepoint +
`SET LOCAL statement_timeout='10min'`, 성공·실패 모두 ROLLBACK TO, 실패는 `timeout`/`exception:<Class>`로 돌려줌).
`_insert_dataset_snapshot_and_release`는 active + 인자 None이면 **advisory lock 앞**에서 지문을 계산하고(실패 시 `notes`에
`data_fingerprint_failed: <code>`), lock 뒤 release INSERT 다음에 인자와 무관하게 `GeoCacheRepository.clear_on(conn)`(`clear()`와
SQL 상수 공유). `hotswap.py`·`partial_restore.py`·`postload.py`는 손대지 않았다. `derive_data_token`(`dd1-`),
`DatasetVersionEntry.data_token`·`ServingRelease.data_token`, `AdminRepository.current_dataset_ref()`·`fingerprint_active_release()`,
`ktgctl serving fingerprint-active [--dry-run]`(dry-run은 READ ONLY transaction; 실제 backfill은 스캔 뒤 activation lock을 잡고 활성
snapshot이 그대로일 때만 씀), Alembic `0029_t325a_data_fingerprint`. T-325b: `DatasetRef` + 네 v2 응답 `dataset`,
`api/dataset_ref.py`(프로세스 TTL 10초, 시계 주입, 조회 실패는 생략·미캐시), 핸들러 `model_copy`.

**설계와 달라진 것(ADR "구현 기록" 절).** (1) 첫 prod dry-run(설계 원안 `to_jsonb(row) - …`)이 10분 timeout — 폴리곤을 GeoJSON으로
만든 뒤 버리는 비용. D1의 첫 지렛대(열 명시, `ROW(…)::text`)로 바꾸고 열 목록을 lint 두 겹(DDL·MV select 파싱 단위 테스트 + live
`pg_attribute` 통합 테스트)으로 고정했다. (2) revision id는 35자 원안이 `varchar(32)`를 넘어 `0029_t325a_data_fingerprint`.
(3) reverse는 `postal_bulk_delivery`를 읽지 않는다(우편번호는 `mv_geocode_target.zip_no`) — 캐시 무효화 reverse 케이스는
`tl_sppn_makarea`로, geocode 케이스는 v2가 구역명을 싣지 않아 공유 geocode 캐시층에서 단언. (4) `postal_pobox`는 v1 전용으로 확인.

**prod 실측(n150, 읽기 전용, `systemd-run` unit, 배포 API 이미지 + PR 소스 마운트, DSN은 API 컨테이너 env에서 이름으로).**
대상 heap+toast 6.98 GB. 1회 `to_jsonb` 600 s timeout → fail-open; 2회(명시 열) 204 s에 `out of shared memory`(53200) → fail-open;
3회 57.4 s(warm); 4회 103.4 s(시작 시 page cache 상주 15%, 지문 3회와 동일 = 결정성). 50%(300 s) 기준 통과
[정정 — 같은 날 아래 항목: 리뷰 반영 뒤 재실측 485.8 s(IO 경합 중)로 경합 시에는 넘는다; 소유자가 경합 시 fail-open을 수용].
2회를 죽인 것은
공용 PG lock table 고갈 — Map `feature-write` advisory lock이 2026-10-12 09Z부터 시간당 약 120건 `out of shared memory`를 낸다
(geo 문제 아님, Map/Manager에 전달 필요; 지속되면 geo 활성화 지문도 가끔 fail-open).

**검증.** n150 venv(py3.12, GDAL 3.12.2) `pytest -q` 전체 1,830 passed/138 skipped(실패 1건 `test_t156` 계약 테스트는 `clear_on` 공유로
갱신), `ruff`·`mypy --strict`(168 files)·`lint-imports` 초록, `export_openapi.py --check` 초록, UI(WSL 미러) `gen:types`·lint·
type-check·vitest 231·`next build` 초록, mock Playwright `debug-v2`·`ops` chromium 12/12(WSL — UI node_modules가 WSL 미러에만 있어
n150 대신; n150 디스크 90%). 통합(n150 throwaway `postgis/postgis:16-3.5-alpine`, tmpfs, 1 CPU) `test_t325_data_fingerprint.py`
26 passed + 기존 race·projection·t319 통과. **일부러 빨갛게** 18개 변형 전부 해당 테스트 실패 확인(ADR 구현 기록 8). T-325b
수용 기준 (3) reverse p50: in-process base/branch 교대 측정은 n150 부하로 ±50% 잡음이라 판정 불가, 스탬프 경로 자체 비용은 요청당
약 2.5 µs(p50 9~21 ms의 0.03% 미만)로 측정. live e2e(`tests/e2e/live`)는 비prod 데이터 스택이 문서에 없어(dev 스택도 공용 PG의
prod DB에 붙음) 실행하지 않았다.

## 2026-10-13 (ADR-070 — geo 스택 odroid 이전 + 빈 호스트 풀로드, 문서만, by claude)

소유자 지시(Track 2): geo·weather·transport와 그들의 PostgreSQL을 odroid(192.168.1.13)로 옮기고 n150의
Map/PinVi/concierge는 REST로만 호출한다 — 포트·URL·이름은 n150과 동일, 호스트만 `.14 → .13`. 각 저장소 문서를
코딩 가능한 상태로 맞춘다. 이 저장소 몫은 [ADR-070](adr/070-odroid-host-and-empty-host-full-load.md)(proposed, Track 1
ADR-069 다음 번호 — README 다음 후보 071) + 백로그 T-326a~c + T-055/T-108/런북 정정. **코드 변경 없음**, branch
`docs/adr-070-odroid-host-full-load`(origin/main `6dd4951`에서). 호스트 쪽 정본은 Manager ADR-58이라 복제하지 않고
포인터만 뒀다.

**실측으로 닫힌 것(2026-10-13, 설계 fact base §A2/§A3 — 저장소 밖 수치).** odroid는 ODROID M1S **aarch64 Cortex-A55×4
1.8 GHz, 7,676 MiB, swap 0**, eMMC 58 GB(`/`·docker) + NVMe 938 GB `/mnt/media`(Plex 라이브러리와 공존, PCIe 2.0 ×1),
Docker 29.1.3에 `docker compose` v2·buildx 없음, cgroup v1(swap accounting on). `docs/t055`의 "H4 Plus x86" 가정은
오류로 확정 — 본문은 역사 기록으로 두고 정정 블록만 붙였다(T-063 보류는 odroid 몫을 T-326a가 승계). 같은 날 03:4xZ
소유자 승인으로 WSL 직접 ssh·NOPASSWD sudo·docker 그룹·NTP 수동 동기까지 **완료**, timesyncd 부팅 순서 drop-in·
compose v2/buildx·방화벽·fstab bind·swapfile은 **미완** — 문서에 그대로 구분해 적었다.

**이 저장소 head(`6dd4951`)에서 설계와 다르게 확인한 것 2건.** (1) 설계·런북의 풀로드 라우팅 env
`KOR_TRAVEL_GEO_DAGSTER_EXECUTED_JOB_KINDS`는 T-290k PR3(#482) 이후 **존재하지 않는다**(`src/kortravelgeo/api/
_full_load_launch.py:9-11` "opt-in gate … are gone") — `docs/deploy/staging-full-load.md:43,78`의 두 줄을 역사 기록으로
표시하고 ADR D3에 "라우팅 설정 없음"으로 적었다. (2) 공개 API 키의 "loopback 신뢰 peer 면제"는 peer IP만으로 성립하지
않는다 — `_trusted_public_client`(`public_api_key.py:55-56,70-71`) → `resolve_request_context`(`security.py:154-176`)는
peer CIDR(`:127-133`) **+** `KTG_ADMIN_PROXY_SECRET` 헤더(`:144-151`) **+** `x-ktg-actor`·role(`:161-170`)을 다 요구하는
admin 프록시 경로다. 오늘 상태는 저장소 안 기록으로 닫힌다(2차 리뷰에서 정정): Map은 actor/roles 헤더를 보내지 않아
(Map `src/kortravelmap/` grep 0건) 오늘도 키 경로이고, 2026-08-08 Map용 DB 키 발급 = env 폴백 컷오버·08-17 전환 완료
(이 journal `:1540-1543`)라 **n150 DB에 발급 키 ≥1, VWorld 폴백 off, Map 키는 loopback에서 이미 대조돼 왔다**. 전환 뒤 peer
`.14`는 CIDR에서 떨어지지만 바뀌는 것은 "어느 DB가 대조하는가"뿐 — 빈 odroid DB(풀로드)로 플립하면 Map의 현재 키가 401이다
→ 결정은 "CIDR에 `.14`를 넣지 않는다(loopback 유지) + 키 정책을 전환 전에 고정(§14-21 — 설계의 (가) VWorld 폴백 유지 추천은
**철회**, Map이 VWorld 키 통로를 가드로 끊었고(Map ADR-110 결정 §4, #979) 08-13 사고 구성과 같다; (나) 소비자별 발급 추천) +
풀로드 재적재 뒤 `public_api_keys`가 비므로 재발급(dump 복원은 `ops` 포함이라 보존, `infra/backup.py:1175-1206`) + 전환 전
n150에서 현재 값 기록 1회(active 키 수·Map 키 200/401 — curl은 actor 헤더가 없어 면제 여부는 측정 불가)"(ADR D2).
all-or-nothing 함정(`public_api_key.py:65` `active_hashes or _vworld_default_key_hashes`)과 "VWorld env가 비면 전부 거부"
(`:144-150` → `:66-67`; Manager compose 기본값 빈 문자열 `:1100,1163`)를 런북·tasks에 명시.

**결정(요약, 정본은 ADR).** D1 호스트만 — `KTG_PG_DSN`·RustFS·Dagster loopback 문자열 불변(odroid 전용 PG는 같은
이름·포트 11000, imresamu arm64 — Manager), `KTG_ADMIN_TRUSTED_PROXY_CIDRS` loopback 유지, `KTG_DAGSTER_PUBLIC_URL`은
odroid plane host(§14-4). D3 빈 호스트 풀로드 = 소스 재확보(n150에도 없음, §14-8) → Manager compose 상시 bind(overlay
대신, 파일 수 > 0 프리플라이트) → **serving DB 직접**(`target_database` 없음; scratch 절차는 "운영 중 재적재"로 한정)
(한 run이 게이트 → `mv_refresh` child까지, 2차 리뷰 정정) → 키 재발급 → smoke; 지름길 = n150 dump(≈4.4 GiB) 복원(NOCREATEDB
롤이라 Dagster `db_restore`는 E0410 — 수동 `pg_restore` 또는 롤 amendment 전제, 2차 리뷰). D4 `full_load_batch`·`db_restore` 24 h는
충분(`recovery.py:15,24`), standalone `mv_refresh`만 6 h 상한의 61~80 %(1.22~1.59 h × A55 ×3 가정 = 3.7~4.8 h — 설계의 "4~5 h"를
산수대로 고침)라 실측 뒤 `LONG_JOBS` 추가 또는 실측×1.5를 `policy_for_job` 매핑으로(`tests/test_definitions.py:76-88` 동기, T-326b). D5
odroid에서 geo 백업·04:00 drill(`backup_maintenance.py:74-75`) off. D6 geo cs `mem_limit 2g + memswap_limit 2g`, 플립
조건 n150 geo cs anon ≤ **0.95 GiB**(여유 0.2 산식 — 과제 지시문의 "≤1.2"는 설계 실측 반영 기록 #29로 대체된 옛 값)
미달이면 n150 잔류. D7 GDAL arm64 현지 빌드(`docker/api.Dockerfile:13-19`, `dagster.Dockerfile:45-49`), 레지스트리·
QEMU 불채택(T-108 보류; 내용 해시 태그에 arch 없음이 선결). D8 Track 1 — 풀로드는 새 `data_token` → (ADR-069 구현 뒤)
소비자 전량 재계획 **수용**(URL 전환은 batch SUCCESS 다음 날), dump 복원은 0; `GEO_HEAVY_POOL` 근거는 'odroid CPU 보호'(Map
ADR-110). D9 실측 항목(T-326a).

**설계와 달리 쓴 점(설계 쪽 정정 전달).** 위 2건 외에 D7 — 설계 §8.2/§8.4는 Dagster base digest가 amd64 manifest면
"태그로 완화"라 하지만, geo Dagster 이미지는 `kor-travel-geo-dagster/tests/test_image_constraints.py:96-102`가 두 FROM의
digest 형식·동일성을 결박하고 있어 태그 완화는 테스트 완화를 수반한다 → ADR은 **index digest 재핀**을 추천안으로 두고
태그 완화를 소유자 §14-6에 병기했다(기존 결박 유지, 새 결박 아님). 설계 §3.6의 "디스크 183 GB"는 세 DB 합계라 geo 몫은 34 GB로
썼다.

**바뀐 파일.** 신규 `docs/adr/070-*.md`; `docs/adr/README.md`(071, 070 행); `docs/t055-…`·`docs/t108-…` 정정/보류
블록; `docs/deploy/staging-full-load.md`(정정 + "빈 호스트(odroid) 풀로드 — 계획" 절: 전제표·순서·소요 표·지름길·
재적재 런북; 기존 curl의 `/admin/loads` → `/v1/admin/loads` 오기 정정, `app.py:177`); `AGENTS.md` 식별자 표·`README.md` 운영
호스트 한 줄(계획); `docs/ports.md:27` PG 행 비고에 "계획(ADR-070 D1)" 1문장(과제 범위 목록 밖 — ADR D1이 예고한 포인터 한 줄,
범위 확장은 이것뿐); `docs/tasks.md` T-326a~c(+T-063 승계 메모; `.env.prod.example` 주석 변경은 T-326b "수정 파일"에 — 이번 PR은
문서만); 이 journal·`resume.md`.

**리뷰 반영(1차 적대 리뷰 2명, 2026-10-13, 커밋 전).** MED 반영: ADR 정정표의 t055 인용 6건을 편집 뒤 head 줄(`:52-57`·`:112`·
`:328`)로, t108 `:33-35`; 새 tasks 문장·런북 curl의 `/admin/loads`를 `/v1/admin/loads`로(`src/kortravelgeo/api/app.py:177`,
`tests/unit/test_api_app_contract.py:47`); T-326a (1) "odroid root 뒤"를 "지금 가능(sudo·docker 완료) / 수동 fio만 fstab bind 뒤"로;
D4·T-326b 수용 기준 "< 상한의 70 %"는 (ⅱ) 실측×1.5에서 항진명제라 효과(태그 값 == round(실측×1.5), (ⅰ)은 21600 s 초과 시만)로;
D7 digest 재핀이 설계 §8.2/§8.4와 다른 점 명시; 근거 A의 183 GB → geo 몫 34 GB; 결과(긍정)의 "오늘 면제 경로" 단정 제거 + Map
`geocoding.py:92-96,103-107` 키 401 처리 정황을 컨텍스트 1에. LOW 반영: 배포 행 D9 → D7; accepted 게이트를 §14-8·12·21 세 건으로
고정(나머지 4건은 추천안 수용 시 변경 0); "공용 plane 기록 없음"을 "T-324·`run_tags.py:1-6`에 있고 포트·Manager PR만 없음"으로;
`prod-deployment.md` 절 번호(§9.1)와 설계 절(§11.1) 분리; fstab bind 귀속 ADR-58 (4) R5, drill 문구 정정 대상은 설계 §3.3·§5.7만;
`docs/ports.md` 변경 보고; resume의 리뷰 반영 문장을 실제 결과로; tasks의 curl·anon 측정법 복제를 ADR D2/D6·런북 6단계 포인터로.
기각: journal 656 KB 아카이브 분리 — geo에는 바이트 상한 규약이 없고 이번 PR 이전 상태라 범위 밖(별도 doc-only 항목은 소유자
제안으로만 보고).

**2차 리뷰 반영(적대 리뷰 2명, 2026-10-13, 커밋 전).** HIGH 2건(한 뿌리): (ⅰ) 지름길 `db_restore`는 CREATEDB + maintenance DB
CONNECT가 없으면 job 생성 전 E0410(`infra/db_capabilities.py:3-11`, `routers/admin.py:2299-2310`, op `infra/backup.py:483-489`)이고
odroid 롤도 NOCREATEDB(설계 §5.4) — `target_dsn`을 줘도 대상이 현재 DB와 달라야·비어야 해서(`infra/backup.py:570-573`) serving DB에는
못 쓴다(리뷰어 제안의 `target_dsn` 우회는 그래서 채택하지 않음) → D3-6·런북 지름길 절·tasks에 "(a) `shared_admin` 수동 `pg_restore`
(추천) 또는 (b) ADR-58 롤 amendment + `db_restore` + 수동 hot-swap"을 전제로 결박, 2.18 h는 전용 12500 시절 값으로 표시, D5의
"CREATEDB면 skip 없음" 문장을 "둘 다 기본"으로 정정; (ⅱ) D2 (가) "변경 0"·"발급 키 유무 미확인"은 이 journal 2026-08-17 기록과
Map ADR-110으로 반박됨 → 컨텍스트 1·D2·결과(긍정)·런북 전제표·T-326a (2)ⓒ를 위 "(2)" 문단대로 재서술, (나) 추천으로 §14-21
재질의, dump 복원의 키 보존을 구분. MED 7건 반영: T-326b 의존을 §11.2 8a(플립 PR·n150 geo cs stop·odroid 재설치) **뒤**로,
T-326c를 9단계 뒤로, 런북 순서 0에 효과 검사(odroid validate의 geo host == odroid); `full_load_batch`가 게이트 → `mv_refresh` child를
한 run에 포함(`loaders/batch_dag.py:3-4,22`)하므로 D3-5·런북 순서 3/4·소요 표·결과(부정)의 이중 합산 제거, D4 입력은 standalone
`mv_refresh` 1회; D4 (ⅱ)는 job 태그가 아니라 `policy_for_job` 매핑(`recovery.py:21-27`; `geo_job`이 policy 태그를 뒤에 병합 `:34`,
`RecoveryPolicy.tags` 소스는 구현 전 1회 확인), T-326b 수정 파일 `recovery.py` 필수; Map actor 헤더 0건으로 면제 여부는 코드로
닫고 curl의 목적을 키 유효성으로 한정; odroid root `.env` `KOR_TRAVEL_GEO_VWORLD_API_KEY` 비면 전부 거부 전제를 런북 전제표·D2·
T-326b 수용 기준에; D8·T-326c의 Track 1 센서를 "ADR-069 구현 뒤의 동작(계획)"·조건부 수용 기준으로; T-326a (2)ⓐ mv_refresh 기동
경로를 `POST /v1/admin/maintenance/refresh-mv`(`routers/admin.py:1867`)로. LOW 반영 7건: 6,416,637은 참고값(통과 조건은 count > 0 +
n150 운영 count 비교); D8 timeout 창을 9단계 `ensure map` 사이로 한정; 상태 줄에 §14-12 잔류 → `rejected` 분기; D7에
`dagster.Dockerfile:31-32` 주석(index digest) 인용 + 재핀 블록을 amd64일 때만으로 축소; T-326a (1)에 `--probe-dir`·디렉터리 권한·scp
반입; overlay 삭제 조건에 `geo-materialize` 볼륨(`:31,34,37`); t055 정정 블록의 PG 값 복제 삭제(ADR-58 포인터만); T-MGR-05 오귀속
→ 런북 수동 프리플라이트; §14-4 `weather-dagster.`/`geo-dagster.` 병기; n150 full load를 "serving DB 적재 없음 + scratch e2e 1회
(2026-07-12, wall clock 미기록)"로. **기각 1건**: "Manager compose `:38` `KOR_TRAVEL_GEO_SOURCE_DIR` 기본값 `/data/juso` 충돌" —
그 줄은 stale 로컬 체크아웃 `F:\dev\kor-travel-docker-manager`(7d6917f)에만 있고 origin/main 기반 ktdm-t2docs에는 grep 0건이며, 설계
§13 머리가 모든 Manager 작업을 origin/main@08a515e 이후로 고정하므로 전달 대상이 아니다.

**미결 소유자 결정(설계 §14).** accepted 게이트: 8(소스 ZIP·직접 풀로드·dump 지름길 — 지름길이면 수동 `pg_restore`/롤 amendment
포함), 12(플립 여유 값/n150 잔류 — 잔류면 ADR `rejected`), 21(키 정책 — (나) 소비자별 발급 추천으로 재질의).
추천안 수용이면 변경 0: 19(Track 1 재계획 수용), 4(odroid plane 공개 host), 7(geo 백업 off), 6(빌드 경로 + base digest 재핀 vs
태그 완화). 게이트 3건이 닫히면 ADR `accepted`(T-326b PR 한 줄).

## 2026-10-13 (ADR-069 — 데이터셋 `data_token` 설계, 문서만, by claude)

소유자 지시: geo 주소 데이터셋 릴리스가 소비자(Map·concierge)에 반영되는 경로를 설계하고 각 저장소 문서를
코딩 가능한 상태로 맞춘다(Track 1). 이 저장소 몫은 [ADR-069](adr/069-dataset-data-token.md)(proposed) +
백로그 T-325a~c. 코드 변경 없음.

**결정(요약, 정본은 ADR).** `version_token`은 릴리스 행의 함수라(`core/dataset_version.py:78-88`) 데이터 동일
재빌드에도 바뀌고, 그때마다 Map이 좌표 보유 feature 전량을 다시 해석한다. `source_set_hash`로 대체하는 안은
batch 없는 릴리스의 `source_set`이 `load_manifest` 기준월 추론(`admin_repo.py:758-759`, `_infer_current_source_set`
`:2868-2884` → `source_yyyymm_by_kind` `:2802`)이라 일변동
(법정동 폐지)을 못 봐 기각. 채택: 활성화 시점에 **v2 응답을 만드는 표의 내용 지문**을 `ops.dataset_snapshots.
data_fingerprint`에 저장하고 `data_token = "dd1-" + sha256(지문)[:32]`로 공개. 소비자 규약은 "`data_token`
동등성, 없으면 판정 불가, `version_token`은 관측용".

**지문 표는 손으로 고르지 않는다.** 다섯 v2 repo(`reverse_repo`·`zip_repo`·`geometry_repo`·`geocode_repo`·
`search_repo`)의 `FROM`/`JOIN` 집합에서 유도해 lint로 고정 — head에서 뽑으니 `mv_geocode_target` + `tl_scco_*` 4 +
`region_radius_parts` + `tl_kodis_bas` + `postal_bulk_delivery` + `tl_sppn_makarea` + `tl_spbd_buld_polygon` +
`tl_sprd_manage` = 11표. `mv_geocode_text_search`(같은 REFRESH 파생, 유도 집합에 있음)는 허용 목록으로 제외;
`geo_cache`는 다섯 repo가 읽지 않아 유도 집합 밖(client 계층 파생 캐시, D6에서 무효화)이라 허용 목록에 두지 않는다.
`_ROW_COUNT_OBJECTS`는 원천 표 목록이라 출처로 못 쓴다. 폴리곤·선 geometry는 WKB md5 대신 `ST_NPoints|Box2D`
요약(2차 리뷰) — bbox·정점 수가 같은 미세 경계 이동은 못 본다는 한계를 ADR에 박고 소유자 승인으로 올렸다.

**발견: standalone 릴리스 경로가 결과 캐시를 남긴다(2차 리뷰 HIGH).** `geo_cache`는 reverse와 geocode 응답을 함께
담고(`client.py:494-505, 613-629` geocode; `:592-611` reverse) 키에 데이터셋 성분이 없으며 TTL 30일, `refresh_mv`에서만
비워진다(`postload.py:67, 95`). 그런데 sppn/pobox/bulk/epost/shp 단독 적재는 `refresh_mv` 없이 `record_mv_refresh_release`만
부른다(`batch_dag.py:470-480`, `cli/main.py:507, 548, 580, 603, 626, 688` 여섯 곳) — 토큰은 바뀌는데 reverse 답은 옛
우편번호·옛 SPPN 후보, geocode 답도 옛 SPPN 후보라, 소비자가 "값 동일"로 읽고 새 토큰으로 봉인하는 거짓 음성이 두 경로의
캐시에서 재현된다. 결정: 네 경로가 지나는 `_insert_dataset_snapshot_and_release`에서 active면 지문 계산과 같은
transaction에서 `DELETE FROM geo_cache`(`GeoCacheRepository.clear_on(conn)` 추가, SQL 상수 공유). 지문 SELECT 자체는 헬퍼의
`pg_advisory_xact_lock`(`admin_repo.py:3042-3049`) **앞**에서 돌린다 — lock은 원장만 직렬화하므로 결과가 같고, 동시
restore/hot-swap/rollback(`statement_timeout=0`)이 지문을 기다리지 않는다(2차 문서 리뷰).

**그 밖에.** 지문 실패는 fail-open(NULL + `serving_releases.notes` 접미 — `run_failure_alerts`는 run 단위 표라
CLI/restore 경로의 실패를 넣을 run이 없다). 네 v2 응답 최상위에 `dataset{version_token,data_token}`(TTL 10 s,
캐시 hit에도 현재 토큰, 외부 출처 vworld·juso 후보가 섞여도 로컬 토큰). ADR-067 상태가 구현 완료(T-291a~f, 2026-08-26)
뒤에도 `proposed`로 남아 있던 drift 정정 — 파일 상태 줄은 `accepted, amended by ADR-069 (proposed, 2026-10-13)`, README
행은 `(proposed)` 표기를 지우고 `(amended by ADR-069)`로(README 관례상 무표기 = accepted). UI 다이얼로그 경로는 설계의
`components/admin/`이 아니라 `components/admin/ops/DatasetVersionDetailDialog.tsx`다.

**1차 문서 리뷰(2명) 반영.** (1) 소비자 규약은 설계 초안 §4a #5/#10의 "없으면 바뀜"이 아니라 2차 리뷰 R4-4의
"없으면 판정 불가(계획 없음)"로 통일하고 ADR D8에 명시 — fail-open의 대가는 과잉 재처리가 아니라 backfill 전
소비자 정지라는 점을 D5 근거에 다시 적고 소유자 승인 §12 #2에 포함(Map ADR-109·concierge ADR-49도 같은 문구).
(2) PR 묶음: `.github/workflows/openapi.yml`(`on: pull_request`, `export_openapi.py --check`)과 `ci.yml:135-137`
(`gen:types` diff 0)이 모든 PR에 돌므로 `openapi.json`·`types/api.gen.ts`·`lib/schemas.gen.ts`는 DTO를 바꾸는
PR-1(a+b)에 싣는다 — PR-2(c)는 UI 화면·문서·CHANGELOG만. (3) `postal_bulk_delivery.bulk_id BIGSERIAL`(`sql.py:360-367`)
같은 surrogate key는 지문 제외(같은 파일 재적재마다 바뀜) — D2 제외 규칙에 추가. (4) lint의 `FROM|JOIN` 정규식은
CTE 이름(`target_pt`·`ranked`·`knn_candidates`(`AS MATERIALIZED`) 등)과 함수 호출을 함께 잡으므로 차감 절차와 양방향
등식 검사를 D2에 고정. (5) prod 실측 수단 `ktgctl serving fingerprint-active --dry-run`(읽기 전용, 머지 전) 추가(D9).
(6) savepoint 안 `SET LOCAL`은 RELEASE하면 transaction 끝까지 남으므로 항상 `ROLLBACK TO SAVEPOINT`로 닫는다(D5).
(7) Alembic 파일명 `0029_t325a_…`, admin_repo 인용 4건 정정(`:952/:995`, `:994`, `:758-759`, `:2868-2884`), ADR 상태
전환은 승인 시 T-325a PR에서, `llm-summary.md`를 T-325c에 추가, tasks.md 상단 포인터 갱신(tasks-rule §6), ADR-067
정정 사유는 이 journal만 정본(README·파일 상태 줄은 한 줄로).

**2차 문서 리뷰(2명) 반영.** (1) D6 캐시 전체 삭제를 1차 반영에서 "승인 항목 아님"으로 닫았으나 설계 plan의
owner_decisions에는 §4a #11로 올라 있어 소유자 승인 **4개**(§12 #1·#2·#18 + §4a #11)로 ADR·resume·tasks를 맞췄다.
(2) 지문 SELECT가 헬퍼의 advisory lock 임계구간 안에서 돌면 동시 활성화가 최대 10 min 대기 — lock **앞**(같은
transaction, savepoint 안)으로 위치를 결정(D4). (3) `geo_cache`는 geocode 결과도 담으므로(`client.py:494-505, 613-629`)
"reverse 캐시"를 "결과 캐시(geocode·reverse)"로 고치고 T-325a 캐시 무효화 수용 기준에 geocode 케이스 추가.
(4) D2 CTE 정규식이 `AS MATERIALIZED (`(`reverse_repo.py:22`·`geocode_repo.py:120`·`search_repo.py:18, 74`)를 못 잡아
head에서 즉시 빨갛게 될 것이라 `AS\s+(?:(?:NOT\s+)?MATERIALIZED\s+)?\(`로 정정; 허용 목록은 유도 집합에 실재하는
`mv_geocode_text_search` 하나로 줄이고(`geo_cache`는 집합 밖) 검사를 `(2) − 허용 == DATA_FINGERPRINT_TABLES` 등식으로;
정규식은 대소문자 구분이 전제임을 명시. (5) `--dry-run`은 헬퍼와 같은 SQL 상수·같은 10 min timeout으로(측정 대상 =
수용 기준 대상), `to_jsonb(row)` geometry 직렬화가 첫 지렛대. (6) D4 "항상 계산"은 `mv_hash`와 같은 "인자 None이면
계산"으로, DELETE는 인자 무관. (7) 활성화 commit 직후 in-flight 요청의 캐시 재삽입 창(요청 1건)은 알고 받아들임
(결과(부정)). (8) `source_set_hash` 동일 테스트는 `load_batch_id=None`·report 없음(추론 분기 `:758-759`)으로 구성.
(9) 외부 출처는 vworld만이 아니라 juso도(`dto/v2.py:25`). (10) PR-1은 사용자 가시 변경이라 `CHANGELOG.md`·journal·
resume를 T-325a 수정 파일에(AGENTS.md 체크리스트), T-325c CHANGELOG는 UI 항목만. (11) resume 배포 순서에서 PR-2·PinVi
재vendor가 소비자 배포의 선행 조건처럼 읽히던 문장 정정(설계 §9/§11: Map PinVi 재vendor는 Map admin OpenAPI 변경
때문, geo와 무관). (12) Map admin geo proxy 경로는 `packages/kor-travel-map-admin/frontend/…`(Map origin/main
`c4d17343e`), weather·transport는 "코드·계약 변경 없음"(문서 1단락은 있음, transport T-045).

**남긴 것.** 소유자 결정 4건(설계 §12 #1·#2·#18 + §4a #11, ADR-069 후속), prod 규모 지문 실측(n150, 소유자,
`--dry-run`), `postal_pobox` v2 경로 재확인, phase 2 코드 인벤토리 diff 착수 여부(§12 #12), 캐시 행에
`serving_release_id`를 저장해 in-flight 재삽입 창을 닫을지(후속 후보).

## 2026-09-30 (T-324 — 긴 geo job의 `dagster/max_runtime`, by claude)

소유자 결정: 공유 instance의 기본 max runtime(6시간)이 geo run에도 걸린다. full load·restore와, 6시간을
정당하게 넘을 수 있는 job만 `dagster/max_runtime=86400`(24시간). PinVi와 같은 모양 — 작은 `run_tags.py`를
job tag dict에 합친다(Dagster는 job 정의 tag를 모든 run에 복사하고, run tag가 instance 값보다 우선한다).

**n150 이력(읽기 전용)**: geo Dagster run store는 2026-09-28부터라 짧다(db_backup 최대 0.64h, mv_refresh 1.22h).
`load_jobs`(2026-07-09~)도 db_restore 최대 2.18h, mv_refresh 1.59h, db_backup 0.72h가 전부 — 6시간 넘은
run은 없고 운영에서 full load는 아직 한 번도 돌지 않았다. 그래서 full load 길이는 T-033(개발 워크스테이션
전국 full load 4시간 8분, 그중 SHP 적재 3시간 37분)으로 판단했다. n150은 더 느리다.

**고른 것**: `full_load_batch`(소유자 지정), `db_restore`(소유자 지정), `load_source`(SHP 한 원천만으로
3시간 37분이라 n150에서 6시간을 넘을 수 있다), `backup_restore_drill`(db_restore와 같은 전체 restore에
reconcile·smoke까지). `source_rebuild_db`는 materialize 후 `full_load_batch`를 **launch만** 하고 끝나므로
기본값. 나머지(backup·verify·copy·janitor·consistency·mv_refresh·run-due)도 기본값.

**Map 리뷰 발견의 geo 점검**: Dagster GraphQL은 `Run.tags`에서 hidden `.dagster/*` tag를 뺀다
(`GrapheneRun.resolve_tags`). geo run 상세의 소유 판정은 처음부터 `repositoryOrigin`을 settings selector와
비교하고 origin이 없으면 `not_found`라 해당 없음 — `Run.tags`에서 hidden tag를 읽는 코드·fixture도 없다.
n150 geo webserver(읽기 전용)로 확인: run 72건 모두 `tags`에 `.dagster/repository`가 없고 `repositoryOrigin`은
`kortravelgeo_dagster.definitions`/`__repository__`, filter는 geo label 72건·Map label 0건. red-check로
tag 기반 판정(own run 2건 실패)·origin 없음 허용(1건)·판정 제거(3건)를 테스트가 잡는 것도 확인했다.

## 2026-09-29 (T-324 — 공유 Dagster plane geo 선행 작업, by claude)

Map·PinVi·geo·weather가 한 Dagster webserver/daemon(`dagster_shared`)을 쓰는 계획(Manager 쪽
`dagster-shared-plan.md`)의 geo 몫. 배포·토폴로지 변경 없음, branch `feat/dagster-shared-stage0`.

**n150 운영 상태를 먼저 읽었다(읽기 전용 GraphQL)**: dagster 1.13.24 / python 3.12.14 / SQLAlchemy 2.1.1,
instigator 넷 중 `scheduled_backup`·`backup_retention_janitor_daily`·`run_failure_sensor`가 RUNNING인데
코드 기본값은 전부 STOPPED였다 — DB에서 손으로 켠 상태라 새 `dagster_shared`에서는 조용히 꺼진다.
`backup_restore_drill_daily`는 STOPPED. run 64건 전부 `.dagster/repository=__repository__@kortravelgeo_dagster.definitions`
filter에 걸렸다(GraphQL `tags` 출력엔 hidden tag라 안 보이지만 filter는 먹는다 — 처음에 `<missing>`으로 읽혀
헷갈렸다). `repositoryOrigin`도 전 run에 채워져 있다.

**한 일**: (1) 이미지 exact 설치 — `constraints-dagster.txt` 하나가 정본, pyproject는 floor 유지, 두 `FROM`
digest 핀, CI `dagster` job도 같은 `-c`, `test_image_constraints.py`가 Dockerfile·pyproject·설치 환경을 묶는다.
(2) admin API 조회 scoping — summary는 `repositoryOrError`+tag filter, run 상세는 `repositoryOrigin`이 geo가
아니면 `not_found`(다른 프로젝트 run의 존재도 드러내지 않는다). (3) D4 — 운영 상태를 `default_status`로.
(4) 계획표에 없던 것 둘: run-failure sensor가 `monitor_all_code_locations=True`였다 — 공유 instance에서는
Map·weather 실패까지 geo `ops.run_failure_alerts`에 쌓였을 것이다(Dagster 1.13.24 소스로 기본값이 "같은
location·repository의 모든 job"임을 확인하고 제거). entrypoint psycopg2 guard가 공유 URL env도 검사.

**남긴 것**: 공유 instance의 run_monitoring 기본 max_runtime(21600초)이 geo run에 새로 걸린다(지금은 무제한).
full load/restore 길이에 따라 `dagster/max_runtime` tag가 필요할 수 있다 — `tasks.md` T-324.

## 2026-09-29 (T-309~T-318 — T-308 후속 일괄 완주 + 백업 2주 주기, by claude)

사용자 지시 "이어서 완주까지 진행", 도중 "백업주기는 2주에 한번으로". 코드 task 6개(T-309·T-310·
T-311·T-312·T-317·T-313+T-316)는 workflow로 각자 독립 worktree·WSL 미러·PR을 만들고, 각 PR을 독립
적대적 리뷰 → 수정했다. blocker/major가 나온 두 PR(T-317·T-312)과 workflow가 리뷰하지 않은 T-316
(같은 agent의 두 번째 PR이라 빠졌다)은 2차 리뷰를 따로 돌렸다. 운영 task(T-314·T-315)는 직접 했다.

**리뷰가 실제로 막은 것들** — 적대적 리뷰 없이 병합했다면 운영에 나갔을 결함:
- T-317 1차: 지번이 아닌 모든 자유 `query`(지역명·키워드)가 parcel lookup으로 가던 dispatch.
  2차: 호수·층·출구 번호가 번지로 잡혀(파서가 **마지막** 숫자를 번지로) 운영에서
  `서울특별시 노원구 상계동 1234 주공아파트 101동 1203호` → 노원검문소(동일로 1794)라는 엉뚱한 OK.
  "읍면동(리) 바로 다음 토큰이 파서의 번지와 같을 때만 parcel" gate로 해결, 5종 mutation으로 테스트가
  실제로 잡는지 확인. 파서 자체의 근본 수정은 호출부가 넓어 T-320으로 남겼다.
- T-312 1차: 새 `pg_dump --no-privileges`가 공용 instance에서 유일하게 중요한 ACL(`GRANT USAGE ON
  SCHEMA x_extension TO kor_travel_geo_app`)을 버려, 복원한 DB에서 PostGIS가 앱 role로 안 돈다.
  dump 형식을 원복하고 복원 쪽에서만 역할 중립화 + smoke가 owner의 확장 schema USAGE를 검사.
  2차 low: 그 검사가 모든 확장 schema를 봐서 `template_postgis`의 `tiger`로도 복원 실패·hot-swap
  자동 rollback이 날 수 있었다 → geo가 쓰는 postgis/pg_trgm/unaccent로 한정(병합 시 직접 반영).
- T-316: 본체는 SQLAlchemy 2.1.1에서 회귀 없음(통합 46건·live uvicorn smoke까지 2.0/2.1 동일)이지만,
  kor-travel-geo-dagster의 `<2.1` pin은 **필수**였다 — 2.1이면 bare `postgresql://`가 psycopg 3로 가서
  dagster_postgres의 `NOTIFY run_events, %(notify_id)s`가 RUN_START에서 SyntaxError, run이 하나도
  시작 못 한다. 그리고 CI는 2.1만 돌고 Dagster 이미지(2.0 resolve)와 Dagster 패키지 테스트는 CI 밖이었다
  → 새 CI job `dagster`(2.0 assert + 본체 pytest 1490 + Dagster 패키지 72).
- T-318(직접 구현): 리뷰가 (1) Dagster→API run-due 클라이언트가 3초라 API가 launch를 최대 30초
  기다리는 동안 먼저 끊겨 성공한 백업을 실패 알림으로 적는다, (2) launch 오류 뒤 run이 먼저 row를
  adopt했으면 무조건 `mark_failed`가 덮어써 reconciler가 일하는 run을 죽인다를 잡았다 →
  `mark_launch_failed`(`WHERE state='queued'`) + run-due timeout = launch + 15초.

**T-318은 배포 중에 발견했다.** T-315로 geo-api/ui를 `/opt`에서 재생성한 직후 첫 백업 launch가
502였고 load_jobs row는 `Dagster launch failed: `(이유 빈칸)이었다. API가 관측 조회용 3초 timeout으로
`launchRun`을 불렀고, cold code-server 경유 launch가 3초를 넘겼다. `ReadTimeout`의 `str()`이 빈 문자열이라
이유도 사라졌다. Dagster에서는 run이 따로 시작됐지만 `adopt_dagster`가 terminal row를 거부해 부작용은
없었다. 재시도는 1.7초에 성공.

**T-315 — 두 트리 사이의 secret 불일치.** 09-28 `/opt`에서 재생성된 geo Dagster와 홈 트리의 geo-api가
서로 다른 `KTG_ADMIN_PROXY_SECRET`을 써서, Dagster `scheduled_backup`의 run-due 호출이 403이었다(09-28
21:45 첫 tick에서 확인). 스케줄이 멈춰 있어 드러나지 않았을 뿐이다. geo-api/ui를 `/opt`에서 재생성해
다섯 컨테이너가 같은 env를 쓰게 했다(두 `.env`의 geo 키 34개 중 26개 동일, secret·백업 키만 달랐고 DSN은
같았다). 그 뒤 run-due는 15분마다 SUCCESS.

**백업 2주 주기.** API run-due가 주기의 권위라 `KTG_BACKUP_SCHEDULE_INTERVAL_HOURS=336`(n150 live
`.env`, lock G 아래에서 한 키만 — installer가 release마다 `.env`를 복사해 넘기므로 유지된다). janitor는
keep_min 3을 하한으로 지키므로 TTL 7일이어도 최신 3본(약 6주, 13GB)이 남는다. 첫 백업은
`retention_class=scheduled`로 떠서 주기가 오늘부터 시작한다(next_due 10-12). Dagster schedule 3개는
09-20 Dagster 메타 DB가 빈 채로 새로 만들어지며 STOPPED가 됐던 것 — 다시 RUNNING(restore drill은 공용
instance에서 CREATE DATABASE 불가라 STOPPED 유지).

**T-314 — 이관본 검증.** 옛 PGDATA(`pgdata-final-20260529`, clean shut down)를 network 없는 임시
컨테이너로 띄워 공용 instance와 51개 테이블 exact row count를 대조했다: 데이터 테이블 44개(원천 tl_*
전부, MV 두 개 6,416,637행, region_radius_parts, codes/manifest)가 **완전히 일치**, 다른 7개는 09-19 이후
운영 기록(audit·serving release·load_jobs·alert·09-28에 비운 geo_cache·retention으로 줄어든
pg_stat_statements snapshot)뿐. Alembic head·확장 이름/버전/schema 동일. 옛 cluster의 마지막 job이
09-19 01:15 백업이라 무기록 이관의 원본은 09-19 상태였다. 새 앱 백업(4.40GB)은 preflight에서
`max(source_yyyymm)` 전수 scan으로 11분을 썼다(T-319).

**배포 중 사고 하나.** 첫 최종 배포는 n150 load 23(4코어; 다른 에이전트의 pytest·map/transport Dagster +
내 복원 리허설)에서 BuildKit session healthcheck가 죽어 `compose build`가 조용히 멈췄다(아무것도 재생성
전 — rollback tag만). 멈춘 build를 정리하고 리허설 컨테이너를 `docker pause`한 뒤 재시도하니 13분에
끝났다. 배포 직후 각 질의의 첫 cold 실행은 리허설 IO 포화 속에서 5초 timeout(이제 `E0504`/504로 정확히
분류돼 보인다 — T-309가 의도한 그대로), warm에서는 도로명 24~100ms, NOT_FOUND 0.23~1.2초(이전
2.7~3.6초), `상계동 … 1203호`는 엉뚱한 OK 대신 NOT_FOUND.

**T-314 마무리 — 복원 리허설 통과 후 옛 사본 정리.** 새 백업을 network 없는 임시 PostGIS
(메모리 3GB 상한 — OOM이 나도 공용 instance가 아니라 이 컨테이너만 죽도록)에 복원했다. MV DATA
항목(REFRESH 명령일 뿐 데이터가 아니다)은 건너뛰었다 — MV 재구축은 09-28 refresh로 이미 증명됐다.
n150 load(다른 에이전트 작업 포함 22~23) 속에서 `pg_restore -j2`가 3.4시간 걸렸고, 최종 배포 build를
굶겨 한 번 `docker pause`했다가 풀었다. 결과: rc=0·error 0, 데이터 테이블 21개(원천 tl_* 전부 포함,
`tl_sprd_intrvl` 16,993,167행까지) live·09-28 parity 기준선과 전부 일치. 리허설 스크립트의 live 측
count가 `SET` 출력과 섞여 자동 diff가 어긋났다 — 결과 파일을 다시 파싱해 판정했다(스크립트 결함, 판정에는
영향 없음). 통과 후 janitor dry-run으로 대상이 09-19 아카이브 하나뿐임을 확인하고 만료, 옛 PGDATA
32GB는 형제 디렉터리(prometheus·grafana·rustfs live 데이터)를 건드리지 않게 정확한 경로만 지웠다.

**T-319·T-320·T-321 (리뷰 후속 2차 묶음).** 같은 방식(workflow → 적대적 리뷰 → minor 반영 → 독립
검증)으로 #564·#563·#562를 병합했다. 눈여겨볼 두 가지:
- T-319의 원래 가정("기준월은 load_manifest에 이미 있다")은 운영에서 절반만 맞았다 — juso 전체분·locsum·
  navi·SHP loader는 manifest를 쓴 적이 없어 7개 중 3개만 있었다. 그래서 "manifest에서 읽기"만으로는
  4개가 null이 된다 → loader가 적재 트랜잭션 안에서 쓰게 하고 Alembic 0028이 1회 backfill. 운영 동등성은
  big-table max를 다시 돌리지 않고 `pg_stats`(n_distinct=1, null_frac=0)와 09-28 refresh release의
  `yyyymm_by_kind`로 증명했다(load 중인 n150에 10GB scan을 추가하지 않으려고).
- T-320은 1차 수정본이 **main 대비 회귀**를 만들었다: 번지 토큰 뒤에 공백만 허용해서 `역삼동 737.`·
  `737번지일원`이 InvalidAddressError(v1 parcel 400, fallback=api까지 못 감). 리뷰가 main·1차·수정본 3자
  비교로 잡았고, 2차 검증은 반대로 너무 느슨해진 틈(`역삼동 2F`가 v2 parcel lot 2)을 잡았다 — 층·단지·관·
  게이트 번호를 번지에서 뺐다(병합 직전 직접 반영).

**T-319·T-320·T-321 배포 (06:05~06:29Z).** 첫 시도는 `compose build api ui dagster`(병렬 다중 서비스)가
11초 만에 BuildKit session을 잃고("only one connection allowed") 조용히 멈췄다 — 09-29 01시 사고와 같은
증상. 서비스별 순차 build + `timeout`으로 바꿨고, 두 번째는 Docker Hub token 요청 TLS timeout(일시적)으로
Dagster build가 실패, 세 번째에 완주. Alembic 0028 backfill은 1분 46초(예상보다 훨씬 짧다 — 4개 테이블
seq scan). `load_manifest` 7행이 09-28 release의 `yyyymm_by_kind`와 정확히 같다(juso·parcel 202603,
locsum·navi·spbd 202604, roadaddr·sppn 202605). live: `역삼동 737.` → 737 parcel, `역삼동 2F` → NOT_FOUND,
`상계동 1234 … 1203호` → query·jibun_address 모두 NOT_FOUND(노원검문소 아님), `세종 전의면 신흥리 123` →
전의면 parcel, hot-swap-plan `maintenance_database='bad-name'` → 400 E0100(이전 409), 정상 이름 → 409
E0410 + `denied` audit row, `/v2/dataset/version` reference_months 7개 전부. 배포 스크립트 결함 하나: rollback
tag를 이미지 **이름**으로 붙여서, 앞선 실패 run이 이름을 새 이미지로 옮긴 뒤의 재시도 run은 새 이미지에
rollback tag를 붙였다 — 진짜 이전 이미지는 첫 run(`rollback-t319-20260929T055235Z`/`T060553Z`) tag다. 다음
스크립트는 컨테이너의 image ID(`{{.Image}}`)로 tag해야 한다.

**T-322·T-323 (07:20~07:51Z).** T-322는 throwaway 검증 agent가 dagster/dagster-postgres 소스와 URL 형식 ×
SQLAlchemy 버전 × 동작(migrate·run storage·NOTIFY·watcher·schedule·daemon·webserver) 표로 답을 냈다(#566):
걱정했던 "`+psycopg2` scheme이 libpq에 닿아 거부된다"는 런타임 경로가 없어 일어나지 않고, 진짜 위험은
반대쪽 — bare URL + 2.1이면 run은 못 도는데 daemon liveness와 manager healthcheck(`repositoriesOrError`)는
통과해서 "건강해 보이는 채로" 배포된다는 점이었다. 운영 적용은 `.env` scheme만(lock G, 원본 백업) → T-323
코드와 함께 api·dagster 이미지 순차 build(GDAL 바인딩 컴파일로 dagster 17분) → Dagster 세 서비스·api 재생성.
검증은 healthcheck가 아니라 GraphQL `runsOrError` 200 + 데이터, 세 컨테이너의 scheme, daemon live,
다음 run-due SUCCESS로 했다. 이번 배포 스크립트는 rollback tag를 컨테이너 image ID로 붙였다(앞선 이름 기준
결함 수정).

**T-309의 503→504 변경이 소비자에게 미치는 영향 확인.** geo API를 부르는 저장소는 셋 — PinVi
`apps/api/app/clients/kor_travel_geo.py`는 `status_code >= 500` 전부를 backoff 재시도(504 포함),
concierge `ktc/etl/admin_region_service.py`(`/v2/reverse`)는 `raise_for_status()`로 5xx 전부 실패 처리,
kor-travel-map admin UI는 HTTP 코드를 그대로 표시. 503만 재시도하는 소비자는 없어 후속 불필요.

## 2026-09-28 (T-308 — geo DB 공용 instance(:11000) 이전 + 관리 UI geocoding 장애 복구, by claude)

사용자 지시 "kor-travel-shared-postgres로 db를 옮겨놔"(대상 확인 결과 "둘 다" —
`kor_travel_geo`와 `kor_travel_geo_dagster`), 이어서 "데이터마이그레이션은 가장 나중에",
"지금은 데이터 없이 일단 빈 db로 옮겨". docker-manager가 하루 전 ADR-44로 concierge만
공용 instance로 옮기면서 "geo/map/pinvi는 범위 밖"이라고 적어 둔 상태였으므로 범위를 geo로
넓히는 ADR-45를 새로 세웠다.

**09-20 — 빈 schema로 이전.** docker-manager PR #365(ADR-45): `kor-travel-shared-db-init-geo`
one-shot이 role `kor_travel_geo_app`(NOSUPERUSER/NOCREATEDB/NOCREATEROLE)과 빈 DB 2개를
만들고 PUBLIC CONNECT를 회수한다. extension은 db-init에서 만들지 않았다 — geo schema는
postgis/pg_trgm/unaccent/pg_stat_statements를 `x_extension`에 두는데, map 커토버 때 initdb가
심은 확장 배치가 dump와 충돌한 전례가 있어서다. n150에는 docker-manager 트리가 둘이다
(`/opt/...`가 공용 instance와 concierge, 홈 트리가 geo-api/ui 소유) — 공용 instance를 소유한
`/opt` 트리에만 새 서비스를 surgical하게 얹었다. 32GB dump는 SSH 끊김으로 도중에 죽었고,
사용자 지시대로 데이터 없이 Alembic 26개 migration을 빈 DB에 처음부터 재생해 schema만
올렸다. 이 과정에서 **아무도 빈 DB에서 전체 migration을 재생해 본 적이 없어서** 숨어 있던
버그가 나왔다: 0016이 0006의 `SCHEMA_SQL`이 이미 만든 FK를 다시 추가한다 → `DO $$ IF NOT
EXISTS` 가드로 idempotent하게(PR #550). 앱 role은 extension을 만들 수 없으므로 cluster
admin(`shared_admin`)이 먼저 만들고 `x_extension` USAGE를 부여했다("type geometry does not
exist"의 원인). geo 컨테이너 정지는 auto-mode classifier가 채팅 승인으로도 통과시키지 않아
사용자가 `!`로 직접 실행했다.

**09-28 — "geocoding admin UI 화면에서 db 연결문제".** 사용자 보고는 "reverse geocode는 잘
됨. ktg_pg_dsn 체크하라는 에러". DSN은 멀쩡했다. 실제 사슬:

1. 09-24/25에 **기록 없는 다른 세션**이 data-only dump로 27GB를 공용 instance에 이미 이관해
   두었다("데이터 이관은 가장 나중에"라는 지시와 별개로). 그 이관은 serving MV
   (`mv_geocode_target`, `mv_geocode_text_search`)를 refresh하지 않아 둘 다 populated 표시에
   0행이었고, truncate 단계가 PostGIS `spatial_ref_sys`까지 비워 `ST_Transform`이 "Cannot find
   SRID (4326)"로 실패했다.
2. MV가 비어 forward geocode가 road fallback(`_ROAD_GEOMETRY_SQL`)으로 떨어지고, 그 쿼리가
   5초 `statement_timeout`에 걸린다. `QueryCanceled`(57014)는 psycopg에서 `OperationalError`
   하위라 geo가 이를 "check KTG_PG_DSN" 503으로 번역했다 — 오해를 부르는 문구의 원인(T-309).
3. reverse가 "잘 된" 것은 `geo_cache` 덕분이었다. 약 12만 건 캐시가 10-08부터 만료되면 reverse도
   깨질 상태였다.

복구하려고 MV refresh를 띄우자 **내 T-307 회귀**가 드러났다: `workspace.yaml`의
`location_name`을 바꿔 geo-api launch selector(`KTG_DAGSTER_REPOSITORY_LOCATION_NAME`)와
어긋났고, 09-19 이후 모든 run launch(백업 포함)가 `PipelineNotFoundError`였다 → PR #551(원복 +
두 값이 같음을 고정하는 unit test). 같은 PR에서 SQLAlchemy 2.1.1이 mypy 추론을 깨 CI가 막혀
`<2.1`로 고정했다(T-316).

**공용 instance crash loop (09-25 이후 5회, 매번 전 tenant 3~11분 장애).** postgres가 컨테이너
PID 1(init 없음)이고 healthcheck가 shell-form `pg_isready`(timeout 5s)였다. 다른 에이전트의
rebuild/e2e/BuildKit으로 호스트가 멈칫하면 Docker가 timeout으로 shell만 죽이고, 고아가 된
`pg_isready`가 PID 1(postmaster)에 입양돼 exit 2로 끝난다. PG16 `CleanupBackend`는 exit 0/1이
아닌 child를 crash로 보고 전 backend를 리셋한다. → docker-manager PR #433 / ADR-52:
`init: true` + exec-form healthcheck(+`stop_grace_period`, `shm_size`), compose validator 허용.
재생성 다운타임 약 10초, 이후 PID 1은 docker-init. refresh 전에 이걸 먼저 배포한 이유: 큰
MV rebuild가 호스트 부하를 올려 같은 crash를 부르면 다른 tenant까지 같이 넘어간다.

**복구 순서**: `spatial_ref_sys` 8,500행 복원(shared_admin) → #551 geo Dagster 배포 → #433 공용
instance 재생성 → `POST /v1/admin/maintenance/refresh-mv?strategy=swap`(job
`job_e0c5da030cc146c895bbae86d1ac1d81`, 13:12 UTC 시작). 사용자 선택에 따라 n150 정리도 먼저
했다(약 74GB, 디스크 88%→71%): geo 09-17/18 백업 아카이브(janitor API로 만료, 09-19는 남김),
테스트 컨테이너 15개, dangling 이미지 2.8GB, weather·parking-radar의 옛 DB volume 67GB. 빌드
캐시는 전부 48시간 안에 쓰인 것이라 남겼고, 옛 geo PGDATA는 선택 범위 밖이라 남겼다(T-314).

**결과 (14:25 UTC 완료, 73분)**: `mv_geocode_target`·`mv_geocode_text_search` 각 6,416,637행
(T-290l 전국 적재와 동일), `region_radius_parts` 54,316행, `geo_cache` 비움, serving release
`e0db4ff8`(manual_rebuild) active — 이전 active였던 08-26 daily_delta release는 superseded.
refresh 동안 공용 instance crash 0건(재생성 후 restart 0). live `POST /v2/geocode`: 도로명
`서울특별시 중구 세종대로 110`·`경기도 성남시 분당구 판교역로 166`·`부산광역시 해운대구
해운대해변로 264` 모두 200 OK, 25~60ms(이전엔 5초 timeout 뒤 503). reverse(세종대로 110 좌표)
200, 156ms — 이제 캐시가 아니라 base table로 응답한다. `/v1/readyz` 200. 검증 중 지번 geocode
누락 2건을 발견했지만 MV에는 해당 행이 있고 코드 경로 문제라 이관과 무관 — T-317로 분리했다.

**교훈 두 가지**를 memory로 남겼다: (1) n150 SSH는 부하 시 끊긴다 — 30초 넘는 작업은 전부
`setsid nohup … & disown` + Monitor. (2) 다른 에이전트가 manager와 n150을 계속 바꾼다 — 이번에도
옛 instance 은퇴(#429), 무기록 데이터 이관, `/opt`에서의 geo Dagster 재생성, 내 배포 몇 분 전의
manager release 설치가 모두 작업 도중에 일어났다. 매 운영 단계 전에 upstream PR·`/opt` symlink·
컨테이너 label·lock G를 다시 확인한다.

## 2026-09-19 (T-307 — geo Dagster 3-프로세스 code-server 분리, by claude)

사용자 지시 "geo의 dagster 구조를 weather과 같이 변경. 공용 db 및 기타구조와 원칙은
manager 레포 참조". weather는 실제 8시간 무감지 장애(in-process webserver/daemon이
코드 로드 hang으로 조용히 얼어붙음) 이후 코드 로딩을 별도 `dagster api grpc`
code-server로 분리하고 webserver/daemon은 `workspace.yaml`의 `load_from: grpc_server`로
원격 접속하도록 고친 전력이 있다(PR #61). geo는 애초에 `dagster dev` 번들 실행을 쓴 적이
없고(webserver/daemon 둘 다 항상 `-m kortravelgeo_dagster.definitions`로 별도 프로세스
in-process 로드) 첫 Dockerfile 주석 초안에서 이 점을 잘못 암시했다가(마치 geo도
`dagster dev`식 번들이었던 것처럼) 커밋 전에 직접 잡아 weather의 구체적 장애 원인에만
정확히 귀속시키도록 재작성했다.

**범위를 정확히 잡는 것이 이번 작업의 진짜 난이도였다.** docker-manager가 같은 시기에
추가한 `docs/platform-topology.md`를 두 개의 병렬 리서치 fork로 교차 확인했다 — 이
문서는 "모든 프로젝트가 공용 `dagster_shared` Postgres + 공용 webserver/daemon(포트
11000-11002)을 쓰는" 5단계 미래 마이그레이션을 "결정된 목표이고 아직 만들어지지
않았다"고 명시하고, 그 1단계가 정확히 "각 프로젝트마다 dagster api grpc code-server를
별도 서비스로 분리한다 — 이 단계까지는 기존 webserver/daemon을 그대로 둔다"였다. 이걸
확인하고서야 "weather와 같이"가 code-server 분리까지만을 뜻하고, 공유 DB/webserver
통합(더 큰, 아직 안 만들어진 미래 단계)은 범위 밖이라고 확신할 수 있었다. weather의
`run_monitoring`/`run_coordinator`/`retention` config 튜닝도 "구조"가 아니라 별개
설정으로 판단해 geo에 옮기지 않았다.

**로컬 검증을 Docker/GDAL 없이 먼저 끝냈다.** `kor-travel-geo-dagster`의
`pyproject.toml`이 `kortravelgeo`의 `[loaders]` extra(GDAL/osgeo 의존)가 아니라 plain
`kor-travel-geo==0.1.0`만 요구한다는 걸 확인하고, 플레인 venv
(`dagster-t307-venv`)에서 `dagster api grpc`/`dagster-webserver -w`/`dagster-daemon
run -w`를 프로덕션과 동일한 커맨드로 직접 기동해 grpc/workspace 배선 전체를 Docker를
건드리기 전에 검증(67개 테스트 스위트 전체 통과 포함). 이 검증 덕분에 Docker/n150
단계에서 나온 문제는 배선 자체가 아니라 배포 절차 쪽뿐이었다.

**cross-repo PR 2건**: geo `agent/claude-t307-dagster-code-server-split`(PR #548, 머지
`c5b753e`) — `kor-travel-geo-dagster/docker/workspace.yaml` 신규, `dagster.Dockerfile`
CMD 교체 + 포트 12503 EXPOSE, `docs/architecture/dagster-boundary.md` §9 재작성,
`docs/ports.md`에 12503 행 추가. docker-manager
`agent/claude-t307-geo-dagster-code-server-split`(PR #357, 머지 `e28fdf7`) —
`docker-compose.yml`에 `kor-travel-geo-dagster-code-server` 서비스 신규,
webserver/daemon `command:`를 `-w workspace.yaml`로 명시. docker-manager 쪽에서
**진짜 gap 하나를 더 찾았다**: `config/docker-targets.yml`의 `containers:` 레지스트리에
geo dagster 3개 서비스가 애초에 전혀 등록돼 있지 않았다(원래 geo 소유자 몫으로 남아
있던 gap) — 이번에 정식 등록하면서 하드코딩된 문자열 리터럴 테스트 4개도 동기화했다.

**배포 전에 잡은 잠재 회귀**: code-server가 코드 로딩을 전담하게 되면서 `@schedule`의
`default_status`가 이제 code-server 로드 시점에만 결정된다는 아키텍처 함의를 추론해,
n150의 host-local `docker-compose.override.yml`(git 비추적)에 있던 scheduled-backup env
override가 webserver/daemon에만 있고 새 code-server엔 없다는 걸 배포 전에 발견 —
누락분을 추가한 뒤에 배포했다. 배포 후 `kortravelgeo_dagster/backup.py`를 직접 읽어
확인한 결과, 이 env var(`KTG_BACKUP_SCHEDULE_ENABLED`)는 실제로는 `@schedule` 자체의
`default_status`(코드에 `DefaultScheduleStatus.STOPPED`로 하드코딩돼 있고, 운영자가
Dagster UI에서 수동으로 켜기 전까지 always STOPPED — env var와 무관)가 아니라, 그
스케줄이 트리거하는 job의 op가 API run-due 엔드포인트를 호출할 때 런타임에 읽는 값이었다.
즉 이 fix가 "당장 조용히 스케줄 자체를 꺼뜨렸을" 상황은 아니었던 것으로 판명났지만 —
op가 실제로 실행되는 프로세스가 이제 code-server이므로, 그 값이 code-server 환경에도
있어야 하는 것 자체는 여전히 맞는 판단이었다.

**n150 배포**: n150의 실제 배포 디렉터리(`/home/digitie/kor-travel-docker-manager`)는
git 비추적이고(`ktdctl` 미설치 확인, 직접 `docker compose` invocation이 실제 배포
방식) origin/main보다 상당히 뒤처져 있어(pinvi/map의 여러 머지된 변경 누락, geo 자신의
과거 healthcheck 개선조차 반영 안 됨) 전체 파일 덮어쓰기는 다른 프로젝트의 검증 안 된
변경을 같이 실려 보내는 위험이 있었다 — 대신 geo-dagster 서비스 블록만 정확한 바이트
범위로 교체하는 surgical splice로 배포했다(원본은 `.bak-t307-*`로 백업, splice
스크립트는 경계 assertion으로 검증). T-306에서 두 번 겪은 SSH 연결 끊김의 교훈으로
배포 스크립트를 처음부터 detached(`setsid nohup ... & disown`)로 실행해 이번엔
끊김 없이 완주했다. 결과: 3개 컨테이너(code-server/webserver/daemon) 전부 healthy,
webserver GraphQL이 code-server로 정상 프록시(로컬 검증과 동일한 12-job 리스트 확인),
daemon `dagster-daemon liveness-check` 통과, admin UI `/admin/dagster` iframe HTTP 200,
map/pinvi/concierge 등 다른 프로젝트 컨테이너 34개 전부 무변동(스코프 밖 변경 없음 확인).

터미널 표시 인코딩 관련 red herring 하나: n150 compose 파일을 `ssh cat > file`로
가져온 뒤 Python `print(repr(...))`로 한글 텍스트를 찍었더니 깨져 보였다 — 실제 데이터
손상이 의심돼 `scp`로 다시 가져와도 같은 깨짐이 나와 한때 우려했지만, `Read` 도구(인코딩
정상 처리)로 확인한 실제 파일 바이트는 시종일관 정상 UTF-8이었다. 이 Bash 파이프라인의
터미널/stdout 표시 문제일 뿐이었다 — splice 스크립트는 이후 한글 텍스트 출력 대신 경계
assertion만으로 검증하도록 다시 짰다.

## 2026-09-11 (T-306 — maplibre-vworld-react 최신 커밋 업데이트, maplibre-gl v6, by claude)

사용자 지시 "maplibre vworld react 최신 레포로 업데이트 후 pr 머지하고 n150 prod 에
디플로이". 이 세션은 ultracode(xhigh + dynamic workflow orchestration)로 진행 중이라
구현은 직접 하되 적대적 리뷰는 Workflow 도구로 3인 병렬 + 개별 verify 구조를 썼다.

핀 커밋을 `95b49d3`(직전 핀, T-292 이전)에서 upstream 최신 `ffa5523`("chore(web): upgrade
maplibre-gl to v6", 이 저장소와 같은 계정의 다른 Claude 세션이 이미 만들고 적대적 리뷰까지
거쳐 머지한 커밋)로 올렸다. 한 커밋인데 파급이 컸다 — `maplibre-gl` 5→6 major bump가
같이 묻어왔다: v6은 CJS/UMD를 버리고 ESM-only + named-exports-only가 됐고(default export
제거), 그 여파로 `vworld-map-web` 패키지 자체가 TS `module`/`moduleResolution`을
NodeNext로 전환하면서 상대 import/export 전체에 `.js` 확장자를 강제하게 됐다(TS NodeNext
표준 관례 — 게시된 `dist/`에서는 실제 `.js` sibling이 있어 정상 동작). 부가 이득으로
maplibre-gl 5.24.0의 실제 disclosed critical XSS(GHSA-jrc7-96c5-q579)도 6.4.1+부터
해소된다는 걸 확인했다(최신 6.9.0으로 핀).

이 `.js` 확장자 강제가 kor-travel-geo-ui의 독특한 소비 방식과 정면으로 충돌했다 — 이 앱은
`maplibre-vworld-react`의 `dist/`(upstream에서 gitignore 대상이라 tarball에 아예 없음)를
전혀 안 쓰고, `next.config.mjs`의 `transpilePackages`+`resolveAlias`로 `vworld-map-web/
src/*.ts(x)` 원본을 Turbopack이 직접 트랜스파일하도록 구성돼 있다(barrel 재수출을 피하려는
의도적 설계, `lib/vworld.ts` 헤더 주석 참조). `tsc`만 NodeNext의 ".js는 sibling .ts로
재해석" 로직을 갖고 있고 Turbopack은 없다 — Next 자체 소스(`next/dist/lib/
turbopack-warning.js`)에서 `experimental.extensionAlias`(webpack 전용 대응 옵션)가
Turbopack 미지원 목록에 명시돼 있음을 직접 확인해 이걸 증명했다. 그 결과 bump 직후
`npm run build`가 vworld-map-web 내부 상대 import 전부(~21개 파일)에서 `Module not
found`로 실패 — 새 postinstall 스크립트(`scripts/patch-vworld-map-web-esm-imports.mjs`)로
해결했다: `npm install` 직후 설치된 vworld-map-web 소스의 상대 import/export에서만
`.js` 접미사를 다시 벗겨 Turbopack의 기본 확장자 없는 해석(이미 `.tsx`/`.ts`를 시도함)이
통하게 만든다. bare package specifier(`from "maplibre-gl"` 등)는 정규식이 relative-path
prefix(`./`, `../`)를 요구해 건드리지 않는다.

**적대적 리뷰가 실제로 놓칠 뻔한 blocker 2건을 잡아냈다** — 이번 세션에서 가장 값진
대목이다. 3인 병렬 리뷰(diff-completeness / bundler-migration-risk / runtime-api-compat)
+ 각 finding 개별 verify pass, 총 9건 raw finding 중 5건 생존:

1. **Dockerfile `deps` stage가 `scripts/` COPY *전에* `npm ci`를 실행** — 새 postinstall이
   `scripts/patch-vworld-map-web-esm-imports.mjs`를 찾다가 MODULE_NOT_FOUND로 죽어
   Docker 빌드 자체가 `builder` stage(`npm run build`)에 도달하기도 전에 실패한다.
   내 검증(로컬 checkout에서 `npm ci`/`npm run build`)은 `scripts/`가 이미 package.json
   옆에 있는 환경에서 돌렸을 뿐, Dockerfile의 단계별 COPY 순서(`deps`는 package.json+lock만,
   `builder`가 되어야 `COPY . .`)를 재현하지 않았다 — 리뷰어가 정확히 그 순서를
   격리 디렉터리에서 재현해 실패를 잡아냈다. 수정: `deps` stage에 `npm ci` 전
   `COPY scripts ./scripts` 추가. 수정 후 같은 방식(package.json+lock+scripts만 있는
   격리 디렉터리)으로 직접 재현해 성공을 재확인했다.
2. **`node:fs/promises`의 `glob`은 Node 22+ 전용인데 이 프로젝트 CI는 ADR-019로 Node 20을
   명시 고정** — 로컬(Node 25.9.0)과 Docker 이미지(node:22-alpine) 둘 다 이 API가 있어서
   내 검증에서는 전혀 안 보였고, CI의 Node 20 `npm ci`에서만 SyntaxError로 죽는다. 리뷰어가
   `@types/node`(^20.19.25로 핀)의 실제 타입 선언에 `glob`이 없음과 ADR-019 문서를 근거로
   찾아냈다. 수정: `readdirSync(..., {withFileTypes:true})` 기반 수동 재귀 walk로 교체 —
   Node 버전 의존성 완전 제거.

**교훈**: 로컬 checkout에서의 `npm ci`/`npm run build` 성공은 "이 diff가 실제 배포
파이프라인(Dockerfile의 단계별 COPY, CI의 고정 Node 버전)에서도 통한다"를 보장하지
않는다 — 특히 새로 추가한 postinstall/lifecycle 훅처럼 "설치 시점에 무엇이 이미 디스크에
있는가"에 의존하는 변경은 실제 빌드 스테이징을 재현해서 검증해야 한다. 이번엔 적대적
리뷰가 이 공백을 정확히 메웠다.

medium 3건도 반영: (a) postinstall이 예상 경로가 없을 때 무조건 조용히 no-op하던 것을,
"패키지는 설치됐는데 그 하위 경로가 없음"(upstream 구조 변경 신호)에 한해
`process.exitCode = 1`로 loud fail하도록 강화(패키지 자체가 아예 없는 정상 케이스는
그대로 no-op 유지) — 이 스크립트의 유일한 호출자가 kor-travel-geo-ui 자신의 postinstall뿐이라
"설치 안 됐을 수도 있다"는 원래 주석의 전제가 이 코드베이스엔 사실상 적용 안 된다는 걸
리뷰가 정확히 짚었다. (b) maplibre-gl v6의 WebGL2 필수화로 새로 생기는
`GPUInitializationError`가 vendored 패키지 안에서 로깅 없이 삼켜지던 것을
`CoordinateMap.tsx`의 fallback에서 `console.error`로 노출하고, `instanceof
GPUInitializationError`(패키지가 문서화한 권장 판별법)일 때 범용 "지도 로딩 실패" 대신
"이 브라우저는 지도에 필요한 WebGL2를 지원하지 않습니다"로 구체화 — v5에선 WebGL1으로도
동작하던 사용자층이 v6에서 새로 겪게 되는 회귀라 UX 관점에서 실질적이었다. (c)
`tests/unit/coordinate-map.test.tsx`의 `vi.mock("maplibre-gl", ...)`이 v5식
`{ default: {...} }` 형태로 남아있던 걸 v6 named-exports 형태로 교정(`GPUInitializationError`
클래스도 mock에 포함, 안 그러면 `instanceof` 체크가 조용히 깨질 잠재 위험이 있었다) — 다만
실제 map mount 경로는 이 3개 테스트 어느 것도 안 거친다는 것도 리뷰로 확인했다(jsdom엔
WebGL2가 없어 구조적으로 진짜 mount 테스트가 불가능 — 그래서 "모든 테스트 통과"가 v6
런타임 호환성에 대한 실증거는 아니라는 게 리뷰의 핵심 통찰).

로컬 실증 검증을 위해 사용자가 "vworld키는 python vworld api 에서 로컬에서 찾아"라고
알려줘서 `F:\dev\kor-travel-geo-claude\.env`의 `KTG_VWORLD_API_KEY`(백엔드용, UI의
`NEXT_PUBLIC_VWORLD_API_KEY`와 같은 VWorld 계정 키 공유)를 찾아 로컬 `next start`
프로덕션 서버에 넣고 `/debug/reverse`를 Playwright로 열어봤다 — 실제 강남역 일대 도로/
지하철/POI 타일이 정상 렌더링되는 canvas(WebGL2 컨텍스트 획득 확인)를 스크린샷으로
직접 확인했다, 콘솔/페이지 에러 zero. 이 키는 커밋되지 않았다(테스트 세션의 환경변수로만
사용).

체크: lint/type-check clean, vitest 210/210, `npm run build` 성공(Docker `deps` stage
재현 검증 별도 완료).

## 2026-09-05 (`kor-travel-common` 공통 라이브러리 도입 검토, by codex)

- 요청: `kor-travel-*`와 Pinvi admin 사이 공통 라이브러리의 장단점을 상세 보고하고 geo 문서로 PR·머지.
- 산출물: [`kor-travel-common-library-review.md`](kor-travel-common-library-review.md) 한 파일에
  여섯 저장소의 커밋 기준, 기술 구성, 실제 이식 근거와 동작 차이, 장단점·대안·패키지 경계,
  라이선스·배포 운영, 단계별 검증·철회 기준과 가정에 기반한 투입량을 정리했다.
- 핵심 근거: map·Pinvi의 UI 파일명 교집합은 27개지만 바이트 일치 파일은 0개다.
  테이블·버튼의 명시적 이식 기록과 실제 계약 차이를 구분했다. 작은 admin 부품부터 두 소비자로
  검증하는 권고안이며 인증·도메인 로직 통합이나 패키지 구현·발행은 수행하지 않았다.
- 환경: 고정 Codex worktree의 원본 Git metadata가 없어 repair가 실패했고 폴더 이동도 거부됐다.
  기존 폴더는 보존하고 유효한 Geo Git 저장소에서 별도 `kor-travel-geo-codex-common-report`
  worktree를 만들었다. 테스트는 전용 WSL ext4 미러에서 수행했다.
  CodeGraph MCP는 이 세션에 노출되지 않았으며 CLI 최초 인덱싱 후 `sync` → `status` 정상 확인.
- 검증: 문서 참조 식별자·커밋 고정 파일 경로 확인, `git diff --check`,
  `ruff check .`, `mypy src/kortravelgeo scripts/export_openapi.py`, `lint-imports` 통과.
  전체 `pytest -q`는 1399 passed·88 skipped·148 warnings(41.44초)였다. 기존 테스트 가상환경을
  재사용하고 `PYTHONPATH=src`로 전용 미러 소스를 지정했다. 문서 변경으로 앱 코드·DTO·스키마는 바뀌지 않았으며,
  공통 패키지의 실제 설치 호환성과 운영 브라우저 검증은 후속 시범 범위다.

## 2026-09-04 (T-305 — Prometheus metric name prefix kor_travel_geo_ → ktg_ 변경, by claude)

사용자가 "prometheus 로 보내는 값은 prefix를 ktg_ 로 변경. pr 머지까지 진행"이라고 지시.
같은 turn 중간에 "로그인 동작 방식을 docker manager과 일치화"라는 두 번째 요청이 별도로
들어왔는데, 조사해보니 kor-travel-geo-ui의 로그인은 이미 docker-manager와 거의 동일했다
(PBKDF2-SHA256 310k iteration, 8시간 TTL, 5회/10분 rate limit, HMAC 서명 쿠키, 로그인 폼
UI/UX 패턴까지). 유일한 실질 차이는 세션 revocation 저장 방식(docker-manager는 자체 DB
AdminSession 테이블, kor-travel-geo-ui는 in-memory globalThis map — 코드 주석에도 이 한계가
명시돼 있음)이었다. 그런데 더 조사해보니 kor-travel-geo 백엔드(`kortravelgeo`)는 ADR-049
#5로 문서화된 "백엔드는 세션을 직접 검증하지 않고 Next.js UI가 신뢰된 프록시로 X-KTG-Actor/
X-KTG-Roles 헤더를 주입한다"는 의도적 아키텍처를 갖고 있어서, "docker-manager와 완전히
동일한 구조"가 이 기존 결정과 충돌할 수 있음을 발견 — AskUserQuestion으로 두 차례 확인한
끝에(1차: 정렬 범위 선택, 2차: ADR-049 처리 방식) 사용자가 로그인 일치화 자체를 취소했다.
**교훈**: 겉보기엔 비슷한 두 구현이라도 그 아래 깔린 아키텍처 결정(ADR)까지 먼저 확인하고
나서 "동일하게 맞춰라"는 지시의 실제 범위를 사용자에게 되물어야 한다 — 이번엔 사전 조사
덕분에 구체적인 근거(ADR-049 인용)를 들고 물을 수 있었고, 결과적으로 불필요한 대규모
아키텍처 변경을 막았다.

Prometheus prefix 변경은 별도 fork 에이전트에 위임했다 — grep 결과 `kor_travel_geo_` 문자열이
실제 metric 이름 외에도 DB 이름(스크래치/테스트 DB ~440건)·백업 파일명 prefix·벤치마크 job
이름으로 저장소 전역에 광범위하게 쓰이고 있어서, 전체 치환이 아니라 매 hit을 metric 이름인지
개별 판정해야 하는 정밀 작업이었다. Fork가 44+5개 실제 metric 이름(API `metrics.py` +
admin UI `lib/metrics.ts`)만 정확히 골라 바꾸고, 나머지는 전부 정당한 사유와 함께 보고했다
(직접 스팟체크로 재확인 — `test_restore_hotswap.py`의 DB 이름, `CHANGELOG.md`/`journal.md`의
과거 기록 언급 모두 옳게 판단됐음을 확인). CHANGELOG.md·journal.md·resume.md·tasks-done.md·
`docs/adr/047`·`docs/t077-kor-travel-geo-rename.md`처럼 과거 결정·이력을 기록한 append-only
문서는 "기존 항목 수정 금지" 원칙에 따라 옛 metric 이름 언급을 그대로 두고 새 항목만 추가했다.
kor-travel-docker-manager repo도 확인해 metric 이름을 하드코딩한 Grafana 대시보드·알림 규칙
파일이 없음을 확인 — cross-repo 후속 불필요.

체크: 백엔드 unit 전체 1395 passed·ruff·mypy clean, 프런트엔드 lint/type-check/test(210
passed)/build clean. 사용자가 이후 "완료 후 n150 prod에 배포"를 추가 지시해 merge 후
n150 API+UI 재배포까지 진행한다(기존 `kor_travel_geo_*` 시계열은 stale 처리, dual-emission
이행 기간 없이 `ktg_*`로 즉시 전환).

## 2026-09-01 (T-304 — Prometheus 계측 경계·Geocoder Admin UI 브랜딩, PR #544, by codex)

Prometheus pull 계측을 운영 경계까지 점검했다. UI의 정확한 `/api/metrics` aggregate endpoint는
`text/plain; version=0.0.4`와 `cache-control: no-store`로 pull할 수 있게 유지하고,
`/api/metrics/web-vitals`와 `/api/runtime-config`는 미인증 401을 유지했다. API에서 매칭되지 않은
404는 `/<unmatched>`로 집계한다. API/UI method label은 표준 method allowlist 밖의 값을 `other`로
접고, Web Vitals name/rating은 제한된 값으로 접으며 known page route가 아닌 pathname은 `/other`로
집계한다. 유한하지 않거나 음수인 Web Vitals 값은 400으로 거절한다.

브라우저 제목·로그인 화면·모바일 상단·사이드바를 `Geocoder Admin UI`로 확인했다. 기존
`kor-travel-geo-ui` package 식별자, 인증 audience, metric prefix와 blue 색상톤은 변경하지 않았다.
두 독립 적대적 리뷰에서 발견한 실제 HTTP 경계·404·label cardinality 테스트 공백을 route handler와
ASGI 테스트로 보강했다. ext4 미러에서 UI lint/type-check/Vitest 43 files·210 tests/build,
React Doctor(error 0, 기존 test-noise warning 2), backend pytest 1,407 passed·80 skipped,
ruff/mypy strict/import-linter를 통과했다.

n150 prod에는 최종 커밋 `68fd1a5` 기준 API/UI Docker 이미지를 캐시 재사용으로 빌드하고
`--no-deps --force-recreate`로 두 컨테이너만 재생성했다(API/UI 모두 healthy). host-local
direct probe에서 UI metrics 200, API metrics 200, Prometheus target API에서 두 job `up=1`,
실제 metric query 응답을 확인했고, 인증 포함 Chromium `admin-browser-readonly` live suite는
31/31 통과했다. 첫 no-cache build가 이미지 export 뒤 compose context deadline으로 종료된 뒤
서비스를 교체하지 않고, 최종 커밋은 별도 cached build 성공 후 반영했다.

정확한 `/api/metrics` 공개는 n150 Prometheus가 `127.0.0.1:12505`를 pull하는 기존 내부망
운영 전제에 따른다. UI는 host network에서 서비스되고 방화벽/manager 설정은 이번 PR에서
임의 변경하지 않았으므로, 외부망에 노출하는 운영 구성에서는 별도 host/network ACL이 필요하다.

## 2026-08-31 (T-303 — 운영 UI 반영·인증 live E2E, PR #543, by codex)

PR 후보를 운영 build context에 반영해 UI 이미지만 새로 빌드·재생성했다. API·PostgreSQL·RustFS
컨테이너는 재기동하지 않았고, 새 UI가 healthy가 된 뒤 API health/ready와 UI `/login`, 미인증
`/admin` redirect를 재확인했다.

첫 live 런은 프로젝트 Playwright 1.61과 운영 호스트의 캐시 이미지 1.60이 어긋나 브라우저
실행 파일을 찾지 못해 중단됐다. disposable Linux Playwright container에 일치하는 Chromium을
설치한 뒤 인증 자격 증명을 프로세스 stdin으로만 주입해 재실행했고, `admin-browser-readonly`
suite 31/31 통과를 확인했다. suite는 화면·탭·검색·데이터셋 버전 미리보기 범위의 읽기 전용
검증이며 백업·복원·재빌드·삭제 작업은 실행하지 않았다.

로컬 게이트(`lint`, `type-check`, 단위 테스트 204건, build, React Doctor, 관련 Chromium e2e)와
원격 PR 체크(frontend/backend/OpenAPI)도 모두 통과했다. T-299/T-300은 상태 dot·텍스트 의미
전달, opaque focus ring, 키보드 경로, dialog focus 복귀까지 반영하고 운영 검증으로 완료했다.

## 2026-08-31 (T-303 — 전체 UI parity 리뷰 반영, draft PR #543, by codex)

최신 `kor-travel-map` `origin/main`의 Workbench 기준을 글꼴에 한정하지 않고 메인 콘텐츠,
Panel/Card, button/input/select/checkbox/tabs, table, status badge, 메뉴 행, mobile drawer와
focus 상태까지 전체 대조했다. 기존 geo의 blue 색상톤·라우트·인증·API 흐름은 유지하면서
본문 15px, 제목 24px, 설명 13.5px, 패널 8px/16px/12px, 기본·보조 컨트롤 36px/30px,
opaque focus ring과 반응형 content gutter를 map 스케일로 맞췄다. 상태 배지에는 map과 같은
6px dot을 추가했고, 카드 제목은 heading role을 복구했으며, 백업 artifact 목록은 semantic
table로 전환했다.

두 독립 적대적 리뷰 결과를 반영했다. (1) 정합성 판정 모달을 닫을 때 승인/보류/거절 원래
트리거로 포커스를 되돌리고, (2) 모바일 drawer backdrop의 실제 overlay와 stacking을 보장하고,
(3) 공용 비활성 컨트롤의 반투명 root 스타일을 제거하고 semantic disabled 색으로 바꾸고,
(4) 640px 이상 태블릿 상태 strip은 3열을 유지하도록 했다. Admin home 메뉴 hover의 이동도
제거해 메뉴 행이 카드처럼 튀지 않게 했다.

WSL ext4 미러에서 `npm run lint`, `npm run type-check`, `npm run test`(41 files / 204 tests),
`npm run build`를 통과했다. Chromium Playwright는 정합성 접근성 5건, 백업 접근성 6건,
Workbench 시각·반응형·drawer 계약 3건을 통과했다. 초기 drawer 측정에서 브라우저가
token `calc()` z-index를 적용하지 않는 것을 발견해 명시적 stacking level로 수정하고 재검증했다.
운영 UI 배포·live e2e·PR 머지는 이 검증 뒤 진행한다.

## 2026-08-31 (T-303 — 메인 콘텐츠 전체 look and feel 대조 시작, by codex)

최신 `kor-travel-map`의 실제 Workbench 스케일을 다시 대조해 페이지 제목 24px, 본문 15px,
설명 13.5px, sm 패널 16px 내부 여백, 36px 컨트롤, 표 본문 15px 기준을 확인했다. 기존
geo의 blue 색상 토큰·라우트·인증·접근성 계약은 유지하고 공통 메인 콘텐츠 표면에만 보정한다.
T-299 색각 구분성 검토와 T-300 포커스 링/키보드 경로 검토를 두 독립 리뷰와 함께 진행한다.

## 2026-08-31 (T-302 — 최신 kor-travel-map admin workbench UI 동기화, PR #542, by codex)

사용자 요청에 따라 최신 `kor-travel-map` `origin/main`의 admin shell 커밋
`2c1cf954`를 기준으로 geo admin의 look and feel·공통 컴포넌트·메뉴 IA를 동기화했다.
map의 녹색 토큰은 복사하지 않고 현재 geo의 blue 토큰을 그대로 유지했다. Rail 폭·header
band·nav row·active mark·collapsed icon rail·모바일 drawer의 구조는 map과 맞추되, geo의
라우트·API·인증·폼 흐름은 변경하지 않았다. `Panel`, `Card`, `PageHeader`,
`DocumentNavLink`를 공통 시각 계약으로 정리했고, 관리 홈 상태 요약은 map과 같은 조밀한
분리선 기반 strip으로 바꿨다.

검증은 WSL ext4 미러에서 `npm run lint`, `npm run type-check`, `npm run test`(41 files /
204 tests), `npm run build`, offline React Doctor를 실행해 모두 통과했다. React Doctor는
오류 0건·점수 92점이며 기존 `test-noise` 경고 2건만 남았다. 로컬 Chromium navigation
e2e와 데스크톱·collapsed rail·모바일 drawer 스크린샷을 확인했고, Firefox는 미러에
Playwright Firefox 바이너리가 없어 실행하지 못했다.

PR 후보를 운영 manager 설정 build context에 archive로 반영해 UI 이미지를 새로 빌드하고,
API·DB·RustFS를 건드리지 않는 `--no-deps --force-recreate`로 UI만 교체했다. 운영에서
UI/API 컨테이너 healthy, `/v1/healthz`·`/v1/readyz`·`/login` 200, 미인증 `/admin` 307,
잘못된 로그인 401, 저장된 인증 설정의 길이 검증, 새 collapsed rail bundle 포함을
확인했다. 운영 대상 Chromium으로 로그인 화면을 캡처해 blue 버튼과 기존 색상톤을
육안 확인했다. 관리자 비밀번호 원문은 세션에 없어 성공 로그인 POST는 추측하지 않았다.

## 2026-08-27 (T-301 — admin UI brand blue를 사용자 레퍼런스 팔레트로 재적용, by claude)

T-298 머지·n150 배포·live e2e 검증까지 끝내고 최종 요약을 보낸 직후, 사용자가
"파일의 blue 톤으로 다시 적용"이라고 요청했다. 어느 파일인지 즉시 알 수 없어서
AskUserQuestion으로 두 차례 물었는데, 첫 번째는 "첨부한 html 기준"이라는 답만 왔고
(어떤 파일인지 여전히 특정 안 됨), 두 번째(강제선택 옵션 두 개 제시)는 "No preference"
— 둘 다 실질적인 답이 되지 못했다. 결국 사용자가 직접 업로드 파일의 전체 경로를
`@` 멘션으로 붙여줘서 해결됐다. **교훈**: 정답이 사용자만 아는 out-of-band 파일 경로일
때는 강제선택 AskUserQuestion이 적합한 도구가 아니다 — 사용자가 직접 경로/텍스트를
붙여넣을 수 있게 열어두는 편이 낫다.

파일은 "Web Service Color Palette UI Testset"라는 자기완결 HTML 데모 — 10개 서비스
색상 팔레트(Blue/Green/Purple/Red/...) 각각 main/dark/soft 3색을 정의하고 스와치·
카드·버튼·배지·탭·alert로 렌더링. 관련있는 건 `Blue: { main: '#2563EB', dark:
'#1D4ED8', soft: '#DBEAFE' }` — Tailwind blue-600/700/100 그대로였다. T-298이 골랐던
muted steel-blue(`#0a618f`, chroma 0.104)보다 훨씬 채도 높고(chroma 0.215) 밝은
(L 0.47→0.546) "전형적인 SaaS 블루"였다.

구현은 T-298과 같은 패턴 — 세 hex를 OKLCH로 역변환(oklch_reverse.py 재사용)해서
`--color-accent`/`--color-brand-ink`/`--color-brand-tint`에 정확히 대입(round-trip
검증), `--color-paper` 계열은 새 hue(262.9)로 회전(T-298이 세운 아키텍처 그대로 계승),
하드코딩 pastel 배경 4곳은 새 accent의 sRGB white-mix로 재산출, 나머지 old-hex
fallback·tailwind.config.ts·CoordinateMap.tsx도 동일 패턴으로 교체. lint/type-check/
test(203/203)/build 전부 clean, Playwright(claude-in-chrome 여전히 미연결이라 번들
Chromium 직접 구동, T-298과 동일 워크어라운드)로 로그인 화면 스크린샷 육안 확인 —
뚜렷한 vivid blue 버튼이 잘 나왔다.

적대적 리뷰 2건 모두 실이슈 없이 통과했는데, 흥미로운 결과가 하나 나왔다. 리뷰
전에는 "brand hue가 262.9로 info(255)와 7.9도밖에 안 떨어져서 T-299(tritanopia
구분성) 우려가 T-298(15도 차이)보다 더 악화됐을 것"이라고 예상했다. 그런데
accessibility 리뷰어가 Brettel 1997 tritanopia 시뮬레이션 + OKLab distance로 직접
재계산해보니 정반대였다 — chroma가 거의 2배(0.104→0.215)로 늘어난 효과가 hue-angle
근접보다 지배적이어서, OKLab distance는 오히려 61% 증가하고 tritanopia ΔE도 2.5배
증가했다(더 잘 구분됨). **hue-angle만 보고 판단하면 오도될 수 있다**는 걸 실측으로
확인한 셈 — T-299 문서에 이 재검증 결과를 반영했다. 별도로, 새 accent chroma(0.215)가
이제 danger semantic(0.175)보다 높아져 시스템에서 가장 채도 높은 토큰이 된 것은
"technical/austere" 톤(design 주석)과 디자인 긴장을 이룬다는 판단성 지적이 있었으나,
버그는 아니고 사용자가 이 정확한 레퍼런스 색을 명시적으로 요청했으므로 기록만 하고
그대로 진행했다.

## 2026-08-27 (T-298 — admin UI 컬러톤 teal → blue 전환, PR #540, by claude)

T-292~T-297 완주 직후 사용자 지시로 시작. "UI 컬러톤을 파란색 계열로" — 범위는
admin UI(`kor-travel-geo-ui`) 전체. globals.css를 읽어보니 shadcn/ui 기반 OKLCH
커스텀 프로퍼티 토큰 시스템이었고, "teal" 브랜드 색은 몇 개 토큰(paper 배경군·
brand-tint·accent·brand-ink, hue 184-188)에만 집중돼 있었다 — neutral(ink/rule/muted)은
이미 hue 210-244로 blue 계열이었다. 가장 안전한 전략은 hue만 회전하고 lightness·
chroma는 그대로 두는 것(대비율이 그대로 보존된다는 게 OKLCH의 요점) — 실제로는
이 가정이 100% 참은 아니라는 걸 나중에 적대적 리뷰가 밝혀냈지만(아래 참조), 이번
케이스에서는 결과적으로 안전한 방향으로 작용했다.

이 worktree에는 Claude in Chrome 확장이 연결돼 있지 않았다(`tabs_context_mcp` 호출이
"Browser extension is not connected"로 실패) — 색상 변경 작업인데 시각적으로 확인할
방법이 없다는 게 첫 난관이었다. 두 가지로 우회했다: (1) OKLCH→sRGB 변환을 표준
Björn Ottosson 행렬로 직접 구현한 Python 스크립트로 정확한 hex 값을 산출(브라우저
없이도 렌더링 결과와 수학적으로 일치하도록 — 나중에 리뷰어가 독립 구현으로
교차검증해 정확함을 확인), (2) 로컬에 이미 설치된 Playwright의 Chromium(claude-in-chrome
확장과는 별개, npm 프로젝트 devDependency)으로 `npm run dev` 스크래치 서버를 띄우고
직접 스크린샷 스크립트를 짜서 로그인 페이지를 렌더링해 확인 — 실제 눈으로 본 것과
다름없는 검증이었다.

hue 선택 자체가 예상보다 까다로웠다. 처음엔 hue 230 근방을 시도했는데 변환된 hex를
HSL로 재환산해보니 ~196도(사람이 보기엔 여전히 "청록/시안"에 가까움)였다 — Tailwind의
실제 "blue" 계열(blue-500/600/700)을 역변환해보니 OKLCH hue 259-264 근방이라는 걸
확인하고, 최종적으로 hue 240(HSL ~201도, R채널이 처음 유의미하게 섞이기 시작하는
지점)을 "명백히 파랗지만 차분한 톤" 경계로 골랐다. 하드코딩된 teal hex(`#0f766e`
등)와 CSS var fallback 7건, `tailwind.config.ts`의 `brand`, `CoordinateMap.tsx`의
지도 마커·polygon 색까지 전수 조사(`.ts`/`.tsx`/`.css`/`.json`/`.mjs` 전체, 이 3개
파일 외 없음 확인) 후 함께 치환.

적대적 리뷰 2건(completeness/correctness 1건 + accessibility/consistency 1건) 결과:
(1) map polygon fill-color만 다른 5개 파생값과 다르게 정확한 OKLCH round-trip이
아니라 눈대중 값이었다(원본보다 확연히 어둡고 채도도 높음) — 정확한 round-trip
값(`#4da9e4`)으로 교정. (2) "같은 OKLCH lightness는 WCAG 대비율을 보존한다"는
전제가 일반적으로는 참이 아님을 실측으로 확인(WCAG 상대휘도는 다른 R/G/B 가중치를
쓰는 다른 공식이라 hue-only rotation이 상대휘도를 바꿀 수 있음) — 이번엔 우연히
유리한 방향으로 움직여 대비율이 오히려 소폭 상승했지만, 앞으로 같은 가정을 안전
보증으로 쓰면 안 된다는 교훈. (3) 가장 중요한 발견 — 두 리뷰어가 독립적으로(OKLab
거리, tritanopia 시뮬레이션) brand의 새 hue(240)가 기존 semantic `info` 색(255)과
15도밖에 안 떨어져 있어 청색맹 사용자에게 구분이 어려워지는 실제 화면 충돌 지점을
2곳(`DagsterPanel.tsx`의 backup 스텝 브랜드 테두리 안에 바로 붙은 info 배지,
`SettingsPanel.tsx`의 브랜드 버튼과 info 알림) 찾아냈다. hue를 info에서 더 멀리
옮기는 시도(210 부근)와 lightness를 낮추는 시도(0.38 부근, tritanopia 분리도가
5.9→15.0으로 개선됨을 직접 계산으로 확인)를 둘 다 검토했지만, 전자는 "청록"으로
되돌아갈 위험이 있고 후자는 hue-only rotation이라는 애초의 최소 침습 전략을 벗어나는
더 큰 변경이라 — 사용자에게 트레이드오프를 직접 제시하고 확인받았다: 현재 hue=240
그대로 유지(텍스트 라벨이 의미를 별도로 전달하므로 WCAG "use of color" 위반은
아니고, 드물게 겪는 CVD 유형이라 트레이드오프로 수용). 발견 자체는 T-299로,
리뷰 중 별개로 발견한 pre-existing 이슈(T-298 회귀 아님 — focus-ring이 teal일
때도 이미 WCAG 1.4.11 non-text contrast 3:1 미달이었음을 독립 계산으로 확인)는
T-300으로 각각 분리 기록했다. **다음 한 작업**: PR #540 머지 → n150 UI 재배포.

## 2026-08-27 (T-292~T-296 완주 + n150 Postgres crash → T-297 디스크 확보, by claude)

T-291f 직후 진행, "더이상 테스크가 없을 때 까지 완주할 것" 지시로 T-292~T-296을 순서대로
implement → 적대적 리뷰 2인 → 리뷰 반영 → n150 배포/검증(해당 시) → merge 사이클로 계속
진행했다. T-293/T-294/T-295/T-296은 각각 PR #535/#536/#537/#538로 구현·적대적 리뷰·리뷰
반영까지 전부 끝냈다(각 task의 상세 발견은 해당 PR과 곧 추가될 tasks-done.md 항목 참조).
T-292는 이 항목의 주제다.

**T-292 구현**: `replace_current` 종단간 실행을 한 번도 검증한 적이 없다는 T-291a 리뷰
지적을 실제로 돌려보니 버그 3개가 드러났다 — `--clean --if-exists` 부재, 그걸 고친 뒤엔
자기참조 wipe가 `load_jobs`/`ops.artifacts`/`ops.maintenance_windows`를 같이 지우는 문제
(job_id FK violation + `end_maintenance_window` 404), `record_restore_candidate`가 실측
reconcile 대신 backup-time manifest row_counts를 쓰던 문제. 적대적 리뷰 2건(디스크
복구 경로라 명시적으로 고위험 표시) 모두 실제 결함을 찾았고 — job_id FK violation은
"finding #1, block할 사항", 저자 자신의 테스트가 `end_maintenance_window`를 호출만 하고
결과를 단언하지 않아 정작 이 회귀를 못 잡던 구조는 "이 리뷰에서 가장 날카로운 발견" — 둘 다
반영 후 mutation-검증까지 마쳤다. 잔여 낮은 우선순위 3건(감사 이벤트 재기록, backup_
artifact_id 추적성, PostGIS extension 마찰)은 T-296으로 분리했다.

**T-296 진행 중 추가 발견**: T-296(a)로 `maintenance_window.authorize` 감사 이벤트만
재기록하는 첫 구현을 냈는데, test-rigor 리뷰어가 같은 wipe 대상 DB에 실 운영 호출자가
쓰는 감사 이벤트가 둘 더 있음을 찾아냈다(`db_restore.submit` — API 라우터, `maintenance_
window.create` — client 계층. 둘 다 지금까지 재기록 대상에서 빠져 있었다). action 이름을
하드코딩하는 대신 job_id/resource_id로 매칭하는 `_snapshot_restore_audit_events`로
일반화해 재구현. correctness 리뷰어는 별개로, 새로 추가된 재기록 단계 2개가 load_jobs와
`ops.maintenance_windows` 재기록 사이에 끼어들면서 운영자에게 가장 영향이 큰 window
재기록의 실패 노출 구간이 넓어졌다는 순서 문제를 찾아 재정렬로 대응했다.

**n150 live 검증과 디스크 crash**: `replace_current`는 두 적대적 리뷰어 모두 프로덕션에
절대 트리거하지 말라고 명시적으로 권고했으므로, 대신 `new_database` 모드 daily
restore-drill(daily 스케줄러가 실제로 쓰는 경로)을 실 4.7GB backup artifact로 수동
트리거해 새 전역 `--clean --if-exists`가 이 안전 경로를 깨지 않는지 확인하기로 했다.
드릴은 4시간+ 동안 `tl_spbd_buld_polygon`·`tl_navi_buld_centroid`·`tl_locsum_entrc`·
`tl_roadaddr_entrc` 등 수십 개 테이블에 걸친 GIST/btree 인덱스 빌드·COPY를
`pg_stat_activity`로 직접 관측하며 정상 진행을 확인했다(client-side `ps aux` CPU time은
거의 안 움직여서 처음엔 멈춘 것으로 오인했으나, 실제 작업은 서버 프로세스에서 일어나므로
`pg_stat_activity`로 확인하는 게 맞는 방법이었다).

완주 직전, n150 루트 디스크(466G)가 100%까지 차서 **PostgreSQL이 실제로 crash**했다.
사후 조사: 디스크는 드릴 시작 전부터 이미 98%(13G 여유)였고, 드릴의 스크래치 대상 DB
(`kor_travel_geo_restoretest_20260826T082157Z`)가 16GB까지 자라며 다수 인덱스를 빌드하던
중 나머지 여유분을 다 써버렸다. PostgreSQL은 WAL을 더 쓸 수 없어 unclean shutdown됐고,
`kor-travel-geo-api-latest` 컨테이너는 DB 접속 실패로 3회 재시작 루프를 돌았다. 다행히
PostgreSQL은 WAL redo로 69초 만에 자체 복구했다("database system is ready to accept
connections") — 사후 직접 검증: `ops.serving_releases` active release 1건 정상,
`mv_geocode_target` 6,416,637 row(알려진 정상값과 정확히 일치). **데이터 손실/손상
없음**. 크래시 원인이 `--clean --if-exists` 자체의 결함이 아니라 순수 디스크 용량
문제임을 확인했다(그 전 4시간+ 동안 이미 그 플래그로 수십 개 테이블이 정상 처리됨).

남은 스크래치 restoretest DB(16GB)는 즉시 DROP해 21G(96%)까지 여유를 확보했지만
여전히 임계 수준이라, drill을 clean PASS까지 재실행하는 대신(재시도가 같은 크래시를
재현할 실질적 위험이 있었음) 사용자에게 판단을 물었다 — "지금까지 증거로 충분, merge
진행"으로 결정. 크래시로 드러난 n150 디스크 용량 문제 자체는 T-297로 분리해 최우선으로
등록했다(사용자 지시: "t292 머지후 디스크 확보작업부터 먼저 진행" — T-293~T-296 PR
머지보다 먼저 처리).

**T-297 디스크 확보 (같은 날, T-292 머지 직후)**: `docker system df`로 실측하니 n150의
디스크 압박 대부분이 이 프로젝트가 아니라 이 호스트를 공유하는 다른 프로젝트들의
Docker 이미지·빌드 캐시 누적이었다 — 예: `pinvi-pr477-stage-*` 스테이징 이미지가
서로 다른 커밋 해시로 40개+ 쌓여 있었고(각 ~2GB, 정리 없이 매 빌드마다 누적된 것으로
보임), 이미지 165.6GB 중 110.8GB·빌드 캐시 61.4GB 전부·볼륨 33.17GB 중 32.31GB가
reclaimable로 잡혔다. 가장 안전한 것부터 순서대로 처리 — `docker builder prune -af`
(빌드 캐시, 순수 재생성 가능이라 무위험) 먼저 실행해 61.4GB 회수(85%, 68G 여유)로
즉시 위험을 해소한 뒤, 사용자에게 더 진행할지 물어 확인받고 `docker image prune -af`
(어떤 컨테이너도 참조하지 않는 이미지만 삭제 — 실행 중/정지된 컨테이너가 쓰는 이미지는
전혀 건드리지 않음)까지 실행해 **최종 58% 사용(189G 여유)**으로 회복했다. 볼륨은
미참조분이 32GB 넘게 잡혔지만 다른 프로젝트의 실 데이터일 가능성이 있어 이번엔 손대지
않았다(사용자에게 범위를 명시적으로 확인받은 두 단계만 진행 — 빌드 캐시, 그다음
미사용 이미지). T-297은 즉시 위험 해소로 우선순위 하향, 재발 방지(백업 free-space
가드가 restore-drill에도 적용되는지)만 낮은 우선순위 후속으로 남겼다.

**T-293/T-294/T-295/T-296 merge + n150 재배포 (디스크 확보 직후)**: 디스크 위험 해소를
확인한 뒤 나머지 4개 PR을 순서대로 머지했다. T-296(PR #538)은 base였던
`feat/t292-replace-current-restore`가 T-292 머지 후 삭제되며 GitHub이 자동으로 close —
reopen 시도(`gh pr reopen`)도 실패해 동일 내용으로 새 PR(#539, base=main)을 만들었다.
이 과정에서 T-296 브랜치가 여전히 T-292의 (스쿼시되기 전) 원본 커밋을 조상으로 갖고
있어 `main`과의 diff에 T-292 변경분이 그대로 다시 나타나는 문제를 발견 —
`git rebase --onto origin/main 20f3bad`(T-296 고유 커밋 2개만 재생)로 정리하고
`--force-with-lease`로 재푸시해 diff를 3파일로 되돌렸다. T-295(테스트 전용, 배포 불필요)
→ T-293 → T-296 → T-294 순으로 머지.

**n150 재배포**: 공유 인프라 매니저의 docker-compose 다중 프로젝트 interpolation
문제(이 세션 이전부터 있던 조건부 필수 변수 워크어라운드)에 더해, 이번엔 플레이스홀더로
채운 변수 중 하나가 실제로는 `kor-travel-map-dagster` 서비스의 볼륨 이름으로
쓰인다는 걸 처음 발견 — "refers to undefined volume placeholder" 에러가 나서, 기존
`unused-placeholder-not-real` 외에 `placeholder`라는 이름의 볼륨도 함께 선언해 해결.
중첩 SSH/WSL 셸을 통과하는 인라인 quoting이 계속 깨져서(예: `docker system df` 이후
disk-check 쿼리들) 이후로는 SQL/배포 스크립트를 로컬 파일로 작성해 `scp`로 복사 후
원격에서 실행하는 방식으로 전환 — 훨씬 안정적이었다. 이번 세션에서 처음 지운 빌드
캐시 때문에 API+Dagster+Dagster-daemon, UI 두 빌드 모두 캐시 없이 처음부터 진행돼
평소보다 오래 걸렸다(각각 10분+). 배포 후 전부 healthy 확인.

**live e2e 검증**: `dataset-version-live.spec.ts`(T-294의 실제 목표였던 Cache-Control
검증 포함) 5건 중 3 passed/2 skipped(mutate opt-in 미설정, 예상대로), 이어서 넓은
회귀 확인용으로 `admin-readonly.spec.ts` + `admin-api-readonly.spec.ts` 40건도
38 passed/2 skipped(데이터 부재로 스킵, 예상대로) — 전부 정상. T-291a/T-291d 리뷰에서
파생된 5개 후속 task(T-292~T-296)와 그 과정에서 드러난 T-297 디스크 위험 전부 완료 —
"더이상 테스크가 없을 때 까지 완주할 것" 지시를 마쳤다. 남은 열린 항목은 T-297의
낮은-우선순위 후속(재발 방지 판단, 공유 호스트 이미지 보존 정책)과 하드웨어 대기 중인
T-063뿐, 둘 다 지금 시작할 진행 중 작업은 아니다.

## 2026-08-26 (T-291f — dataset-version 메서드 실 Postgres 통합 테스트, PR #533, by claude)

T-291e 직후 진행. T-291b+c 적대적 리뷰에서 발견된 공백(`current_dataset_version`/`find_
dataset_version`/`dataset_version_history`가 순수 함수 또는 fake repo만 검증하고 실제
SQL은 한 번도 실행되지 않음 — 특히 `_DATASET_VERSION_SELECT`의
`WHERE sr.state IN ('active','superseded','rolled_back')`가 이 표면에서 가장
안전-critical한 필터인데도)를 닫는다. 신규 파일 하나(`tests/integration/test_dataset_
version_projection.py`)만 추가, 프로덕션 코드 변경 0건.

**로컬 disposable DB 확보**가 이 task의 첫 난관이었다 — 이 저장소는 Postgres를 직접
구동하지 않고 `kor-travel-docker-manager`의 공용 인프라에 접속만 하는데, 로컬 개발
머신에는 그 인프라가 떠 있지 않았다. WSL Docker에 임시 `postgis/postgis:16-3.5-alpine`
컨테이너를 띄우고 부트스트랩을 시도했는데, `alembic upgrade head`를 빈 DB에 바로
돌리면 `constraint ... already exists` 에러로 실패했다 — 원인은 `sql/ddl/001_schema.sql`
+ Alembic 마이그레이션 체인이 "빈 DB에서 알렘빅으로 처음부터" 경로가 아니라, `ktgctl
init-db`(SCHEMA_SQL/INDEX_SQL/MV_SQL 직접 적용) 후 `alembic stamp head`로 버전 테이블만
현재로 맞추는 것이 정본 부트스트랩 절차였기 때문(`docs/geocoding-readiness.md`에 이미
문서화돼 있었다). 이 절차로 스키마를 올린 뒤 테스트를 돌리고, 끝나면 컨테이너를
제거했다 — CI/실행 환경에 영구 인프라를 추가하지 않았다.

**신규 테스트 2개**(리뷰 반영 전): (1) `test_dataset_version_history_excludes_pending_
and_failed_releases` — `ops.serving_releases`/`ops.dataset_snapshots`에 active/pending/
failed 행을 직접 INSERT하고, `dataset_version_history`/`find_dataset_version`이
pending/failed를 실제로 배제하는지 확인(mutation: WHERE절에 pending/failed 추가 시
실패 확인 후 복원). (2) `test_dataset_version_resolves_reference_months_via_snapshot_
lineage` — 부모 스냅샷(form B)과 hot-swap 스냅샷(form C, 메타 전용)을 만들어
`parent_dataset_snapshot_id` 계보 폴백이 실제 스키마에서 동작함을 확인.

**적대적 리뷰 2건**이 각 1건씩 실제 공백을 찾았다. correctness 리뷰어: 두 테스트 모두
`pending`/`failed`가 **배제**되는지만 검증했지, `superseded`/`rolled_back`가 실제로
**포함**되는지는 한 번도 검증하지 않았다 — IN-list를 좁히는 방향의 회귀(`superseded`
오타로 누락 등)는 이 PR의 테스트를 그대로 통과했을 것이다. test-rigor 리뷰어: (a)
`COALESCE(sr.activated_at, sr.created_at)`의 fallback 분기(`activated_at IS NULL`일
때)가 어느 테스트에서도 관측된 적이 없었다 — 반환/단언되는 모든 행이 `activated_at
NOT NULL`이었다. (b) `dataset_version_history`의 `before`/`since` keyset 커서 경계
비교(실 Postgres가 반환한 timestamp 튜플 비교)가 이 저장소 어디에도 실 DB로 검증된 적이
없었다 — fake repo는 커서를 무시하고 고정 페이지만 반환하고, T-291b+c의 순수 함수
테스트는 커서 인코딩/디코딩만 검증했다.

세 발견을 모두 반영했다: test 2의 parent release(`superseded`)에 `find_dataset_
version` 조회를 추가해 포함을 직접 증명하고, 동시에 그 release의 `activated_at`을
`NULL`로 바꿔 COALESCE fallback도 함께 검증했다(하나의 fixture 변경으로 두 공백을
닫음). 신규 `test_dataset_version_history_keyset_pagination_bounds`를 추가해 3개
release(active 1 + superseded 2, 1시간 간격)로 `before`/`since` 양쪽 경계를 정확히
검증한다. 세 테스트가 반복하던 engine 생성+guard 보일러플레이트는
`test_full_load_batch_dagster_roundtrip.py`의 기존 `_fresh_engine()` 선례를 따라
공유 헬퍼로 추출했다. 두 신규 안전 속성 모두 mutation으로 재현·수정 확인했다 — IN-list에서
`superseded` 제거 시 실패, `before` 경계를 배타(`<`)에서 포함(`<=`)으로 바꾸면 실패.

프로덕션 코드 변경이 전혀 없어(신규 테스트 파일 1개뿐) n150 배포·live e2e는 생략했다 —
test-rigor 리뷰어가 diff 확인 후 명시적으로 "안전하게 생략 가능"하다고 판단.

## 2026-08-26 (T-291e — 기록 경로 위생, PR #532, by claude — T-291 epic 완료)

T-291d 직후 독립 후속으로 진행했다(design doc §5, T-291a~d와 달리 서로 무관한 5개 hygiene
항목을 하나로 묶었다).

**(1) 백업 artifact FK**: `run_backup_job`(`infra/backup.py`)의 finalize `update_artifact`
호출이 `manifest["active_serving"]`(이미 `build_backup_manifest`에서 계산돼 있었다)을 안
넘기고 있어서, 모든 백업의 `ops.artifacts.dataset_snapshot_id`/`serving_release_id`가
계속 NULL이었다. `active_serving.get(...)`으로 채우도록 한 줄 고쳤다 — restore 쪽은 이미
이 FK를 채우고 있었으니 대칭을 맞춘 셈이다.

**(2) `BackupArtifact.version_token`**: `serving_release_id`에서
`core.dataset_version.derive_version_token`으로 파생(T-291d와 동일 함수, 순수 계산이라
추가 DB 조회 없음). `_backup_artifact_response`에서 계산해 BackupsPanel "백업 시점 토큰"
컬럼 + ManifestViewer 1줄로 노출.

**(3) hot-swap/rollback 자기완결화**: `_insert_dataset_snapshot_and_release`가 지금까지는
hot-swap/rollback 기록(source_set이 `{"hot_swap": {...}}` 같은 메타 전용 payload — 형태
C)마다 읽을 때마다 `_resolve_reference_months`의 5-hop 계보 폴백을 새로 타야 했다. 이제
기록 시점에 그 폴백을 한 번 풀어 `"yyyymm_by_kind"` 키로 자기 `source_set`에 병합한다 —
이후 모든 읽기는 이 행 자체에서 바로 정규화된다. `source_set_hash`는 원본 `source_set`
기준이라 이 병합의 영향을 받지 않는다(`rebuild_metadata` 병합과 동일한 패턴).
`_resolve_reference_months`를 module-level `_resolve_reference_months_for_conn`으로
추출해 인스턴스 메서드(T-291d의 기존 호출자들)와 이 신규 호출자가 같은 구현을 공유한다.

**(4) `batch_dag._source_set` repr 열화 수정**: 값 타입을 안 가리고 `str()`로 평탄화하던
코드가 `None`/nested dict를 `"None"`/repr 문자열로 만들어, `core.dataset_version`의
정규화기가 매번 이를 `^\d{6}$` 불일치로 조용히 걸러내고 있었다. 이제 소스에서부터
`str`/`int` + YYYYMM 정규식 통과 값만 남긴다.

**(5) restore drill 원장 정리**: 일일 restore drill(`ktgctl backup restore-drill`,
04:00, 항상 `mode=new_database`)이 `run_restore_job` → `record_restore_candidate
(activate=False)` 경로를 그대로 타면서 매번 `pending` release+snapshot 행을 메인 서빙
DB의 `ops.*` 원장에 남겼다(drill의 throwaway target DB는 drop되지만 이 메타데이터는 안
지워짐 — 연 ~365행 누적). drill 종료 시 `notes`의 `"restore target_database={db};"`
접두어(끝의 `;`가 실제 충돌 방지 장치 — `"foo"`가 `"foobar"`에 오탐하지 않게 한다)로 자기
행만 찾아 정리하는 `AdminRepository.delete_pending_restore_candidate_by_target_database`를
추가했다. `ops.serving_releases.dataset_snapshot_id`가 `ops.dataset_snapshots`에 대해
`ON DELETE RESTRICT`라 release를 먼저 지우고 snapshot을 지운다. best-effort — 정리
실패가 drill의 PASS/FAIL 결과를 절대 가리지 않는다.

**적대적 리뷰 2명**: correctness 리뷰어는 5개 항목 전부에서 버그를 찾지 못했다 — 특히
hot-swap 자기완결화의 읽기 경로(`yyyymm_by_kind` 병합이 형제 키와 충돌하지 않음)·해시
격리·다른 3개 호출자(`record_mv_refresh_release`/`record_restore_candidate`)에 대한
영향 없음을 실제 데이터 형태까지 추적해 확인했다. test-rigor 리뷰어가 2건을 반영시켰다 —
`delete_pending_restore_candidate_by_target_database`의 매칭 로직을 순수 함수
`_match_pending_restore_rows`로 분리해 "foo"/"foobar" 접두어 충돌 방지 속성을 DB 없이
직접 검증(mutation으로 ";" 제거 시 실패 재현·수정 확인), BackupsPanel 신규 컬럼은 그
파일의 `VirtualTable` 행이 jsdom height mock 부재로 렌더되지 않는 기존(무관) 한계를
`getByRole("columnheader", ...)`로 우회해 저비용 검증(헤더는 행 가상화와 무관하게 항상
렌더된다는 점을 리뷰어가 직접 실증).

**n150 배포**는 T-291d와 달리 `loaders/batch_dag.py`가 바뀌어 Dagster도 재빌드가
필요했다 — `kor-travel-geo-api`/`-ui`/`-dagster`/`-dagster-daemon` 4개 컨테이너 전부
재생성했다(daemon은 별도 서비스로, 최초 `up` 명령의 `--no-deps` 대상에서 빠뜨렸다가
뒤늦게 추가로 재생성). daemon 재기동 직후 로그에서 `scheduled_backup_run_due` 센서가
정상 실행됨을 확인했다. 항목 1·3·5는 쓰기 경로라 read-only live e2e로 직접 트리거하지
않았다 — 다음 실제 백업·hot-swap·drill 실행(drill은 매일 04:00 자동)에서 자연 검증된다.

live e2e: Chromium 243 passed/7 skipped. 실패 2건은 사전 존재·무관 — 일시적 503 1건은
격리 재실행에서 통과(n150 부하), `/admin/dagster` iframe은 n150
`KOR_TRAVEL_GEO_DAGSTER_PUBLIC_URL` `.env` 공백 문제로 T-291d에서 이미 기록됨.

**T-291 epic(a/b+c/d/e) 전체 완료** — `docs/tasks-done.md`로 이동.

## 2026-08-26 (T-291d — admin 확장: dataset-version additive 필드, PR #531, by claude)

T-291b+c 직후 이어서 ADR-067의 admin 관측 표면을 구현했다. 새 admin 엔드포인트는 추가하지
않는다는 ADR-067 D6 원칙에 따라, 기존 `list_serving_releases`가 반환하는 `ServingRelease`에
외부 `/v2/dataset/version`이 계산하는 것과 동일한 5개 필드(`version_token`/`change_type`/
`reference_months`/`reference_months_mixed`/`source_set`)를 추가만 했다.

**backend**: `AdminRepository._with_dataset_version_fields`가 스냅샷당 1회 추가 조회(`ops.
dataset_snapshots`의 `source_set`+`parent_dataset_snapshot_id`) 후 기존 `_resolve_reference_
months`(T-291b+c의 계보 폴백)를 그대로 재사용한다. `list_serving_releases`는 admin 전용
저QPS(`limit` 상한 200)라 T-291b+c의 candidate/entry 2단계 분리 없이 직접 N+1 패턴으로
계산했다 — 공개 API의 최대 5000행 스캔과는 다른 트레이드오프.

**frontend**: OpsPanel 서빙 릴리스 표에 token/change_type/기준월 컬럼과 상세 다이얼로그
버튼을 추가했다. `DatasetVersionDetailDialog`는 `BackupsPanel`의 `ManifestViewer` 패턴을
그대로 따르되, "외부 응답 미리보기" 섹션이 실제 `POST /v2/dataset/version`을 trusted-proxy
경유로 호출한다 — `public_api_key.py`의 `require_public_api_key`가 admin 인증과 같은
`resolve_request_context` 신뢰-클라이언트 우회를 이미 갖고 있고, `lib/proxy.ts`의
`buildProxyTarget`도 이미 `/v1/*`·`/v2/*`를 모두 허용해서 신규 배선이 0건이었다.

**적대적 리뷰 2명**이 각 1건씩 blocking을 찾았다. (1) correctness: 미리보기 버튼이
`known_version` 없이 항상 호출해, superseded/rolled_back 등 비활성 릴리스를 보고 있어도
응답은 항상 "현재 활성 릴리스"였다 — 행과 무관한 데이터를 그 행의 상태처럼 오인시키는
UX 버그. `release.version_token`을 `known_version`으로 보내고 응답의 `changed`/
`known_version_found`로 "이 release가 지금도 현재 활성인지"를 명시적으로 안내하도록
고쳤다. (2) test-rigor: 신규 unit test(`test_list_serving_releases_attaches_dataset_
version_additive_fields`, source-inspection 방식)가 `"reference_months": reference_months`
값 자체는 고정하지 않아 `own_source_set`으로 바뀌어도 통과했다 — assert 1줄 추가 후
mutation으로 재현·수정 확인. `DatasetVersionDetailDialog.tsx`는 `ManifestViewer.tsx` 선례와
달리 vitest 커버리지가 전혀 없어 CI에서 한 번도 실행되지 않았다(live e2e만 있고 CI는
`LIVE_E2E` 미실행) — `manifest-viewer.test.tsx`/`backups-panel.test.tsx` 패턴을 그대로 따라
5개 테스트를 신규 추가했다.

**n150 배포**에서 두 가지 무관한 발견이 있었다. (a) docker-manager의 단일
`docker-compose.yml`이 kor-travel-map/pinvi 등 무관 프로젝트의 `${VAR:?...}` 필수
변수 ~40개를 전부 interpolation하므로 `up -d --no-deps kor-travel-geo-api kor-travel-geo-ui`
조차 이들이 없으면 실패했다 — 순수 config 파싱 단계 실패(실제 docker 작업 없음)임을 확인한
뒤, `KOR_TRAVEL_GEO_*` 계열(내 프로젝트의 실제 DSN)은 제외하고 나머지에만 무해한 placeholder
값 + 임시 catch-all named volume을 얹어 우회했다(`.env` 자체는 건드리지 않음, 다른
서비스는 전혀 recreate되지 않음 확인). (b) live e2e에서 신뢰 admin 프록시
(`app/api/proxy/[...path]/route.ts`)가 `content-type` 하나만 forwarding하고 나머지 응답
헤더(`Cache-Control` 포함)를 전부 버리는 기존 동작을 발견 — `POST /v2/dataset/version`의
`Cache-Control: no-store`가 프록시 경유로는 검증 불가능해, 실 공개 API 직접 호출(mutate
opt-in 테스트)로 검증을 옮기고 일반화된 gap은 T-294로 분리했다(모든 admin 엔드포인트
공통, POST라 실사용 영향은 낮음). `/admin/dagster` iframe도 n150
`KOR_TRAVEL_GEO_DAGSTER_PUBLIC_URL` 공백으로 렌더되지 않았으나 T-291d와 무관한(코드 변경
없음) n150 `.env` 설정 문제라 task를 만들지 않고 기록만 남긴다.

n150 live e2e: Chromium 전체 244 passed/7 skipped(1 pre-existing·무관 Dagster 실패
제외), Firefox T-291d 관련 스펙 114 passed/4 skipped(스킵은 데이터 가용성·mutate opt-in).

## 2026-08-26 (T-291b+c — 외부 데이터셋 버전 API, PR #530, by claude)

T-291a 직후 이어서 ADR-067의 외부 표면을 구현했다. T-291b(backend 정규화기/사영/커서)와
T-291c(외부 v2 엔드포인트)를 하나의 PR로 묶었다 — 전자는 이를 소비하는 endpoint 없이는
외부 가치가 없어서다.

**`core/dataset_version.py`**(신규, 순수 함수 전용 — infra 의존 없음): 토큰 파생은
`"dv1-" + sha256("ktg.dataset.version:" + serving_release_id)[:32]`. 기준월 정규화기
`normalize_reference_months_from_source_set`은 실전 `source_set` 4형태를 흡수한다 —
(A) rebuild 경로 category 코드(`_CATEGORY_TO_LOAD_KINDS`와 대조해 매핑표 확정,
`roadname_hangul_full`은 juso+parcel_link 두 키), (B) `admin_repo._infer_current_source_set`
(7종+source)/`backup.infer_source_set`(6종, source 없음, sppn_makarea 없음) 두 writer의
서로 다른 shape, (C) hot-swap 기록의 메타 전용 payload(항상 None → 계보 폴백 트리거),
(D) `batch_dag._source_set`의 flat map(`str()` 평탄화로 열화된 repr 문자열은
`^\d{6}$` 불일치로 자동 거부). opaque keyset 커서는 `{before_at, before_token}`만 담고
내부 UUID를 절대 포함하지 않는다.

**`admin_repo.py`**에 `current_dataset_version`/`find_dataset_version`/
`dataset_version_history` 3개 공용 사영 메서드를 추가했다. `parent_dataset_snapshot_id`
최대 5 hop 계보 폴백(hot-swap/rollback release의 자기 `source_set`이 정규화 안 될 때)은
처음엔 스캔한 최대 5000행 전부에 대해 미리 계산했는데, 적대적 리뷰에서 "find_dataset_version
의 전체 스캔·since_version 이력 조회가 불필요하게 무거워진다"는 지적을 받아 2단계로
리팩터했다 — 값싼 1차 패스(토큰·정렬 키만, DB 왕복 0회)로 정렬·필터·매칭을 끝낸 뒤, 실제
반환되는 항목(매칭 1건 또는 페이지당 최대 `limit`건)에 대해서만 `reference_months`를
해석한다.

**`api/routers/dataset.py`**(신규): `POST /v2/dataset/version`은 `known_version`이 현재
토큰과 같으면 전체 스캔 없이 바로 `changed:false`를 반환하고(빠른 경로), 다르면
`find_dataset_version`으로 이력 전체를 뒤져 `known_version_found`를 판정한다.
`POST /v2/dataset/history`는 `since_version`(하한, 배타)과 `cursor`(상한, 배타)를 각각
독립적으로 매 요청마다 재계산한다 — 클라이언트가 매 페이지마다 같은 `since_version`을
재전송해도(설계 문서가 유도하는 패턴) 올바르게 범위가 유지된다.

**`admission.py`**: 전역 `address` 예산과 별개인 전용 `dataset` scope를 추가했다(ADR-067
D3). `scopes_for_path`가 `_is_public_address_path` 하나로 "scope 대상"과 "전역 예산
대상"을 함께 판정하던 걸 `_endpoint_scope_for_path`/`_is_global_budget_path` 두 판정으로
분리했다 — 그냥 dataset 경로를 전역 판정에서 빼기만 하면 조기 반환 때문에 전용 scope까지
같이 사라진다.

**적대적 리뷰 2명(전문 서브에이전트, 다각도)**이 각 2건씩 실제 결함을 잡았다: (1)
correctness 리뷰어 — `reference_months_mixed: bool = False`가 `reference_months=None`일
때도 `exclude_none`을 통과해 `false`로 새던 문제(DTO 자체 docstring·ADR-067 예시 응답과
모순 — `bool | None`로 고쳐 명시적으로 `None`을 넘기게 함), `_dataset_version_candidates`가
필터링 전에 스캔한 모든 행의 `reference_months`를 미리 계산하던 낭비(위 리팩터로 해결).
(2) test-rigor 리뷰어 — `next_cursor` 테스트가 항목 1개짜리 페이지만 써서 `page[0]`과
`page[-1]`을 구분 못 하는 무판별 테스트였음(뮤테이션으로 확인 — `page[0]`으로 바꿔도
전부 그린이었다. 2개 항목 페이지 + 커서가 정확히 마지막 항목으로 디코딩되는지 단언하도록
수정), hot-swap 정규화기 테스트 fixture가 실제 저장 형상을 과소 근사했음(`record_hot_swap_
release`가 `source_set`과 `snapshot_metadata` 양쪽에 `hot_swap` 키를 넣고 `_snapshot_
source_set`이 후자를 `rebuild_metadata` 키로 병합해 실제로는 2개 키가 동시에 존재 — fixture를
그에 맞게 보강). 남은 지적(라이브 DB 통합 테스트 완전 부재 — 특히 `pending`/`failed` 제외
필터가 실행된 적이 없음)은 T-291f로 분리했다(blocking 아님, T-291b/c 자체 테스트 계획이
unit+contract만 약속했었고 이건 별도 검증 공백).

**검증**: WSL ext4 미러 `ruff check .`·`mypy src/kortravelgeo scripts/export_openapi.py`·
`lint-imports`·`python scripts/export_openapi.py --check`(DTO 타입 변경으로 openapi.json
재생성) 전부 clean, `pytest -q` 1379 passed / 79 skipped / 0 failed. 프론트엔드
`npm run type-check`·`npm run lint`·`npm run gen:types` clean. n150에 `kor-travel-geo-api`만
재빌드 배포(이 PR은 Dagster가 실행하는 코드 경로를 건드리지 않아 `kor-travel-geo-dagster`
재빌드는 생략).

## 2026-08-26 (T-291a — 서빙 전환 기록 완결, PR #529, by claude)

ADR-067 D0가 지적한 5류 위반(CLI `all-sidos --refresh` swap·postload `execute_safe`·restore
`replace_current`·직접 서빙 base table 단독 적재 pobox/sppn/polygon/bulk·benchmark 스크립트
shadow-swap)을 모두 고쳐 `ops.serving_releases`에 release가 기록되게 했다. 스키마 변경은
0건 — `record_mv_refresh_release`에 `release_kind: str | None` override, `record_restore_
candidate`에 `activate: bool` 파라미터만 추가했다. `replace_current`는 대상이 이미 서빙 중인
DB라(호스트 명, hot-swap 없음) `activate=True`로 곧장 active release를 기록한다. 직접 서빙
kind(`pobox_load`/`sppn_makarea_load`/`shp_polygons_load`/`bulk_load`)는 `run_source_loader`에
`_DIRECT_SERVING_KINDS` 게이트를 추가했는데, `load_batch_id`가 있는 batch child일 때는 기록을
건너뛴다 — 그 시점엔 batch의 consistency gate가 아직 안 돌았으므로 여기서 기록하면 gate가
나중에 막을 상태를 미리 active로 승격시키는 위험이 있다(batch 자신의 최종 `run_mv_refresh`가
게이트 통과 후 통합 기록한다). CLI 5개 커맨드(shp/shp-all/sppn-makarea/pobox/bulk)는
`load_jobs` 행 없이 로더를 직접 부르므로 각자 끝에서 기록한다 — ADR 원 목록엔 없던
`load_epost_command`도 같은 pobox/bulk 헬퍼를 쓰길래 같이 고쳤다(같은 위반류의 완결이지
새 범위 아님).

`release_kind='daily_delta'`는 CHECK 제약·DTO enum엔 있었지만 쓰는 코드가 없었다. 처음엔
`daily-juso`/`daily-parcel-links --refresh`·`shp --mode delta`에만 붙였는데, 2번째 적대적
리뷰어가 실제 문서화된 운영 절차(`docs/t028-daily-juso-delta.md`: daily delta 묶음 적용 후
별도로 `ktgctl refresh mv`/REST `mv_refresh` job 실행)는 안 건드렸다고 지적했다 — 그래서
CLI `refresh mv --daily-delta`와 REST `POST /maintenance/refresh-mv?daily_delta=true`에도
스레딩했다(`run_mv_refresh`에서 `load_batch_id`가 있으면 무조건 무시 — batch는 항상
full_load). 신규 `_DIRECT_SERVING_KINDS`의 daily_delta 자동 라벨도 애초엔 mode=="delta"인
4종 전부에 적용했었는데, ADR의 delta 계열 열거(`daily_juso_delta`·`juso_parcel_link_delta`·
`shp_polygons_delta`)엔 sppn_makarea/pobox/bulk가 없어서 shp만 남기고 좁혔다.

**적대적 리뷰 2명(전문 서브에이전트, 다각도)**이 각 1건씩 blocking을 잡았다: (1) correctness
리뷰어 — `all-sidos --no-refresh`(shp/pobox/bulk 경로 없이)가 아무것도 안 바뀌었는데도
`record_mv_refresh_release`를 무조건 호출해 active release를 기록하던 거짓 양성(juso/locsum/
navi는 MV refresh로만 서빙에 반영되는데 refresh 자체가 없었음) — `refresh or
direct_serving_loaded` 게이트로 고쳤다. (2) test-rigor 리뷰어 — `release_kind` override
테스트가 파생 로직 줄만 확인하고 실제 SQL insert에 스레딩되는지는 안 봐서, override를
call site에서 몰래 버리는 뮤테이션에도 그린이었다(call-site 인자 자체를 확인하도록 보강).
daily-delta CLI 게이팅 테스트도 같은 문제 — 첫 수정은 `source.split("if refresh:", 1)[1]
.split("return result", 1)[0]`로 텍스트를 자르는 방식이었는데, record 호출을 `if refresh:`
블록 밖으로 옮겨도(즉 `--no-refresh`에서도 항상 daily_delta release를 기록) "return result"
앞에만 있으면 여전히 통과했다 — Python 스코프는 텍스트 위치가 아니라 들여쓰기로 정해지는데
텍스트 슬라이싱은 그걸 무시하므로 원천적으로 무력한 검증이었다. 들여쓰기 기준으로 블록을
잘라내는 헬퍼(`_indentation_scoped_if_body`)로 다시 짜고, 두 번 다 뮤테이션(고의로 프로덕션
코드를 되돌려 실제로 레드가 뜨는지)으로 재검증했다.

**n150 live e2e**: 브랜치를 n150 소스에 체크아웃하고 `kor-travel-geo-api`/`kor-travel-geo-
dagster`/`kor-travel-geo-dagster-daemon` 세 이미지를 순차로 rebuild+recreate(마이그레이션
없음, healthy 확인). REST `POST /maintenance/refresh-mv?strategy=concurrent&daily_delta=true`를
실제로 실행해 `ops.serving_releases`에 `release_kind=daily_delta` active row(`2c4272d6-6acf-
44ce-89e7-99a011d7a862`, `activated_by_job_id=job_76ef225d8cfc4641bf2558949df5adff`)가
기록됨을 확인했다 — T-291a 이전엔 이 DB에 active release가 단 하나도 없었다(전부 옛
`pending`/`restore` 2건뿐)는 것도 이번에 드러나, 5류 위반이 실제로 아무것도 기록 안 하고
있었음을 재확인했다. 이 refresh 자체는 n150이 다른 프로젝트(kor-travel-map/pinvi/concierge
등)와 공유하는 호스트라 load average ~14~18까지 올라가며 벤치마크(`docs/t035-mv-refresh-
benchmark.md` 기준 CONCURRENTLY ~2분) 대비 약 10배 느린 약 96분이 걸렸다 — `pg_stat_activity`
로 매 단계(REFRESH mv_geocode_target → REFRESH mv_geocode_text_search → 10개 테이블
row_count 수집)가 실제로 진행 중임을 여러 차례 확인했고, lock 대기·에러는 없었다.

**후속으로 분리한 것(T-291a 범위 밖, 새 task)**: T-292(restore `replace_current`가 실제
비어있지 않은 서빙 DB에 대해 종단간 검증된 적 없음 + `record_restore_candidate`의
`row_counts`가 실측 reconcile 대신 백업 시점 manifest 값을 씀), T-293(`_insert_dataset_
snapshot_and_release` 동시 호출 시 `previous_serving_release_id` 계보가 끊길 수 있는
사전 존재 race — T-291a로 신규 호출 지점이 늘어 노출도가 커짐).

**검증**: WSL ext4 미러 `ruff check .`·`mypy src/kortravelgeo scripts/export_openapi.py`·
`lint-imports`·`python scripts/export_openapi.py --check`(daily_delta 쿼리 파라미터로
`openapi.json` 재생성) 전부 clean, `pytest -q` 1333 passed / 79 skipped / 0 failed.

## 2026-08-26 (T-291/ADR-067 — 데이터셋 버전 외부 공개 API 설계, by claude)

외부 소비자가 "주소 DB가 바뀌었는가"를 감지하고 이력을 확인해 자기 파생 데이터를 갱신할 수
있게 하는 외부 API + admin 관측의 **설계 문서만** 작성했다(구현은 T-291a~e 후속).

핵심 판정 — **단조 seq 원장 기각**: hot-swap restore(ADR-036)가 원장 테이블 자체를 백업
시점으로 되돌리므로 같은 epoch 안에서 seq가 재사용된다. 채택은 active serving release에서
파생한 opaque 토큰(`"dv1-" + sha256("ktg.dataset.version:" + serving_release_id)[:32]`) —
uuid4 파생이라 이력 리셋·복원 후에도 재사용이 없고 신규 저장이 0건이다.

적대적 리뷰 2명(문서 일관성 / 설계 실질)이 설계의 실질 결함을 잡았다.

- **기반 불변식이 거짓이었다** — "모든 서빙 전환은 release 행을 만든다"고 썼지만, 실제
  위반이 **다섯 부류**다: refresh 3경로(`ktgctl load all-sidos --refresh`·postload
  `execute_safe`·restore `replace_current`)에 더해, 2차 재리뷰가 **MV를 거치지 않고 base
  table을 직접 서빙하는 표면**(pobox·sppn_makarea·건물 polygon)의 단독 적재와 benchmark
  스크립트의 라이브 shadow-swap을 추가로 찾았다. pobox 파일 하나 교체해도 토큰이 안 바뀌는
  **거짓 음성**(회복 불가 실패 모드)이다. ADR을 "불변식은 이 설계의 요구사항이며 현재
  미성립, T-291a(기록 완결 — 5류 전부)가 외부 공개의 선행 조건"으로 재서술했다.
- `release_kind='daily_delta'`는 enum에만 있고 쓰는 코드가 없다 — `change_type: "delta"`가
  도달 불가였다. T-291a의 라벨링에 포함.
- `rollback → "revert"` 매핑은 hot-swap rollback 사건을 1:1로 노출해 "은닉 위해 coarse"라는
  자기 논리와 모순 — `full`로 흡수하고 change_type을 2종으로 축소.
- admission 서술 오류 — "/v2 전역 semaphore"는 없고 단일 `address` scope 공유 + 기본
  비활성이 사실. 전용 scope를 T-291c에 추가.
- `source_set` 실전 형태는 3이 아니라 4(+비카테고리 키 오염, `effective_yyyymm` nullable) —
  정규화기 사양을 writer별 픽스처 고정으로 재작성. restore 1-hop 근거도 정정(부모는 manifest
  복사본이 아니라 교체된 DB의 백업 시점 active 스냅샷). `reference_months`의 **키 어휘**도
  writer 계열마다 달랐다(kind명 vs source category 코드) — 외부 고정 enum + 매핑표로 계약.
- 엣지 표 정정: `rolled_back` 상태는 어떤 코드도 쓰지 않음(전이는 active→superseded뿐),
  restore 3모드 분리, hot-swap smoke 실패 자동 원복(토큰 일시 요동) 행 추가.
- admin은 신규 패널이 아니라 **기존 `/ops/releases`+OpsPanel releases 표 확장**으로 rescope —
  "중복 UI 없음" 원칙의 자기 적용.

워크플로 스펙의 오류도 문서화 전에 잡았다 — "active 다중은 이론상 가능, partial unique
index는 후속 검토"라 했으나 `idx_ops_serving_releases_one_active`(T-049)가 이미 DB에서
active ≤ 1을 강제한다.

함께 정리한 문서 불일치: `docs/adr/README.md` 헤더 "다음 후보 = ADR-066"(066은 이미 존재)
→ 068, `CLAUDE.md` "현재 ADR-001~063" → ~067, 그리고 stub인 옛 `docs/decisions.md`를
가리키던 **살아있는 지침·색인 19곳**(SKILL.md 1·AGENTS.md 2·README 1·resume 2·agent-guide
7·architecture 2·frontend-package 1·dev-environment 1·windows-reinstall-recovery 2)을
`docs/adr/`로 일괄 수정. 이력·설계 기록물(doc-consistency-audit, reflection-summary, 과거
tNNN 설계 문서의 당시 인용 등)은 과거 서술이라 의도적으로 유지.

## 2026-08-25 (이슈 #525 — C11~C17 가드 + src/ 헬퍼 blind spot, by claude)

#523에서 분리한 항목. 가드를 붙이기 전에 **각 suite가 실제로 어떤 DB를 가리키는지 먼저 감사**했다 —
#523 P1이 정확히 그 감사를 건너뛰어 T-246 e2e를 죽인 사고였기 때문이다.

감사에서 나온 것
- **C14는 DB 테스트가 아니다.** engine도 DSN도 없고 순수 ZIP/DBF 파싱이다. 범위에서 뺐다.
- staging 테이블은 전부 **permanent**다(`ShapeStagingSpec.temporary`가 False 기본이고 아무도
  True를 넘기지 않는다). 두 번째 세션에서 읽히는 것으로 확인했다.
- **C15/C16/C17은 안전성이 거꾸로 걸려 있다** — 깨끗한 scratch DB에서는 serving 관계가 없어 skip하고,
  적재된 운영 DB에서만 돈다. 즉 "안전한 곳에서는 안 돌고 위험한 곳에서만 도는" 구조다.
- 실제로 `kor_travel_geo` 이름의 DB에 대고 C17을 돌리면 가드 없이 접속해 staging DDL을 실행한다.
- 반면 **pytest로 이 suite들을 돌린 기록이 문서에 하나도 없다.** T-121/T-122/T-215의 live 검증은
  `scripts/run_phase1_augment_reports.py`가 `KTG_PG_DSN`으로 돌린 것이라 테스트 경계 가드와 무관하다.
  그래서 가드를 붙여도 실제로 잃는 커버리지는 없다 — 다만 C15~C17은 대상 DB를 문서에 남겨야 한다
  (일반 안내인 "예: `kor_travel_geo_test`"는 이들에겐 **틀린 조언**이다. 빈 test DB엔 serving
  테이블이 없어서 또 skip된다). `hint` 인자를 추가하고 t115~t117 문서에 대상 DB를 적었다.

구조적 빈틈 — 마커 정규식이 `src/` 헬퍼의 쓰기를 못 본다
C1x는 DDL을 전부 `src/kortravelgeo/loaders/augment_harness.py` 등을 통해 낸다. 테스트 파일만
훑는 정규식으로는 안 보이고, 그래서 6개가 무방비로 남아 있었다. **import 기반 도출**로 바꿨다:
`src/` 모듈 중 쓰기 SQL을 가진 것을 추려두고, 그 모듈을 import하는 테스트를 writer로 본다.
과대 근사이므로 진짜 read-only면 `_READ_ONLY_ON_CURRENT_PATH`에 **근거 토큰과 함께** 등재하고,
그 토큰이 소스에 남아 있는지 테스트가 검사한다(근거 없는 면제는 구멍으로 썩는다).
이제 새 `c18_*.py`에 DROP TABLE이 생기면 그걸 import하는 테스트가 같은 커밋에서 자동으로
가드 필수가 된다 — 누가 기억해야 하는 구조가 아니다.

skip budget — 이번 작업의 핵심
가드가 정당한 이름을 거부해서 커버리지가 사라지는 걸 잡는 장치가 없었다. `pytest -q`에서 skip은
"DSN 미설정"과 구분되지 않고, RuntimeWarning도 마찬가지로 안 보인다. DSN을 **설정했는데도** 가드가
거부하면 세션을 실패시킨다(`KTG_TEST_ALLOW_GUARD_SKIPS=1`로 명시 수용 가능). #523에서 T-246이
`3 passed`→`3 skipped`로 조용히 사라진 걸 잡았을 유일한 장치다.

try/finally 분리 (감사도 종합도 놓쳤다가 구현 중 확인)
`pytest.skip`은 `Skipped(BaseException)`을 던지므로, 기존의 단일 `try/finally`면 가드가 거부한
바로 그 DB에 `DROP TABLE IF EXISTS`가 나간다. 안쪽 try가 staging drop을, 바깥 try가 dispose를
맡도록 쪼갰다.

`test_backup_restore_hot_swap_roundtrip.py`는 **가드하지 않는다** — 문서화된 DSN이 `.../postgres`
(보호 대상)이고 모든 쓰기는 하네스가 만든 `ktg_t246_*_e2e_*`로 간다. 여기에 가드를 걸면 #523이
한 번 낸 사고를 그대로 재현한다. `_MANAGES_OWN_DATABASES`에 이유와 함께 등재했다.

부수: 인덱스 행의 `dead_tuples`도 `estimated_rows`와 같은 결함이었다(인덱스에는
`pg_stat_user_tables` 행이 아예 없는데 `COALESCE(..., 0)`이 0을 지어냈다). relkind로 막아 NULL을
남긴다. 계약 변경 없음. `/admin/tables` 절단과 죽은 `toast` 분기는 하지 않기로 했다 —
실측 27/200이고, toast는 #524가 이미 주석과 테스트로 문서화했다.

## 2026-08-25 (이슈 #523 — 운영 DB를 통과시키던 테스트 가드 + 미분석 관계 0행 기록, by claude)

#515 리뷰에서 범위 밖으로 밀어둔 세 건. 실제 위험도로 다시 매기니 이슈에 적힌 순서가 뒤집혔다.

**P1 — 테스트 DB 가드가 운영 DB를 통과시켰다.** `test_t210_source_integration.py`의 판정식이
`startswith("kor_travel_geo")`였고, 운영 DB 이름이 정확히 `kor_travel_geo`라 그대로 통과했다.
통과 뒤에는 스키마를 적용하고 ops 테이블 13개를 `TRUNCATE ... CASCADE` 한다. 조사하다 이슈에
없던 것을 더 찾았다 — 가드가 **아예 없는** 모듈이 둘 있었고(`test_full_load_batch_dagster_roundtrip.py`
의 `TRUNCATE load_jobs CASCADE`는 FK로 ops 제어 평면 전체를 비운다), 리뷰 중 셋째(`_backup_roundtrip.py`
의 `build_minimal_serving_schema` — `INDEX_SQL`의 `TRUNCATE region_radius_parts`와 `MV_SQL`의
`DROP MATERIALIZED VIEW`)와 넷째 판정식 사본(`_t177_full_load_harness.py`)이 나왔다.

판정식을 `tests/integration/_pg_guard.py` 하나로 모았다. **첫 시도는 이 버그를 방향만 바꿔
재현했다** — `t\d{2,4}` 세그먼트를 "일회용"으로 허용했는데, `docs/t213-data-preservation.md`가
`kor_travel_geo_t213_<YYYYMMDD>`를 **보존** 기준 DB 이름으로 규정하고 그 DB는 active serving
release와 6.4M행 MV를 들고 있다. 태스크 태그는 "누구 소유인가"지 "버려도 된다"가 아니다.
최종 형태는 (1) 절대 denylist(운영·Dagster·t213 보존본·ADR-036 restore 타깃), (2) 명확한
throwaway 세그먼트만 허용, (3) 그 밖의 이름은 `KTG_TEST_PG_ALLOW_WRITES`에 DB 이름을 명시.
denylist는 opt-in으로도 뚫리지 않는다.

**P2 — `reltuples = -1`(미분석)이 `0행`으로 이력에 기록됐다.** 라이브 조회라면 0이 방어적
기본값이지만 `ops.table_stats_snapshots`는 이력이라 나중에 구분할 수 없다. 운영 실측으로 지금
public+ops 관계 20개가 이 상태다. relkind마다 쓸 수 있는 신호가 다르다 — `r`/`m`은 #515의
anchored 규칙, `p`(파티션 부모)는 자기 튜플이 없어 `n_live_tup`이 구조적으로 0인데 ANALYZE는
`last_analyze`를 세우므로 `reltuples`만, 인덱스는 `reltuples`가 행이 아니라 엔트리 수라 NULL,
신호가 없으면 NULL. 출처는 기존 `stats` JSONB에 `estimated_rows_source`로 남겨 마이그레이션을
피했다. MV swap 직후 리포트(`postload_maintenance.py`)도 같은 결함이라 함께 고쳤다.

**P3 — 조용한 절단은 탐지만.** 운영 실측 201/500, 27/200이라 한 번도 걸린 적이 없다. 상한이나
응답 형태를 바꾸면 openapi·TS 재생성을 부르므로 `LIMIT :limit + 1`로 포화를 탐지해 로그 경고와
`stats.truncated`만 남긴다.

**prod live 검증(2026-08-25).** capture를 한 번 돌려 실제 기록을 확인했다 — 201개 객체,
`not_applicable` 302행(인덱스, 전부 NULL) / `unanchored_estimate` 61행 / `unknown` 35행(전부 NULL) /
`live_tuples_anchored` 4행. 핵심 검사인 "unanchored인데 0으로 기록된 행"은 **0건**이다. 수정 전이면
`unknown` 35건이 전부 `0`이 되고 인덱스 302건에는 행 수가 아닌 엔트리 수가 들어갔을 자리다.
`mv_geocode_target`은 `unanchored_estimate`로 6,416,323을 기록했다 — hot-swap 이후 통계가 리셋된
상태라 `reltuples` 폴백이 도는 것이고, 이게 #515/#523이 만든 동작이다.

**검증에서 배운 것.** 오구현을 하나씩 넣어 각각 다른 단언에서 실패하는지 확인하는 방식을 계속
썼는데, 이번에는 **테스트 쪽 결함이 네 번 나왔다**: (1) 가드 호출을 지워도 `import` 줄이 남아
이름 매칭이 통과, (2) 가드를 첫 쓰기 뒤로 옮겨도 통과(호출 시점을 안 봤다), (3) 헬퍼 이름
부분 문자열이 `make_async_engine(`에 걸림, (4) heredoc이 ``를 실제 backspace 바이트(0x08)로
써 넣어 정규식이 조용히 무력화. 마지막 건은 파일에 제어문자가 들어간 것이라 grep으로도 안
보였다 — 이후 저장소 전체를 스캔해 다른 사례가 없는 것을 확인했다.

## 2026-08-24 (이슈 #515 — 라이브 e2e 경미 결함 6건 정리, by claude)

라이브 UI e2e에서 나온 P3 묶음. 6건 모두 개별 원인이 달라 하나씩 짚었다.

1. **로그인 페이지 401 콘솔 노이즈** — `VWorldKeyProvider`와 web-vitals 리포터가 루트 레이아웃에
   있어 인증 전 `/login`에서도 발사되고 미들웨어가 401로 막았다. 둘 다 `usePathname()`으로 `/login`
   에서는 호출하지 않는다(로그인 화면에는 지도가 없다). 비활성 쿼리는 `isLoading`이 영원히 true라
   `loading` 계산도 함께 손봤다.
2. **모바일 드로어 tab order** — 닫힌 드로어를 CSS `transform`으로만 밀어내 링크가 화면 밖에서
   포커스를 받았다. 모바일 미디어 쿼리 안에서만 `visibility: hidden`(전환 지연으로 슬라이드
   애니메이션 유지) → 데스크톱 사이드바는 그대로 포커스 가능.
3. **`/admin/tables` 행 수 0** — `n_live_tup`은 restore/hot-swap이 0으로 리셋하는 러닝 델타라 복원
   직후 전 테이블이 0행으로 보였다(프로드 실측: 51개 중 **23개가 n_live_tup=0인데 reltuples는 실값**,
   `mv_geocode_target` 6,416,323). 플래너가 쓰는 `pg_class.reltuples`로 폴백한다(한 번도 ANALYZE 안 된
   관계는 -1이라 GREATEST로 가드). `최근 갱신`은 vacuum/analyze 타임스탬프라 복원 DB에서 비는 것이
   정상 — 별도 조치 없음.
4. **페이지 `<title>`** — `metadata` export가 없던 관리 페이지 8개에 `ADMIN_PAGES` 기반으로 추가.
5. **`/admin/ops` 가짜 결과** — 초기 state가 `{status:"READY"}`라 아무 작업 전에도 JSON이 보였다.
   `null`로 바꾸니 `ActionResultPanel`이 이미 갖고 있던 빈 상태 안내가 나온다.
6. **폐기한 공개 API 키 평문 잔존** — revoke가 목록만 갱신하고 "생성된 키" 박스를 비우지 않았다.
   hint로 대조해 방금 폐기한 키일 때만 지운다.

## 2026-08-24 (이슈 #514 — 320/375px 표·카드가 잘려 접근 불가, by claude)

**측정 방법부터 틀려 있었다**: `documentElement.scrollWidth`는 `html/body { overflow-x: clip }` 때문에
내용이 잘려도 뷰포트 폭을 보고한다. #510의 "320~1280 가로 오버플로 없음" 검증이 이 케이스를 놓친
이유다. `main.scrollWidth` + "요소 bounding box가 뷰포트를 넘는데 스크롤 가능한 조상이 없는가"로
재측정하니 프로드 320px `/admin/source-files`에서 `main.scrollWidth=395`, 잘린 요소 **74개**(375px 19개).

**원인**: grid/flex 자식의 기본 `min-width: auto`(내용보다 작아지길 거부) + `.source-card-grid`의
`minmax(260px, 1fr)` 하한. 전역 `overflow-x: clip`이 넘침을 스크롤 대신 숨겼다.

**1차 수정과 적대 리뷰**: `.vtable-static > table { display: block; overflow-x: auto }`로 처리했는데,
리뷰어가 실제 CSS를 로드해 측정해 **모든 뷰포트에서 표가 shrink-wrap**됨을 증명했다(1280px에서 행 폭
909 → **175px**). CSS 2.1 §17.2.1대로 `display: block`이 table 자식들을 익명 table box로 재포장해
`width: 100%`가 바깥 block에만 걸리고 안쪽 표는 max-content가 되기 때문. `/admin/consistency`는
`min-width: 980px` 스크롤 박스 안에 142px 표가 갇혀 **이전보다 나빠졌다**. 또 Chromium은 포커스 가능한
자식(정렬 헤더 버튼)이 있는 스크롤러에 자동 포커스를 주지 않아 **키보드로 스크롤 불가**(WCAG 2.1.1).

**최종 수정**: `display: block`을 버리고 VirtualTable이 **표만** `.vtable-scroll` div로 감싼다
(`role="region"`, `aria-label`, `tabIndex=0`, 포커스 링). 툴바는 밖에 둔다 — 안에 넣으면 검색창이 표
스크롤 폭까지 늘어난다(리뷰어 실측 1173px). 카드 쪽(`min-width: 0`, `minmax(min(260px,100%),1fr)`,
`flex-wrap`, `overflow-wrap`)은 회귀가 없어 유지.

**2차 적대 리뷰 — 같은 실패 모드가 다른 3곳에 살아 있었다**: (a) grid 모드(`.vtable-grid`,
`/admin/backups` 백업 탭)는 스크롤러가 없어 320px에서 `main.scrollWidth=494`, (b)
`/admin/consistency`의 패널 제목이 `consistency_77db…` 같은 끊을 곳 없는 식별자라 438px,
(c) `/admin/source-files` 정합성 탭의 `.toolbar-inline`이 `flex-wrap` 없이 416px. 또 내가 붙인
`role="region"`이 표마다 랜드마크를 만들어 caption 없는 10곳이 전부 "표"라는 같은 이름으로 잡혔다.
→ grid 모드에 자체 스크롤러(+`min-width: max-content`로 헤더/본문 정렬 유지), 패널 h2와
`.toolbar-inline` 수정, 랜드마크 대신 `role="group"` + 구체적 이름으로 변경. 중복 CSS 블록 병합,
죽은 `.table-pane` 주석 갱신.

**검증**: 실제 globals.css를 로드한 측정에서 좁은 표가 컨테이너를 채우고(1280px 1262=1262, 즉
shrink-wrap 없음), 빈 상태 `colSpan` 셀도 전체 폭을 차지하며, 넓은 표는 도달 가능하고 `main`이 넘치지
않는다(6/6). 유닛 테스트는 jsdom이 CSS를 로드하지 않으므로 **마크업 계약**(스크롤 래퍼가 표만 감싸는지,
포커스 가능·이름 보유, 네이티브 표 시맨틱 유지)을 고정하고, 뷰포트 측정은
`tests/e2e/live/viewport-overflow-live.spec.ts`(320/375px × 5개 화면, 잘린 요소 0·main 폭·표
shrink-wrap 0)로 분리했다.

## 2026-08-24 (이슈 #513 — 폐기 세션이 Edge middleware를 통과하던 문제, by claude)

**증상**: 로그아웃 후 복사해 둔 세션 쿠키를 replay하면 `/admin` 200 렌더, `/api/runtime-config`가
VWorld API 키 반환. `/api/proxy/*`만 401이었다.

**1차 진단(맞음, 그러나 불충분)**: 폐기 목록이 Node in-process `Map`인데 `middleware.ts`는 Edge
런타임이라 못 본다. → Node에서 재검증하는 가드(`lib/session-guard.ts`)와 `admin/debug` 레이아웃,
`runtime-config` 검증을 추가했다.

**적대 리뷰가 잡은 것 — 1차 수정은 실제로 동작하지 않았다**: 리뷰어가 `next build && next start`
프로덕션 빌드로 재현해 `/admin`이 여전히 **200**임을 증명했다. 원인은 Edge/Node 경계가 아니라
**번들러 레이어별 모듈 인스턴스**였다 — turbopack이 `lib/auth.ts`를 라우트 핸들러 레이어(module id
45049)와 페이지 SSR 레이어(id 5246)로 각각 내보내 `const revokedSessionIds = new Map()`가 두 벌
존재했다. 라우트 핸들러끼리는 id가 같아 `/api/runtime-config`·`/api/proxy`만 우연히 동작했던 것.

**최종 수정**: 폐기 목록(과 로그인 실패 버킷)을 `globalThis`에 고정해 같은 프로세스의 모든 레이어가
한 Map을 공유한다. 여기에 Node 재검증 가드가 얹혀 페이지·키 반환 라우트가 모두 막힌다. middleware가
matcher(`\.js$` 부정 선읽기)에서 건너뛰던 `[report_id]` 동적 경로도 가드가 덮는다. 재로그인 시
`?next=` 보존을 위해 middleware가 요청 경로를 `x-ktg-pathname`으로 전달한다(값은 `sanitizeLocalPath`를
거치므로 open-redirect 불가).

**검증**: 프로덕션 빌드 재현 스크립트로 **수정 전 4/10 → 수정 후 10/10**. 이 결과를 영구 테스트로
`tests/e2e/live/session-revocation-live.spec.ts`(LIVE_E2E 게이트)에 남겼다. **유닛 테스트로는 이
버그를 잡을 수 없다** — 모듈을 한 번만 import하므로 revoke/verify가 항상 같은 Map을 본다. 그 사실을
스펙 상단에 적어 뒀다.

**2차 적대 리뷰 — globalThis 수정 뒤에도 뚫렸다**: 레이아웃 `redirect()`는 **인가 경계가 아니다**.
리뷰어가 프로덕션 빌드에서 `RSC: 1` 헤더로 `/admin/dagster`를 요청해 **200 + 서버렌더된
`KTG_DAGSTER_PUBLIC_URL` 값 유출**을 실증했다(Next는 RSC 요청에 redirect digest와 렌더 payload를
함께 스트리밍한다). `Next-Router-State-Tree`까지 붙이면(=클라이언트 내비게이션) Next가 이미 매칭된
세그먼트를 건너뛰어 **레이아웃 자체가 실행되지 않는다**. 지금 앱이 무사한 건 `DocumentNavLink`가
모든 이동을 `window.location.assign`으로 강제하기 때문인데, 이는 통제가 아니라 우연이다.

**최종 구조**: Next 16이 `middleware`를 deprecate하고 도입한 **`proxy.ts`(Node 런타임)**로 전환했다.
Node에서 돌기 때문에 `globalThis` 폐기 목록이 보이고, 따라서 **document·RSC·클라이언트 내비게이션
모든 요청 형태에 대해 pre-render 단계에서 authoritative하게** 막힌다. 레이아웃 가드는 defence-in-depth로
남긴다. `/api/metrics`도 이 게이트가 함께 덮는다(리뷰어가 폐기 쿠키로 200을 확인했던 경로).
인가 응답(401)에는 `cache-control: no-store`를 붙였다.

**최종 검증(프로덕션 빌드, 14/14)**: 페이지 5종·`.js` 우회 경로·`?next=` 보존·RSC 2종(sentinel 미유출)·
`/api/metrics` 401·401 no-store. 이 벡터들을 라이브 스펙에 모두 넣었다.

**남는 한계**: 폐기 목록은 여전히 in-process라 UI 재시작 시 사라진다(세션 TTL까지 replay 가능).
UI는 단일 컨테이너라 복제본 공유 문제는 현재 없다. durable 폐기는 백엔드가 이미 받고 있는
`admin_auth.logout` audit 이벤트를 활용해 "최신 로그아웃 이후 발급된 세션만 유효"로 좁히는 것이
자연스러운 후속이며, 그때는 백엔드 오류 시 **fail-closed**여야 한다(현재 rate-limit 경로는 fail-open).

## 2026-08-24 (이슈 #512 — 관리 콘솔 SSE 연결 고갈 수정, by claude)

**증상**: `/admin/source-files` 업로드 탭이 "재개 가능한 업로드" 행마다 `EventSource`를 열었다.
브라우저는 origin당 6 connection(HTTP/1.1, prod는 `next start`)이 한도라 재개 가능 세션이 ~6건을
넘으면 **관리 콘솔 전체**가 멈췄다(레일 클릭 5분 hang, 같은 시각 curl 0.79s). 라이브 UI e2e로만
잡혔다 — mock e2e는 SSE를 mock해 재현 불가.

**수정**: `lib/live-stream-budget.ts`(신규)에 공유 상한 `MAX_LIVE_SSE_STREAMS=2`와
`selectLiveStreamIds()`를 두고, 업로드 탭과 백업 job 목록이 **최근 항목 N건만** 실시간 구독하게
했다. 선택은 활동시각 desc + id tiebreaker로 안정적이라 EventSource가 재개폐되지 않는다.

**적대 리뷰 2인(프론트 정확성/UX·성능/아키텍처)이 잡은 것 — 전부 반영**:
- (P1) "나머지는 폴링이 갱신한다"는 내 주장이 **거짓**이었다. `["upload-sessions","all"]` 쿼리에
  `refetchInterval`이 없고 전역 기본값도 `staleTime` 뿐이라, 라이브 슬롯 밖 세션은 영원히 멈춘
  카운터를 보여줬다(구현 전에는 모든 행이 SSE terminal로 목록을 무효화했으므로 **내가 만든 회귀**).
  → 진행 중일 때만 10초 폴링 추가.
- (P2) `VirtualTable`이 `flexRender`에 매번 새 클로저를 넘겨 셀을 remount → 무관한 리렌더마다
  스트림이 끊겼다 재연결(업로드 중에는 part마다). 셀 렌더러를 직접 호출하도록 수정 — 모든 관리
  테이블에 적용된다.
- (P2) 같은 버그가 `/admin/backups`에도 있었다(진행 중 job마다 스트림, 상한 50). 실측 9 job → 9
  스트림. 같은 상한 적용.
- (P2) 순수 selector만 테스트해 **정작 #512를 막는 배선(`enabled`)은 무커버리지**였다.
  → 컴포넌트 테스트 추가: 6세션 fixture에서 실제 EventSource 생성 수가 2인지 확인. `enabled`를
  되돌리면 `expected 6 to be 2`로 실패함을 확인 후 고정.
- (P3) `updated_at`은 계약상 required non-null이라 `?? created_at` 폴백이 죽은 코드였고, 그 경로를
  테스트가 이중 캐스트로만 도달했다 → 실제 도달 가능한 "형식이 깨진 timestamp"로 교체.
- (P3) `failed_register`는 terminal이 아니라 resumable로 남지만 이벤트가 오지 않아 슬롯을 영구
  점유할 수 있었다 → 후순위로.
- (P3) 중복 id일 때 안내 문구가 실제 라이브 행 수를 과소 표기 → 행 기준으로 계산.

**남은 관찰(별건)**: `lib/multipart-upload.ts`가 파트를 `Promise.all`로 한 번에 올려 업로드 중에는
연결 여유가 사실상 0이다(유한 요청이라 배수되지는 않음). 필요하면 별도 이슈로 동시 파트 수를 캡.

## 2026-08-18 ("백업 켜" — geo prod 첫 백업 + 보존 janitor 스케줄, manager #177 결선, by claude)

**배경**: 08-17 실측으로 geo prod(33 GB)에 백업이 0건임을 확인(manager #177 사실). T-239 스케줄 백업·T-290g Dagster
`db_backup`·T-230 janitor는 전부 구현돼 있으나 prod에 `KTG_BACKUP*` env가 없어 꺼져 있었다.

**한 것**: ① 수동 안전 백업 — `POST /v1/admin/backups`(destructive_admin, Dagster `db_backup` run) 21:43:45→21:59:28Z
(15m43s): preflight(db 32.7 GiB, 필요 42.5, 여유 107.8) → dump → archive → checksum → finalize.
`manual-safety-20260818 (pre-schedule, manager #177).tar.zst` 4,706,720,810 B, `-rw------- 999:999`, sha256
`58beca96…` quick verify OK, catalog `available`/`default`/expires 09-16, temp 정리, Dagster SUCCESS, 여유 108→101 GB.
② 설계 공백 발견 — 만료 archive를 지우는 **주기** 실행이 어디에도 없다(T-230은 on-demand). 일일 4.7 GB × 기본 TTL
30일 = ~140 GB > 여유. → PR #516: `retention_janitor` @op(client leaf 직접 호출) + `backup_retention_janitor` @job +
`backup_retention_janitor_daily` @schedule(06:00 KST, STOPPED 기본). 적대 리뷰 2명 approve(P3만): cron 근거
정정(드릴 보호는 06:00 간격이 아니라 keep_min≥1), 디스크 상한 공식 문서화, 음수 keep_min Failure, skipped_locked
경고 로그, 심볼명 `retention_janitor_op`, keep_min=0 pass-through·job execute_in_process 테스트, t046/드릴 런북 포인터.

**막힌 것**: 스케줄 자체를 켜는 env는 manager compose에 passthrough가 없어 prod host-local
`~/kor-travel-docker-manager/docker-compose.override.yml`(08-17부터 root:600)에 넣어야 하는데, 에이전트의 root 파일
편집은 권한 정책이 차단(sudo compose 실행은 허용). 넣을 스니펫(세 서비스 `kor-travel-geo-api`·`kor-travel-geo-dagster`·
`kor-travel-geo-dagster-daemon` 각각):
```yaml
    environment:
      KTG_BACKUP_SCHEDULE_ENABLED: "true"
      KTG_BACKUP_SCHEDULE_INTERVAL_HOURS: "24"
      KTG_BACKUP_ARTIFACT_TTL_DAYS: "7"
      KTG_BACKUP_RETENTION_KEEP_MIN: "3"
```
그 뒤 `sudo -n docker compose --env-file .env -f docker-compose.yml -f docker-compose.override.yml up -d --force-recreate`
를 api → dagster → dagster-daemon 순차 단독으로, `docker exec kor-travel-geo-dagster-latest dagster schedule start
scheduled_backup` + `… backup_retention_janitor_daily`, `GET /v1/admin/backups/scheduled/status`가 `enabled:true, due:true`
→ 15분 내 첫 run-due. 대안: manager compose에 `${KOR_TRAVEL_GEO_BACKUP_*}` passthrough PR + prod `.env`.

**적용 완료 (같은 날, 사용자 `!` 실행 후)**: override에 세 블록 추가(`.bak-geo-backup-20260818T000925Z`, compose 36
서비스 resolve, 세 서비스 env 확인) → PR #516 dagster 이미지 재빌드·재생성 → api/dagster/daemon 순차 재생성 → 세
컨테이너 `KTG_BACKUP_*` 4개 확인, `scheduled/status` `enabled:true, due:true(due_initial)` → `scheduled_backup`·
`backup_retention_janitor_daily` start(RUNNING; drill은 STOPPED 유지). **첫 tick 00:15:00Z**: `scheduled_backup_run_due`
SUCCESS → `db_backup` 00:15:07~00:24:39Z(9.5분) → `kor_travel_geo_backup_20260818T001517Z_zstd3.tar.zst`
4,706,711,752 B `-rw------- 999`, class `scheduled`, expires 08-25, quick verify OK, audit `db_backup.scheduled_run_due
started`·`db_backup.verify succeeded`; `scheduled/status` `due:false, last 00:15:17Z, next_due 08-19T00:15:17Z`. 여유
101→89 GB(2본 8.8 GB). 매일 ~09:15 KST 백업, 06:00 KST janitor(TTL 7일 → 정상 상태 ~8본).

**교훈**: (1) "백업 기능이 있다"와 "백업이 돈다"는 다르다 — env 하나로 전체가 꺼져 있었다. (2) 보존 janitor 없는
스케줄 백업은 디스크 폭탄이다 — 켜기 전에 상한 공식을 문서에 박아라. (3) `display_name`이 그대로 파일명이 된다
(공백·괄호·`#`) — 셸 도구 친화적이지 않다(스케줄본은 규칙 이름을 쓴다). (4) 에이전트 권한 분류기는 prod root 파일
편집을 채팅 승인만으로는 풀지 않는다 — 스크립트를 파일로 준비해 사용자가 `!`로 실행하는 경로가 가장 빠르다(단,
차단된 명령 안에 파일 생성까지 넣으면 파일도 안 만들어진다 — Write 도구로 따로 써 둘 것).

## 2026-08-17 (manager ADR-37 반영: geo PostgreSQL 5432 → 12500, 라이브 UI e2e, n150 운영 기록, by claude)

**계기**: `kor-travel-docker-manager` PR #176(2026-08-17 12:24Z 머지, ADR-37)이 prod PostgreSQL을 프로젝트별
전용 인스턴스 4개로 나누고 포트를 `12x00`으로 정렬했다(geo `12500`·concierge `12600`·map `12700`·pinvi
`12800`, `5432`를 듣는 것은 없음). 이 저장소는 manager를 포트 source of truth로 삼는데(`docs/ports.md`) 현재
상태를 말하는 표면이 전부 `5432`였다. 실제로 prod에서 `docker exec kor-travel-geo-postgres psql -U addr …`가
`-p` 없이 `.s.PGSQL.5432` "No such file"로 실패해 발견했다.

**PR #511**: `Settings.pg_dsn` 기본값·`alembic.ini`·`scripts/docker_app.sh`(`KTG_DB_PORT`, `KTG_DOCKER_PG_DSN`)·
`scripts/fullload_test.sh`·`.env*.example`·`CLAUDE.md`·`docs/ports.md`·`dev-environment(.md/-recovery.md)`·
`architecture.md`·`external-apis.md`·`docs/deploy/staging-full-load.md`(psql `-p 12500`)를 `12500`으로;
ADR-047/048은 본문을 두고 `## 후속` + status `amended`; `t213-data-preservation.md`는 AGENTS.md가 현행 참조로
가리켜 상단 날짜 주석. 과거 기록·테스트 fixture DSN은 그대로. bridge 모드 주의(`listen_addresses=127.0.0.1`이라
`host.docker.internal:12500`이 Linux 엔진에서 안 닿을 수 있음)와 "#176 이전 manager checkout은 `KTG_PG_DSN`
명시" 전환 주의를 `docs/ports.md`에. 적대 리뷰 2명(completeness·correctness 렌즈)의 P2 4/P3 ~14를 반영 —
`.env.prod.example` 인라인 주석(파일 자체 규칙 위반, `--env-file` 깨짐)·`fullload_test.sh` 누락·staging 런북
psql·`or` 폴백 "문서화 없음" 오기(ADR-064 §결정·api-keys.md:31에 이미 있음 — 부족한 건 운영 컷오버 경고)·
pg_hba "고쳐야 한다"(이미 prod 적용 완료)·UI 이미지 빌드 시각 UTC/KST·ADR 인라인 주석 관례·resume 구조·prod
공개 키 hint 6자 공개 저장소 노출(제거) 등. gate: ruff/mypy(161)/lint-imports/openapi drift/unit 75 + CI 3종 green.

**라이브 UI e2e (#510 Hallmark, 실 백엔드·실 DB·Chromium)**: 로컬 PGDATA 사본(`pgdata-final-20260529`,
`kor_travel_geo` 31 GB, `mv_geocode_target` 6,416,637)으로 임시 postgres(12599) + WSL 미러 `uvicorn` 12501 +
Windows Next dev 12505 + Playwright MCP. 27 체크: pass 22 / warn 4 / fail 1 — 로그인·16 라우트 레일 내비·proxy
전부 200·위저드 열고 취소·공개 API 키 생성→폐기·geocode/reverse 실데이터·드로어·로그아웃 정상. mock e2e가
못 본 결함을 이슈로: **#512 P1** 업로드 탭이 재개 가능 세션마다 SSE를 열어 브라우저 per-host 6연결 고갈 → 레일
클릭 5분 hang(9 세션 fixture, curl은 0.79 s); **#513 P2** 로그아웃 후 옛 쿠키로 `/admin`·`/api/runtime-config`
200(revocation이 Node in-memory Map, Edge middleware 미반영); **#514 P2** 375/320px 업로드 탭 표·카드가
`overflow-x:clip`에 잘림(#510의 320~1280 검증은 `documentElement.scrollWidth`만 봐서 통과); **#515 P3 묶음**.
e2e 환경 함정: `.env.local`에 `pbkdf2_sha256$310000$…` 해시를 넣으면 `@next/env`가 `$310000`을 변수 확장해
13자로 잘린다(따옴표·`\$` 모두 무효) → 프로세스 env로 주입해야 함; 로그인 실패 rate limit(5회/10분)은
`ops.audit_events`(append-only) 기반이라 재시작으로 안 풀림.

**n150 운영 기록 (07-28~08-17)**: 07-28 `18ad3b0`(Next 16.2.12)·07-29 `1a52ae0`(#509) 배포 — 실제 빌드 컨텍스트
`/home/digitie/dev/kor-travel-geo`에서 `git reset --hard origin/main` 후 빌드, API·UI를 **순차 단독**
`--force-recreate` 하니 "UI auth env 비는" 현상 재발 없음. 07-30 `kor_travel_geo_restore`(31 GB, 07-10 in-process
복원 잔여; 커넥션 0·롤백 alias 0·maintenance window 0) `DROP DATABASE`, 볼륨 89%→82%(여유 53→85 GB, `df` 실측),
`ops.serving_releases` pending 1·audit 3 보존. 08-08 `kor-travel-map`용 공개 API key 발급 — 그전 `ops.public_api_keys`
8건 전부 revoked라 `KTG_VWORLD_API_KEY` env 폴백 하나로 24h 26만 건(`/v2/reverse` 배치, 컨테이너 로그 집계)이
인증되고 있었고, ADR-064 §결정("활성 DB key가 있으면 DB key만 유효")대로 **첫 DB 키 발급 = env 폴백 컷오버**임을
사용자에게 알린 뒤 발급, 옛 env 키 401 전환 실측. 08-17: 24h 401 0건·public 2xx 238건 → 소비자 전환 완료.
08-17: manager #177(geo 33 GB 백업 주체 없음) 실측 사실 — `scheduled/status` `enabled:false`, `KTG_BACKUP*` env
없음, 카탈로그 5건 만료, host bind `data/backups` 비어 있음 → `resume.md` 다음 후보 ①.

## 2026-08-13 (Hallmark Workbench 프로덕션 UI 배포 및 브라우저 검증, by codex)

**배포**: 검증한 commit archive를 운영 소스 디렉터리에 전개하고 UI 이미지만 재빌드했다. 의존
서비스 전체를 기다리는 compose 재생성 요청은 중단하지 않고, UI 컨테이너가 이미 제거된 경우
`--no-deps` UI 단독 생성으로 즉시 복구했다. 컨테이너 이름도 관리 도구가 기대하는 표준 이름으로
정규화했고, API와 UI는 모두 healthy 상태다. 이 재발 방지 절차는 로컬 배포 runbook에 기록했다.

**라이브 검증**: UI 로그인 페이지와 API health가 200, 동일 Origin의 잘못된 로그인은 401,
UI/API의 admin proxy secret 일치와 역할이 필요한 admin API 200을 확인했다. UI 컨테이너의
시크릿·해시 환경 길이도 유효했다. 운영 노드 Chromium에서 컨테이너 시크릿으로 만든 일회성
세션(비밀번호를 읽거나 변경하지 않음)으로 `/admin` 200·`관리 홈` 렌더·Geocode 메뉴 이동·런타임
오류 0·1280px 가로 오버플로 0을 검증했다. 실제 평문 관리자 비밀번호가 배포 노드에 없으므로
정상 비밀번호를 넣는 로그인 POST 200만 운영자가 별도로 확인할 수 있다.

## 2026-08-13 (Hallmark Workbench 전면 개편 및 UI 품질·보안 감사, by codex)

**작업**: Hallmark 설계 규칙으로 `kor-travel-geo-ui` 전체를 청록 기반 Workbench로 고정했다.
좌측 작업 레일, 조밀한 상태 요약, 경계 중심의 작업 패널, 작은 화면 drawer를 일관 적용하고
`design.md`·`.hallmark/preflight.json`에 장르·토큰·보존 범위를 기록했다. 라우트, 인증, API 및
폼 작업 흐름은 바꾸지 않았다. CodeGraph MCP가 이번 세션에 노출되지 않아 Linux CLI의
`codegraph sync`/`status`와 영향 범위 조회를 대신 사용했다.

**감사 수정**: iframe sandbox에서 `allow-same-origin`을 제거하고, 브라우저가 내부 전용
Dagster URL이나 loopback 주소를 iframe에 쓰지 않게 공개 URL만 허용했다. 생성한 공개 API key와
VWorld 키는 `localStorage` 대신 현재 탭 메모리에만 보존한다. 업로드 작업 후 목록 무효화,
virtual table 키보드 접근성, 안정 key, 과대 컴포넌트 분할과 mock 로그인 browser fingerprint를
함께 정리했다.

**검증**: backend `pytest -q`, `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`,
OpenAPI freshness check와 frontend `type-check`, lint, 단위 테스트, build, React Doctor를
통과시켰다. mock 로그인 Chromium Playwright 내비게이션 e2e를 통과했고, 320·375·414·768·1280px
실제 화면에서 가로 오버플로 없이 Workbench 레이아웃을 확인했다. 프로덕션 배포·라이브 검증·PR CI와
머지는 이 항목 다음 단계로 진행한다.

## 2026-07-29 (`X-KTG-API-Key` 적대적 리뷰 반영, by codex)

**리뷰**: 독립 보안·계약 리뷰 2명이 branch delta를 검토했다. OpenAPI frontend 생성 타입 누락
(P1), trusted proxy의 query/header 충돌 우회, 중복 credential 축약, non-ASCII
`compare_digest(str, str)` 500, header shape 위치·길이 제약, 401 envelope·API reference 누락을
확인했다.

**수정**: query/header 원시 다중값을 직접 읽어 같은 위치의 반복 key를 거부하고, 두 위치 비교는
UTF-8 bytes constant-time 비교로 바꿨다. trusted proxy도 credential을 보낸 경우 shape·중복·충돌을
먼저 검증한다. public 9개 operation에 1~128자 header schema와 실제 v1/v2별 401 envelope를
게시하고 `openapi.json`·frontend 생성 타입·API reference를 동기화했다.

**검증**: 관련 backend 테스트 31개, Ruff 통과. 전체 gate 결과는 PR 최종화 때 별도 최신 항목으로
기록한다.

## 2026-07-29 (`kor-travel-map` 서버 간 public API key 최소 권한 경계, by codex)

**작업**: Claude Code PR 사후 감사에서 `kor-travel-map` API·worker·Dagster가 Geo Admin proxy
shared secret을 함께 가지면 침해된 Map 컨테이너가 `X-KTG-Roles`를 위조할 수 있음을 확인했다.
Admin secret 공유 대신 기존 공개 API key를 `X-KTG-API-Key` header로 전달하는 서버 간 인증 경계를
추가했다. 이 header는 v1/v2 public endpoint의 기존 `require_public_api_key`에서만 읽고 Admin role
gate에는 관여하지 않는다. 브라우저/VWorld 호환 `key` query는 유지하며, 두 전달 위치의 값이 다르면
키 원문을 응답하지 않고 요청을 거부한다.

**검증**: header 성공·충돌 거부·Admin 권한 비부여 단위 테스트를 추가했다. 전체 검증 결과는 PR
최종화 때 이 항목에 이어 별도 최신 journal 항목으로 기록한다.

## 2026-07-12 (T-290 에픽 완료 — 실행이 Dagster-only + 전국 full-load 스테이징 라이브 e2e, by claude)

**작업**: geo backup/restore·적재 오케스트레이션의 독립 Dagster 이관(T-290)을 끝까지 완료했다. 통합 브랜치
`agent/claude-dagster-migration`(HEAD `9bcb949`)에 T-290h~l을 병합하고 n150에 cutover 배포·검증했다. 실행이
프로덕션에서 **Dagster-only**가 되고 in-process `JobQueue` drain이 삭제됐다.

**수정 (PR)**:
- **#471 T-290h** — run-detail op 로그·artifact + 실패/overdue 알림(`ops.run_failure_alerts` 영속).
- **#472 T-290i** — `db_restore`(새 빈 DB) Dagster op.
- **#476/#477/#478 T-290j** — loader·`full_load_batch` Dagster 실행(`batch_dag.py` 미러) + GDAL 이미지 + blue-green target-DB.
- **#479** — blue-green `full_load_batch` submit E0404 수정(scratch DB에서 상태 readback).
- **#480 PR1** — additive Dagster jobs(`source_rebuild_db` 단일 op·`consistency_check`·release-gated `mv_refresh`).
- **#481 PR2** — `DagsterJobReconciler` + queue-free cancel + 실제 `terminateRun`/liveness GraphQL + 주기 reconcile tick.
- **#482 PR3** — 라우팅 무조건 Dagster, `dagster_executed_job_kinds` 삭제, `insert_load_job` 기본 executor `dagster`.
- **#483 PR4** — `api/_jobs.py` JobQueue drain + app.py 핸들러/lifespan 큐/`get_job_queue` 삭제; DDL `0026`(api_in_process→failed 수렴·executor 기본 dagster); ADR-006 superseded / 011 partial.

**전국 full-load 스테이징 라이브 e2e (blue-green, 프로드 serving 무손상)**: 격리 scratch DB `kor_travel_geo_fullload_e2e`로
Dagster가 7 로더 직렬 → `tl_juso_text`=**6,416,637**(serving 정확 일치) → consistency=ERROR(C2 "SHP-only BD_MGT_SN"
34,699, 혼합 기준월 juso 202603<SHP 202604의 정당한 산물) → **ADR-017 게이트가 mv swap을 정확히 차단**
(root failed, mv_refresh child 미생성 — "ERROR-차단" 순서 규칙 변형을 라이브 증명) → forced 직접 mv 빌드로
`mv_geocode_target`·`mv_geocode_text_search` 둘 다 **6,416,637**(serving 정확 일치 — swap 경로 증명). 기준월
juso=202603, locsum/navi/shp/sppn=202604, roadaddr=202605. 검증 후 scratch DB drop.

**검증**: cutover 후 app이 `get_job_queue` 없이 기동, reconciler 라이브(`fetch_run_state` 실제 상태 반환),
serving mv 무손상 6,416,637. backend 회귀 unit **1224** + ruff/mypy(161)/lint-imports/openapi green. frontend는
T-290k 미변경(#3 last-green). 경미: co-deploy 직후 reconciler startup이 dagster GraphQL 준비를 앞질러 probe가
lease-grace로 degrade(안전, 다음 60s tick 자가복구). n150 빌드 컨텍스트는
`KOR_TRAVEL_GEO_REPO_DIR=/home/digitie/dev/kor-travel-geo` 필수(기본 `../kor-travel-geo`는 stale non-git).

**남은 후속**: `integration→main` 머지, geo Dagster 공개 URL(`geo-dagster.digitie.mywire.org`) 관측 UI iframe/CSP 임베드.

## 2026-07-09 (T-290h Agent B 선행 — Dagster run detail backup artifact 연결, by codex)

**작업**: Agent B의 T-290h 관측 표면 선행 작업으로 `/admin/dagster` run detail에서 Dagster
`db_backup` run과 백업 artifact를 연결했다. 아직 `POST /admin/backups` → Dagster `launchRun` adapter가
완료되지 않아 live UI e2e #2는 닫을 수 없지만, launch adapter가 run tag `kor_travel_geo.job_id`를 싣는
즉시 admin UI에서 load job id, backup artifact 상태·크기·다운로드 링크가 보이도록 준비했다.

**수정**:
- `DagsterRunDetailData.backup_artifact`와 `DagsterBackupArtifact` DTO 추가.
- `AdminRepository.get_artifact_by_job_id()`와 `AsyncAddressClient.get_artifact_by_job_id()` 추가.
- `GET /v1/ops/dagster/runs/{run_id}`가 run tag `kor_travel_geo.job_id`를 읽고 `ops.artifacts.job_id`의
  최신 `db_backup` artifact를 best-effort로 연결한다. artifact DB 조회 실패는 run/event log 응답을 깨지
  않고 sanitized error로만 추가한다.
- `/admin/dagster` run detail에 load job id, backup artifact 이름, 상태, 크기, 다운로드 버튼을 표시한다.

**검증**:
- `compileall` 대상 파일 통과
- `pytest -q -s tests/unit/test_dagster_router.py tests/unit/test_infra_repo_sql.py` → 51 passed
- `pytest -q -s` → 1175 passed, 75 skipped
- `ruff check .`, `mypy src/kortravelgeo scripts/export_openapi.py`, `lint-imports` 통과
- `scripts/export_openapi.py --check --output openapi.json` 통과
- `kor-travel-geo-ui` `npm run gen:types`
- `kor-travel-geo-ui` `npm run test -- dagster-panel.test.tsx` → 2 passed
- `kor-travel-geo-ui` `npm run test` → 153 passed
- `kor-travel-geo-ui` `npm run build`, `npm run lint`, `npm run type-check` 통과
- `kor-travel-geo-ui` `npx react-doctor@latest . --offline --verbose --json` → `ok=true`, warning 10
  (기존 iframe sandbox/대형 컴포넌트/web storage 등 잔여 경고)

## 2026-07-09 (T-290g Claude PR 리뷰 후속 — Dagster load_jobs adopt guard, by codex)

**작업**: Claude Code가 머지한 T-290g 관련 PR #441/#442/#445/#448/#449/#450/#451을 통합 브랜치
`agent/claude-dagster-migration` 기준으로 리뷰했다. #441 scheduler role 온램프, #442 op/schedule/sensor
테스트 보강, #445 Dagster URL sanitize, #448/#449 레이어링 추출은 추가 blocking finding 없이 수용 가능했다.
#450의 `db_backup` Dagster op에서는 `LoadJobExecutor.adopt_dagster()`가 `job_id`만 보고 row를 갱신해,
API enqueue 직후 사용자가 취소한 terminal/cancelled row도 Dagster step worker가 재채택하고 leaf 실행을
시작할 수 있는 race를 발견했다. 상세 리뷰 코멘트는 #450에 남겼고, 수정 항목은 #452로 분리했다.

**수정**: `LoadJobExecutor.adopt_dagster()`를 `queued` row 또는 같은 Dagster run이 이미 소유한
`running` row만 채택하도록 guarded `UPDATE ... RETURNING`으로 바꿨다. terminal row, 다른 run이 소유한
`running` row, 누락 row는 `LoadJobAdoptionError`로 거부해 `execute_load_job()`이 leaf 실행이나
done/failed/cancelled terminal mark로 진행하지 않는다. 브리지 테스트에는 adopt 실패 시 leaf와 terminal
write가 호출되지 않는 회귀 테스트를 추가했고, SQL guard는 infra unit test로 고정했다.

**검증**:
- `compileall` 대상 파일 통과
- `TMPDIR=/tmp PYTHONPATH=src:kor-travel-geo-dagster/src uv run --python 3.12 --extra api --extra dev ... pytest -q -s kor-travel-geo-dagster/tests/test_load_job_bridge.py tests/unit/test_infra_repo_sql.py` → 40 passed
- `.venv/bin/pytest -q -s` → 1170 passed, 75 skipped
- `.venv/bin/ruff check .` 통과
- `.venv/bin/mypy src/kortravelgeo scripts/export_openapi.py` 통과
- `.venv/bin/lint-imports` 통과
- `.venv/bin/python scripts/export_openapi.py`로 #441의 run-due role 설명 drift를 `openapi.json`에 반영
- `kor-travel-geo-ui` `npm run gen:types` 실행, `types/api.gen.ts` 설명 주석 갱신
- 테스트 파일 직접 mypy는 기존 fake/test 함수의 미타입 정의가 CI 범위 밖이라 실패한다. CI의 mypy 게이트는
  `.github/workflows/ci.yml` 기준 `src/kortravelgeo scripts/export_openapi.py`다.

## 2026-07-09 (T-290 M2 마무리 + 리뷰 후속 하드닝 — #437/#429/#431/#443/#444, by claude)

**작업**: M2 마일스톤을 마무리하고(#438 live e2e #1 spec 머지), M1/M2 후속 리뷰의 열린 이슈를 모두 정리했다.

**#437 정정·클로즈(무효)**: M2 회귀에서 본 v2/geocode no-match 503을 "mv_refresh가 ANALYZE 안 함"으로
파일했으나, 검증 결과 `refresh_mv` leaf는 concurrent/swap 양 전략 모두 이미 REFRESH 후 ANALYZE한다
(`postload.py`, 프로젝트 rename 커밋 b5ac977부터). 마intenance 엔진도 `statement_timeout=0`. 503은
stale-stats가 아니라 대량 refresh 직후 cold-page/near-timeout 경계의 선존 서빙 flap이며 Dagster 회귀가
아니다. 잘못된 전제였음을 정정 코멘트로 남기고 클로즈.

**#429 온램프 최소권한(머지 #441)**: scheduled_backup 온램프가 `run-due`에 `destructive_admin`을
제시하던 least-privilege 위반 수정. `security.py`에 헤더 반입 가능한 `scheduler` role 신설
(+`KNOWN_ADMIN_ROLES`), `run-due`를 `require_role(scheduler, destructive_admin)`로 게이트, dagster
`DagsterAdminApiClient` 기본 roles를 `(scheduler,)`로(파괴 온램프는 명시 override). role 문자열을 로컬
리터럴로 유지해 dagster 패키지의 `kortravelgeo.api` 미import(lint-imports 계약) 유지. t109 role 표 +
dagster-boundary §7 갱신.

**#431 op/schedule/sensor 테스트(머지 #442)**: backup.py의 op/schedule/sensor 본문 미테스트 갭 해소.
직접 `@sensor`/`@schedule` 호출은 컨텍스트 타입을 강제 검사해 duck-typed fake를 거부하므로, dispatch
로직을 테스트 가능한 헬퍼(`_dispatch_run_failure_notification`, `_scheduled_backup_run_request`)로
추출하고 sensor/schedule은 얇은 위임 wrapper로 둠. op은 `build_op_context`로 직접 검증. +13 테스트
(25 passed). [low] 실패-센서 페이로드 §5 정렬은 선행 머지로 이미 완료됨을 확인.

**codex PR 리뷰**: #436(public-URL 에러 sanitize)·#440(M2 gate docs) 리뷰 — 모두 LGTM. 개선점 이슈화 →
#443(graphql_url raw echo)·#444(docker-manager Dagster env 누락).

**#444 배포 갭(docker-manager #49 + n150, 클로즈)**: docker-manager 레포의 Dagster webserver/daemon
서비스에 `KTG_ADMIN_PROXY_SECRET` pass-through가 없어(codex는 n150 로컬 override에만 적용) 레포 기준
재배포 시 on-ramp 403 회귀. 레포 compose 양 서비스에 `KTG_ADMIN_PROXY_SECRET`+`KTG_DAGSTER_ADMIN_API_URL`
추가 + `.env.example` 문서화(및 .env.example 주석의 실 prod 도메인을 placeholder로 정정, compose 기본값이
비어 있다는 사실오류도 수정). n150 재빌드 후 `scheduled_backup_run_due` recent run SUCCESS로 검증.

**#443 graphql_url sanitize(머지 #445, 클로즈)**: #436이 summary의 `dagster_url`만 sanitize했으나,
summary의 `graphql_url`과 run-detail의 `dagster_url`+`graphql_url`이 config-error 경로에서 raw echo되던
것을 `_safe_summary_graphql_url` 추가로 두 엔드포인트 모두 일관 sanitize(validated-or-empty). operator
설정값이라 실벡터는 아닌 방어적 정합성.

**환경**: dagster 패키지 검증용 Python 3.12 전용 venv를 미러의 `kor-travel-geo-dagster/.venv`에 구축
(dagster 1.13.12; 3.14 미러 venv는 dagster 미지원). M3+ dagster 작업에서 재사용한다.

## 2026-07-09 (T-290 M2 live gate — n150 Dagster observe/e2e 검증, by codex)

**작업**: 통합 브랜치 `agent/claude-dagster-migration` HEAD를 n150 소스 트리에 동기화하고, M2 live UI
e2e #1 게이트를 수행했다. 대상은 `/admin/dagster` summary/runs/iframe 렌더, 기존 `/admin/backups`
정상 렌더, 그리고 `scheduled_backup_run_due` Dagster run 가시화다. 추적 이슈는 #439다.

**운영 보강**:
- n150 docker-manager의 `kor-travel-geo-dagster`/`kor-travel-geo-dagster-daemon` 서비스가
  `KTG_DAGSTER_ADMIN_API_URL`과 `KTG_ADMIN_PROXY_SECRET`을 받지 않아 `scheduled_backup_run_due`가
  API `run-due` 호출에서 403으로 실패했다. docker-manager 로컬 `docker-compose.override.yml`에 두
  env pass-through를 추가하고 Dagster webserver/daemon만 재생성했다. 이 변경은 현재 docker-manager
  운영 파일 보강이며, 이 repo의 코드 변경은 아니다.
- 첫 수동 launch 1건은 `-a defs`로 만든 일회성 code location 이름이 daemon workspace와 달라
  dequeue 실패했다. 이후 실제 daemon과 같은 `-m kortravelgeo_dagster.definitions` launch 기준으로
  재검증했다.

**검증**:
- n150 API `healthz`/`readyz` 정상, Dagster webserver 직접 200, `/v1/ops/dagster/summary`는
  `status=ok`와 public browser-facing `dagster_url`을 반환했다.
- `scheduled_backup_run_due`를 Dagster CLI로 launch해 recent runs에서 `SUCCESS`를 확인했다. 운영
  `KTG_BACKUP_SCHEDULE_ENABLED`는 비활성이라 실제 `db_backup`은 enqueue되지 않았고, run log는
  `scheduled backup not enqueued: disabled` no-op 성공으로 남았다.
- n150 자체 Playwright는 Chromium 시스템 라이브러리 `libatk-1.0.so.0` 누락으로 브라우저 launch가
  실패했다. 정책상 fallback으로 로컬 Linux Playwright에서 n150 UI에 접속해 검증했다.
  명령 형태: `PLAYWRIGHT_BASE_URL=http://<n150>:12505 node /tmp/ktg-m2-dagster-smoke.js`
  (세션 쿠키는 `KTG_UI_SESSION_SECRET`으로 서명, secret 값은 출력하지 않음). 결과:
  `/admin/dagster` heading/panels/iframe과 `/admin/backups` heading이 모두 렌더됐다.
- 통합 브랜치에 추가된 공식 live spec
  `kor-travel-geo-ui/tests/e2e/live/dagster-readonly.spec.ts`는 n150 대상
  `LIVE_E2E=1 PLAYWRIGHT_BROWSER=chromium ... npx playwright test ...` 실행 시 평문
  `KTG_LIVE_E2E_ADMIN_PASSWORD`가 없어 설계대로 1 skipped였다. 실제 화면 검증은 위 세션 서명
  smoke로 보완했다.

## 2026-07-09 (T-290 #434 리뷰 후속 — Dagster public URL 오류 응답 보강, by codex)

**작업**: Claude Code의 T-290 후속 PR #433/#434를 통합 브랜치 기준으로 리뷰했다. #433은 이전 리뷰
이슈(#427/#428/#430/#431/#432)에 대한 후속으로 blocking finding이 없다고 PR 코멘트에 기록했다. #434에서는
`dagster_public_url` 정상 경로는 검증되지만, summary 오류 응답 경로가 `_empty_summary_data()`에서
`settings.dagster_public_url` raw 값을 다시 읽어 iframe/link용 `dagster_url`로 반환하는 회귀를 확인했다.
추적 이슈는 #435로 분리했다.

**변경**:
- `_empty_summary_data()`가 `Settings`를 받아 raw URL을 다시 읽지 않고, 호출자가 검증된 browser-facing
  `dagster_url`을 명시적으로 넘기게 했다.
- `_dagster_urls()` 성공 이후의 Dagster unavailable / GraphQL error summary는 `dagster_urls.public_url`을
  재사용한다.
- `_dagster_urls()` 자체가 실패한 config-error summary는 `_safe_summary_dagster_url()`에서 public URL을
  별도 검증하고, invalid public URL이면 allowlist를 통과한 internal URL로 fallback한다. 둘 다 유효하지
  않으면 빈 문자열을 반환해 raw invalid value가 iframe/link 필드로 나가지 않게 한다.
- invalid `dagster_public_url`이 raw로 응답되지 않는 테스트와 outage summary가 정규화된 public URL을
  유지하는 테스트를 추가했다.

**검증**:
- `.venv/bin/python -m pytest tests/unit/test_dagster_router.py -q -s` → 14 passed.
- `.venv/bin/python -m ruff check src/kortravelgeo/api/routers/dagster.py tests/unit/test_dagster_router.py` 통과.
- `.venv/bin/python -m mypy src/kortravelgeo` 통과.

## 2026-07-08 (T-290f scheduled backup Dagster 온램프, by codex)

**작업**: M2의 남은 실행엔진 항목인 T-290f를 통합 브랜치 위에서 진행했다. 이 단계는 `db_backup`
leaf를 Dagster로 옮기지 않고, Dagster `@schedule`이 기존 idempotent
`POST /v1/admin/backups/scheduled/run-due`를 호출하는 온램프다. due 판정, advisory lock, audit, 실제
backup enqueue는 기존 API/`load_jobs` 경계가 계속 소유한다.

**변경**:
- `Settings`에 `KTG_DAGSTER_ADMIN_API_URL`을 추가했다. Dagster→geo API 호출은 이 URL과 기존
  `KTG_ADMIN_PROXY_SECRET`/admin role header 경계를 사용한다.
- `kortravelgeo_dagster.resources`에 `DagsterAdminApiClient`와 `admin_api` resource를 추가했다.
- `kortravelgeo_dagster.backup`을 추가해 `scheduled_backup_run_due` job/op,
  `scheduled_backup` schedule(15분 주기, 기본 STOPPED), `run_failure_sensor`와 optional
  `failure_notifier` resource 경계를 등록했다.
- `definitions.py`가 backup job/schedule/sensor와 `admin_api` resource를 aggregate하게 했다.
- 예제 env와 Dagster 마스터플랜/경계 문서를 새 URL·온램프 구조에 맞췄다.

**검증**:
- `TMPDIR=/tmp PYTHONPATH=src:kor-travel-geo-dagster/src uv run --python 3.12 --extra api --extra dev --with 'dagster>=1.9,<2' --with 'dagster-webserver>=1.9,<2' --with 'dagster-postgres>=0.25,<1' --with 'boto3>=1.34,<2' --with 'botocore>=1.34,<2' pytest -q -s kor-travel-geo-dagster/tests`
  → 8 passed.
- 같은 Dagster 의존성 환경에서 `ruff check kor-travel-geo-dagster/src kor-travel-geo-dagster/tests src/kortravelgeo/settings.py`
  통과.
- 같은 Dagster 의존성 환경에서 `mypy kor-travel-geo-dagster/src kor-travel-geo-dagster/tests src/kortravelgeo/settings.py`
  통과.
- 같은 Dagster 의존성 환경에서 `dagster definitions validate -m kortravelgeo_dagster.definitions` 통과.
- `uv run --python 3.12 --extra api --extra dev ruff check .` 통과.
- `uv run --python 3.12 --extra api --extra dev mypy src/kortravelgeo` 통과.
- `uv run --python 3.12 --extra api --extra dev lint-imports` 통과.
- `TMPDIR=/tmp uv run --python 3.12 --extra api --extra dev pytest -q -s` → 1152 passed, 75 skipped.

## 2026-07-08 (T-290c reconciler 리뷰 후속 — terminal orphan 경로 보강, by codex)

**작업**: Claude Code의 T-290 M1 PR #419~#423을 통합 브랜치 기준으로 리뷰했다. #420의
executor-aware recovery에서 순수 reconciler는 `failed + Dagster RUNNING -> FLAG_ORPHAN`을 갖고
있지만, 실제 `reconcile_dagster_jobs()` 경로가 `state='running'` 행만 조회하고 `job_state='running'`을
하드코딩해 해당 분기가 도달 불가능한 결함을 확인했다. 상세 리뷰 코멘트는 #420, 추적 이슈는 #424에
남겼다.

**변경**:
- `JobQueue.reconcile_dagster_jobs()`가 Dagster 실행 중인 `running` 행과 terminal orphan 후보
  (`failed`/`cancelled` + `orchestrator_run_id`)를 함께 스냅샷하고, row의 실제 `state`를
  `reconcile_load_job()`에 전달하게 했다.
- app-side `cancelled` 상태에서 Dagster run이 계속 `RUNNING`인 경우도 양방향 cancel 정책상
  `FLAG_ORPHAN`으로 처리하도록 decision table과 문서를 맞췄다.
- terminal orphan 후보 scan용 partial index `idx_load_jobs_dagster_terminal_orphan`을 fresh DDL,
  `sql/indexes.sql`, alembic 0024에 추가했다.
- public reconcile path 테스트가 `failed`/`cancelled` orphan cancel hook 호출까지 검증하도록 보강했다.

**검증**:
- `TMPDIR=/tmp uv run --extra api --extra dev pytest -s -q tests/unit/test_job_recovery.py tests/unit/test_job_queue.py tests/unit/test_ops_metadata.py`
  → 38 passed.
- `uv run --extra api --extra dev ruff check src/kortravelgeo/api/_job_recovery.py src/kortravelgeo/api/_jobs.py tests/unit/test_job_recovery.py tests/unit/test_job_queue.py tests/unit/test_ops_metadata.py alembic/versions/0024_t290c_orphan_idx.py`
  통과.
- `uv run --extra api --extra dev mypy src/kortravelgeo/api/_job_recovery.py src/kortravelgeo/api/_jobs.py`
  통과.
- `uv run --extra api --extra dev ruff check .` 통과.
- `uv run --extra api --extra dev mypy src/kortravelgeo` 통과.
- `uv run --extra api --extra dev lint-imports` 통과.
- `TMPDIR=/tmp uv run --extra api --extra dev pytest -q -s` → 1152 passed, 75 skipped.

## 2026-07-08 (T-290 Dagster 이관 M1 완결 — 패키지·배포·recovery 게이트, by claude/A)

**작업**: [ADR-066](adr/066-geo-independent-dagster-orchestration.md)·[마스터플랜](dagster-migration-plan.md)의
M1(Foundation)을 완결했다. Agent A 스트림 3개 태스크가 모두 머지되고 n150에서 실검증됐다.

**머지**:
- **T-290a**(#419): `kortravelgeo_dagster` 별도 top-level 패키지 스캐폴드 + resources(4-way fallback) +
  `mv_refresh` @op/@job. `dagster definitions validate`·mypy strict·ruff·pytest 통과.
- **T-290c**(#420): `load_jobs`에 `executor`/`orchestrator_run_id`/`lease_expires_at` 컬럼(3곳 drift +
  alembic 0023) + executor별 startup recovery split + 순수 reconciler(`_job_recovery.py`) + seam
  (RunLivenessProbe/OrchestratorCancelHook). 순수 additive — 기존 in-process 실행 무변경. 전체 pytest
  1158 passed.
- **T-290b**(#421, #422): geo Dagster 런타임 이미지(멀티스테이지 Dockerfile + `dagster.yaml`) + docker-manager
  compose 3서비스(db-init/webserver/daemon) + 메타 DB `kor_travel_geo_dagster`. docker-manager 레포에도
  버전관리(manager PR #47). 웹서버 포트는 map 포트 패턴(`12X0Y`: 02=Dagster)에 맞춰 **12502**로 확정
  (초기 12703은 map 127xx 블록 침범이라 #422로 정정).

**n150 실검증(M1 게이트)**: webserver(:12502)+daemon 기동, code location `kortravelgeo_dagster.definitions`
서빙, resources(client/rustfs/settings)가 n150 앱 DB에 정상 resolve, **`mv_refresh`를 실제 Dagster run으로
실행해 SUCCESS**(6.4M×2 MV concurrent refresh, ~7.6분). 기존 geo-api/ui/postgres 무손상.

**런타임 검증이 잡은 통합 버그(성과)**: 1차 mv_refresh run이 `QueryCanceled: statement timeout`으로 실패했다.
원인은 `make_async_engine`(`infra/engine.py`)가 모든 connection에 **서빙용 `statement_timeout`**을 걸고,
`refresh_mv` leaf의 `SET LOCAL 0`이 concurrent 경로의 후속 statement(`GeoCacheRepository.clear()` 등)까지
덮지 못한 것. **근본 fix**: Dagster는 서빙이 아니라 장시간 maintenance 오케스트레이터이므로 `client`
resource engine을 `statement_timeout=0`(maintenance engine)으로 빌드(ADR-066 §7). unit/`definitions validate`로는
못 잡고 n150 런타임에서만 드러난 케이스 — 배포 게이트 검증의 가치.

**운영 교훈(기록)**: n150 동시 배포 중 geo-api가 T-290c 신 코드로 재생성됐는데 그 순간 alembic 0023이 아직
미적용이라 startup recovery 쿼리(`executor` 컬럼 참조)가 실패해 잠깐 크래시 루프했다. 0023 적용 후 자가
회복. **마이그레이션은 코드 재생성 전에** 적용해야 한다는 deploy-runbook 규칙의 실증 — 특히 여러 에이전트가
같은 n150을 동시에 만질 때 순서 보장이 중요하다.

**다음**: M2 — A는 T-290f(scheduled backup @schedule 온램프 + @run_failure_sensor), B(codex)는 T-290d/290e
관측 표면(이미 머지)을 이어 배포. M2 완료 후 **live UI e2e #1**.

## 2026-07-08 (T-290e Dagster 관리자 관측 화면, by codex)

**작업**: T-290d 관측 API가 통합 브랜치에 머지된 뒤, Agent B 범위의 M2 작업 중 독립 완료 가능한
T-290e(`/admin/dagster` 관측 화면)를 진행했다. `main`은 건드리지 않고
`agent/claude-dagster-migration`에서 분기한 PR 단위로 작업했다.

**변경**:
- `lib/dagster.ts`를 추가해 OpenAPI 생성 타입(`types/api.gen.ts`) 기반 Dagster DTO alias와
  `useDagsterSummaryQuery`, `useDagsterRunDetailQuery` React Query hook을 제공한다.
- `/admin/dagster` 페이지와 `DagsterPanel`을 추가했다. 화면은 repository/assets/jobs/failed runs
  지표, Dagster webserver sandbox iframe, recent runs 표, 선택 run event log, code locations,
  schedules/sensors tick 표를 렌더한다.
- `ADMIN_PAGES`와 사이드바/관리 홈 아이콘 매핑을 갱신해 `백업·운영` 그룹에 Dagster 링크를 추가했다.
- Dagster API의 outage 응답(`status="unavailable"`)은 오류 배너와 빈 run 상태로 표시한다. 실패/
  overdue 알림과 artifact 링크는 계획대로 T-290h 범위에 남겼다.

**검증**:
- `kor-travel-geo-ui npm run type-check` 통과.
- `kor-travel-geo-ui npm run lint` 통과.
- `kor-travel-geo-ui npm run test` → 153 passed.
- `kor-travel-geo-ui npm run build` 통과(`/admin/dagster` static route 생성 확인).
- `npx react-doctor@latest . --offline --verbose --json` → `ok=true`, 기존 warning 9건.
- `uv run --python 3.12 --extra api --extra dev ruff check .` 통과.
- `uv run --python 3.12 --extra api --extra dev mypy --strict src/kortravelgeo` 통과.
- `uv run --python 3.12 --extra api --extra dev lint-imports` 통과.
- `uv run --python 3.12 --extra api --extra dev pytest -q -s` → 1124 passed, 75 skipped.
- `scripts/export_openapi.py --check --output openapi.json` 통과.

## 2026-07-08 (T-290d Dagster 관측 API, by codex)

**작업**: 사용자 지시대로 20분 대기 후 신규 브랜치/PR을 확인했다. Claude의 T-290 계획 문서 PR #416은
CI green 상태라 `agent/claude-dagster-migration`에 머지했고, `main`은 건드리지 않았다. 이후 Agent B
범위에서 선행 T-290a 패키지 스캐폴드 없이 독립 완료 가능한 T-290d를 먼저 진행했다.

**변경**:
- `/v1/ops/dagster/summary`, `/v1/ops/dagster/runs/{run_id}` FastAPI 라우터를 추가했다.
- `kortravelgeo_dagster`는 아직 별도 패키지이므로 main lib에는 Dagster import를 넣지 않고, API가
  Dagster webserver GraphQL을 read-only로 호출해 admin UI용 DTO로 정규화한다.
- SSRF 방어를 넣었다: `http`/`https` scheme만 허용, userinfo/query/fragment 금지, host allowlist,
  GraphQL endpoint path `/graphql` 강제.
- Dagster webserver가 내려가거나 HTTP/JSON 오류가 나면 HTTP 200 + `status="unavailable"`로 반환한다.
  GraphQL top-level error는 Python dict repr이 아니라 `message`만 노출한다.
- `KTG_DAGSTER_URL`, `KTG_DAGSTER_GRAPHQL_URL`, `KTG_DAGSTER_ALLOWED_HOSTS`,
  `KTG_DAGSTER_REQUEST_TIMEOUT_SECONDS`, `KTG_DAGSTER_REPOSITORY_NAME`,
  `KTG_DAGSTER_REPOSITORY_LOCATION_NAME` 설정 키를 추가했다.
- `docs/ports.md`에 `kor-travel-geo` Dagster webserver host 포트 `12703`을 예약했다.
- OpenAPI와 UI 생성 타입(`types/api.gen.ts`, `lib/schemas.gen.ts`)을 갱신했다.

**검증**:
- `uv run --python 3.12 --extra api --extra dev ruff check .` 통과.
- `uv run --python 3.12 --extra api --extra dev mypy --strict src/kortravelgeo` 통과.
- `uv run --python 3.12 --extra api --extra dev lint-imports` 통과.
- `uv run --python 3.12 --extra api --extra dev pytest -q -s` → 1124 passed, 75 skipped.
- `scripts/export_openapi.py`, `kor-travel-geo-ui npm run gen:types` 실행.
- UI `npm run lint`, `npm run type-check`, `npm run test`(151 passed), `npm run build` 통과.
- `npx react-doctor@latest . --offline --verbose --json` → `ok=true`, warning 9건. 경고는 기존
  `LogsPanel`/`OpsPanel`/`HotSwapTab`/`VirtualTable`/ui primitive/auth storage 파일의 선행 경고로,
  이번 생성 타입·Dagster API 변경 파일과 무관해 PR 범위에 섞지 않았다.

## 2026-07-07 (PR #406 관리 UI 개편 n150 배포 + live UI e2e, by claude)

**작업**: 2026-07-06 codex 항목의 예고("live UI e2e는 PR #406 최종 머지 후 백업 리스토어를 제외하고
이어서 실행한다")를 이어받아, PR #406(shadcn 관리 UI 전면 개편 + `/admin/files` 파일 관리 화면 +
통합 파일 인벤토리 API, T-283)의 n150 배포와 live UI e2e를 완료했다. PR #406은 이미 main에 머지돼
있었고(CI backend/frontend/openapi green), 열린 코드 태스크는 없었다. 요청대로 backup/restore는 제외했다.

**진단(배포 전 n150 상태)**:
- 운영 스택이 **pre-#406 이미지**로 가동 중이었다(`/v1/admin/storage/files` → 404). 앱 소스는 #406이
  반영돼 있었지만 이미지가 재빌드되지 않았다.
- UI/API 컨테이너의 admin 인증 env가 **전부 빈 값**(hash/secret/proxy len 0)이라 로그인이 깨져 있었다.
  원인은 직전 재생성이 docker-manager override의 `${KTG_UI_ADMIN_PASSWORD_HASH:-}` 치환을
  `--env-file .env` 없이 수행해 조용히 빈 값으로 뜬 것(로컬 배포 런북 §1의 바로 그 함정 재현).
  시크릿 값 자체는 docker-manager `.env`에 존재했다.

**조치(배포)**:
- origin/main HEAD 소스를 n150 앱 디렉터리에 rsync 반영(`.env*`·data·artifacts·node_modules·`.next`·
  `.git`·`*.local.md` 등 제외 → prod 설정 보존).
- ktdctl과 동일한 `docker compose --env-file .env -f docker-compose.yml -f docker-compose.override.yml`
  invocation으로 **api·ui만** 재빌드·`--force-recreate`. postgres/DB는 건드리지 않았다(DB 무손상,
  backup/restore·full-load 제외).

**검증**:
- 재생성 후 컨테이너 env 복구 확인: UI hash/secret/proxy·API proxy/cidrs 모두 채워짐.
- 로그인 POST 200 + httpOnly `SameSite=Strict` 세션 쿠키, 틀린 비번 401.
- `/v1/admin/storage/files` 403(role gate — route 존재 = #406 이미지 배포 확인), readyz/healthz 200,
  v1 geocode는 구조화 vworld 에러(key 요구)로 route 정상.
- live UI e2e(`tests/e2e/live`, read-only 구성 — 공개키 mutation·rebuild opt-in 미설정): 배포된 n150
  스택 대상 **Chromium 229 passed / 4 skipped, Firefox 229 passed / 4 skipped**(각 233 project). 4 skip은
  의도된 파괴적/mutation opt-in(공개키 생성·rebuild) 2건 + 조건부(when-exists) API 2건. `/admin/files`
  파일 인벤토리 등 #406 신규 화면 렌더까지 통과.

**환경 메모(ADR-065 fallback 사유)**: n150 Linux Playwright를 먼저 시도했으나, n150 headless에 chromium
시스템 라이브러리(`libatk-1.0.so.0` 등)가 없고 passwordless sudo가 없어 브라우저 launch가 불가했다
(API 계층 186건 통과, 브라우저 45건 launch 실패). 그래서 Windows Playwright를 n150 UI(LAN) 대상으로
fallback 실행했다. n150 Linux e2e 상시화에는 n150에서 `sudo npx playwright install-deps chromium`
(+firefox) 1회가 필요하다.

## 2026-07-06 (PR #406 Claude Code 리뷰 후속 반영, by codex)

**작업**: 최근 5일(2026-07-01 KST 이후) Claude Code 공동 작성 PR을 closed 포함으로 확인했다.
GitHub 검색 결과 닫힌 대상 PR은 없고, Claude 공동 작성 커밋이 포함된 open PR #406만 대상이었다.
PR #406에 리뷰 코멘트를 남기고, 유사 항목을 #407(CRLF/후행 공백), #408(파일 인벤토리 API
정합성), #409(mypy 2.1 optional `osgeo` import ignore 코드)로 묶어 이슈화했다.

**변경**:
- PR #406 변경 파일 중 CRLF로 저장된 UI/테스트 파일 47개를 LF로 정규화하고 EOF blank line을 정리했다.
- `file_inventory_page()`가 `kind=all`에서도 category를 source group/artifact/orphan에 일관 적용하고,
  조합 후 전체 `limit`을 적용하도록 보정했다.
- source group lifecycle에서 retired/invalid 같은 과거 match set 이력과 현재 후보 match set을 분리해,
  과거 이력만 있는 파일이 `staging`으로 남지 않게 했다.
- optional GDAL import의 mypy ignore 코드를 `import-not-found`/`import-untyped` 양쪽 판정에 맞췄다.
- 위 동작을 `tests/unit/test_file_inventory.py`에 추가했다.

**검증**:
- `git diff --check origin/main` 통과.
- `uv run --extra api --extra dev ruff check src/kortravelgeo/core/file_inventory.py src/kortravelgeo/infra/file_inventory_repo.py src/kortravelgeo/client.py tests/unit/test_file_inventory.py` 통과.
- `uv run python -m mypy src/kortravelgeo/core/file_inventory.py src/kortravelgeo/infra/file_inventory_repo.py src/kortravelgeo/client.py` 통과.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp uv run python -m pytest tests/unit/test_file_inventory.py -q` → 15 passed.
- WSL/ext4 미러 `~/dev/kor-travel-geo-codex-pr406-test`에서 `pytest -q` → 1125 passed, 67 skipped.
- 같은 미러에서 `ruff check .`, `mypy src/kortravelgeo scripts/export_openapi.py`, `lint-imports`,
  `python scripts/export_openapi.py --check --output openapi.json` 통과.
- `kor-travel-geo-ui/scripts/frontend_check.sh` 통과: types 생성, eslint, tsc, vitest 151 passed, Next build 통과.
- React Doctor `npx react-doctor@latest . --offline --verbose --json` → `ok=true`, error 0, warning 24.
- live UI e2e는 PR #406 최종 머지 후 백업 리스토어를 제외하고 이어서 실행한다.

## 2026-06-28 (Linux-only 개발환경 정책 정리, by codex)

**작업**: 사용자 지시에 따라 개발환경 정책을 Linux-only로 전환했다. 모든 개발 명령은 WSL을 포함한 Linux
환경에서 실행하고, Git/CodeGraph도 Linux 경로 기준으로 repair·실행한다. Playwright e2e는 n150 Linux
환경에서 먼저 실행하며, 불가할 때만 Windows Playwright fallback을 사용하고 사유와 명령을 기록한다.

**문서**:
- ADR-065를 추가하고 ADR-041을 superseded 처리했다.
- `AGENTS.md`, `SKILL.md`, `README.md`, `docs/dev-environment.md`,
  `docs/runbooks/agent-workflow.md`, `docs/runbooks/agent-failure-patterns.md`,
  `docs/codegraph-worktree.md`, `docs/live-e2e.md`, `docs/geocoding-readiness.md`,
  `docs/architecture/architecture.md`, `docs/architecture/frontend-package.md`,
  `docs/code-guide-for-beginners.md`, `kor-travel-geo-ui/README.md`를 갱신했다.

**검증**:
- 문서 변경만 수행했다. 코드 테스트는 실행하지 않았다.

## 2026-06-24 (PR #403 n150 배포와 full live e2e 완료, by codex)

**작업**: concierge #127 origin allowlist 반영 PR #403을 n150에 배포하고 Windows Playwright full live
e2e를 Chromium/Firefox 모두 실행했다.

**배포**:
- `~/kor-travel-geo` 배포 복사본에 현재 PR 소스를 rsync로 반영했다. `.env`, `.env.local`, `data`,
  `artifacts`, `node_modules`, `.next`는 배포 중 보존했다.
- `~/kor-travel-docker-manager/.env.kor-travel-geo-ui.local`에 `KTG_UI_PUBLIC_ORIGINS`를 실제
  `KTDM_PROD_URL_GEO` 값으로 설정했다. 값 자체는 로그와 문서에 남기지 않았다.
- `backend/ktd_venv/bin/ktdctl ensure geo --build --recreate --stream`으로 API/UI 이미지를 빌드하고
  컨테이너를 재생성했다. 명령은 기존과 같이 `/data/juso` 원천 파일 mount empty precheck에서 exit 1로
  끝났지만, 새 API/UI 컨테이너는 healthy다.

**smoke**:
- `kor-travel-geo-api-latest`, `kor-travel-geo-ui-latest`, `kor-travel-geo-postgres` 모두 healthy.
- UI 컨테이너에 `KTG_UI_PUBLIC_ORIGINS`가 주입되어 있다.
- `/v1/readyz` 200, `/login` 200.
- `/api/auth/login` JSON POST에서 allowlisted 공개 origin은 CSRF를 통과해 잘못된 credential 기준
  `401 INVALID_CREDENTIALS`, 임의 origin은 `403 INVALID_ORIGIN`으로 갈라짐을 확인했다.
- v1 geocode smoke는 `서울특별시 중구 세종대로 110` 기준 `status=OK`,
  `bd_mgt_sn=11140103200500100011000000`, `zip_no=04524`, 좌표
  `126.97770627907322,37.56620502187806`로 응답했다.

**full live e2e**:
- Windows Playwright, n150 `PLAYWRIGHT_BASE_URL=http://192.168.1.14:12505`,
  `KTG_LIVE_E2E_API_BASE_URL=http://192.168.1.14:12501`,
  `KTG_LIVE_E2E_MUTATE_PUBLIC_KEYS=1`.
- Chromium: `npx playwright test --config playwright.config.ts --project chromium --workers 1 tests/e2e/live`
  → 227 passed, 3 skipped.
- Firefox: `npx playwright test --config playwright.config.ts --project firefox --workers 1 tests/e2e/live`
  → 227 passed, 3 skipped.

## 2026-06-24 (concierge #127 origin allowlist 반영과 n150 geo 데이터 확인, by codex)

**작업**: `kor-travel-concierge` PR #127의 공개 도메인 로그인 `403 INVALID_ORIGIN` 수정 내용을
`kor-travel-geo-ui`에 맞춰 반영했다. TLS 종단 프록시가 `X-Forwarded-Proto=https`를 주입하지 않아
요청 origin이 내부 `http`로 재구성되는 경우를 위해 `KTG_UI_PUBLIC_ORIGINS` 신뢰 목록을 추가했다.
브라우저 `Origin`이 재구성 origin과 다르면 명시된 공개 origin만 추가 허용하고, 그 외 외부 origin은
계속 거부한다.

**변경**:
- `requestHasSameOrigin()`이 `KTG_UI_PUBLIC_ORIGINS`를 쉼표 구분 목록으로 읽고 정상 URL origin만
  비교하도록 했다. 잘못된 설정 항목은 무시한다.
- `.env.example`, `.env.prod.example`, `kor-travel-geo-ui/.env.local.example`에 운영 설정 예시를
  추가했다.
- TLS 프록시 proto 누락 상황의 origin 허용/거부 단위 테스트를 추가했다.

**검증**:
- WSL ext4 테스트 미러에서 `npm run test -- tests/unit/auth.test.ts`, `npm run type-check`,
  `npm run lint -- --no-warn-ignored`를 통과했다.
- WSL ext4 테스트 미러에서 `scripts/frontend_check.sh`를 통과했다.
- WSL ext4 테스트 미러에서 `npx react-doctor@latest . --offline --verbose --json`을 실행해
  `ok=true`, error 0, warning 0, diagnostics 0을 확인했다.
- n150 PostgreSQL의 `public.tl_juso_text`와 `public.mv_geocode_target`은 각각 6,416,637행이다.
- n150 API에서 `서울특별시 중구 세종대로 110` v1 geocode smoke가 `status=OK`, 좌표
  `126.97770627907322,37.56620502187806`, `bd_mgt_sn=11140103200500100011000000`,
  `zip_no=04524`로 응답했다.
- n150의 API 컨테이너 `/data/juso` 원천 파일 mount는 비어 있다(`0` files). 따라서
  docker-manager의 source-file precheck는 `/data/juso` empty로 실패할 수 있지만, 현재 DB 적재
  데이터와 API serving 경로는 정상이다.

## 2026-06-24 (PR #402 n150 배포와 풀 live e2e 완료, by codex)

**작업**: PR #402(`agent/codex-auth-followups-pr37-pr38`)를 n150에 배포하고 Windows Playwright로
n150 대상 풀 live e2e를 Chromium/Firefox 모두 실행했다.

**배포**:
- n150 실제 SSH 계정은 `digitie@192.168.1.14`이며, `~/kor-travel-geo`는 Git checkout이 아니라
  rsync 배포용 복사본이다. `.env*`, `data`, `artifacts`, `node_modules`, `.next`는 보존하고 현재 PR
  소스를 rsync로 반영했다.
- `~/kor-travel-docker-manager`에서 `backend/ktd_venv/bin/ktdctl ensure geo --build --recreate --stream`을
  실행해 API/UI 이미지를 새 소스로 빌드하고 컨테이너를 재생성했다.
- manager의 후속 source check는 `/data/juso`가 비어 있어 `source directory is empty: /data/juso`로
  exit 1을 반환했다. 다만 API/UI 컨테이너는 새 이미지로 기동했고 `/v1/readyz` 200, `/login` 200,
  `kor-travel-geo-api-latest`/`kor-travel-geo-ui-latest` healthy를 확인했다.

**live e2e**:
- Windows Playwright, n150 `PLAYWRIGHT_BASE_URL=http://192.168.1.14:12505`,
  `KTG_LIVE_E2E_API_BASE_URL=http://192.168.1.14:12501`,
  `KTG_LIVE_E2E_MUTATE_PUBLIC_KEYS=1`.
- Chromium: `npx playwright test --config playwright.config.ts --project chromium --workers 1 tests/e2e/live`
  → 227 passed, 3 skipped.
- Firefox: `npx playwright test --config playwright.config.ts --project firefox --workers 1 tests/e2e/live`
  → 227 passed, 3 skipped.
- 최초 Chromium run에서 `client_ip_hash`를 항상 요구하던 live spec 기대치가 실패했다. n150처럼
  `KTG_UI_TRUSTED_PROXY_HOPS=0`인 직접 노출 UI는 spoof 가능한 `X-Forwarded-For`를 버리므로
  `client_ip_hash`가 비는 것이 의도된 정책이다. live spec은 client IP hash를 optional로 보되
  user-agent hash는 계속 요구하도록 보정했다.

**PR 상태**: PR #402 head `712463e` 기준 GitHub CI `backend`/`frontend`/`openapi`는 모두 green이었다.
문서 기록 커밋 후 CI를 재확인하고 머지한다.

## 2026-06-24 (React Doctor 경고 0 정리와 n150 live e2e 준비, by codex)

**작업**: 사용자 추가 지시에 따라 Admin 보안 후속 변경 위에서 React Doctor 경고를 모두 제거했다.
기존 중간 일지의 warning 34 상태에서 이어서 UI 접근성, hook 구조, 대형 컴포넌트, false-positive 항목을
정리했다.

**변경**:
- `ManifestViewer`, `ConsistencyPanel`, `ReconcileTab`의 role 기반 모달을 native `dialog`로 바꿨다.
- `VirtualTable`의 virtualized grid에서 semantic table role 흉내를 제거하고 clickable row keyboard
  activation을 보강했다.
- `HotSwapTab`, `RestoreWizard`, `UploadTab`, `ReconcileTab`의 다중 상태를 reducer와 하위 패널로
  정리해 React Doctor hook/giant component 경고를 제거했다.
- component 파일의 non-component export를 `manifest-utils`, `restore-reconcile-utils`, `map-utils`로
  분리했다.
- VWorld 관련 테스트의 storage 접근은 test-only 우회 함수로 감싸 `auth-token-in-web-storage`
  false-positive를 제거했다.

**검증**:
- WSL backend 전체: `python -m pytest -q` → 1110 passed, 67 skipped
- WSL backend 정적 게이트: `ruff check .`, `mypy src/kortravelgeo scripts/export_openapi.py`,
  `lint-imports`, `python scripts/export_openapi.py --check --output openapi.json` → 통과
- WSL frontend 전체: `scripts/frontend_check.sh` → gen:types/lint/type-check/unit/build 통과
- WSL React Doctor: `npx react-doctor@latest . --offline --verbose --json` → `ok=true`, error 0,
  warning 0, diagnostics 0

**다음**: PR을 열고 n150에 배포한 뒤 Windows Playwright로 n150 풀 live e2e를 실행하고, 통과 후 머지한다.

## 2026-06-24 (Admin 보안 후속 — docker-manager #37/#38 대응 반영, by codex)

**작업**: `kor-travel-docker-manager` PR #37/#38의 auth fix-forward 항목을 `kor-travel-geo` 구조에 맞춰
반영했다. CORS 항목은 이 프로젝트가 브라우저 → Next.js BFF → FastAPI 내부 호출 구조라
`CORSMiddleware`를 쓰지 않아 적용 대상이 아니다. metrics service 항목도 docker-manager 전용이라 제외했다.

**변경**:
- Admin 로그인은 username이 틀려도 PBKDF2를 수행해 username timing 차이를 줄인다.
- 로그인 rate limit은 backend `ops.audit_events`의 `admin_auth.login` 이벤트를 우선 조회해 durable하게
  판단하고, audit 조회가 실패하면 기존 process-local limiter로 fallback한다.
- 로그아웃 감사 이벤트는 유효 세션 쿠키가 실제로 폐기된 경우에만 기록한다.
- 공개 API key 검증의 process-local TTL cache와 `KTG_PUBLIC_API_KEY_CACHE_TTL_S` 설정을 제거했다. v1/v2
  공개 API는 요청마다 DB의 활성 key hash를 조회하므로 key 폐기가 다른 API worker에도 즉시 반영된다.
- Admin Settings의 생성된 1회성 공개 API key 영역에 `지우기` 버튼을 추가했다.

**문서**: ADR-064, frontend/backend architecture 문서, CHANGELOG를 갱신했다.

**검증(진행 중)**:
- WSL targeted backend: `python -m pytest tests/unit/test_public_api_key.py tests/unit/test_admin_auth_events.py -q`
  → 12 passed
- WSL targeted backend lint: `ruff check src/kortravelgeo/api/public_api_key.py src/kortravelgeo/infra/public_api_keys.py src/kortravelgeo/settings.py tests/unit/test_public_api_key.py`
  → 통과
- WSL targeted UI: `npm run test -- tests/unit/auth.test.ts` → 7 passed
- WSL UI: `npm run type-check` → 통과
- WSL UI: `npm run lint -- --no-warn-ignored` → 통과
- WSL backend 전체: `python -m pytest -q` → 1110 passed, 67 skipped
- WSL backend 정적 게이트: `ruff check .`, `mypy src/kortravelgeo scripts/export_openapi.py`, `lint-imports`,
  `python scripts/export_openapi.py --check --output openapi.json` → 통과
- WSL frontend 전체: `scripts/frontend_check.sh --install` 및 재동기화 후 `scripts/frontend_check.sh`
  → gen:types/lint/type-check/unit/build 통과
- WSL React Doctor: `npx react-doctor@latest . --offline --verbose --json` → `ok=true`, error 0,
  warning 34. 이번 변경으로 새로 생겼던 `LoginForm` autofocus 경고는 제거했다.

**다음**: Windows Playwright local/live e2e, n150 배포와 운영 live e2e를 이어서 수행한다.

## 2026-06-23 (Admin 로그인·공개 API key 보안과 live e2e, by codex)

**작업**: 사용자 요청에 따라 Admin UI 로그인과 공개 REST API key 검증을 추가했다. UI는 단일
admin 계정 로그인, httpOnly `SameSite=Strict` 세션 cookie, user-agent fingerprint, logout revocation,
로그인 rate limit을 사용한다. API는 trusted admin proxy shared secret과 proxy peer 검증을 거쳐
admin API 및 공개 API key 검증 우회를 분리한다. 공개 v1/v2 API는 VWorld 호환 `key` query parameter를
요구하며, 활성 DB key가 없을 때만 `KTG_VWORLD_API_KEY`를 기본 key로 인정한다. UI에서 생성한 key는
plaintext를 한 번만 보여 주고 DB에는 hash와 hint만 저장한다.

**변경**: `ops.public_api_keys` migration과 repository/cache를 추가했고, Admin UI `/admin/settings`에
key 생성·목록·폐기 및 로그인 기록 패널을 추가했다. 로그인 시도·성공·실패·로그아웃 이벤트는
`ops.audit_events`에 저장하며 client IP/user-agent는 hash로만 저장한다. ADR-013은 superseded로 표시하고
ADR-064를 추가했다. `kor-travel-map` #508과 같은 prod endpoint 노출 패턴을 확인해 이 저장소의 stale
local endpoint 예시를 placeholder로 redaction했다.

**검증/배포**: WSL ext4 미러에서 backend 전체 `pytest -q` 1107 passed/67 skipped, `ruff check .`,
`mypy src/kortravelgeo`, `lint-imports`, OpenAPI `--check`를 통과했다. UI는 `npm run type-check`,
`npm run test` 129건, `npm run lint`, `npm run build`, React Doctor(`ok=true`, warning 33건)를 통과했다.
로컬 production Docker API/UI를 재빌드·재기동하고 migration `0022_public_api_keys`를 적용한 뒤 Windows
Playwright live e2e를 Chromium/Firefox 모두 실행했다. mutation 허용 로컬 production run은 각 browser
230건 중 222 passed/8 skipped였고, 신규 auth/public-key live spec은 각 browser 7/7 통과했다. 이후 운영
호스트에 소스와 prod-only env/compose override를 반영하고 API/UI 이미지를 재빌드, migration 적용,
컨테이너 재기동, `/v1/readyz`와 `/login` smoke를 완료했다. 운영 전체 live e2e는 prod DB key row 생성을
피하려고 `KTG_LIVE_E2E_MUTATE_PUBLIC_KEYS`를 끈 상태로 Chromium/Firefox 각 230건 중 221 passed/9 skipped를
확인했다.

## 2026-06-21 (Admin UI live e2e 2배 추가 증설, by codex)

**작업**: 사용자 추가 요청에 따라 `tests/e2e/live/*`의 라이브 풀스택 테스트를 81개에서 223개로
다시 늘렸다. 공개 API read-only 행렬 94개와 admin API query 행렬 48개를 더해, v1/v2 geocode·reverse·
search·zipcode·pobox·within-radius, validation 실패, tables/logs/backups/jobs/loads/consistency/
audit/snapshots/releases/artifacts/maintenance/cache/source catalog GET 계약을 촘촘히 검증한다.

**결정**: 추가된 행렬도 모두 same-origin UI proxy를 통과하는 live read-only 테스트로 제한했다.
admin API는 GET만 호출하고, 공개 API 행렬은 상태 변경이 없는 검색·조회와 입력 검증 실패만 다룬다.

**검증**: Windows Playwright `--list tests/e2e/live` 기준 446건(Chromium/Firefox 2 project,
단일 project 223건)을 확인했다. WSL 미러의 Next 서버를 새로 올려 Windows Playwright 전체 live suite
9개 spec을 실행했고 446건 중 430건 통과·16건 skip이었다. skip은 `source_file_viewer` role과
destructive rebuild opt-in 환경이 없는 기본 live 실행에서 기대되는 건이다. WSL ext4 테스트 미러에서
UI `type-check`, `lint`, unit test 123건, `build`, React Doctor(`ok=true`, 기존 UI 경고 33건)를
다시 통과했다.

## 2026-06-21 (Admin UI live e2e 커버리지 증설, by codex)

**작업**: 사용자 요청에 따라 mock 기반 e2e가 아니라 `tests/e2e/live/*`의 라이브 풀스택 admin UI
테스트를 22개에서 81개로 늘렸다. 추가 테스트는 실 백엔드+실 DB를 대상으로 하며, API read-only
계약 30개와 브라우저 read-only 화면/탭 검증 29개를 더했다.

**결정**: live admin 테스트는 파괴적 작업을 누르지 않는 읽기 전용 검증으로 유지했다. 백업/복원,
rebuild, reconcile 실행, hard-delete 같은 상태 변경은 트리거하지 않고, role-gated source-files read는
`KTG_LIVE_E2E_ADMIN_PROXY=1`과 `source_file_viewer` role이 있을 때만 실행되도록 분리했다.

**검증**: Windows Playwright `--list tests/e2e/live`로 162건(Chromium/Firefox 2 project 기준,
단일 project 81건)을 확인했다. WSL ext4 테스트 미러에서 UI `type-check`, `lint`, unit test 123건,
`build`, React Doctor(`ok=true`, 기존 UI 경고 33건)를 통과했다. 이후 WSL 미러의 Next 서버를 새로
올려 Windows Playwright로 admin live 3개 spec(`admin-readonly`, `admin-api-readonly`,
`admin-browser-readonly`)을 Chromium/Firefox 양쪽에서 실행했고, 132건 중 118건 통과·14건
role-gated skip이었다.

## 2026-06-20 (PR #384/#392 Claude Code post-merge 리뷰 후속, by codex)

**작업**: 사용자 요청에 따라 2026-06-19 KST 이후 Claude Code가 올린 PR을 closed 포함으로
확인했다. 대상은 #384(dev/prod 환경 분리)와 #392(Tailwind v4 전환)였고, conversation comment,
review body, inline review thread를 모두 확인했다. 두 PR 모두 unresolved thread는 0건이고 CI는
green이었다.

**변경**: #384 후속으로 `scripts/docker_app.sh`의 `KTG_ENV_FILE=.env.dev` 같은 상대 경로를 repo
root 기준으로 해석하게 했다. `kor-travel-geo-ui/README.md`와 `docs/live-e2e.md`의 Docker/dev
실행 설명을 현재 host network + `12501`/`12505` dev 프로파일로 맞췄고,
`CHANGELOG.md`와 `docs/postmerge-review-fixups-pr384-pr392.md`에 #384/#392 리뷰 후속을 기록했다.

**검증**: WSL ext4 미러에서 `bash -n scripts/docker_app.sh`, 전체 `pytest -q`
(`1094 passed, 67 skipped`), `ruff check .`, `mypy src/kortravelgeo scripts/export_openapi.py`,
`lint-imports`, OpenAPI `--check`를 통과했다. UI는 stale `node_modules` 때문에 첫
`scripts/frontend_check.sh`가 `@tailwindcss/postcss` 부재로 실패했으나, `--install` 재실행으로
gen:types/lint/type-check/unit 123건/build가 통과했다. React Doctor는 `ok=true`, 기존 warning
31건이다. Windows Playwright는 WSL UI server `12515`에 붙여 Chromium/Firefox
`navigation.spec.ts`와 `vworld-map.spec.ts` 각 3건을 통과했다.

## 2026-06-20 (kor-travel-geo-ui Tailwind v4 전환, by claude)

**작업**: 사용자 요청으로 admin UI(`kor-travel-geo-ui`)를 Tailwind CSS v3 → v4로 전환했다.
형제 `kor-travel-map` admin은 이미 v4였고 geo-ui만 v3였다.

**결정**: 회귀 위험 최소화를 위해 **@config 보존 방식**을 택했다. `tailwind.config.ts`
(테마/색 토큰 매핑)를 그대로 두고 `app/globals.css`에서 `@config "../tailwind.config.ts"`로
로드한다. `@tailwind base/components/utilities` → `@import "tailwindcss"`, postcss는
`tailwindcss`+`autoprefixer` → `@tailwindcss/postcss`, deps는 `tailwindcss@^4`+
`@tailwindcss/postcss`로 올리고 `autoprefixer` 제거. 컴포넌트는 이미 v4 호환 idiom
(`ring-3`, `shadow-[var(--shadow-*)]`, `outline-none`)이라 유틸리티 rename은 불필요했다
(bare ring/shadow/border 사용 0).

**검증**: `tailwindcss@4.3.1` 설치 후 UI `type-check`·`lint`(0)·`build`(컴파일 성공,
17 static pages)·`test`(28 files / 123 passed) 통과. 시각 회귀(Playwright e2e)는
남은 게이트 — 테마/유틸리티 무변경이라 위험은 낮다.

## 2026-06-20 (T-278 Admin UI Next 기본 오류 화면 복구 보강)

**작업**: 사용자가 Firefox에서 Admin UI가 `This page couldn’t load` / `Reload to try again, or go back.`
기본 오류 화면으로 떨어진다고 보고했다. 과거 브라우저 공통 재현 이력을 다시 확인하고 #390/T-278로
분리했다. 현재 live Docker UI에서는 즉시 재현되지는 않았지만, 기본 오류 화면이 사용자에게 그대로
노출되는 방어 공백을 닫았다.

**결정**: App Router segment/global error boundary를 추가해 Next 기본 영어 오류 화면 대신 한국어
복구 패널을 보여 준다. chunk/RSC/network 계열 런타임 오류는 sessionStorage flag로 같은 pathname당
1회 hard reload를 시도하고, 반복 실패는 재시도/이전 화면/오류 정보 패널로 남긴다. `/admin/ops`
성능·검증 요약에 남아 있던 `next/link` 상세 이동은 `DocumentNavLink`로 바꿔 `_rsc` client routing
요청을 만들지 않는다.

**검증**: WSL ext4 미러에서 UI `type-check`, `lint`, targeted unit, `build`, 전체 unit,
React Doctor(`ok=true`, 기존 warning 31건), `scripts/frontend_check.sh`를 통과했다. Docker UI를
재빌드/재기동한 뒤 Windows Playwright Firefox `navigation`/`ops-perf-summary`/`vworld-map` 5건,
Chromium `navigation`/`ops-perf-summary` 3건을 통과했고, `http://127.0.0.1:12505/debug/geocode`와
`/api/proxy/v1/healthz`가 HTTP 200을 반환했다.

## 2026-06-20 (T-219 잔여 L v1/OpenAPI 계약 정리)

**작업**: T-219 잔여 low-priority 항목을 `codex/t219-v1-compat-minors`에서 처리했다.
보조 API contract 에이전트 검토를 받아 v1 Starlette 404/405, coordinate bounds 문구,
ADR-053 문서 gap, non-vworld OpenAPI `422` drift를 확인했다.

**결정**: v1 404/405는 `/v1/address/geocode`·`/v1/address/reverse`처럼 operation을
명확히 결정할 수 있는 경로만 VWorld error envelope로 감싼다. coordinate bounds는 한글 범위
메시지로 통일하되 v1은 VWorld `INVALID_RANGE`, v2는 `E0102`를 유지한다. v2에서 폐기한
`StructuredErrorEnvelope`는 되살리지 않고, legacy non-vworld 경로 문서화용
`LegacyErrorEnvelope`를 OpenAPI component로 추가한다.

**검증**: Windows quick check로 targeted pytest 55건과 ruff를 통과했다. NTFS 변경 파일을
WSL ext4 미러에 반영한 뒤 OpenAPI `--check`, targeted pytest 55건, backend 전체
`pytest` 1086 passed/75 skipped, `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`,
UI lint/type-check/unit/build를 통과했다. React Doctor는 `ok=true`였고 기존 UI 경고 31건을
보고했다.

## 2026-06-20 (T-177H 벤치마크 수용 완료)

**작업**: PR #387(T-197 REST 벤치마크 client disconnect cancellation 오탐 수정)을 머지한 뒤,
`codex/t177h-benchmark-acceptance`를 `origin/main`
`2a3bee2b3db5675e39066abb31029feaa5b66573` 위로 리베이스했다. 사용자 지시에 따라 다음
벤치마크 전 `README.md`, `SKILL.md`, runbook, architecture/resume/ADR/tasks, `docs/ports.md`,
`docs/dev-environment.md`, T-177 계획, `.env.dev.example`, `.env.prod.example`,
`kor-travel-geo-ui/.env.local.example`를 다시 읽었다.

**결정**: 새 prod 정의는 공식 도메인과 `.env.prod` 기준이므로, T-177H는 prod가 아니라 dev
프로파일 기준으로 명시한다. API는 WSL ext4 테스트 미러에서 `127.0.0.1:12501`에만 띄우고,
PostgreSQL은 이미 동작 중인 `127.0.0.1:5432`의 T-177G DB
`kor_travel_geo_t177g_codex_20260618133300`에 접속했다. 저장소 정책대로 PostgreSQL/RustFS
생명주기는 조작하지 않았다.

**검증**: SQL 벤치마크 산출물
`/home/digitie/dev/kor-travel-geo-codex-test/artifacts/perf/t177h-sql-20260619T182225Z`는
18,000 measurement/error 0, 최악 p95 SQL c64 `Q4_SEARCH/search_fuzzy` 146.225ms를 기록했다.
REST 벤치마크 산출물
`/home/digitie/dev/kor-travel-geo-codex-test/artifacts/perf/t177h-rest-20260619T182653Z`는
21,600 measurement/error 0, 최악 p95 REST c64
`Q8_NO_RESULT/geocode_no_result_road` 406.511ms를 기록했다. 벤치마크 뒤 dev API 프로세스는
종료했고 `12501` 포트가 비었음을 확인했다. 최종 판정은
`docs/t177h-benchmark-acceptance.md`에 남겼다.

## 2026-06-19 (T-197 REST benchmark client disconnect cancellation 오탐 수정)

**작업**: T-177H REST benchmark를 T-177G DB
`kor_travel_geo_t177g_codex_20260618133300`에 붙인 dev API(`127.0.0.1:12501`)로 실행하자,
client error 4,104건(`Server disconnected without sending a response`)과 API
`CancelledError` 로그가 반복됐다. 문제를 #386/T-197로 분리하고 T-177H를 일시 중단했다.

**결정**: `ClientDisconnectCancellationMiddleware`가 `http.disconnect`에서 app task를 cancel한
직후 receive task와 app task가 동시에 완료되면, app task의 `CancelledError`가 ASGI error로
흐를 수 있었다. middleware가 응답 완료 여부를 추적하게 하고, disconnect receive task가
완료된 경우를 우선 처리해 정상 취소를 흡수하도록 고쳤다. body streaming 중 실제 disconnect와
빈 body GET 실행 중 disconnect는 계속 app task를 취소하며, 응답 완료 뒤 들어온 disconnect만
정상 응답을 취소하지 않는다.

**검증**: WSL ext4 미러에서 targeted
`tests/unit/test_api_app_contract.py::test_client_disconnect_cancels_public_address_request_while_body_streams`
와
`tests/unit/test_api_app_contract.py::test_client_disconnect_after_empty_body_cancels_public_get`,
`tests/unit/test_api_app_contract.py::test_disconnect_after_response_complete_does_not_cancel_public_request`
3건을 포함한 `test_api_app_contract.py` 전체 8건을 통과했다. 패치된 API로 같은 SQL corpus REST full benchmark
`t197-rest-disconnect-fix-20260619T175900Z`를 실행해 21,600 measurement, error 0을 확인했다.
dev API 프로세스는 종료했고 `12501` 포트가 비었음을 확인했다.

## 2026-06-19 (T-183 UI 기반 full-load 적재 e2e 완료)

**작업**: PR #383(T-196) 머지 뒤 `codex/t183-ui-full-load-e2e`를 `origin/main`의
dev/prod 환경 분리 정의(#384) 위로 리베이스하고 관련 문서(`docs/ports.md`,
`docs/t108-deploy-automation.md`, `.env.*.example`, runbook)를 다시 읽었다. 새 정의에 맞춰
다음 live 검증은 prod 도메인이 아니라 dev 기본 포트(API `12501`, UI `12505`)에서 수행했다.

**결정**: T-183 live run은 이미 완료된 `source_rebuild_db`
`job_5e7106d5ca58414f86f1bc7d26953f35` / `full_load_batch`
`batch_66a52eb91d9c4833b1e8763cf1ec72e0`를 채택해 post-load serving evidence를 재검증했다.
이전 Playwright 실패는 실제 적재 실패가 아니라 forced promotion 근거를
`dataset_snapshot.metadata`에서 찾던 테스트 계약 오류였다. API 응답 정본은
`dataset_snapshot.source_set.rebuild_metadata`와 `serving_release.consistency_gate`이므로 live
spec을 그 구조에 맞췄다. Admin UI에는 rebuild control job과 downstream batch 진행 상태를
보여 주는 패널을 추가해 실제 UI에서 적재 진행을 추적할 수 있게 했다.

**검증**: `kor_travel_geo_t213_20260615_r3` DB에 API/UI를 붙여 Windows Playwright live e2e
`tests/e2e/live/source-files-rebuild-live.spec.ts`를 Chromium/Firefox에서 각각 1/1 통과했다.
최종 serving release는 `b232a167-682d-4e5c-b197-577f617e5107`, snapshot은
`6fb47bac-dccd-4791-a39f-f2f1e712689e`이며 row count는
`mv_geocode_target=6,419,795`, `mv_geocode_text_search=6,419,795`,
`tl_juso_text=6,419,795`, `tl_juso_parcel_link=1,771,043`이다. 산출물은
`artifacts/t183/t183-ui-rebuild-20260618T120705Z/t183-ui-rebuild-live.json`에 남겼다. WSL
프론트 게이트 `scripts/frontend_check.sh`는 lint/type-check/unit 120건/build까지 통과했고,
React Doctor는 `ok=true`로 종료했다(기존 warning 31건, 이번 변경 파일 신규 warning 없음).

## 2026-06-19 (T-196 rebuild-db materialize OOM 완화)

**작업**: T-195 force-promotion live UI e2e 재시도에서 UI POST와 `source_rebuild_db`
control job 생성은 성공했지만, RustFS materialize 단계가 `[Errno 12] Cannot allocate memory`로
실패했다(#382). 실패 job payload에는 `force_promotion=true`, actor/reason이 정상 기록됐고,
API/UI는 계속 응답했다.

**결정**: 대형 materialize category(`navi_full`, `electronic_map_full`)가 포함된 rebuild는
압축 해제를 한 번에 하나만 수행하도록 제한했다. 내비게이션 `.7z` 해제는 `7z` 출력을
메모리 `PIPE`로 누적하지 않고 임시 파일로 흘린 뒤 tail만 읽으며, `-mmt=1`로 내부 thread
메모리 사용을 줄인다. materialize 실패 메시지에는 `category/source_file_group_id`를 포함해
다음 live 실패 때 어느 원천에서 터졌는지 바로 볼 수 있게 했다.

**검증**: WSL ext4 테스트 미러에서
`python -m pytest tests/unit/test_t189_rebuild_materialize.py -q` 13건을 통과했다. 이후
`python -m pytest -q` 1075건 통과(75 skipped), `ruff check .`,
`python -m mypy src/kortravelgeo`, `lint-imports` 통과. PR로 머지하고 T-183/T-195 live UI e2e를
다시 시작한다.

## 2026-06-19 (아키텍처 문서 UI 테이블 의존성 정정)

**작업**: `docs/architecture/architecture.md`의 프론트엔드 테이블 항목이 여전히
native table 우선, TanStack Table 후속 승격으로 설명되어 있어 현재 UI 구현과 달랐다.
실제 `kor-travel-geo-ui`는 `@tanstack/react-table`과 `@tanstack/react-virtual` 기반
공용 `VirtualTable`로 관리 UI 표면을 통일했다.

**결정**: `architecture.md`와 `frontend-package.md`를 현재 구현 기준으로 정정했다.
지도 의존성은 `maplibre-vworld-js`가 아니라 ADR-063의 `maplibre-vworld-react` 기준을
유지한다.

**검증**: 문서 변경만 수행했다. `rg`로 `docs/architecture/architecture.md`에
`maplibre-vworld-js`가 남아 있지 않고, 테이블 설명이 `TanStack React Table` /
`TanStack React Virtual` 기준으로 바뀐 것을 확인했다.

## 2026-06-18 (T-193 text loader event loop starvation 해소)

**작업**: T-183 live UI e2e 재개 중 `source_rebuild_db` 제어 job과 RustFS materialize는
완료됐지만, downstream batch의 첫 `juso_text_load` child가 시작된 뒤 `/v1/healthz`,
`/v1/readyz`, `/v1/admin/jobs/{job_id}`가 60초 이상 응답하지 않았다. 원인은 대용량 text
loader handler가 row parsing/COPY loop를 API main asyncio event loop 안에서 직접 실행한
것으로 보고 #376으로 분리했다.

**결정**: text 계열 loader handler만 coroutine factory를 worker thread의 별도 event loop에서
실행하도록 `_run_loader_off_event_loop()`를 추가했다. SHP/SPPN은 이미 내부에서 worker thread를
사용하고 있고, `source_rebuild_db` materialize는 이번 재현에서 status polling이 가능했으므로
범위를 넓히지 않았다.

**검증**: WSL ext4 테스트 미러에서 targeted
`tests/unit/test_api_app_contract.py::test_loader_thread_wrapper_keeps_api_event_loop_responsive`를
통과했다. 이후 `python -m pytest -q` 1072건 통과(75 skipped), `ruff check .`,
`python -m mypy src/kortravelgeo`, `lint-imports` 통과. PR 머지 뒤 T-183 live UI e2e를
처음부터 다시 실행한다.

## 2026-06-18 (T-192 JobQueue drain nudge/exception logging)

**작업**: T-183 live UI e2e 재개 중 `rebuild-db` POST가 200을 반환하고
`source_rebuild_db` 제어 job을 만들었지만, live API에서 job이 `queued`에 머물고
`log_tail=[]` 상태로 worker progress가 기록되지 않는 문제를 #374로 분리했다.

**결정**: `JobQueue.enqueue()` 직후 drain task가 방금 commit된 queued row를 놓치거나
advisory lock이 잠깐 busy인 상태를 queue empty처럼 처리하지 않도록, 즉시 drain과 짧은 지연
nudge를 함께 등록하고 lock busy는 backoff 후 재시도한다. queue semaphore가 있어 중복 drain은
직렬화된다. drain task가 실패하면 `logger.exception`으로 회수해 live 로그에서 원인을 볼 수
있게 했다.

**검증**: WSL ext4 테스트 미러에서 targeted `tests/unit/test_job_queue.py`와
`tests/unit/test_t189_rebuild_materialize.py` 13건을 먼저 통과했다. 이후
`python -m pytest -q` 1071건 통과(75 skipped), `ruff check .`,
`python -m mypy src/kortravelgeo`, `lint-imports` 통과. T-183 live UI e2e는 PR 머지 뒤
재개한다.

## 2026-06-18 (T-191 rebuild-db audit outcome 제약 위반 수정)

**작업**: T-183 live UI e2e 재시작 중 `rebuild-db` 버튼이 `source_rebuild_db` 제어 job을
enqueue한 뒤 HTTP 500(`database statement failed`)을 반환했다. 원인은 enqueue 직후
`ops.audit_events.outcome`에 `queued`를 기록했지만, 실제 CHECK 제약과 DTO 계약은
`started`/`succeeded`/`failed`/`cancelled`/`denied`만 허용하는 불일치였다. 실행 중이던
실패 재현 job은 `/v1/admin/jobs/{job_id}/cancel`로 취소했다.

**결정**: HTTP 요청은 `source_rebuild_db` 제어 job을 시작시키는 lifecycle 이벤트이므로
새 outcome을 추가하지 않고 기존 허용값인 `started`를 기록한다. route unit test도 이 값을
계약으로 고정한다.

**검증**: WSL ext4 테스트 미러에서 targeted
`tests/unit/test_t189_rebuild_materialize.py` 10건, `python -m pytest -q` 1068건 통과(75 skipped),
`ruff check .`, `python -m mypy src/kortravelgeo`, `lint-imports` 통과. T-183 live UI e2e는
PR 머지 뒤 재개한다.

## 2026-06-18 (T-190 rebuild-db 요청 timeout 해소)

**작업**: Admin UI live T183 `rebuild-db` 요청이 Next.js proxy 5분 timeout
(`UND_ERR_HEADERS_TIMEOUT`)에 걸리고, backend가 `pg_try_advisory_lock` 뒤
idle-in-transaction 연결을 유지한 채 RustFS materialize를 계속하던 문제를 백엔드에서
T-190/#370으로 분리해 수정했다. `POST /v1/admin/source-match-sets/{id}/rebuild-db`는 이제 즉시
`source_rebuild_db` 제어 job을 영속 큐에 넣고 반환한다. 제어 job이 기존
`prepare_source_match_set_rebuild()` 경로로 integrity gate와 RustFS materialize를 수행한 뒤
기존 `full_load_batch`를 enqueue한다.

**결정**: full async 재설계 대신 최소 변경으로 `load_jobs` 기반 제어 job을 추가했다. 제어
job은 `full_load_batch`가 생성되면 `load_batch_id`로 연결해 진행 상황을 추적할 수 있게 했다.
`source_rebuild_db`를 batch successor 계산의 control kind에 포함해 consistency가 조기 enqueue되지
않게 했고, session advisory lock helper는 lock/unlock 직후 commit해 장시간 lock 보유 중
idle-in-transaction 상태를 만들지 않게 했다.

**검증**: WSL ext4 테스트 미러에서 targeted pytest 44건을 먼저 통과한 뒤
`python -m pytest -q` 1068건 통과(75 skipped), `ruff check .`,
`python -m mypy src/kortravelgeo`, `lint-imports` 통과. 실제 T183 live UI 재실행은
아직 미검증이다.

## 2026-06-18 (라이선스 GPL-3.0-only 전환)

**작업**: 사용자 요청에 따라 프로젝트 라이선스 표기를 MIT에서 `GPL-3.0-only`로
변경했다. 공식 FSF GPLv3 본문을 `LICENSE`로 추가하고, `pyproject.toml`의 license
metadata/classifier, README badge와 법적 고지, `CHANGELOG.md`를 함께 갱신했다.

**결정**: "GPL3" 요청은 별도 `or later` 명시가 없으므로 `GPL-3.0-only`로 해석했다.
현재 reference 문서의 MIT 현재형 문구는 "당시 MIT"로 고쳤다. 기존 작업 로그의
과거 항목은 당시 의사결정 기록이므로 소급 수정하지 않았다.

**검증**: `rg`로 현재 표기 대상의 `MIT` 잔존 여부를 확인하고, license metadata와 README
로컬 `LICENSE` 링크를 확인한다. 코드 동작 변경은 없어 전체 테스트는 실행하지 않는다.

## 2026-06-18 (README 중복 정리)

**작업**: 사용자 요청에 따라 `README.md`를 정리했다. README에 길게 복제되어 있던
진행 상황 목록, 상세 개발환경 절차, ADR 표, 외부 API 세부 설명, VWorld/MapLibre 세부
설명을 줄이고, 각각의 정본 문서(`docs/resume.md`, `docs/dev-environment.md`,
`docs/architecture/*`, `docs/adr/README.md`, `docs/architecture/external-apis.md`)로
연결했다.

**결정**: README는 새 진입자가 "무엇인지"와 "어디를 읽을지"를 판단하는 입구 문서로
유지하고, 변경 가능성이 높은 실측 상태와 운영 절차는 세부 문서에만 둔다. Python 지원
버전 badge도 `pyproject.toml`의 `requires-python >=3.12`와 맞췄다.

**검증**: 문서 전용 변경이라 코드 테스트는 실행하지 않았다. README의 로컬 링크와
마크다운 구조를 별도로 확인한다.

## 2026-06-18 (T-189 rebuild-db RustFS staging materialize 누락 수정)

**작업**: T-183 live UI full-load e2e 준비 중 Admin UI에서 `rebuild-db`를 실제 enqueue했지만,
backend가 RustFS registry 객체를 로컬 staging으로 materialize하지 않은 채
`rebuild_staging/<match-set>/<category>` 상대 경로만 batch payload에 넣어 loader가
`text source path does not exist`로 실패했다. 이를 #367/T-189로 분리해
`prepare_source_match_set_rebuild()`가 integrity gate 통과 뒤 RustFS 객체를 다운로드하고
loader별 입력 형태로 풀어 둔 다음 batch를 enqueue하도록 고쳤다.

**결정**: UI/API의 `rebuild-db` 경로는 기본적으로
`settings.rustfs_materialize_dir/rebuild_staging/<source_match_set_id>/run_<uuid>` 아래에
category별 staging을 만든다. 같은 match set 재시도가 이전 loader 입력을 지우지 않도록
attempt-scoped 경로를 사용한다. 도로명주소 한글 원천은 같은 staging path를 공유하는
`juso_text_load`와 `juso_parcel_link_load` 두 child로 fan-out하며, FK 순서가 뒤집히지 않도록
batch child `created_at`에 microsecond offset을 부여한다. 기존 T-213 live pipeline은 자체
artifact staging을 사용하므로 `materialize=False`로 기존 동작을 유지한다.

**검증/문서**: materializer 단위 테스트는 텍스트 ZIP 추출, 전자지도 시도별 ZIP 추출, ZIP-aware
loader 입력 보존, generic RustFS object key 충돌 회피, roadname fan-out을 고정한다. Windows와
WSL ext4 미러에서 T189 타깃 pytest 55건을 통과했고, WSL 전체 backend gate는 pytest
1072건, ruff, mypy, lint-imports를 통과했다. T-183 live UI e2e는 이 PR 머지 뒤 같은
DB/RustFS로 재시작한다.

## 2026-06-18 (T-184 opt-in live e2e admin role proxy)

**작업**: T-183 UI 기반 적재 e2e의 선행 조건으로, Next.js `/api/proxy`가 live e2e에서만
backend admin role gate용 `X-KTG-Actor`/`X-KTG-Roles`를 주입할 수 있게 했다. 기본 allow-list는
`accept`/`content-type`/`user-agent`만 유지하고, 브라우저가 직접 보낸 `X-KTG-*` 헤더는 계속
버린다.

**결정**: role header는 `KTG_LIVE_E2E_ADMIN_PROXY=1`, `KTG_LIVE_E2E_ADMIN_ACTOR`, 유효한
`KTG_LIVE_E2E_ADMIN_ROLES`가 모두 있을 때만 주입한다. role 문자열은 backend
`KNOWN_ADMIN_ROLES`와 같은 `source_file_viewer`/`source_file_manager`/`rebuild_operator`/
`destructive_admin`으로 제한하고, `system`이나 미지 role은 버린다. backend 쪽 trust 경계는
기존 `KTG_ADMIN_TRUSTED_PROXY_CIDRS`를 사용한다.

**검증/문서**: WSL ext4 미러에서 `api.test.ts` 7/7과 production `next build`를 통과했다.
fresh T-177G DB `kor_travel_geo_t177g_codex_20260618133300`에 API/UI를 붙여
`/api/proxy/v1/admin/source-file-categories`와 `/api/proxy/v1/admin/source-match-sets?limit=5`
가 각각 200을 반환함을 확인했고, Windows Playwright
`tests/e2e/live/admin-readonly.spec.ts`는 chromium 7/7 통과했다. `docs/live-e2e.md`에는
T-184 env 예시와 source-files RBAC 제약 갱신을 추가했다.

## 2026-06-18 (T-177G/T-188 전국 long-run full-load e2e 완료)

**작업**: T-177G fresh run `t177g-codex-20260618T022500Z-fresh-t187`는 전국 원천 적재와
serving MV swap까지 완료했지만, `postload_serving_smoke_consistency`에서 smoke sample SQL이
전국 `mv_geocode_target` 후보를 `ORDER BY CASE WHEN EXISTS (...)`로 정렬하다
`statement_timeout`에 걸렸다. 이를 #364/T-188로 분리했다.

**결정**: smoke sample은 acceptance용 대표 row 1건이면 충분하므로 전체 후보 정렬을 없앴다.
기존 T-177F acceptance의 `has_locsum_link is True` 의미는 유지하기 위해 locsum-linked entrance
row를 `LIMIT 1`로 고르고, 선택된 단일 `bd_mgt_sn`에 대해서만 roadaddr link 여부를 확인한다.
이 쿼리는 실패 DB에서 0.028초, 전체 smoke report는 0.097초에 완료됐다.

**검증/문서**: 실패 DB `kor_travel_geo_t177g_codex_20260618112500`에서 post-load phase를 다시
실행해 1,466.775초에 성공했고, release `585e4e86-6ed7-4287-9d58-7d7b70615a99`와 snapshot
`8206cafa-e271-4307-9a9c-ff7e2ba2c468`을 기록했다. 이후 fresh scratch DB
`kor_travel_geo_t177g_codex_20260618133300`에서 run
`t177g-codex-20260618T043300Z-fresh-t188`를 처음부터 다시 실행해 2:05:08에 통과했다.
성공 artifact는 `artifacts/t177/t177g-codex-20260618T043300Z-fresh-t188/t177g-nationwide-longrun-full-load.json`이고,
DB 크기는 35GB, serving MV 2종은 각각 6,419,795행이다. 같은 DB에 API/UI를 붙여 Windows
Playwright live e2e `tests/e2e/live`를 chromium으로 실행했고 20/20 통과했다.

## 2026-06-18 (T-277 `maplibre-vworld-react` 지도 전환)

**작업**: 사용자 지시에 따라 디버그 UI 지도를 GitHub `digitie/maplibre-vworld-react` 기반으로
전환했다. npm registry에는 공개 package가 없어 GitHub tarball
`a7cb0f8f41ec00b44b1d106664506730b87033bd`를 고정했고, 기존
`maplibre-vworld-js`/`maplibre-vworld` dependency는 제거했다. `kor-travel-geo-ui/lib/vworld.ts`는
`packages/vworld-map-web/src/*` source의 `VWorldMapView`, `Marker`, map hook, VWorld helper를
재수출하고, `CoordinateMap`은 click callback, key 미설정 preview, tile error overlay 임계치,
API 응답 geometry overlay만 계속 domain wrapper로 담당한다.

**결정**: `maplibre-vworld-react` root tarball은 monorepo source를 포함하고
`vworld-map-web`이 bare import `vworld-map-core`를 사용하므로, TypeScript/Vitest/Next webpack뿐
아니라 Next.js 16 Turbopack `resolveAlias`도 함께 둔다. 전역 CSS는 package CSS가 아니라
`maplibre-gl/dist/maplibre-gl.css`를 import한다. 새 core style source id는 `vworld-base`와
`vworld-satellite` 기준으로 테스트를 갱신했다. 의존성 선택은 ADR-063에 기록하고,
ADR-020/028/032는 최신 의존성 선택만 ADR-063으로 넘긴다.

**검증**: WSL ext4 테스트 미러에서 `npm ci`, `npm run lint`, `npm run type-check`,
`npm run test`(27 files / 118 tests), `npm run build`, `npx react-doctor@latest . --offline --verbose --json`을
실행했다. React Doctor는 exit 0이지만 기존 source-files/VirtualTable 계열 경고 29건이 남아 있어
이번 변경 범위에서는 수정하지 않았다. Windows Playwright는 WSL production `next start` 서버에 붙여
`tests/e2e/vworld-map.spec.ts`를 `chromium`과 `firefox` project에서 각각 2/2 통과시켰다.

## 2026-06-18 (T-185/T-186 T-177G DB live UI e2e 선행 검증)

**작업**: T-183/T-184 진행 전에 T-177G로 적재된
`kor_travel_geo_t177g_codex_20260618073652` DB를 API/UI에 붙여 Windows Playwright live UI e2e를
먼저 실행했다. 첫 실행은 20건 중 19건이 통과했고, `/admin/ops` read-only 테스트만
`ops.serving_releases=0`, `ops.dataset_snapshots=0` 때문에 실패했다. 동시에 T-177G pytest
후처리 실패 원인인 link evidence 집계가 SQL 최적화 뒤에도 기본 `statement_timeout=5s`에
걸릴 수 있음을 #359/T-185로, ops ledger 공백을 #360/T-186으로 분리했다.

**결정**: timeout은 전역 설정을 바꾸지 않고 T-177G post-load 호출에서만
`statement_timeout=0`을 `SET LOCAL`로 적용한다. T-177G의 serving MV swap 뒤에는 새 ledger
로직을 만들지 않고 기존 `AdminRepository.record_mv_refresh_release()`를 재사용해
`ops.dataset_snapshots`와 active `ops.serving_releases`를 남긴다. 이 hook은 기존 active release를
transaction 안에서 supersede하므로 live UI가 기대하는 운영 표면과 같다.

**검증/문서**: 실제 T-177G DB에서 link evidence는
`text_rows=6419795`, `locsum_rows=6405091`, `locsum_resolved_rows=2905941`,
`locsum_serving_rows=2905941`, `locsum_smokeable_serving_rows=2905941`을 9.784초에 반환했다.
같은 DB에 release `e2f5c948-b64c-4f08-a618-d20c7bb84653`와 snapshot
`d27900cc-41a0-49e4-bdc7-97c7f4e81ea5`를 기록한 뒤, live UI e2e
`tests/e2e/live`는 20/20 통과했다. 2026-06-16 이후 PR 리뷰/코멘트를 다시 훑었고,
PR #318/#319 지적은 #320/T-269에서 이미 닫혔으며 마지막 T-181 머지 이후 새 Claude Code
후속 코멘트는 없었다. T-177G 본체는 fresh scratch DB 재실행 전까지 진행 중으로 유지한다.

## 2026-06-17 (T-182 T-177G long-run 디스크 여유 preflight)

**작업**: T-177G를 T-181 fix 포함 새 scratch DB에서 재실행하던 중, artifact materialize가
약 19GB까지 진행되고 도로명주소 한글 적재가 시작된 뒤 PostgreSQL 5432 연결 거부와 WSL
`Bus error`/`Input/output error`가 발생했다. Windows `C:` 여유가 약 2.5GB였고, WSL 기본 명령
(`/bin/true`, `/bin/pwd`, `ls`, `df`, `dmesg`)도 실패해 #355/T-182로 분리했다.

**결정**: 이 저장소는 DB/WSL을 직접 재시작하지 않으므로, long-run e2e가 환경을 망가뜨리기
전에 중단해야 한다. T-177G 전용으로 artifact filesystem free space를 먼저 검사하고, 기본
요구량을 120GiB로 둔다. 로컬 장비별 여유 공간 정책은 `KTG_TEST_FULL_LOAD_E2E_LONGRUN_MIN_FREE_GB`
환경변수로 명시 override한다.

**검증/문서**: 단위 테스트는 기본 요구량, override, 부족 시 `T177PreflightError` 메시지를
고정한다. T-177G success/failure artifact에는 통과한 disk space report를 함께 남긴다.
현재 WSL/DB 런타임은 외부 복구가 필요하므로, 복구 뒤 fresh scratch DB로 T-177G를 다시 실행한다.

## 2026-06-17 (T-181 전국 long-run 링크 증거 집계 timeout 해소)

**작업**: T-177G 전국 long-run full-load e2e 중 실제 전국 원천 적재와 serving MV swap까지
완료된 뒤, 후처리 smoke의 위치정보요약DB 링크 증거 집계가 `statement_timeout`으로 실패하는
문제를 #353/T-181로 분리했다.

**결정**: 실패한 쿼리는 `mv_geocode_target` 전체 row에서 `tl_locsum_entrc` 존재 여부를
`EXISTS`로 세는 형태였다. 전국 DB에서는 같은 증거를 더 안정적으로 수집하기 위해
`tl_locsum_entrc`의 resolved `bd_mgt_sn` distinct key를 `MATERIALIZED` CTE로 먼저 만들고,
unique `mv_geocode_target.bd_mgt_sn`과 조인한다. 전역 timeout 설정은 바꾸지 않는다.

**검증/문서**: 실패 DB `kor_travel_geo_t177g_codex_20260617183049`에서 새 쿼리가
`text_rows=6419795`, `locsum_rows=6405091`, `locsum_resolved_rows=2905941`,
`locsum_serving_rows=2905941`, `locsum_smokeable_serving_rows=2905941`을 약 10초에 반환했다.
회귀 테스트는 링크 증거 SQL이 materialized locsum key 조인을 쓰고 `WHERE EXISTS`로 되돌아가지
않음을 고정한다. T-181 PR 머지 뒤 T-177G는 fresh scratch DB에서 다시 실행한다.

## 2026-06-17 (T-177F post-load serving/smoke/consistency fast-sample e2e)

**작업**: T-177 파일 기반 full-load e2e의 다섯 번째 구현 Task로 실제 텍스트 snapshot,
위치정보요약DB, 전자지도 SHP, 도로명주소 출입구 정보, `TL_SPPN_MAKAREA` fast-sample을 한
scratch PostGIS DB에 적재한 뒤 post-load serving 표면을 검증하는 opt-in 테스트를 추가했다.

**결정**: 현재 보존 원천에는 materialize되지 않은 daily ZIP과 7z 내비게이션용DB만 있어,
T-177F는 T-177C helper를 그대로 재사용하지 않고 도로명주소 한글 snapshot과 위치정보요약DB를
직접 적재하는 전용 fast-sample helper를 둔다. fresh DB에서는 `refresh_mv(strategy="swap")`보다
`rebuild_mv()`가 단순하고 안정적인 serving 구축 표면이므로, 링크 해소 뒤
`resolve_text_geometry_links()`와 `rebuild_mv()`를 실행한다. 서비스 캐시가 post-load smoke를
가릴 수 있으므로 T-177F smoke client는 cache를 끄고, smoke 직전 `geo_cache`를 비운다. C1~C10
consistency severity는 fast-sample의 원천 기준월 혼합과 제한된 row 수 때문에 acceptance gate로
보지 않고, SQL 실행과 artifact 생성 smoke로만 검증한다.

**검증/문서**: `tests/integration/_t177_full_load_harness.py`에 T-177F text snapshot load,
위치정보요약DB 링크 evidence, serving object/index report, cache-off API-level smoke,
consistency report helper를 추가했다. `tests/integration/test_t177_file_driven_full_load_e2e.py`는
opt-in 상태에서 `t177f-postload-serving-smoke.json` artifact를 쓰고, GDAL Python binding이
없으면 skip한다. WSL scratch DB `kor_travel_geo_t177f_codex_20260617181345`에서 실제 opt-in 한
건이 통과했으며 `mv_geocode_target=34`, `mv_geocode_text_search=34`, `region_radius_parts=271`,
`load_consistency_reports=1`, `locsum_smokeable_serving_rows=33`, geocode/reverse/search/zipcode
smoke `OK`, geocode/reverse source `local`을 확인했다. 다음 PR은 T-177G 전국 long-run full-load
e2e다.

## 2026-06-17 (T-177E 선택 보강 원천 fast-sample e2e)

**작업**: T-177 파일 기반 full-load e2e의 네 번째 구현 Task로 실제 도로명주소 출입구 정보와
`TL_SPPN_MAKAREA` 원천을 scratch PostGIS DB에 적재하는 opt-in 테스트를 추가했다.

**결정**: fast-sample은 전국 전체가 아니라 세종 ZIP 단일 파일을 선택한다. `roadaddr_entrance`
원천은 폴더월 `202604`와 ZIP 내부 `RNENTDATA_2605_*` 파일명월이 다르므로, loader 호출 시
`source_yyyymm=None`을 넘겨 파일명 기준월 `202605`를 row/manifest에 기록한다. SPPN 원천은
실제 보존 경로 `구역의도형/202603`과 과거 문서 경로 `구역의 도형`을 모두 discovery 후보로
본다. core `reverse_geocode()`는 serving MV를 요구하므로 T-177E에서는
`ReverseRepository.sppn_areas()`까지를 reverse smoke로 보고, MV 기반 reverse smoke는 T-177F로
분리한다.

**검증/문서**: `tests/integration/_t177_full_load_harness.py`에 T-177E source 선택, table reset,
manifest, SRID/validity, SPPN geocode/reverse repository smoke, C10 report helper를 추가했다.
`tests/integration/test_t177_file_driven_full_load_e2e.py`는 opt-in 상태에서
`t177e-supplemental-fast-sample-load.json` artifact를 쓰고, GDAL Python binding이 없으면 skip한다.
WSL scratch DB `kor_travel_geo_t177e_codex_20260617173732`에서 실제 opt-in 한 건이 통과했다.
다음 PR은 T-177F post-load serving, smoke, consistency e2e다.

## 2026-06-17 (T-177D 전자지도 SHP/PostGIS geometry fast-sample e2e)

**작업**: T-177 파일 기반 full-load e2e의 세 번째 구현 Task로 실제 전자지도 SHP를 selected
시도 단위로 scratch PostGIS DB에 적재하는 opt-in 테스트를 추가했다.

**결정**: SHP loader에는 공개 `layers=`/row limit 옵션이 없으므로 private `_load_plans_sync()`에
의존하지 않는다. 대신 전자지도 월 폴더에서 세종 ZIP 또는 dataset을 우선 선택하고, 없으면
이름순 첫 시도 원천을 고른다. ZIP 원천은 artifact 작업 디렉터리에 materialize한 뒤 공개
`load_shp_polygons(mode="full")` API로 serving 9개 레이어를 모두 적재한다. 적재 뒤 CLI/API와
같은 후처리 의미를 확인하기 위해 `refresh_region_radius_parts()`도 실행한다.

**검증/문서**: `tests/integration/_t177_full_load_harness.py`에 T-177D source 선택, SHP row
guard, table count, SRID 5179, `ST_IsValid`, source metadata, `region_radius_parts` report helper를
추가했다. `tests/integration/test_t177_file_driven_full_load_e2e.py`는 opt-in 상태에서
`t177d-shp-geometry-fast-sample-load.json` artifact를 쓰고, GDAL Python binding이 없으면 skip한다.
다음 PR은 T-177E 선택 보강 원천 e2e다.

## 2026-06-17 (T-180 SHP invalid geometry repair)

**작업**: T-177D 실제 opt-in 실행 중 세종 202604 전자지도 SHP 적재 결과에서
`ST_IsValid(geom)=false` row가 남는 문제를 #348/T-180으로 분리했다.

**결정**: `ogr2ogr` subprocess를 도입하지 않고 기존 GDAL Python binding 적재 경로를 유지한다.
대신 SHP geometry target table 적재가 끝난 직후 target table별 DDL geometry type에 맞춰
`ST_MakeValid`와 `ST_CollectionExtract`를 적용하고 SRID 5179 `MultiPolygon`/`MultiLineString`으로
되돌린다. geometry가 없는 `tl_sprd_intrvl`은 repair 대상에서 제외한다.

**검증/문서**: `tests/unit/test_shp_loader_gdal.py`가 repair가 analyze 전에 실행되고
`tl_sprd_manage`/`tl_spbd_buld_polygon` repair type이 target DDL과 맞는지 고정한다. 이 fix를
main에 먼저 머지한 뒤 T-177D opt-in e2e를 다시 실행한다.

## 2026-06-17 (T-177C 텍스트 정본/daily delta fast-sample e2e)

**작업**: T-177 파일 기반 full-load e2e의 두 번째 구현 Task로 실제 텍스트 계열 원천 fast-sample DB 적재 테스트를 추가했다.

**결정**: 테스트는 `scripts/fullload_test.sh`를 재사용하지 않고, `load_juso_hangul`, `load_juso_parcel_link_snapshot`, `load_daily_juso_delta`, `load_daily_parcel_link_delta`, `load_locsum`, `load_navi`, `resolve_text_geometry_links()`를 직접 호출한다. 지번 링크 loader의 FK 제약 때문에 sample 지번/daily LNBR 행의 parent `tl_juso_text` row를 먼저 seed한다. 기본 sample limit은 2행이고 `KTG_TEST_FULL_LOAD_E2E_SAMPLE_LIMIT`로 조정한다.

**검증/문서**: `tests/integration/_t177_full_load_harness.py`에 T-177C source path, target reset, loader 실행, table count, manifest, 링크 해소 metric helper를 추가했다. `tests/integration/test_t177_file_driven_full_load_e2e.py`는 opt-in 상태에서 `t177c-text-delta-fast-sample-load.json` artifact를 쓰고 `load_manifest`와 링크 해소 전후 수치를 검증한다. 다음 PR은 T-177D 전자지도 SHP/PostGIS geometry e2e다.

## 2026-06-17 (T-177B opt-in full-load e2e 하니스)

**작업**: T-177 파일 기반 full-load e2e의 첫 구현 Task로 opt-in pytest 하니스와 destructive preflight를 추가했다.

**결정**: 하니스는 `KTG_TEST_FULL_LOAD_E2E=1`, `KTG_TEST_PG_DSN`, `KTG_TEST_FULL_LOAD_E2E_CONFIRM="RUN-T177-E2E <database>"`를 모두 요구한다. DB 이름은 `t177`/`test`/`scratch` 계열 scratch DB만 허용하고, 기존 row가 있으면 typed confirmation만으로는 부족하게 두어 `KTG_TEST_FULL_LOAD_E2E_ALLOW_NONEMPTY=1`을 별도로 요구한다. 저장소는 PostgreSQL을 구동/정지하지 않고, 이미 떠 있는 DB에 schema/index smoke만 수행한다.

**검증/문서**: `tests/integration/_t177_full_load_harness.py`가 data-root discovery plan과 JSON artifact를 만들고, `tests/integration/test_t177_file_driven_full_load_e2e.py`가 opt-in DB preflight를 수행한다. 기본 CI에서는 skip되며 `tests/unit/test_t177_full_load_harness.py`가 env gate, confirmation, non-empty guard, discovery artifact shape를 검증한다. 다음 PR은 T-177C 텍스트 정본/daily delta 실제 파일 적재 e2e다.

## 2026-06-17 (T-179 CI GDAL 설치 hardening)

**작업**: PR #344의 backend CI가 `Install GDAL system libraries` 단계에서 장시간 진행 중으로 멈춘 문제를 #345/T-179로 분리했다.

**결정**: backend workflow는 외부 apt mirror/network/lock 상태에 직접 의존하므로, job 전체 timeout과 GDAL 설치 step timeout을 명시한다. `apt-get update`에는 retry를 두고, install에는 `Dpkg::Lock::Timeout`, `--no-install-recommends`, `DEBIAN_FRONTEND=noninteractive`를 적용해 실패가 무기한 대기로 바뀌지 않게 한다.

**검증/문서**: `.github/workflows/ci.yml`, `CHANGELOG.md`, `docs/tasks-done.md`, `docs/resume.md`를 갱신한다. 이 PR이 머지되면 #344를 최신 main으로 갱신하거나 CI를 재실행해 T-177B를 계속 진행한다.

## 2026-06-17 (T-177A 파일 기반 full-load e2e 계획)

**작업**: 사용자의 "T-073 스크립트에 맞추지 말고 e2e 테스트가 파일을 읽어 DB를 구축" 지시에 맞춰 T-177 테스트 계획을 먼저 검토하고 Task로 쪼갰다.

**결정**: T-177은 shell script 재실행이 아니라 pytest opt-in integration/e2e 트랙으로 진행한다. 테스트는 `KTG_TEST_PG_DSN`으로 이미 떠 있는 scratch PostgreSQL/PostGIS에 접속하고, `KTG_TEST_FULL_LOAD_E2E=1`과 typed confirmation, DB 이름 allowlist를 모두 요구한다. Loader Python API가 실제 파일 discovery/parse/load를 수행하고, fast sample e2e에서 전국 long-run e2e와 benchmark acceptance로 확장한다.

**검증/문서**: `docs/t177-file-driven-full-load-e2e-plan.md`를 추가하고 `docs/tasks.md`에 T-177B~T-177H를 등록했다. T-178a~T-178f 선행 리뷰 후속은 모두 완료됐으므로 다음 PR부터 T-177B 하니스 구현에 들어간다.

## 2026-06-17 (T-178f RustFS HEAD/size 정직화)

**작업**: #336/T-178 선행 리뷰 후속 중 PR #290 Claude Code 코멘트를 반영했다. RustFS HEAD 오류와 `content-length` 부재가 missing 또는 size `0`으로 뭉개지던 경로를 분리했다.

**결정**: RustFS HEAD 404만 object missing으로 본다. 그 밖의 HEAD 오류나 불완전한 HEAD 응답(`content-length` 부재/비정수/음수)은 숨기지 않는다. Restore/relink/source-reconcile처럼 상태를 바꾸는 경로는 비-404 HEAD 오류를 실패로 드러내고, 백업 manifest inventory처럼 best-effort인 경로는 `head_error` status/count로 기록한다. 진짜 0바이트와 알 수 없는 크기를 섞지 않기 위해 `head.size or 0/None` 패턴을 제거했다.

**검증/문서**: RustFS transport, backup source inventory, manifest source reconcile 단위 테스트에 404/missing과 head_error/불완전 응답 분리 회귀를 추가했다. 이로써 T-178a~T-178f 선행 리뷰 후속은 모두 닫혔다.

## 2026-06-17 (T-178e pg_stat snapshot retention)

**작업**: #336/T-178 선행 리뷰 후속 중 PR #253 Claude Code 코멘트를 반영했다. `ops.pg_stat_statements_snapshots`가 주기 capture로 무한 증가하지 않도록 retention 설정과 pruning 경로를 추가했다.

**결정**: 기본 보존 기간은 7일로 두고, capture interval이 켜져 있을 때 scheduler와 수동 Admin API capture가 모두 같은 retention 정책을 탄다. 삭제는 `pg_stat_statements` capture advisory transaction lock을 잡은 같은 transaction 안에서 실행해 중복 scheduler worker 간 pruning 경쟁을 줄인다. `retention_days < 1` 직접 호출은 방금 캡처한 row까지 지울 수 있으므로 입력 오류로 막는다.

**검증/문서**: `tests/unit/test_ops_metadata.py`와 `tests/unit/test_settings.py`에 설정 기본값, scheduler 전달, 저장소 pruning SQL 회귀를 추가했다. 남은 선행 후속은 T-178f RustFS HEAD/size 정직화 하나다.

## 2026-06-17 (T-178d DBAPIError 분류)

**작업**: #336/T-178 선행 리뷰 후속 중 PR #266 Claude Code 코멘트를 반영했다. `DBAPIError` handler가 모든 DBAPI 오류를 transient 503으로 접던 것을 `OperationalError`/connection-invalidated와 그 밖의 DBAPI 오류로 분리했다.

**결정**: 연결 단절·운영 장애는 기존 503 `database operation failed`와 retry 안내 hint를 유지한다. `ProgrammingError`/`IntegrityError` 같은 SQL/schema/constraint 오류는 재시도 가능한 운영 장애로 보이지 않도록 500 `database statement failed`로 반환한다. 두 경로 모두 SQL/parameter는 응답에 노출하지 않는다.

**검증/문서**: `tests/unit/test_api_responses.py`에 legacy/v1 VWorld shape의 운영 DB 오류와 비운영 DBAPI 오류 회귀 테스트를 추가했다. `docs/tasks.md`의 선행 후속은 T-178e~T-178f만 남았다.

## 2026-06-17 (T-178c 번호형 가지도로 파싱)

**작업**: #336/T-178 선행 리뷰 후속 중 PR #277 Claude Code 코멘트를 반영했다. `테헤란로1길 10`, `올림픽로35길 123-4` 같은 번호형 가지도로를 도로명으로 보존하도록 `_ROAD_RE`를 보정했다.

**결정**: `로/대로 + 숫자 + 길`은 건물번호가 아니라 도로명 suffix의 일부로 우선 인식한다. 건물번호 없는 `올림픽로35길` 같은 road-name-only 입력은 `35`를 건물번호나 지번으로 소비하지 않고 `InvalidAddressError`로 남겨, v2 geocode의 도로 도형 fallback 경로가 처리하게 한다.

**검증/문서**: T-165 normalization 테스트에 번호형 가지도로 full address 2건과 road-name-only negative 2건을 추가했다. `docs/tasks.md`의 선행 후속은 T-178d~T-178f만 남았다.

## 2026-06-17 (T-178b cache write best-effort)

**작업**: #336/T-178 선행 리뷰 후속 중 PR #285 Claude Code 코멘트를 반영했다. Geocode/reverse OK 응답을 계산한 뒤 `geo_cache` write가 실패해도 응답이 500으로 바뀌지 않게 했다.

**결정**: cache read 실패는 기존처럼 호출 경로에서 오류를 드러내지만, cache write는 결과 저장 부가 경로이므로 best-effort로 처리한다. 실패 시 warning log만 남기고 uncached 응답을 반환한다.

**검증/문서**: T-156 cache 단위 테스트에 geocode/reverse write 실패 회귀 테스트를 추가했다. `docs/tasks.md`의 선행 후속은 T-178c~T-178f만 남겼다.

## 2026-06-17 (T-178a Claude Code 리뷰 후속)

**작업**: 2026-06-16 이후 PR을 Closed 포함해 훑고, 리뷰 반영 PR은 제외한 뒤 Claude Code 코멘트 중 미반영으로 보이는 6건을 #336/T-178로 분리했다. 그중 T-178a로 PR #248 코멘트를 먼저 반영했다.

**결정**: v2 geocode의 보조 road 후보 조회는 primary geocode OK 응답을 보강하는 best-effort 경로다. 따라서 보조 조회 실패는 warning log만 남기고 이미 계산된 primary 응답을 반환한다. `InvalidAddressError` 이후의 fallback 후보 조회는 primary 응답이 없으므로 기존처럼 실패를 드러낸다.

**검증/문서**: `tests/unit/test_v2_api.py`에 보조 `GeometryRepository.road_geometries()` 실패 시 primary 후보가 유지되는 회귀 테스트를 추가했다. 남은 T-178b~T-178f는 `docs/tasks.md`에 열린 선행 리뷰 후속으로 등록했다.

## 2026-06-17 (T-119/T-139 종료 판정)

**작업**: `docs/tasks.md`에서 `T-119`를 보류 항목에서 제거하고 완료/종료 항목으로 이동했다. `T-139`도 조건부 대기 항목에서 제거하고 완료/종료 항목으로 이동했다. `docs/resume.md`의 현재 기준과 "다음 한 작업"도 두 task가 잔여로 보이지 않도록 갱신했다.

**결정**: `T-119`는 T-137 최종 gate와 T-153 acceptance 근거에 따라 C11 active serving promotion no-go로 닫는다. C11은 validation-only로 고정하며, 향후 새 같은 기준월 C11 원천 또는 동등한 새 증거가 있으면 기존 task 재개가 아니라 신규 task/ADR과 사용자 명시 승인으로 다룬다. `T-139`는 T-153 기준 구조적 성능 blocker가 없어 별도 변경 DB 실험을 no-action 종료한다.

**검증/문서**: 문서-only 변경이다. `CHANGELOG.md`에도 backlog 종료 기준을 기록했고, `git diff --check`로 공백 오류를 확인했다.

## 2026-06-16 (Timescale PostgreSQL 계열 Codex skill 변환)

**작업**: `timescale/pg-aiguide`의 `skills/` 하위 Claude Code용 skill 8종을 Codex repo-scoped skill 형식으로 변환해 `.agents/skills/`에 추가했다. Codex frontmatter에는 `name`/`description`만 남기고, 원본 `license`/`compatibility`/source URL은 본문 상단에 보존했다. `postgres` 통합 skill의 reference 파일은 Windows에서 symlink 텍스트로 남지 않도록 실제 대상 내용을 펼쳐 넣었다.

**결정**: subagent는 `.codex/agents`, skill은 Codex 공식 repo discovery 위치인 `.agents/skills`를 사용한다. `agents/openai.yaml`은 `skill-creator` 스크립트로 생성한다. 원본 skill 본문은 제공자 원문이므로 영어를 유지한다.

**검증/문서**: `quick_validate.py`로 8개 skill 모두 검증했고, YAML frontmatter가 `name`/`description`만 갖는지 별도 파싱으로 확인했다. 같은 agent/skill 구성을 `F:\dev` 바로 아래 다른 Git repo 78개에도 복사했고, 모든 대상이 agent 6개와 skill 8개를 갖는 것을 확인했다. `.codex/agents`와 `.agents/skills`는 어느 대상 repo에서도 ignore되지 않아 `.gitignore` 추가 수정은 없었다.

## 2026-06-16 (Codex 프로젝트 subagent 정의 등록)

**작업**: VoltAgent core-development subagent 6종(`api-designer`, `backend-developer`, `frontend-developer`, `mobile-developer`, `ui-designer`, `ui-fixer`)을 프로젝트 `.codex/agents/`에 추가해 Git 추적 대상 구성으로 옮겼다. 기존 사용자 전역 `C:\Users\digit\.codex\agents` 복사본도 같은 값으로 맞췄다.

**결정**: 모든 subagent의 `model`은 `gpt-5.5`, `model_reasoning_effort`는 `xhigh`로 통일한다. 프로젝트 `.codex/agents/`가 전역 agent보다 우선하므로 이 저장소에서는 repo-scoped 정의를 기준으로 사용한다.

**검증/문서**: Python `tomllib`로 전역/프로젝트 TOML 12개를 파싱하고 `name`, `description`, `developer_instructions`, model 설정을 확인했다. 코드 변경이 아니라 pytest/Ruff/mypy는 실행하지 않았다.

## 2026-06-16 (T-153 최종 안정화 acceptance)

**작업**: Agent A 성능·정확도 트랙과 Agent B Admin UI·백업/복원 트랙을 `docs/t153-final-stabilization-acceptance.md`로 묶었다. Golden corpus, C1~C17, SQL/REST c64 budget, Admin UI Playwright, 백업/복원 round-trip·fault injection·hot-swap, React Doctor, OpenAPI/typegen drift를 같은 수락 표로 정리했다.

**결정**: T-153은 "새 release blocker 없음"으로 완료한다. C1~C10 `ERROR`는 T-213 r3 force promotion의 known source-quality 상태로 유지하고, C11 active serving promotion은 T-137 결론대로 금지한다. 실제 60분 live soak, N150/Odroid 실측, T-219 published contract 정합, T-105 audit 이후 ADR-060 반영 backlog는 T-153 blocker가 아니라 별도 잔여다. 사용자 지시에 따라 T-246은 acceptance 근거로만 인용하고 추가 작업·추가 리뷰는 하지 않는다.

**검증/문서**: React Doctor hard error 3건(`JobProgress` prop-state sync, `MatchSetComparePanel` query result 구독, `useModalA11y` dependency)을 정리했다. WSL ext4 미러에서 backend pytest 997 passed/69 skipped, Ruff, mypy, import-linter, OpenAPI check, frontend `gen:types`/lint/type-check/unit 110/build를 통과했다. React Doctor는 `ok=true`, warning 16, error 0이며 생성 타입 drift는 0이다.

## 2026-06-16 (T-127 optional source 구조 validator 강화)

**작업**: `core.source_validation`에 optional single-file category 6종(`detail_address_db_full`, `national_point_grid_shape`, `national_point_grid_center`, `civil_service_institution_map`, `address_db_full`, `building_db_full`)의 상세 구조 profile을 추가했다. `infra.source_member_scan`은 UTF-8 flag가 없는 legacy ZIP member name을 CP949로 복원하고, member filename에서 기준월을 감지한다. `national_point_grid_center` catalog의 `expected_member_kinds`는 실제 `SPPN_*.TXT` 원천에 맞춰 `grid_center_txt`로 정정했다.

**결정**: T-216 수용 결과를 깨지 않도록 `.prj` 누락은 계속 `warning`이다. 필수 TXT prefix, SHP layer, `.shp/.shx/.dbf` sidecar 누락은 `failed`로 좁혔다. 한 archive 안에서 여러 기준월이 감지되면 `warning`으로 기록한다.

**검증/문서**: Windows에서 `PYTHONPATH=src`를 명시하고 focused pytest 61개와 변경 파일 Ruff를 통과했다. WSL ext4 테스트 미러에서는 전체 pytest 990 passed/61 skipped, Ruff, mypy, import-linter, OpenAPI drift check를 통과했다. 실제 보존 원천 smoke는 `data/juso/unused` 또는 `F:/dev/geodata/juso/unused`가 있을 때만 ZIP 중앙 디렉터리를 읽고, 현재 6개 실제 archive는 기대 결과(`national_point_grid_shape`만 `.prj` 없음 warning, 나머지 passed)를 만족했다. 상세는 `docs/t127-optional-source-validator.md`에 기록했다.

## 2026-06-16 (T-158 slow-query·overload 구조화 로깅)

**작업**: `ops.slow_observability_samples`와 Alembic `0021_t158_slow_observability`를 추가했다. `infra.slow_observability`가 느린 API 요청, admission overload, 느린 DB query를 sample rate·최소 간격·queue 크기로 제한해 큐에 넣고, API lifespan flush task가 batch insert한다. DB query metric hook은 `ops_slow_samples_enabled=true`일 때만 slow query callback을 설치한다.

**결정**: 기본은 비활성이다. 원문 SQL, query parameter, 주소 문자열은 저장하지 않고 `query_fingerprint`와 literal 마스킹 `query_preview`만 남긴다. Optional plan은 `KTG_OPS_SLOW_QUERY_EXPLAIN_ENABLED=true`일 때 `SELECT`/`WITH` 쿼리에 한해 `EXPLAIN (FORMAT JSON)`으로 수집하며 `ANALYZE`는 사용하지 않는다. Admission timeout은 `sample_type="overload"` 표본으로 기록하되 raw 요청 값은 저장하지 않는다.

**검증/문서**: Windows 집중 검증에서 T-158/관측성 관련 단위 테스트 42개 통과, 변경 파일 Ruff 통과, `mypy`는 변경 infra 모듈 3개 기준 통과했다. Windows 전체 app mypy는 기존 GDAL `osgeo` stub 부재가 app import 경로에 섞여 WSL 전체 검증에서 확인한다. 상세는 `docs/t158-slow-observability.md`에 기록했다. Agent A 단독 명시 잔여는 닫혔고, `T-153`은 A+B 통합 gate로 진행한다.

## 2026-06-16 (T-247 백업/복원 벤치마크 스크립트)

**작업**: `scripts/benchmark_backup_restore.py`를 추가해 `profile(serving-ready/lean-serving/forensic) × jobs(1/2/4) × zstd compression(3/9/19)` 기본 조합의 백업/복원 소요시간, dump directory 크기, `.tar.zst` 아카이브 크기, 압축률을 `benchmark-report.json`과 `summary.md`로 남기게 했다. 기본은 계획 전용이고, 실행 모드는 typed confirmation(`RUN-T247-BENCHMARK <current_database>`)과 백업 도구(`pg_dump`/`pg_restore`/`tar`/`zstd`)를 요구한다. T-055 N150/Odroid runbook도 T-247 실행기 기준으로 갱신했다.

**결정**: 실제 실행은 행별 일회용 target DB를 만들고 복원 후 drop한다. 벤치마크 settings는 `backup_allowed_dirs`/`backup_temp_dir`를 output dir 아래로 고정하고 `restore_failed_target_cleanup="drop"`을 강제한다. 아카이브는 크기 비교 산출물이므로 삭제하지 않고 보존한다. 저전력 장비 해석은 `jobs=1/2/4`와 zstd `3/9/19`의 총합 최단, 최소 아카이브, 최고 압축률을 같은 표에서 비교하는 방식으로 정리했다.

**검증/문서**: Windows에서 `python -m pytest tests/unit/test_t247_backup_restore_benchmark.py -q` 4개 통과, `python -m ruff check scripts/benchmark_backup_restore.py tests/unit/test_t247_backup_restore_benchmark.py` 통과, `python -m mypy scripts/benchmark_backup_restore.py` 통과, 계획 전용 smoke 통과 후 산출물은 삭제했다. WSL ext4 미러에서도 T-247 단위 테스트 4개, 계획 전용 smoke, 전체 `pytest -q` 967 passed/60 skipped, `ruff check .`, `mypy src/kortravelgeo`, `mypy scripts/benchmark_backup_restore.py`, `lint-imports`, `scripts/export_openapi.py --check`를 통과했다. 현재 Windows/WSL PATH에는 `pg_dump`/`pg_restore`/`zstd`가 없어 실행 모드 live 조합은 실행하지 않았다. 상세는 `docs/t247-backup-restore-benchmark.md`에 기록했다. 사용자 지시에 따라 이번 작업까지만 진행하고 다음 작업은 착수하지 않는다.

## 2026-06-16 (T-245 복원 장애 주입 live 통합 테스트)

**작업**: T-244 round-trip fixture를 재사용하는 `tests/integration/test_backup_restore_fault_injection.py`를 추가했다. 실제 백업 artifact를 만든 뒤 archive-level sha256 flip, truncated tar, 내부 `checksums.sha256` 위조, checksum 누락을 주입하고, 각 실패 뒤 `restore_failed_target_cleanup="drop"` 정책으로 job-owned target DB가 남지 않아야 함을 검증한다. 별도 테스트로 백업 cancel의 failed artifact·최종 archive/`.part`/work dir 삭제, `replace_current`의 `target_dsn` 금지·typed confirmation·maintenance window confirmation matching guard도 고정했다.

**결정**: 제품 복원 코드는 바꾸지 않고 T-235/T-243/T-244의 정책을 live opt-in 통합 테스트로 묶었다. `replace_current` positive restore는 실제 serving DB를 덮어쓰는 위험 경로라 T-245에서 실행하지 않고, `pg_restore` 도달 시 테스트가 실패하도록 막은 뒤 matching confirmation이 없는 window가 `run_restore_job`에서 인가되지 않는 guard를 검증한다. 실제 hot-swap/rollback round-trip은 T-246 범위다.

**검증/문서**: Windows에서 `python -m pytest tests/integration/test_backup_restore_fault_injection.py -q`는 `KTG_TEST_PG_DSN` 미설정으로 3 skipped, Ruff는 새 테스트 파일 기준 통과했다. 현재 Windows/WSL PATH에는 `pg_dump`/`pg_restore`/`zstd`가 없어 live 실행은 할 수 없었고, 이 상태는 "live off skip" 합격조건으로 문서화했다. 상세는 `docs/t245-restore-fault-injection.md`에 기록했다. 다음 Agent A 작업은 T-247이다.

## 2026-06-16 (T-238 백업 manifest 원천 3자 reconcile)

**작업**: 백업 `manifest.json`의 `source_match_set` per-file을 현재 DB `ops.source_files`와 RustFS `HEAD` 결과에 대조하는 opt-in reconcile을 추가했다. 새 manifest는 `ManifestSourceFile.object_etag`를 보존하고, `ktgctl backup reconcile-source --artifact-id ...` 또는 `--manifest-path ...`가 `present`/`missing`/`etag_mismatch`/`size_mismatch`/DB 불일치 row report를 JSON으로 출력한다.

**결정**: 기본 백업/복원 흐름은 실패시키지 않는다. RustFS 비활성 또는 credential 없음, `source_match_set` 없는 legacy manifest는 `skipped=true` report로 graceful 처리한다. ETag는 SHA-256으로 간주하지 않고 빠른 HEAD 정합성 신호로만 사용한다. 실제 DB/RustFS 검증은 `KTG_TEST_RUSTFS_SOURCE_RECONCILE=1`과 `KTG_TEST_BACKUP_MANIFEST`를 요구하는 opt-in integration으로 분리했다.

**검증/문서**: Windows focused unit `tests/unit/test_t238_manifest_source_reconcile.py`와 `tests/unit/test_t208_backup_restore_source.py` 28개가 통과했고, 변경 backend 파일 Ruff와 T-238 순수/infra mypy가 통과했다. WSL ext4 미러에서는 전체 `pytest -q` 965 passed/55 skipped, Ruff, mypy, `lint-imports`, OpenAPI check가 통과했다. 상세는 `docs/t238-backup-manifest-reconcile.md`에 기록했다. 다음 Agent A 작업은 T-245다. CodeGraph MCP는 이번 세션에서도 `Transport closed`로 실패해 파일 직접 확인으로 진행했다.

## 2026-06-16 (T-144 성능 우선 v2/API 계약 후보 검증)

**작업**: `docs/t144-api-contract-performance.md`와 ADR-059를 추가해 성능 우선 API 계약 후보를 평가했다. 현재 v2의 `include_geometry=false`, `response_model_exclude_none=True`, geocode/search 상한 100을 accepted profile로 고정하고, geometry endpoint 분리·field slim mode·detail expansion·pre-shaped response table은 T-105/T-139 근거가 생길 때 별도 breaking change로 다루기로 했다.

**결정**: 이번 PR은 wire schema를 바꾸지 않는다. 따라서 OpenAPI/typegen migration은 없고, UI는 기존처럼 geometry가 필요한 debug 호출에서만 `include_geometry=true`를 명시하면 된다. Payload/p99 budget은 새 `scripts/evaluate_t144_api_contract.py`로 REST benchmark `api-report.json`에서 판정한다.

**검증/문서**: Windows focused unit `tests/unit/test_t144_api_contract.py` 4개와 Ruff가 통과했다. WSL ext4 미러에서는 전체 `pytest -q` 959 passed/54 skipped, Ruff, mypy, `lint-imports`, OpenAPI check가 통과했다. Golden response test는 기본 geocode 응답에 후보 `geometry`/`bbox`가 없고, geocode/search 상한 100과 v2 route `response_model_exclude_none=True`가 유지됨을 고정한다. 다음 Agent A 작업은 T-238이다.

## 2026-06-16 (T-162 런타임 캐시/버퍼 예열)

**작업**: `loaders.runtime_warm`을 추가해 API 재기동·서빙 swap 직후 read path를 데우는 plan/execute report를 만들었다. Report는 `pg_prewarm` extension과 서빙 relation 존재 여부, 선택형 `pg_prewarm`, geocode exact/search text/reverse nearest/region radius 상한 있는 읽기 전용 probe 실행 결과를 담는다. API lifespan에는 기본 비활성 opt-in scheduler를 붙였고, `RUNTIME_WARM` advisory lock으로 여러 worker가 동시에 예열을 실행하지 않게 했다.

**결정**: T-162는 공개 API 계약이나 DB object를 추가하지 않는다. `pg_prewarm` extension 설치·DB 재시작·RustFS/DB 구동은 이 저장소가 수행하지 않으며, extension이 이미 있고 명시 설정이 켜진 경우에만 호출한다. 재기동 직후 p99 acceptance는 이 저장소가 DB를 재시작하지 않는 제약을 반영해 `scripts/evaluate_t162_cold_warm_ratio.py`가 cold REST benchmark와 예열 후 REST benchmark의 같은 `(group, sql_name, concurrency)` p99를 비교하는 gate로 남긴다.

**검증/문서**: Windows focused unit은 `tests/unit/test_t162_runtime_warm.py`/`tests/unit/test_settings.py` 15개가 통과했고, 변경 source/script/test Ruff와 T-162 순수 모듈 mypy가 통과했다. WSL ext4 미러에서는 전체 `pytest -q` 955 passed/54 skipped, Ruff, mypy, `lint-imports`, OpenAPI check가 통과했다. WSL 읽기 전용 execute smoke는 `artifacts/perf/t162-runtime-warm-execute-smoke/report.json`이며 `pg_prewarm` extension 없음으로 선택형 단계만 skipped, 4개 쿼리 예열 profile은 모두 succeeded였다. 상세는 `docs/t162-runtime-warm.md`에 기록했다. 다음 Agent A 작업은 T-144다. CodeGraph MCP는 이번 세션에서도 `Transport closed`로 실패해 파일 직접 확인으로 진행했다.

## 2026-06-16 (T-146 post-load read-optimized maintenance)

**작업**: `loaders.postload_maintenance`를 추가해 적재 직후 read-mostly maintenance plan/report를 표준화했다. Report는 source/MV/index catalog 상태, `VACUUM (ANALYZE)` opt-in 단계, `resolve_text_geometry_links()`, `refresh_mv(strategy=...)`, table stats capture, index budget/dead tuple/analyze warning을 담는다. `scripts/run_t146_postload_maintenance.py`는 기본 plan-only와 `execute-safe`, T-265 benchmark artifact 등록을 지원한다.

**결정**: T-146은 새 API 계약이나 DB object를 만들지 않는다. `REINDEX CONCURRENTLY`, raw `CLUSTER`/물리 정렬, `pg_prewarm`은 자동화하지 않고 수동 runbook 또는 T-162 runtime warm 범위로 분리한다. Rollback은 relation-level undo가 아니라 기존 백업/복원 또는 serving hot-swap rollback에 의존한다.

**검증/문서**: Windows focused unit 17개, Ruff, 변경 source/script mypy가 통과했다. WSL ext4 미러에서는 전체 `pytest -q` 948 passed/54 skipped, Ruff, mypy, `lint-imports`, OpenAPI check가 통과했다. WSL plan smoke artifact는 `artifacts/perf/t146-postload-maintenance-plan/report.json`이며 75개 object, index bytes 12,183,379,968, relation bytes 27,936,006,144, warning 2건(`postal_bulk_delivery`/`postal_pobox` analyze 누락)을 확인했다. 상세는 `docs/t146-postload-maintenance.md`에 기록했고, 다음 Agent A 작업은 T-162다.

## 2026-06-16 (T-156 geocode/reverse hot-key 결과 캐시)

**작업**: 기존 `geo_cache` 테이블을 `AsyncAddressClient._geocode_v1()`과 `_reverse_geocode_v1()` local OK 응답 경로에 연결했다. Cache key는 service와 요청 파라미터 canonical JSON의 SHA-256 digest로 만들고, payload는 v1 DTO serializer의 `ROAD`/`PARCEL` 변환을 되돌려 내부 `model_validate()` round-trip이 되게 저장한다. Cache hit는 v1 geocode `x_extension.source`와 reverse item `source`를 `cache`로 표시한다.

**결정**: 외부 API fallback, keyword/search, geometry enrich, `NOT_FOUND`는 이번 캐시 범위에서 제외한다. v2 공개 source는 T-169 결정대로 `cache`를 별도 provider로 드러내지 않고 `local`로 접는다. `refresh_mv()`가 concurrent refresh와 shadow swap 성공 뒤 `geo_cache`를 삭제해 적재/MV swap 뒤 stale 응답을 막는다.

**검증/문서**: Windows focused unit 14개, Ruff, 변경 source mypy가 통과했다. WSL live smoke artifact는 `artifacts/perf/t156-hot-key-cache-smoke-r2/`이며 같은 cache key 반복 호출 뒤 geocode/reverse `hit_count=21`을 확인했다. `서울특별시 종로구 자하문로 94` 기준 geocode p95는 cold 11.871ms → hot 4.630ms, reverse p95는 cold 37.455ms → hot 4.757ms였다. 상세는 `docs/t156-hot-key-cache.md`에 기록했고, 다음 Agent A 작업은 T-146이다. CodeGraph MCP는 `Transport closed`로 실패해 `codegraph status` CLI 최신 상태를 확인했다.

## 2026-06-16 (T-155 psycopg prepared statement·plan cache 튜닝)

**작업**: `Settings.pg_prepare_threshold`와 `KTG_PG_PREPARE_THRESHOLD`를 추가하고, `make_async_engine()`이 psycopg `prepare_threshold`로 전달하게 했다. SQL benchmark는 `--prepare-threshold`와 `--disable-prepared-statements`를 받아 run별 threshold를 바꾸고, `environment.json`/`summary.md`에 값을 기록한다. 또한 `pg_prepared_statements` session-local snapshot을 `prepared-statements-before/after.json`으로 남긴다.

**결정**: production 기본값은 psycopg 기본과 같은 `5`로 유지한다. WSL hot-query smoke에서 `threshold=1`은 prepared count 17로 가장 많이 prepare했지만 전체 p95가 `5.644ms`로 기준보다 약간 나빠졌고, `threshold=5`는 prepared count 13, 전체 p95 `5.383ms`로 `threshold=None`의 `5.585ms`보다 낮았다. `pg_prepared_statements`와 `pg_stat_statements` snapshot은 read-only SELECT라도 transaction을 열기 때문에, connection 반환 시 psycopg가 `ROLLBACK`을 보고 prepared cache를 지우지 않도록 명시 `commit()`한다.

**검증/문서**: Windows focused unit 31개, Ruff, 변경 source mypy가 통과했다. WSL smoke artifact는 `artifacts/perf/t155-prepared-disabled-nofuzzy-r2/`, `artifacts/perf/t155-prepared-threshold1-nofuzzy-r2/`, `artifacts/perf/t155-prepared-threshold5-nofuzzy-r2/`이며 17개 hot-query corpus error 0이다. live DB의 Q3 fuzzy helper MV는 T-171 컬럼이 없어 no-fuzzy corpus로 측정했다. 상세는 `docs/t155-prepared-plan-cache.md`에 기록했고, 다음 Agent A 작업은 T-156이다.

## 2026-06-16 (T-142 reverse-geocoder 공간 조회 최적화)

**작업**: reverse nearest runtime SQL과 radius-heavy benchmark SQL을 분리했다. `ReverseRepository.nearest()`는 `knn_candidates AS MATERIALIZED` CTE로 `mv_geocode_target.pt_5179` GiST KNN 후보를 먼저 뽑고, outer query에서 `distance_m <= :radius_m`을 적용한다. Q6 benchmark는 새 `_RADIUS_SQL`로 기존 `ST_DWithin` prefilter path를 유지한다. 우편번호 point lookup은 polygon 경계 좌표를 포함하도록 `ST_Contains`에서 `ST_Covers`로 바꿨다.

**결정**: 이번 PR에서는 새 DB object, migration, OpenAPI/typegen 변경을 만들지 않는다. KNN runtime path는 실제 API의 "가장 가까운 후보" 요구에 맞추고, radius benchmark는 T-141/T-164에서 별도 plan surface로 계속 측정한다. KNN 후보는 tie-break와 반경 경계 포함을 유지하기 위해 `GREATEST(limit * 8, 64)`까지 over-fetch한다.

**검증/문서**: Windows focused unit 83개, Ruff, 변경 파일 mypy가 통과했다. WSL ext4 미러에서는 전체 `pytest -q` 932 passed/54 skipped, Ruff, mypy, `lint-imports`, OpenAPI check가 통과했다. WSL reverse/zipcode/SPPN smoke artifact는 `artifacts/perf/t142-reverse-spatial-smoke/`이며 7건 error 0, `reverse_nearest` p95 18.649ms, `reverse_radius` p95 4.034ms다. EXPLAIN은 nearest 계열이 `knn_candidates` CTE와 `idx_mv_geom5179`, zipcode가 `idx_kodis_bas_geom`, SPPN이 `idx_sppn_makarea_geom`을 탔다. 상세는 `docs/t142-reverse-spatial-optimization.md`에 기록했고, 다음 Agent A 작업은 T-155다.

## 2026-06-16 (T-143 geocode/search query plan 안정화)

**작업**: `/v2/search` address/road exact preflight SQL을 OR 기반 단일 scan에서 `rn_nrm`/`buld_nm_nrm`/`sigungu_buld_nm_nrm` branch의 `UNION ALL`로 분리했다. 각 branch는 같은 region hint filter를 유지하고, 중복 후보는 `DISTINCT ON (bd_mgt_sn)`과 match priority로 결정 정렬한다. Broad fallback은 SQL 내부 공백 제거 대신 `_normalize_search_query()`가 만든 `query_nrm` bind를 받게 했다.

**결정**: 이번 PR에서는 새 DB object, migration, OpenAPI/typegen 변경을 만들지 않는다. Exact equality path는 이미 exact match가 보장되므로 `similarity()`/`GREATEST()` 계산을 제거하고 score를 `1.0`으로 고정한다. 기존 benchmark corpus는 `query_nrm` 필드를 강제하지 않고 실행 직전 `_search_sql_params()`로 합성해 호환한다.

**검증/문서**: Windows focused unit 81개, Ruff, mypy가 통과했다. WSL ext4 미러에서는 전체 `pytest -q` 929 passed/54 skipped, Ruff, mypy, `lint-imports`, OpenAPI check가 통과했다. WSL Q4 search smoke artifact는 `artifacts/perf/t143-search-plan-q4-smoke/`이며 `search`/`search_sig`/`search_fuzzy` 각 1건 error 0, p95는 각각 6.756ms/5.926ms/5.923ms다. EXPLAIN에서 exact case는 `exact_keys` CTE와 `idx_mv_*_nrm_exact`, fuzzy miss는 `scored` CTE와 `idx_mv_text_search_*_trgm`를 탔다. 상세는 `docs/t143-geocode-search-plan.md`에 기록했고, 다음 Agent A 작업은 T-142다. CodeGraph MCP는 이전과 같이 안정적으로 붙지 않아 `codegraph sync/status` CLI 최신 상태를 확인했다.

## 2026-06-16 (T-165 주소 정규화/파싱 견고성 강화)

**작업**: `core.normalize`의 `normalize_spaces()`와 도로명/지번 parser를 보강했다. 입력은 NFKC로 접고, 전각 숫자·대시 변형, 쉼표류 구분자, 숫자 사이 하이픈 공백을 canonicalize한다. 시도 별칭에는 `서울시`, `강원도`, `전라북도` 같은 약어·구/신 표기를 추가했고, `성복1로35`, `왕산로189-4`, `산12 - 3번지`, `189번` 같은 입력이 exact lookup key를 잃지 않도록 했다.

**결정**: 영문 주소 transliteration은 하지 않는다. 한국어 도로명이 함께 들어온 영문 혼용 prefix가 parser를 깨지 않게 하는 범위에 머문다. 도로명 오타 ranking은 T-171 fuzzy fallback 책임으로 유지하고, T-165는 오타 입력에서도 본번·부번·지하구분을 보존하는 데 집중한다.

**검증/문서**: `tests/unit/test_t165_normalization.py`가 정규화 helper, 도로명 변형, 지번 변형, core geocode repository 전달 값을 고정한다. T-140 `T140-GEO-WHITESPACE-ALIAS-001`은 `서울시 동대문구 왕산로１８９－４ (청량리동)` 입력이 `왕산로 189-4`/`sig_cd=11230` road 후보를 반환해야 하는 기본 live case로 좁혔다. Fixture smoke는 25/25 통과했고 SHA-256은 `0b4ff00d1a59520da3237daf57c51e9be1e870a699976f1b86e1d48482d32b99`이다. 상세는 `docs/t165-normalization-robustness.md`에 기록했고, 다음 Agent A 작업은 T-143이다. CodeGraph MCP는 `Transport closed`로 실패해 `codegraph sync/status` CLI 최신 상태를 확인했다.

## 2026-06-16 (T-176 reverse 경계·근접 정확도 정합)

**작업**: reverse nearest SQL의 KNN 정렬 뒤에 `distance_m`, `pt_source='entrance'`, `bd_mgt_sn`, `rncode_full`, `bjd_cd` tie-break를 추가해 같은 거리 후보 순서를 결정적으로 고정했다. `type="both"`는 SQL base row `limit` 적용 후 `road`/`parcel` 순으로 fan-out하는 계약을 단위 테스트로 고정했다.

**결정**: `radius_m`은 `ST_DWithin` 기준이라 경계 거리도 포함한다. v2 reverse의 거리 confidence는 `distance_m == radius_m`에서 `0.0`이지만 후보는 유지한다. 주소 후보가 없는 먼 좌표라도 국가지점번호 계산 context가 있으면 `OK`/SPPN 후보이고, 주소 후보와 SPPN context가 모두 없을 때만 `NOT_FOUND`다.

**검증/문서**: `tests/unit/test_t176_reverse_boundary.py`가 SQL 정렬, `both` fan-out, context-only `OK`, true `NOT_FOUND`, radius edge confidence를 검증한다. T-140 corpus는 `T140-REV-BOUNDARY-001` 기대값을 좁히고 `T140-REV-SEA-001`을 기본 live SPPN context-only case로 승격했다. Fixture smoke는 25/25 통과했고 SHA-256은 `7db1b91c556e8fea22a05eda4a209d6c06925dacea287ff26e8eb47292173f83`이다. 상세는 `docs/t176-reverse-boundary.md`에 기록했고, 다음 Agent A 작업은 T-165다. CodeGraph MCP는 `Transport closed`로 실패해 `codegraph sync/status` CLI 최신 상태를 확인했다.

## 2026-06-16 (T-175 region hint 정확도·교차검증)

**작업**: `RegionHint`에 `sig_cd`/`bjd_cd` prefix 일관성 검증을 추가하고, v2 geocode/reverse/search 입력 모델도 생성 시점에 같은 검증을 실행하게 했다. 모순 hint는 SQL까지 내려가지 않고 기존 validation 계약대로 HTTP 400 입력 오류가 된다.

**결정**: `sig_cd=11230` + `bjd_cd=1123010700`처럼 `bjd_cd`가 `sig_cd`로 시작하는 조합만 유효하다. `sig_cd=11680` + `bjd_cd=1123010700`처럼 서로 다른 지역을 가리키는 조합은 조용한 `NOT_FOUND`가 아니라 오적용 방지를 위한 입력 오류로 고정한다. v1 VWorld 호환 geocode/reverse는 상세 validation hint를 숨기고 `INVALID_TYPE` envelope를 유지한다.

**검증/문서**: `tests/unit/test_t175_region_hint_validation.py`가 v1/v2 public API의 모순 hint 4xx와 core search/reverse hint 전달을 검증한다. `test_infra_repo_sql.py`는 geocode/search/reverse/road geometry SQL이 공통 hint bind를 모두 갖는지 고정한다. T-140 corpus는 정상 BJD hint와 모순 hint negative를 추가해 25개가 됐고 fixture smoke 25/25를 통과했다. 상세는 `docs/t175-region-hint-validation.md`에 기록했고, 다음 Agent A 작업은 T-176이다. CodeGraph MCP는 `Transport closed`로 실패해 `codegraph sync/status` CLI 최신 상태를 확인했다.

## 2026-06-16 (T-173 negative/악성/경계 입력 안전성 하니스)

**작업**: geocode text 입력의 ASCII control character를 DTO에서 거절하고, v2 reverse 입력을 `FiniteFloat`와 한국 lon/lat bounds 검증으로 좁혔다. FastAPI request validation도 좌표 bounds 오류는 `E0102`로 매핑하도록 기존 Pydantic validation helper를 재사용한다.

**결정**: T-219의 non-vworld validation envelope 재결정은 하지 않는다. 일반 request validation은 기존 `E0100`/HTTP 400을 유지하고, 좌표 bounds custom error만 `E0102`로 보존한다. malformed SPPN은 parser/core에서 `None` 또는 `NOT_FOUND`로 끝나는 안전성만 이번 범위에서 고정한다.

**검증/문서**: `tests/unit/test_t173_input_safety.py`가 v1/v2 geocode/reverse/SPPN 악성·경계 입력의 구조화 4xx와 core `NOT_FOUND`를 검증한다. 상세는 `docs/t173-input-safety-harness.md`에 기록했고, 다음 Agent A 작업은 T-175다.

## 2026-06-16 (T-172 confidence 산정 결정성·교정 중앙 모델)

**작업**: `kortravelgeo.core.confidence`를 추가해 geocode centroid cap, 국가지점번호 grid cell, external fallback, reverse distance, search/geometry score confidence를 중앙 helper로 모았다. 기존 호출부의 하드코딩 상수는 helper 호출로 바꿨다.

**결정**: exact local 주소 후보 기본 confidence는 `1.0`, centroid cap은 `0.82`, SPPN grid cell 후보는 geocode/reverse 모두 `0.72`, VWorld/Juso fallback은 `0.70`/`0.65`로 둔다. SPPN reverse 후보는 `point_precision="grid_cell"` 의미와 맞게 기존 `1.0`에서 `0.72`로 낮췄다. 결정은 ADR-058에 기록했다.

**검증/문서**: `tests/unit/test_confidence.py`가 clamp와 단조성을 고정하고, v2/external adapter 단위 테스트와 T-140 SPPN corpus expected field를 갱신했다. 상세는 `docs/t172-confidence-model.md`에 기록했고, 다음 Agent A 작업은 T-173이다.

## 2026-06-16 (T-171 fuzzy ranking 결정성·품질 보강)

**작업**: `mv_geocode_text_search` helper MV에 `buld_slno`와 `buld_se_cd`를 추가하고, `GeocodeRepository.fuzzy_roads()`가 fuzzy fallback에서도 본번·부번·지하구분을 모두 맞춘 후보만 ranking하게 했다. 기존 `similarity DESC → entrance 우선 → bd_mgt_sn` 정렬은 유지해 동률 순서를 결정적으로 둔다.

**결정**: 도로명 fuzzy는 도로명 오타 보정 범위로 한정하고, 건물번호 오타까지 동시에 보정하지 않는다. 따라서 exact 조회와 같은 `buld_mnnm`/`buld_slno`/`buld_se_cd` 계약을 유지한다. `pg_trgm.similarity_threshold`는 기존 `0.42`를 유지하고 트랜잭션 `SET LOCAL`만 사용한다.

**검증/문서**: T-140 corpus의 `T140-GEO-ROAD-FUZZY-001`을 `왕산길 189-4` → `왕산로 189-4` ranking case로 강화하고, runner expected에 `numeric_gte`를 추가했다. Windows focused unit 44개와 fixture smoke가 통과했다. 상세는 `docs/t171-fuzzy-ranking.md`에 기록했고, 다음 Agent A 작업은 T-172다.

## 2026-06-16 (T-164 p99 regression guard)

**작업**: `scripts/evaluate_t164_p99_regression.py`를 추가해 T-141 `matrix-report.json` baseline/current의 같은 `profile_id`를 비교하는 p99 회귀 gate를 만들었다. 결과는 `p99-guard.json`과 `summary.md`로 남기고, `--mode enforce`에서는 실패 시 exit code 2로 종료한다.

**결정**: 기본 허용 p99는 `max(baseline * 1.20, baseline + 25ms)`다. Current row의 error는 기본 0이어야 하며, `phase="soak"` row는 T-163 `soak_guard.passed=true`를 요구한다. Adversarial/입력분포 변화 gate는 `--workload adversarial_fuzzy`, `worst_case_mix`, `reverse_polygon_heavy` 필터를 우선 사용한다.

**검증/문서**: Windows focused unit 4개, Ruff, mypy가 통과했다. 상세는 `docs/t164-p99-regression-guard.md`에 기록했고, 다음 Agent A 작업은 T-171이다.

## 2026-06-16 (T-163 60분 soak resource guard)

**작업**: `scripts/run_t141_load_matrix.py`의 artifact schema를 `2`로 올리고, T-141 soak profile에 `soak_guard_budget`과 profile별 `soak_guard`를 추가했다. Soak 실행 중 runner process current RSS, CPU seconds, `/proc/self/io` delta를 sampling해 `soak-resource-samples.json`과 `soak-guard.json`에 남긴다.

**결정**: 기본 60분 budget은 RSS 증가 256MiB, leak floor 64MiB, CPU 3600초, read/write 각 2GiB다. Leak은 current RSS 첫 1/3 평균 대비 마지막 1/3 평균과 final growth가 모두 floor를 넘을 때로 판정한다. PostgreSQL server와 외부 REST worker process 자원은 runner process guard 범위 밖으로 문서화했다.

**검증/문서**: Windows focused unit 6개와 Ruff가 통과했고, `--mode plan --include-soak --soak-seconds 3600 --soak-guard-mode enforce` smoke가 schema v2 artifact를 생성했다. 상세는 `docs/t163-soak-guard.md`에 기록했고, 다음 Agent A 작업은 T-164다.

## 2026-06-16 (T-159 DB 장애 주입·안정 저하 검증)

**작업**: SQLAlchemy `DBAPIError` 계열 DB 드라이버/연결 오류를 FastAPI exception handler에서 `DatabaseError(E0500, HTTP 503)`로 구조화했다. VWorld 호환 경로는 기존 `SYSTEM_ERROR` envelope를 유지하며, SQL 문장·파라미터·secret 값은 응답에 노출하지 않는다.

**관측/검증**: `/metrics`에 `kor_travel_geo_api_db_errors_total{method,route,error_type}` counter를 추가했다. `/v1/readyz`는 느린 DB probe를 `api_readiness_timeout_ms` 안에서 끊고, DB가 정상화되면 같은 프로세스에서 자동 회복하는 단위 테스트를 추가했다. `scripts/run_t159_db_fault_injection.py`는 실제 PostgreSQL/RustFS를 제어하지 않는 ASGI 가짜 engine 하니스로 `ok → down → slow → ok` 시나리오를 재현한다.

**문서**: 상세는 `docs/t159-db-fault-injection.md`에 기록했다. `docs/tasks.md`의 Agent A 재정렬 순서는 T-159 완료 후 다음 작업을 T-163으로 갱신했다.

## 2026-06-16 (T-161 client disconnect/query cancellation)

**작업**: 공개 주소 API(`/v1/address/*`, `/v2/*`)에서 ASGI `http.disconnect`를 감지하면 inner app task를 cancel하는 middleware를 추가했다. 성능 middleware는 취소 요청을 `status_code=499` request metric과 `api_request_cancelled` 로그로 남기고 `CancelledError`를 재전파한다.

**관측**: `/metrics`에 `kor_travel_geo_api_request_cancellations_total{method,route}`와 `kor_travel_geo_db_query_cancellations_total{operation,query_fingerprint}`를 추가했다. SQLAlchemy query metric은 `asyncio.CancelledError`와 PostgreSQL "user request" `QueryCanceled`를 `status="cancelled"`로 분류한다.

**문서/검증**: 상세는 `docs/t161-cancellation.md`에 기록했다. Windows focused run은 disconnect ASGI 단위 테스트와 cancel metric 단위 테스트 4개, 변경 파일 Ruff를 통과했다. `KTG_TEST_PG_DSN`이 있으면 `pg_sleep` 취소 후 orphan query/connection leak이 없는지 선택형 통합 테스트가 실행된다.

## 2026-06-16 (T-145 운영 backpressure/fail-fast)

**작업**: 기존 `api_max_concurrency` 전역 admission control을 `AdmissionController`로 분리하고, geocode/reverse/search/zipcode/pobox/regions endpoint scope별 concurrency cap을 추가했다. Admission timeout은 `RateLimitError(E0200, HTTP 429)` 또는 VWorld `OVER_REQUEST_LIMIT`로 변환하며 `Retry-After: 1`과 `Cache-Control: no-store`를 함께 반환한다.

**결정**: endpoint scope가 포화됐을 때 전역 slot을 오래 잡지 않도록 endpoint scope를 먼저 얻고, 전역 `address` scope를 나중에 얻는다. Admission 포화는 DB 단절과 달리 process가 살아 있는 overload 신호이므로 `/v1/readyz`는 HTTP 200을 유지하되 `components.admission.status="saturated"`와 `degraded=true`로 노출한다.

**문서/검증**: 상세는 `docs/t145-backpressure-failfast.md`에 기록했다. Windows 전체 pytest는 860 passed/56 skipped, Ruff는 통과했다. Windows 전체 mypy는 로컬 GDAL `osgeo` import/stub 부재로 기존 loader 파일에서 실패했으나, WSL ext4 미러 공식 gate는 pytest 863 passed/53 skipped, Ruff, mypy, import-linter, OpenAPI check 모두 통과했다.

## 2026-06-16 (T-154 DB pool checkout timeout/fail-fast)

**작업**: `Settings.pg_pool_timeout_ms`와 `create_async_engine(pool_timeout=...)` 배선을 추가했다. SQLAlchemy pool checkout timeout은 API exception handler에서 구조화된 `DatabaseError(E0500, HTTP 503)`로 변환하고, `/metrics`에는 route/method별 checkout timeout counter를 추가했다.

**결정**: 풀 포화는 DB 인프라 가용성 문제라 503 + `E0500`으로 둔다. `E0409`는 advisory lock 기반 동시 실행 충돌 전용으로 유지한다. `/v1/readyz`는 pool detail에 `timeout_ms`를 보여 주되, overload admission/envelope 전체 설계는 T-145로 넘긴다.

**문서/검증**: 상세는 `docs/t154-pool-failfast.md`에 기록했다. Windows focused run은 30 passed/1 skipped이며 Ruff와 mypy가 통과했다. `KTG_TEST_PG_DSN`이 없으면 실제 pool timeout 통합 테스트는 skip된다.

## 2026-06-16 (T-174 좌표계 왕복 정밀도 검증·변환 경로 통일)

**작업**: `src/kortravelgeo/infra/coordinates.py`를 추가해 EPSG:5179↔4326 point projection helper를 단일화했다. `GeocodeRepository.project_sppn_point_4326()`와 `ReverseRepository.project_reverse_point_5179()`는 자체 projection SQL을 갖지 않고 shared helper를 호출한다.

**결정**: 새 Python projection dependency를 추가하지 않고 PostGIS `ST_Transform`을 단일 source로 유지한다. Serving SQL 안에서 index-friendly 하게 한 번만 변환하는 CTE는 성능 계획에 묶여 있으므로 유지하고, 명시적 helper method만 단일 경로로 모은다. 왕복 정밀도 기준은 EPSG:5179 x/y 각각 `0.001m` 이하로 둔다.

**문서/검증**: 상세는 `docs/t174-coordinate-transform.md`에 기록했다. Windows focused run은 28 passed/1 skipped이며 Ruff와 mypy가 통과했다. WSL ext4 미러에서 backend pytest 856 passed/52 skipped, Ruff, mypy, import-linter, OpenAPI check를 통과했다.

## 2026-06-16 (T-160 DB readiness/degradation 신호)

**작업**: `/v1/healthz`는 DB를 건드리지 않는 liveness로 유지하고, 새 `/v1/readyz`를 추가했다. Readiness 응답은 `ready`, `degraded`, `components.database`, `components.pool`을 반환하며 DB probe와 SQLAlchemy pool 상태를 분리해서 보여준다.

**결정**: pool이 capacity까지 checked-out이고 checked-in이 없으면 DB checkout을 새로 만들지 않고 즉시 503을 반환한다. DB 단절·timeout·client 미시작은 `ready=false`와 `degraded=true`로 표시한다. Pool utilization 0.8 이상은 트래픽 수신은 가능하므로 200을 유지하되 `degraded=true`로 운영 경고를 노출한다. Readiness DB probe timeout 기본값은 `api_readiness_timeout_ms=1000`이다.

**문서/검증**: 상세는 `docs/t160-db-readiness.md`에 기록했다. `docs/tasks.md`에서는 T-160을 완료로 옮기고 다음 Agent A 작업을 T-174로 갱신한다. WSL ext4 미러에서 backend pytest 854 passed/51 skipped, Ruff, mypy, import-linter, OpenAPI check, UI lint/type-check/test/build를 통과했다. React Doctor는 `errorCount=0`, 기존 경고 16건이다.

## 2026-06-16 (T-157 pg_stat_statements 상시 수집·노출)

**작업**: `ops.pg_stat_statements_snapshots` table/Alembic migration을 추가하고, `AdminRepository`/`AsyncAddressClient`/Admin router에 `pg_stat_statements` top-N snapshot 조회·수집 표면을 붙였다. API lifespan scheduler는 기본 5분마다 시작 시 1회 포함 capture를 수행하고, `/metrics`는 최신 persisted snapshot을 Prometheus gauge로 노출한다. `/admin/ops`에는 top-N panel과 수동 capture 버튼을 추가했다.

**결정**: query 원문은 Prometheus label로 노출하지 않는다. label은 `rank`, `operation`, `query_fingerprint`만 쓰고, Admin `query_preview`는 literal/숫자를 `?`로 마스킹한 뒤 500자로 제한한다. 수동 capture와 scheduler는 PostgreSQL advisory transaction lock을 공유해 중복 실행을 막는다.

**문서/검증**: 상세는 `docs/t157-pgstat-observability.md`에 기록했다. `docs/tasks.md`에서는 T-157을 완료로 옮기고 다음 Agent A 작업을 T-160으로 갱신한다. WSL ext4 미러에서 backend pytest 849 passed/51 skipped, ruff, mypy, lint-imports, OpenAPI check, UI lint/type-check/test/build를 통과했다. React Doctor는 `JobProgress` prop-state sync error와 이번 `OpsPanel` giant component warning을 해소해 `errorCount=0`으로 통과했고, 기존 source-files/backups warning 16건은 별도 후속 정리 대상으로 남긴다.

## 2026-06-16 (Agent A 남은 작업 진행순서 재정렬)

**작업**: `docs/tasks.md`의 병행 운영 규칙을 다시 확인하고, Agent A(Codex)에 남은 성능·안정성·정확도 작업의 실행 순서를 재정렬했다.

**결정**: 번호순이 아니라 의존성과 검증 기반을 우선한다. 순서는 기반 관측·헬스(`T-157`/`T-160`/`T-174`) → 풀 포화·fail-fast(`T-154`/`T-145`/`T-161`/`T-159`) → 고부하 회귀 gate(`T-163`/`T-164`) → 정확도·결정성(`T-171`/`T-172`/`T-173`/`T-175`/`T-176`/`T-165`) → 쿼리·공간 최적화(`T-143`/`T-142`/`T-155`/`T-156`) → maintenance/API 계약(`T-146`/`T-162`/`T-144`) → 백업/복원 A 몫(`T-238`/`T-245`/`T-247`) → 최종 gate(`T-153`)다.

**검증**: docs-only 변경이다. `docs/resume.md`의 "다음 한 작업"도 같은 순서로 갱신한다. 리뷰 반영(fixup) PR은 추가 리뷰하지 않는 규칙을 유지한다.

## 2026-06-16 (T-170 v2 producer 1:N candidate-list 전환)

**작업**: v2 geocode producer의 단일 후보 collapse를 풀었다. `core/v2.py`에 후보 dedup helper와 geocode 응답 병합 helper를 추가했고, `AsyncAddressClient.geocode()`는 local v1 primary 후보와 보조 road geometry 후보를 같은 `candidates` tuple 안에 병합한다.

**결정**: public wire schema는 바꾸지 않는다. `CandidateV2.candidate_id`가 아직 없으므로 dedup은 `national_point_number`, `bd_mgt_sn`, `rncode_full`, 행정구역 코드, POI 이름/좌표, fallback metadata 순서로 처리한다. 후보 순서는 먼저 나온 후보를 유지해 v1 primary를 보존한다.

**검증**: 상세는 `docs/t170-v2-multicandidate-producer.md`와 ADR-057에 기록했다. 단위 테스트는 primary+보조 후보 병합과 dedup 후 limit 적용을 추가했다.

## 2026-06-16 (T-169 v2 enum 정직화)

**작업**: v2 후보 enum을 실제 producer 의미 기준으로 정리했다. `V2MatchKind`에서 미사용 `postal`/`category`를 제거하고 `detail`/`poi`를 추가했다. 장소 검색 결과는 `keyword`가 아니라 `poi` 후보로 변환한다.

**결정**: 국가지점번호 후보는 EPSG:5179 10m cell 중심 계산 좌표이므로 v2 `point_precision="grid_cell"`을 사용한다. `V2Source`에서는 provider가 아닌 `cache`를 제거하고, v1 `source="cache"`가 들어오면 v2에서는 `local`로 접는다. ADR-056에 배경과 후속 범위를 남겼다.

**문서/검증**: 상세는 `docs/t169-v2-enum-honesty.md`에 정리했다. OpenAPI와 UI 생성 타입 갱신이 필요하다. 단위 테스트는 dead enum 거절, `detail`/`poi`/`grid_cell` 수용, place→poi 변환, SPPN grid_cell 변환을 추가했다.

## 2026-06-16 (T-166~T-168 국가지점번호 계산 좌표 first-class 노출)

**작업**: 국가지점번호 forward geocode의 `TL_SPPN_MAKAREA` gate를 제거했다. 유효한 국가지점번호 문자열이면 `core.sppn` 계산식으로 EPSG:5179 10m cell 중심을 만들고, PostGIS 투영 helper로 EPSG:4326 좌표를 반환한다. `TL_SPPN_MAKAREA`는 좌표 생성 조건이 아니라 `x_extension.sppn_makarea` enrich로만 남긴다.

**보강**: `core.sppn` parser/formatter에 한국 SPPN 지원 envelope를 추가해 명백한 바다·국경 밖 grid code를 거절한다. reverse geocode는 입력 좌표를 EPSG:5179로 투영한 뒤 formatter를 배선해 `x_extension.national_point_number`를 반환하고, v2 reverse는 makarea가 없어도 `match_kind="sppn"` 후보를 노출한다.

**문서/검증**: 상세는 `docs/t166-t168-sppn-first-class.md`에 정리했다. 단위 테스트는 forward makarea 없음, reverse makarea 없음, envelope 거절, v2 후보 metadata, SPPN 투영 SQL을 추가했다. DTO 변경이 있으므로 OpenAPI와 UI 생성 타입을 갱신한다.

## 2026-06-16 (T-141 SQL/REST 고부하 benchmark matrix)

**작업**: T-047/T-138 단발 SQL/REST benchmark를 운영형 matrix로 묶는 `scripts/run_t141_load_matrix.py`를 추가했다. workload는 `actual_mix`, `worst_case_mix`, `adversarial_fuzzy`, `reverse_polygon_heavy`로 나누고, phase는 steady/burst/recovery/soak, concurrency는 1/4/16/64/128/256을 지원한다. SQL은 pool checkout·DB execute·`pg_stat_statements` delta를, REST는 응답 크기와 admin summary endpoint를 함께 기록할 수 있다.

**검증/산출물**: DB 없는 plan-only artifact를 `F:\dev\geodata\t141-load-matrix\20260616-r1\plan\`과 `...\full-plan\`에 남겼다. Full plan은 64개 profile이다. 단위 테스트는 workload weighting, REST admin case, plan serialization을 검증한다.

**제약**: 실제 T-213 r3 SQL live smoke는 Windows async event loop 문제를 runner에서 고친 뒤 재시도했지만, 현재 `127.0.0.1:5432`가 listen 중이 아니라 connection timeout으로 실패했다. 이 저장소는 DB를 직접 구동하지 않으므로 live 고부하 수치는 남기지 않았고, 성능 결론도 내리지 않는다. 상세는 `docs/t141-load-matrix.md`.

## 2026-06-16 (T-140 geocoder/reverse golden corpus)

**작업**: 정확도 회귀 방지용 static golden corpus 23개 case를 `tests/fixtures/geocoder_golden_corpus.json`에 추가하고, `scripts/run_geocoder_golden_corpus.py`로 fixture/schema 검증과 live DB 실행을 모두 지원하게 했다. 범위는 도로명 exact/fuzzy, 지번, reverse nearest/boundary, search, zipcode, 국가지점번호, negative, 후속 seed(행정구역/건물명/사서함/도서/산지/동명이인 도로명)를 포함한다.

**결정**: 기본 live 실행에서는 `optional-source`와 `future-followup` 태그를 제외한다. epost 사서함/다량배달처와 아직 기대 field를 좁히지 않은 ranking/boundary seed는 fixture에는 남기되, T-165/T-171/T-172/T-176에서 구체 expected field로 승격한다. Runner는 `query_id`를 제거한 stable response hash와 `golden_fields` snapshot을 artifact에 남긴다.

**검증**: WSL ext4 미러에서 새 단위 테스트 5개와 fixture run이 통과했다. Fixture artifact는 `F:\dev\geodata\t140-geocoder-golden-corpus\20260616-r1\fixture\`에 보존한다. Live mode는 T-213 r3 DB명으로 시도했지만 현재 세션의 WSL `.env` `KTG_PG_DSN` credential이 로컬 PostgreSQL 인증과 맞지 않아 DB 접속 전 단계에서 실패했다. 올바른 DSN을 주입하면 같은 runner로 재실행한다.

## 2026-06-16 (T-138 read-mostly serving 성능 benchmark)

**작업**: T-213 r3 기준 DB(`kor_travel_geo_t213_20260615_r3`)에서 SQL 2,000 case/32,000 measurement와 REST 425 case/1,275 measurement를 재측정했다. Q4 broad search threshold `0.42`, `limit-before-join` 후보를 같은 corpus로 비교하고 `docs/t138-read-heavy-serving-performance.md`에 정리했다.

**결정**: 이번 단계에서는 production index/MV/API SQL을 바꾸지 않는다. SQL baseline worst c64 p95는 `Q4_SEARCH/search_fuzzy=289.146ms`, REST fixed run worst c64 p95는 `Q1_ROAD_EXACT/geocode_road=350.545ms`로 T-214/T-216 band 안이다. Q4 threshold와 join 지연 후보는 p95를 개선하지 못했다. 대신 REST latency harness에서 synthetic `search_fuzzy` case가 `NOT_FOUND`를 정상 latency 표본으로 인정하도록 보정했다.

**후속**: T-139는 즉시 착수하지 않는다. checkout 대기와 high-load tail은 T-141/T-154/T-155/T-156/T-146에서 이어서 다룬다. Artifact는 `F:\dev\geodata\t138-read-heavy-serving-performance\20260616-r1\`에 보존한다.

## 2026-06-16 (T-137 C11 후속 종합 gate 및 ADR-051 재판정)

**작업**: T-129~T-134와 Admin UI 반영 T-220/T-221을 종합해 C11 최종 gate를 닫았다. 새 문서 `docs/t137-c11-final-gate.md`를 추가하고, ADR-051·T-118·T-125·tasks/resume를 같은 결론으로 갱신했다.

**결정**: Blanket C11은 T-125/T-129/T-130 근거로 계속 no-go다. Guarded `centroid_c4_50_c6_c7_move_500` 정책은 T-131/T-132에서 C4/C6/C7 오류 0을 재현했지만 100m 초과 이동 10,099건과 기준월 차이가 남는다. T-133 shadow serving은 rollback/cleanup은 통과했지만 SQL max p95 회귀 83.087%, REST max p95 회귀 132.447%로 성능 gate가 실패했다. 따라서 C11은 validation-only로 고정하고, ADR-051은 accepted로 전환하지 않는다.

**후속**: T-119는 착수하지 않는다. 새 같은 기준월 C11 원천 또는 동등한 새 증거, correctness 무회귀, SQL/REST p95 회귀 5% 이하, rollback, ADR-055 구현 계획, ADR-051 accepted PR, 사용자 명시 승인이 모두 갖춰질 때만 재논의한다. 다음 Agent A 후보는 T-138/T-140/T-141 또는 T-127이다.

## 2026-06-16 (T-134 C11 좌표 출처 노출 계약)

**작업**: C11이 나중에 다시 serving 후보로 논의될 때 v1/v2 응답에서 좌표 출처를 어떻게 표현할지 `docs/t134-c11-coordinate-source-contract.md`와 ADR-055로 확정했다. `pt_source`는 coarse enum `entrance`/`centroid`만 유지하고, `c11_bundle_guarded` 같은 세부 원천명은 `coord_source_detail`로 분리한다.

**결정**: v1 VWorld 호환 표면에는 최상위나 `result` 내부 field를 추가하지 않는다. 필요 시 `response.x_extension.pt_source`/`coord_source_detail`만 사용한다. v1 reverse는 후보별 detail을 새로 노출하지 않고, v2는 `CandidateV2.point_precision`과 `metadata.pt_source`/`metadata.coord_source_detail`을 사용한다. 현재 코드에는 해당 DTO field가 없으므로 이번 작업은 OpenAPI/typegen/code 변경 없이 문서와 테스트 계획만 확정했다.

**후속**: T-137에서 C11 최종 gate와 ADR-051을 재판정한다. C11이 계속 no-go면 구현하지 않고, 조건부 go가 되더라도 T-119는 ADR-051 accepted와 사용자 명시 승인 뒤에만 착수한다.

## 2026-06-16 (T-133 C11 shadow serving 성능·rollback 리허설)

**작업**: `scripts/run_t133_c11_shadow_serving_rehearsal.py`를 추가해 T-132 guarded C11 정책을 active serving으로 승격하지 않고 `_ktg_t133_shadow` schema의 shadow `mv_geocode_target`/`mv_geocode_text_search`로 리허설했다. shadow REST 서버용 `KTG_PG_SEARCH_PATH` 설정도 추가했다(기본값은 기존과 같은 `public,x_extension`).

**결과**: flag off public identity는 전후 동일했다(`mv_geocode_target=6,419,795`, point rows `6,404,343`, text-search rows `6,419,795`, sample hash `98b0cc91c67176575a87ddd856156d8d`, active release `54e17e80-312e-46da-a58f-d8b10be37c85`). shadow row count도 public과 같고 guarded C11 적용 row는 3,482,270건이었다.

**Gate**: rollback과 cleanup은 통과했다(`_ktg_t133_shadow` drop, `_ktg_t125_*`/`_ktg_t131_*` 잔존 0). 하지만 SQL/REST p95 성능 gate는 실패했다. 최종 summary 기준 SQL max p95 regression은 83.087%, REST(T-216 c64-425 baseline 대비) max p95 regression은 132.447%다. 오류 row는 0건이므로 correctness 문제가 아니라 shadow search path/table 경로의 latency 회귀다. 따라서 active serving promotion은 계속 금지한다. 상세와 artifact는 `docs/t133-c11-shadow-serving-rehearsal.md`, `F:\dev\geodata\t133-c11-shadow-serving-rehearsal\20260616-r1\`.

## 2026-06-16 (T-132 C11 guarded 후보 검증 harness)

**작업**: `scripts/run_t132_c11_guarded_policy_validation.py`를 추가해 T-131의 `centroid_c4_50_c6_c7_move_500` 정책을 threshold flag 기반으로 반복 검증할 수 있게 했다. 정책 mode, sample CSV/GeoJSON export, 결정적 `summary.json` schema, `coord_source_detail="c11_bundle_guarded"` sample column, 작업 테이블 cleanup 검증을 포함한다.

**결과**: T-213 r3 DB에서 T-131 feature table과 T-125 candidate table을 재사용해 live 검증을 실행했다. 정책은 후보 3,482,270건을 사용해 C3 결측을 같은 수만큼 채우고 candidate C4/C6/C7 오류 0건, p99 이동 64.981m, max 495.345m, 500m 초과 0건을 재현했다. 100m 초과 이동 10,099건 warning이 남아 active serving promotion은 계속 금지한다.

**산출물/검증**: Artifact는 `F:\dev\geodata\t132-c11-guarded-policy-validation\20260616-r1\`, 상세는 `docs/t132-c11-guarded-policy-validation.md`에 기록했다. 실행 후 `_ktg_t125_*`와 `_ktg_t131_c11_policy_features` 작업 테이블 cleanup `passed=true`를 확인했다. Windows와 WSL ext4 미러에서 focused pytest/ruff/mypy가 통과했다.

## 2026-06-16 (PR #210~#217 사후 리뷰 후속 반영)

**작업**: Claude Code의 최근 병합 PR #205/#206/#208/#210/#211/#213/#214/#215/#217에 사후 리뷰 코멘트를 남기고, M급 결함 중 복원 preflight/cleanup에 직접 영향을 주는 항목을 fixup으로 반영했다.

**수정**: restore dry-run과 실제 restore version guard가 현재 앱 DB가 아니라 실제 `target_dsn` 클러스터의 PostgreSQL/PostGIS 버전을 조회한다. dry-run의 target DB 접속/존재 확인 실패와 target version query 실패는 warning이 아니라 blocker로 처리한다. 실패 cleanup은 target DB 이름을 런타임 검증한 뒤 quote하고, quarantine 이름은 PostgreSQL 63자 제한 안에 들어오도록 잘라 생성한다. 전체 Windows 단위 테스트 중 함께 드러난 `TL_SPPN_MAKAREA` ZIP member prefix의 OS별 separator 회귀도 `PurePosixPath`로 고쳤다.

**문서/검증**: 상세는 `docs/postmerge-review-fixups-pr210-pr217.md`에 기록했다. Windows `pytest -q`는 758 passed/53 skipped로 통과했고, WSL ext4 mirror에서는 `pytest -q` 761 passed/50 skipped, `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`가 모두 통과했다.

## 2026-06-16 (PR #142/#145/#149 리뷰 후속 반영)

**작업**: 전체 PR review thread 스캔에서 남아 있던 source registry 계열 unresolved thread 7건을 코드로 반영했다. register coverage 검증을 full member 검증에서 분리하고, `revalidate_group`의 child state 갱신 순서를 바로잡았으며, janitor multipart abort key를 실제 upload endpoint layout과 맞췄다.

**수정**: `source_reconcile`은 RustFS object scan limit을 실제 `list_objects`에 적용하고, `import_object` resolve가 registry 등록 없이 item을 닫지 않도록 차단한다. `delete_object`는 object가 살아 있는데 RustFS client가 없으면 DB row를 `hard_deleted`로 바꾸지 않고 `blocked:rustfs_unavailable`을 반환한다.

**문서/검증**: 상세 매핑은 `docs/postmerge-review-fixups-pr142-pr149.md`에 기록했다. Windows 단위 테스트 94개, 변경 파일 ruff, 변경 source mypy는 통과했다. T-210 통합 테스트는 현재 Windows 환경에서 DB-gated 케이스 대부분이 skip되고 실행 가능한 3개만 통과했으므로 WSL ext4 미러에서 추가 확인한다.

## 2026-06-16 (T-131 C11 guarded policy simulation)

**작업**: `scripts/run_t131_c11_guarded_policy_simulation.py`를 추가해 C11 후보를 blanket 승격하지 않는 guarded policy 7개를 오프라인으로 비교했다. T-129/T-130 후보 테이블을 재사용하고 `_ktg_t131_c11_policy_features` feature table에서 C4/C6/C7, baseline 결측, movement budget을 집계했다.

**결과**: blanket C11은 candidate C4/C6/C7 오류가 68/3,635/9,896이라 계속 no-go다. `centroid_c4_50_c6_c7_move_500`은 C3 결측 3,482,270건을 채우면서 candidate C4/C6/C7 오류 0건, p99 이동 64.981m, max 495.345m, 500m 초과 0건으로 가장 보수적인 반복 검증 후보가 됐다. 다만 100m 초과 이동이 10,099건 남아 active serving promotion은 여전히 금지한다.

**산출물**: `F:\dev\geodata\t131-c11-guarded-policy-simulation\20260616-r1\`에 `summary.json`, `policy_summary.csv`, 재현 SQL을 보존했다. 상세는 `docs/t131-c11-guarded-policy-simulation.md`에 정리했다. T-132에서 재사용할 수 있도록 `_ktg_t125_*`와 `_ktg_t131_*` 작업 테이블은 남겨 두었다.

## 2026-06-16 (T-130 C11 C4/C6/C7 회귀 원인 분석)

**작업**: `scripts/run_t130_c11_regression_root_cause.py`를 추가해 T-125에서 악화된 C4/C6/C7을 row-level로 분석했다. T-129에서 남긴 `_ktg_t125_*` 후보 테이블을 재사용하고, baseline serving 출입구와 C11 후보점의 건물·우편번호·행정구역 polygon 오류를 같은 row에서 비교했다.

**결과**: C4 over500 68건은 candidate regression 52건, shared error 16건이다. C6는 candidate error 3,635건 중 candidate regression 2,834건, shared 801건, 개선 2건이며, 회귀 2,834건 중 2,827건은 기존 baseline 출입구가 없어 평가 대상이 아니던 row다. C7는 candidate error 9,896건 중 candidate regression 3,087건, shared 6,809건, 개선 6건이며, 회귀 3,087건 중 3,077건은 baseline 출입구 결측 row다.

**문서화**: GitHub PR thread 스캔 중 Windows Python 기본 encoding(cp949)이 GitHub UTF-8 JSON을 잘못 디코딩해 실패한 패턴과, `gh pr merge`가 repo 생략 시 로컬 worktree checkout 충돌을 일으키는 패턴을 `docs/agent-failure-patterns.md`에 추가했다.

**산출물**: `F:\dev\geodata\t130-c11-regression-root-cause\20260616-r1\`에 case별 CSV/GeoJSON, `summary.json`, 재현 SQL을 보존했다. 상세는 `docs/t130-c11-regression-root-cause.md`에 정리했다. T-131에서 재사용할 수 있도록 작업 테이블은 계속 남겨 두었다.

## 2026-06-16 (T-129 C11 outlier 원인 태깅)

**작업**: `scripts/run_t129_c11_outlier_triage.py`를 추가해 T-125의 C11 후보 100m 초과 outlier 14,433건 전체를 자동 태깅했다. 기존 T-125 staging/candidate 생성 함수를 재사용하고, row별 건물·우편번호·행정구역 containment, 경도 약 2도 shift, 다중 후보, natural-key polygon 미매칭, 기준월 차이를 CSV/GeoJSON/summary로 export한다.

**결과**: primary tag는 `candidate_coordinate_error=13,000`, `current_representative_error=899`, `source_month_drift_possible=287`, `key_mismatch=210`, `crs_or_source_coordinate_error=33`, `manual_review=4`다. 전체 outlier는 후보 202604와 텍스트 202605 기준월 차이를 secondary tag로 갖지만, 단독 원인으로 보지 않고 공간/key 신호가 약한 경우에만 primary로 승격했다.

**산출물**: `F:\dev\geodata\t129-c11-outlier-triage\20260616-r1\`에 `summary.json`, `outlier_tags.csv`, `outlier_tags.geojson`, `representative_samples.sql`을 보존했다. 상세는 `docs/t129-c11-outlier-triage.md`에 정리했다. T-130에서 재사용할 수 있도록 T-213 r3 DB의 `_ktg_t125_*` 작업 테이블은 남겨 두었다.

## 2026-06-15 (고성능 geocoder와 Admin UI 안정화 task 보강)

**작업**: 사용자 지시에 따라 T-140~T-153을 추가했다. Agent A(Codex)는 geocoder/reverse-geocoder golden corpus, 고부하 SQL/REST benchmark matrix, reverse 공간조회 최적화, geocode/search query plan 안정화, 성능 우선 API 계약 재설계, backpressure/fail-fast, post-load read-optimized maintenance를 맡는다. Agent B(Claude Code)는 성능·검증 artifact Admin UI 노출, source-files Playwright e2e matrix, 파일 적재 UX, deterministic fixture harness, 운영 편의 기능, 접근성·회복성 e2e를 맡는다.

**결정**: 아직 배포 단계가 아니므로 호환성 유지와 코드 수정 최소화보다 성능·안정성을 우선한다. API 계약 변경, MV 적극 활용, 인덱스/통계/maintenance 조정, 더 과격한 DB 구조 변경은 모두 후보가 될 수 있다. 단, DB 구조 변경은 T-139의 별도 변경 DB 비교 workflow를 거쳐 현 DB와 같은 corpus로 검증한 뒤 실제 migration Task를 다시 분리한다.

## 2026-06-15 (read-heavy 성능 최적화 task 추가)

**작업**: 적재 후 write가 사실상 없고 read가 대부분이라는 운영 전제를 반영해 T-138/T-139를 `docs/tasks.md`에 추가했다. T-138은 현재 구조 안에서 benchmark, index, MV, 통계, query plan, API 계약을 조정하는 속도 튜닝 작업이고, T-139는 T-138으로 충분히 빠르지 않을 때 별도 변경 DB를 만들어 현 DB와 구조 변경안을 비교하는 후속 작업이다.

**결정**: 아직 배포 전이므로 성능 작업에서는 호환성 유지와 코드 수정 최소화보다 성능·안정성을 우선한다. API 계약 변경이 payload, query path, precomputed response, geometry 제공 방식, pagination 정책을 더 빠르고 안정적으로 만든다면 후보로 포함한다. 계약을 바꾸면 OpenAPI/typegen/UI/문서/회귀 테스트와 migration note를 같은 흐름에서 갱신한다. DB 구조 변경은 즉시 현재 DB에 섞지 않고, 변경 DB와 현 DB를 같은 원천, 같은 commit, 같은 benchmark corpus로 비교한 뒤 최적안을 문서화한다. 실제 migration은 T-139 결론 뒤 별도 후속 Task로 다시 쪼갠다.

## 2026-06-15 (T-125 후속 Action task 분할)

**작업**: T-125 `blocked / no-go` 결과를 바로 T-119 구현으로 넘기지 않고, 후속 검증과 UI 반영을 T-129~T-137로 세분화해 `docs/tasks.md`에 등록했다. outlier 원인 태깅, C4/C6/C7 회귀 분석, guarded policy simulation, 검증 harness 확장, shadow serving 성능·rollback, v1/v2 노출 계약, Admin UI 정합성 감사, T-125 적재·승격 보류 상태 UI 반영, 최종 gate/ADR-051 재판정으로 나눴다.

**결정**: 실제 파일이 RustFS/source registry에 등록됐다는 사실과 active serving 좌표로 활용 중이라는 사실을 UI에서 분리해야 한다. `T-135`는 실제 활용 파일과 Admin UI 표시의 정합성 감사로, `T-136`은 T-125/T-216 이후의 등록·검증·승격 보류 상태를 Admin UI에 반영하는 구현 작업으로 둔다. T-119는 T-129~T-137, ADR-051 accepted, 사용자 승인 전까지 계속 보류한다.

## 2026-06-15 (T-128 optional 원천 최종 사용 판정)

**작업**: PR #193/#194의 Claude Code clean-slate v2 분석을 확인했다. 두 PR 모두 GitHub conversation comment, review, review thread가 0건이라 별도 comment 반영은 없었고, PR 문서 본문 의견을 T-125 C11 no-go 결과와 합쳐 최종 판정으로 정리했다.

**결정**: `docs/optional-source-usage-decision.md`를 새 source-of-truth로 추가했다. 국가지점번호 좌표는 `core.sppn` 계산값으로 활용하고, `TL_SPPN_MAKAREA`는 zone context로 유지한다. `도로명주소 건물 도형`의 C11 출입구점은 T-125에서 p95/p99/outlier와 C4/C6/C7 회귀가 확인됐으므로 현행 대표 좌표 ranking에 blanket 승격하지 않는다. `상세주소DB`와 `건물군 내 상세주소 동 도형`은 상세주소 typed feature 후보로 두되 호별 좌표처럼 표시하지 않는다. `주소DB`, `건물DB`, `민원행정기관전자지도`, 국가지점번호 grid/center는 기본 주소 좌표 원천이 아니라 검증·별도 기능 후보로 둔다.

**문서**: ADR-054를 accepted로 추가하고, `docs/source-data-accuracy-review.md`와 `docs/backup-restore-source-inventory.md`는 최종 판정 문서를 우선 참조하도록 갱신했다.

## 2026-06-15 (T-125 C11 serving 사전 검증 완료)

**작업**: `scripts/run_t125_c11_serving_preflight.py`를 추가해 T-213 r3 DB에서 C11 `roadaddr_building_shape_bundle` 후보를 staging으로 만들고 기존 `mv_geocode_target` 대표점과 비교했다. `TL_SGCO_RNADR_MST`에는 `BD_MGT_SN`이 없으므로 26자리 `ADR_MNG_NO`를 후보 `bd_mgt_sn`으로 사용했고, C4는 전자지도 polygon의 직접 `bd_mgt_sn`이 아니라 natural key로 비교했다.

**결과**: T-125 gate는 `blocked / no-go`다. 후보 coverage는 matched 6,404,009건, current-only 15,786건, candidate-only 2,156건이다. 거리 impact는 p95 `22.801m`, p99 `54.283m`, 100m 초과 14,433건이며, C3 결측은 3,513,854건에서 15,786건으로 줄었지만 C4 over500 16→68, C6 ERROR 803→3,635, C7 ERROR 6,815→9,896으로 악화됐다.

**후속**: ADR-051은 `proposed` 유지, T-119는 계속 보류한다. Artifact는 `F:\dev\geodata\t125-c11-serving-preflight\20260615-r2\`, 상세는 `docs/t125-c11-serving-preflight-result.md`에 남겼다. 검증 완료 후 `_ktg_t125_*` 작업 테이블은 모두 삭제했다.

## 2026-06-15 (T-106 v1 VWorld geocode/reverse 호환 반영)

**결정**: ADR-053으로 T-106의 호환 수준을 REST v1 geocode/reverse의 VWorld HTTP envelope/key/대소문자 호환으로 확정했다. byte-for-byte VWorld 원응답 동일성은 목표로 두지 않고, 로컬 보강 정보는 기존 ADR-003 원칙대로 `x_extension`에 유지한다.

**수정**: `/v1/address/geocode`와 `/v1/address/reverse` 정상 응답을 `{"response": ...}`로 감싸고, HTTP 직렬화에서 `service.name=address`, `operation=getCoord/getAddress`, 응답 `type` 대문자를 내도록 했다. geocode `simple`/`refine` 생략 규칙과 reverse `simple` 파라미터를 반영했다. v1 geocode/reverse 요청 검증·도메인 에러는 VWorld식 `response.error.level/code/text`로 분기한다.

**검증**: DB 없이 dependency override 기반 v1 HTTP 회귀 테스트를 추가해 envelope, 대문자 type, `simple`, 요청 검증 error object를 고정했다. `openapi.json`, `kor-travel-geo-ui/types/api.gen.ts`, `kor-travel-geo-ui/lib/schemas.gen.ts`를 재생성했다.

**프론트엔드 진단**: React Doctor 재실행 중 기존 source-files UI의 label 접근성 진단과 upload session SSE hook의 prop-change state sync error가 발견되어 함께 정리했다. 최종 React Doctor는 error 0, warning 7(source-files 구조 리팩터 제안) 상태로 통과했다.

## 2026-06-15 (PR #187 리뷰 후속 반영)

**작업**: 머지된 PR #187의 post-merge 리뷰 코멘트를 확인했다. formal review thread는 없고 top-level 상세 리뷰 1건이었으며, blocking은 없었다. Low 후속 2건 중 `_canonical_layer_name`의 dot-delimited 가정은 코드로 반영하고, optional single-file category 상세 validator 부족은 T-127 백로그로 분리했다.

**수정**: `source_member_scan`의 layer token 추출을 dot 전용에서 token boundary 기반으로 넓혀 underscore/hyphen/space 같은 구분자도 허용했다. 구분자 없이 완전히 붙은 vendor 파일명은 계속 full-stem fallback으로 남겨 구조 검증이 missing layer로 실패하게 한다. 공급자 파일명 테스트에 underscore 구분 케이스와 full-stem 오인 방지 assertion을 추가했다.

## 2026-06-15 (T-216/T-126 live acceptance 완료)

**작업**: 사용자가 RustFS를 올린 뒤 T-126 잔여 live acceptance를 실행했다. 기본 `.env`의 `kor_travel_geo`는 T-213 기준 DB가 아니어서, 실행 wrapper에서 DB 이름만 `kor_travel_geo_t213_20260615_r3`로 명시 치환했다. RustFS endpoint `http://127.0.0.1:12101`, bucket `kor-travel-geo` 접근을 확인하고 prefix `kor-travel-geo/t216/20260615-r2`를 사용했다.

**수정**: 실제 optional shape bundle ZIP의 SHP 파일명이 `Total.JUSURB.20260501.TL_...11000.shp` 형태라 기존 `source_member_scan`이 전체 stem을 layer명으로 잡아 구조 검증이 실패했다. scanner가 알려진 layer명을 파일명 내부 token에서 추출하도록 보강했고, `TL_SPBD_ENTRC_DONG`이 `TL_SPBD_ENTRC`로 접히지 않도록 긴 layer명 우선 매칭을 적용했다. runner의 구조 검증 실패 메시지도 part별 이유를 포함하게 했다.

**결과**: `scripts/run_t126_acceptance_followup.py --execute`로 optional source 8개 category/40개 archive를 source registry에 등록했다. base source match set은 `a0c2d514-a91d-44c4-bdb6-0bc4771ae61a`, custom source match set은 `0c7d7ee7-75bf-4a1e-ae0b-015485e73656`이다. C11~C17 run-validation은 `runnable=7`, `skipped=0`, `failed=0`, quarantine 0건이다.

**REST**: 기존 `12501` API는 admin ops 조회가 500이라 수용검증 서버로 쓰지 않았다. WSL 미러에서 T-213 DSN, pool `20/64`, GeoIP gate off, uvicorn worker 1/uvloop 조건으로 임시 API를 `127.0.0.1:12518`에 띄우고 benchmark 후 종료했다. 동일 표본 425 REST case 결과는 error 0, worst c64 p95 `Q4_SEARCH/search_hint=415.022ms`로 T-214 기준 `534.031ms` 이하라 수용했다. `--max-cases-per-sql`을 빠뜨린 1800 case exploratory run은 수용 판정에서 제외하고 artifact만 보존한다.

**검증**: WSL ext4 미러에서 `pytest tests/unit/test_t203b_member_scan.py -q` 4 passed, 전체 `pytest -q` 674 passed/47 skipped, ruff 통과, mypy 통과, import-linter `Layered architecture KEPT`를 확인했다. Artifact는 `F:\dev\geodata\t216-acceptance\20260615-r2\`, 상세는 `docs/t216-live-acceptance.md`.

## 2026-06-15 (T-126 phase ② 수용 후속 준비)

**작업**: T-215에서 남긴 C11~C17 optional source run-validation과 REST c64 tail 후속을 진행했다. `scripts/run_t126_acceptance_followup.py`를 추가해 `F:\dev\geodata\juso\unused\`의 optional 검증 원천 8개 category/40개 archive를 source registry에 등록하고, 기존 active source match set에 optional group을 더한 `custom` match set으로 `run_consistency_validation()`을 실행할 수 있게 했다. rebuild/promote는 하지 않는다.

**수정**: C17 registry 입력을 독립 category처럼 보이던 `navi_full.match_jibun`에서 실제 업로드 category `navi_full` + `member_flag="navi_full.match_jibun"`로 정정했다. `tl_juso_parcel_link`는 source archive가 아니라 active serving DB table이므로 `requires_active_table` metadata로 남겼다. run-validation 정상 입력도 `source_file_group_id`를 응답에 보존하도록 고쳤고, API run-validation은 현재 presence/integrity gate만 실행한다는 범위를 주석/문서로 명확히 했다.

**성능 하네스**: `scripts/benchmark_api_latency.py` artifact schema를 `2`로 올리고 `--server-profile KEY=VALUE`, `--capture-prometheus`를 추가했다. REST c64 수용 기준은 T-214 기준 `REST c64 worst p95=534.031ms`, error 0으로 다시 고정했다.

**검증**: WSL ext4 미러에서 focused unit `24 passed`, changed-file ruff 통과, `mypy src/kortravelgeo scripts/benchmark_api_latency.py scripts/run_t126_acceptance_followup.py` 통과, `lint-imports` 통과를 확인했다. plan 모드도 optional source 8개 category/40개 archive를 확인했다.

**주의**: 현재 세션에는 `KTG_RUSTFS_*`와 `data/rustfs/config.json`이 없고, API 서버 포트 `12501`/`12514`/`12518`도 응답하지 않아 RustFS verifier 포함 live run-validation과 REST c64 live benchmark는 실행하지 않았다. 남은 실행 절차는 `docs/t126-phase2-acceptance-followup.md`에 정리했다.

## 2026-06-15 (T-213 기준 DB 접속 경로 문서화)

**작업**: 다른 에이전트가 T-214/T-215 기준 데이터를 바로 사용할 수 있도록 `docs/t213-data-preservation.md`에 현재 T-213 r3 baseline 접속 정보를 보강했다. PostgreSQL host/port는 `localhost:5432`, DB는 `kor_travel_geo_t213_20260615_r3`, DSN은 `KTG_PG_DSN` template로 기록하고, RustFS endpoint/prefix, 원천 루트, T-213/T-214/T-215 artifact 루트, WSL/bash와 PowerShell 환경변수 예시를 함께 정리했다.

**주의**: PostgreSQL 기준 DB는 raw `pgdata` 파일 경로가 아니라 `KTG_PG_DSN`으로 접근하는 논리 DB로 문서화했다. DB 계정과 password는 로컬 secret이므로 문서에 쓰지 않는다.

## 2026-06-15 (T-215 phase ② 튜닝·최종 검증 평가 완료)

**작업**: T-213 r3 전용 baseline(`kor_travel_geo_t213_20260615_r3`, serving release `54e17e80-312e-46da-a58f-d8b10be37c85`)에서 T-215 preflight, C1~C10 재실행, C11~C17 run-validation, v1/v2 geocode/search/reverse/zipcode smoke, SQL/REST c64 재측정을 수행했다. 검증 artifact는 `F:\dev\geodata\t215-acceptance\20260615-r1\`에 남겼다.

**결과**: Preflight는 DB/release/snapshot/source match set/row count가 모두 일치했다. v1/v2 smoke는 `경기도 용인시 수지구 성복1로 35` 기준으로 geocode/search/reverse/zipcode 모두 HTTP 200/`OK`였다. C1~C10 새 report는 `consistency_87ce6c3f2d574cfca39976a5a8f74f3d`, `severity_max=ERROR`다. C2 32,496건, C4 `over_500m=16`, C6 803건, C7 6,815건은 known data-quality 상태로 남았고, C10은 `tl_juso_text=202605`와 나머지 `202604` 혼합 WARN이다.

**주의**: C11~C17 run-validation은 현 T-213 r3 `serving_recommended` match set에 보강 검증 원천이 없어 7건 모두 `skipped`였고 실패/quarantine은 0건이었다. SQL c64 재측정은 error 0건, worst p95 `Q4_SEARCH/search_fuzzy=308.617ms`였지만, REST c64 sample은 pool `20/64`에서도 error 0건, worst p95 `Q3_FUZZY_GEOCODE/geocode_fuzzy_hint=3631.900ms`로 T-214보다 크게 악화됐다. REST c64 tail과 C11~C17 optional source run-validation은 T-126 후속으로 분리했다. 상세: `docs/t215-phase2-final-acceptance.md`.

## 2026-06-15 (T-214 phase ② 성능평가·벤치 완료)

**작업**: T-213 r3 전용 baseline(`kor_travel_geo_t213_20260615_r3`, RustFS `kor-travel-geo/t213/20260615-rerun3`, serving release `54e17e80-312e-46da-a58f-d8b10be37c85`)을 preflight로 확인한 뒤 T-214 benchmark를 실행했다. T-213 r3 full-load/rebuild-db 로그를 기준 load 벤치로 사용했고, T-047 SQL/REST 하네스, T-035 MV refresh/swap 하네스, source registry deep rehash/multipart synthetic 하네스, 실제 RustFS quick/deep reconcile을 실행했다.

**결과**: artifact는 WSL mirror에서 생성한 뒤 `F:\dev\geodata\t214-benchmark\20260615-r3\`로 복사했다. SQL benchmark는 오류 0건이며 c64 worst p95가 `Q4_SEARCH/search_fuzzy=245.895ms`다. REST sample benchmark도 오류 0건이며 c64 worst p95가 `Q4_SEARCH/search_fuzzy=534.031ms`다. MV는 `concurrent=126.414s`, `swap-rerun=340.128s`로 측정했고 row count는 `mv_geocode_target=6,419,795`, `mv_geocode_text_search=6,419,795`를 유지했다.

**주의**: 첫 `swap` 측정은 실제 swap 이후 `ANALYZE mv_geocode_target` 단계에서 DB statement timeout에 걸렸다. relation과 row count를 확인한 뒤 `ANALYZE`를 수동 보정했고, statement timeout을 늘려 `swap-rerun.json`으로 최종 측정했다. 실제 RustFS quick/deep reconcile은 등록 DB file missing 없이 prefix orphan object warning 2건(`object_missing_db`)만 남겼다. 상세 결과는 `docs/t214-phase2-performance-benchmark.md`에 정리했다.

## 2026-06-15 (T-214 baseline 재구성 및 Juso 원천 정리)

**작업**: `F:\dev\python-kraddr-geo\data\juso`와 `F:\dev\python-kraddr-geo\data\juso-incoming-20260614`의 Juso 원천을 `F:\dev\geodata\juso`로 복사한 뒤, T-213/T-214가 직접 쓰는 6개 원천만 루트에 남겼다. 현재 쓰지 않는 파일과 과거 snapshot, 검증 전용 묶음은 삭제하지 않고 `F:\dev\geodata\juso\unused\` 아래 같은 상대 경로로 이동했고, 이동 로그는 `unused\move-log.csv`에 남겼다.

**작업**: `scripts/run_t213_live_pipeline.py`의 기본 데이터 루트를 `/mnt/f/dev/geodata/juso`로 우선 탐색하게 바꾸고, 기준년월이 없는 원천은 `202604`로 갈음하는 정책을 plan/summary에 기록하게 했다. NAVI row count table 이름도 실제 테이블명(`tl_navi_buld_centroid`, `tl_navi_entrc`)으로 보정했다. README, SKILL, AGENTS, 개발환경/워크플로/복구 문서, T-213/T-214 handoff 문서에는 공용 `geodata` 원천과 `unused` 보존 규칙, T-213 baseline 보존 정책을 반영했다.

**실행 결과**: T-214 기준 baseline을 전용 DB `kor_travel_geo_t213_20260615_r3`와 RustFS prefix `kor-travel-geo/t213/20260615-rerun3`에 재실행했다. source match set은 `a0c2d514-a91d-44c4-bdb6-0bc4771ae61a`, active serving release는 `54e17e80-312e-46da-a58f-d8b10be37c85`, dataset snapshot은 `1b354560-52bc-4ec6-8760-55fed63d9e98`, load batch는 `batch_ee0c66494eac490ba927e0a689dfd29a`다.

**검증**: source load 6개, consistency check, MV refresh가 모두 `done`이다. row count는 `tl_juso_text=6,419,795`, `tl_locsum_entrc=6,405,091`, `tl_navi_buld_centroid=10,687,317`, `tl_navi_entrc=12,830`, `tl_spbd_buld_polygon=10,687,732`, `tl_roadaddr_entrc=6,404,697`, `tl_sppn_makarea=24,204`, `mv_geocode_target=6,419,795`, `mv_geocode_text_search=6,419,795`다. `경기도 용인시 수지구 성복1로 35` smoke geocode는 `OK` 후보 1건을 반환했다. summary와 run log는 `F:\dev\geodata\t213-baseline\20260615-rerun3\`에 복사했다.

## 2026-06-15 (T-125 C11 serving 사전 검증 문서 보강)

**작업**: T-119 착수 전 빠뜨리면 안 되는 증거를 `docs/t125-c11-serving-preflight.md`에 별도 gate로 고정했다. 기존 `mv_geocode_target` 대표점 대비 impact, C3/C4/C6/C7 회귀, T-047/T-214 계열 성능 회귀, feature flag rollback, v1/v2 노출 정책을 필수 산출물로 분리하고, 하나라도 없으면 ADR-051 accepted 전환과 T-119 착수를 금지한다고 명시했다.

**반영**: `docs/tasks.md`, `docs/resume.md`, `docs/decisions.md` ADR-051, `docs/t118-phase1-go-no-go.md`, `docs/t123-phase1-acceptance.md`, `CHANGELOG.md`가 새 T-125 gate 문서를 참조한다.

## 2026-06-15 (PR #173 backend CI 계층 위반 수정)

**수정**: GitHub Actions backend check가 `kortravelgeo.infra.epost_server_fetch -> kortravelgeo.loaders` import로 계층 규칙을 위반해 실패했다. T-207 server-fetch 서비스는 epost downloader/validation loader를 직접 재사용해야 하므로 파일을 `kortravelgeo.loaders.epost_server_fetch`로 이동하고 admin router import와 unit test monkeypatch 경로를 갱신했다.

## 2026-06-15 (T-207/PR #172 최종 검증)

**검증**: WSL ext4 테스트 미러 `~/dev/kor-travel-geo-codex-test`에서 전체 backend `pytest -q` 657 passed, 47 skipped, 24 warnings를 통과했다. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`도 통과했다.

**검증**: `kor-travel-geo-ui`에서 `npm run lint`, `npm run type-check`, `npm run test` 14 files/63 tests, `npm run build`를 통과했다. `npx react-doctor@latest . --offline --verbose --json`은 `ok=true`이고, T-207 변경으로 생긴 query invalidation/lazy state/unused export/native dialog 경고는 정리했다. 잔여 9개 warning은 기존 `lib/multipart-upload.ts`, `CurrentConfigTab.tsx`, `MatchSetsTab.tsx`, `ReconcileTab.tsx`의 접근성·구조 개선 항목이다.

## 2026-06-15 (T-207 epost server-fetch 완료)

**작업**: PR #172 리뷰 코멘트를 먼저 반영했다. `scripts/run_t213_live_pipeline.py`는 기본 DSN fallback을 제거하고 `--allow-destructive`와 기존 active match set 복구 경로를 추가했으며, 운영 promotion은 `--promote-active-match-set`으로 명시하게 했다. batch consistency/timeout/MV sample 관련 테스트는 문자열 source 검사 대신 fake handler/connection 기반 동작 검증으로 바꿨고, `discover_sido_datasets()`는 malformed 시도 폴더명을 오류 메시지에 포함한다.

**작업**: T-207로 `/v1/admin/source-files/epost-fetch`와 `infra.epost_server_fetch`를 추가했다. 서버는 epost ZIP을 내려받아 사서함/다량배달처 텍스트를 선택하고, T-120 검증 모듈로 검증한 뒤 RustFS source registry에 `single_file`로 등록하고 `pobox_load`/`bulk_load` job을 enqueue한다. `/admin/source-files` 업로드 탭의 `epost 받기` 버튼도 실제 endpoint에 연결했다.

**검증**: focused backend unit/ruff는 통과했다. 전체 backend/frontend 검증은 이어서 실행한다.

## 2026-06-15 (T-213 phase ② 전국 라이브데이터 로딩 완료)

**작업**: `scripts/run_t213_live_pipeline.py`를 추가해 전국 실 원천 6종을 RustFS source registry에 등록하고, `serving_recommended` source match set을 validate/activate한 뒤 rebuild-db source load를 실행했다. destructive 실행은 `--execute`와 `--typed-confirmation "RUN-T213-LIVE <database>"`를 요구하고, force promotion은 별도 사유를 요구하도록 했다.

**실행 결과**: source match set `6eb2b07b-f34f-460a-91ab-a5847a1e979e` 기준 source load 6개 job은 모두 성공했다. 최종 active serving release는 `96e60a10-695c-4a45-ad26-91422eb2f855`, dataset snapshot은 `856537e1-c8f2-44c9-8b8a-c51d0b99c494`다. row count는 `mv_geocode_target=6,419,795`, `mv_geocode_text_search=6,419,795`, `tl_sppn_makarea=24,204`다. smoke로 `경기도 용인시 수지구 성복1로 35` geocode가 `OK` 후보를 반환했다.

**복구 및 보강**: 초기 batch root는 consistency case가 기본 5초 `statement_timeout`에 걸리고, fresh rebuild DB에서 `mv_geocode_target` 생성 전 sample point 보강이 실행되며 실패 이력을 남겼다. 이를 보강해 consistency case별 `SET LOCAL statement_timeout = 0`, MV 존재 시에만 sample point 보강, batch consistency ERROR의 promotion gate 위임, `registered` upload session terminal state, 전자지도 multi-sido staging parent 탐색을 추가했다. 패치 후 post-load recovery로 consistency report `consistency_7238f3fb50e347ccb8b3c6808402e656`와 `mv_refresh` job `job_9d3adfe221214bf3aceb69563a86812e`를 완료했다. 상세: `docs/t213-phase2-live-loading.md`.

**검증**: WSL ext4 테스트 미러에서 관련 ruff/focused unit을 통과했고, T-213 live run artifact는 `artifacts/t213-live-proper-20260614T225300Z/t213-live-recovery-summary.json`에 남겼다. 최종 전체 검증은 문서 갱신 뒤 다시 실행한다.

## 2026-06-15 (T-213 proper 선행 전환)

**작업**: 사용자가 “T-213을 먼저 해야 하면 그거부터 진행”이라고 지시해, T-214 성능평가·벤치 착수 전에 T-213 proper를 먼저 닫는 흐름으로 전환했다. PR #165는 세종 단일 slice 검증이므로, Codex 브랜치는 `agent/codex-t213-proper` 기준으로 전국 신규 파이프라인 적재 실행 경로와 안전장치를 먼저 확인한다.

**상태**: T-125는 T-119 승인 전 선행 gate로 유지하고, T-119는 T-125 완료 + ADR-051 accepted + 사용자 승인 전까지 계속 보류한다. T-214는 T-213 proper 산출물과 active serving release 확인 뒤 재개한다.

## 2026-06-15 (T-125 추가 및 T-214 착수)

**작업**: 사용자 지시에 따라 T-119를 바로 구현하지 않고, C11 출입구 후보의 serving 편입 승인 전 사전 검증 task를 T-125로 추가했다. T-125는 기존 `mv_geocode_target` 대표점 대비 impact, C3/C4/C6/C7 회귀, 성능 회귀, feature flag rollback, v1/v2 노출 정책을 ADR-051 accepted 전환 전 증거로 요구한다.

**상태**: PR #165(T-213 부분 세종 live end-to-end 검증)는 머지됐고, Codex가 post-merge 상세 리뷰 코멘트로 runbook destructive DB 동작 안전장치와 Markdown 한글 문서 정책 정리를 후속으로 남겼다. 현재 Codex 브랜치는 `agent/codex-t214-benchmarks`이며, 다음은 T-214 성능평가·벤치 실행 가능 범위를 확인한다.

## 2026-06-15 (T-124 T-110~T-123 리뷰 후속 검증 완료)

**검증**: WSL ext4 테스트 미러 `~/dev/kor-travel-geo-codex-test`에서 focused unit 56건, `ruff check .`, `mypy src/kortravelgeo scripts/benchmark_phase1_augment_performance.py scripts/run_phase1_augment_reports.py`, `lint-imports`, 전체 `pytest -q`를 통과했다. 전체 테스트 결과는 651 passed, 47 skipped, 24 warnings다. NTFS worktree에서 `git diff --check`를 통과했고, `codegraph sync`는 already up to date였다.

## 2026-06-15 (T-124 T-110~T-123 Claude 리뷰 재조사 후속 반영)

**작업**: 사용자 추가 지시에 따라 PR #137(T-110), #138(T-111), #140(T-112), #141(T-113), #143(T-114), #144(T-115), #146(T-116), #147(T-117), #148(T-118), #150(T-120), #155(T-121), #160(T-122), #161(T-123)의 Claude review comment를 다시 조사했다. 대상 PR 모두 GraphQL review thread 0건이었고, 남은 내용은 상위 감사 코멘트였다.

**반영**:
- T-110/T-115: 공통 SHP/DBF 파일·ZIP iterator와 C15 민원행정기관 POI reader를 stream 경로로 바꾸고, `.shp.xml` metadata sidecar가 SHP 후보가 되지 않게 했다.
- T-112: C12 road adjacency에 `road_geometry_missing`을 추가해 road key match와 road geometry 결손을 분리했다.
- T-113: 상세주소DB 숫자 필드를 parser 단계에서 검증하고, 비숫자는 `member:line` 문맥의 `LoaderError`로 실패하게 했다.
- T-114: C14 coverage용 row count가 DBF deleted record를 제외하도록 보정했다.
- T-110~T-118 문서에 `measure_key_overlap()`, full key/weak key 차이, C12 tolerance와 geometry 결손, C13 숫자 정규화, C14 row count, C17 sample SQL 해석 경계를 보강했다.

**검증**: 진행 중. WSL ext4 테스트 미러에 동기화한 뒤 focused unit, `ruff`, `mypy`, `lint-imports`, 전체 `pytest -q`를 다시 실행한다.

## 2026-06-15 (T-124 T-120~T-123 Claude 리뷰 후속 반영)

**작업**: PR #150(T-120), #155(T-121), #160(T-122), #161(T-123)의 Claude post-merge review와 inline review thread를 재확인하고 비차단 코멘트를 코드/문서에 반영했다. 네 PR 모두 unresolved inline thread 0건, blocking issue 0건이었다.

**반영**:
- T-120: `epost_validation`의 `empty_file` issue가 정상 디코딩 후 0행일 때만 붙는 흐름임을 주석으로 명시했다.
- T-121: C17 실행 분기를 명시하고, 현재 runner가 고정 staging table 이름을 쓰는 순차 실행 전제임을 주석화했다.
- T-122: `ResourceSampler` 종료 timeout을 보수화하고, `/proc/self/status` RSS 단위가 `kB`가 아니면 값을 버리도록 엄격화했다. benchmark Markdown 표는 컬럼 수 검증 helper로 생성하고, preparation 로그와 opt-in parser 테스트를 보강했다.
- T-123: C12/C16의 `_quote_ident_path`, `_quote_ident`, `_optional_float`, `_jsonb_sample` 중복 구현을 `augment_harness` import 재사용으로 줄였다.
- `docs/tasks.md`와 `docs/resume.md`에 T-124 완료 항목을 추가했다.

**검증**: WSL ext4 테스트 미러에서 focused unit 26건, `ruff check .`, `mypy src/kortravelgeo scripts/benchmark_phase1_augment_performance.py scripts/run_phase1_augment_reports.py`, `lint-imports`, 전체 `pytest -q`를 통과했다. 전체 테스트 결과는 649 passed, 47 skipped, 24 warnings다.

## 2026-06-14 (T-123 phase ① 튜닝·최종 검증 평가)

**작업**: T-122 benchmark를 기준으로 phase ① C11~C17 prototype의 staging 튜닝을 적용하고, warm-cache 전국 재측정과 최종 source별 go/no-go를 남겼다.

**반영**:
- `augment_harness`에 `StagingKeyIndexSpec`, staging key index SQL, `ANALYZE` helper를 추가했다.
- C11/C12/C16 staging table에 반복 조인 key btree index와 `ANALYZE`를 적용했다.
- T-122 `materialized/` cache를 hardlink로 재사용해 cold materialization 비용과 warm-cache case 실행 비용을 분리했다.
- C12는 같은 세션에서 no-index A/B(`artifacts/perf/t123-c12-noindex-live/`)를 실행했고, index 포함이 더 빨라 최종 코드에 유지했다.
- `docs/t123-phase1-acceptance.md`를 추가하고 `docs/tasks.md`, `docs/resume.md`, `docs/decisions.md`, `CHANGELOG.md`를 갱신했다.

**실행 결과**: WSL ext4 테스트 미러 `artifacts/perf/t123-phase1-tuned-live/`에서 C11~C17 전체를 3090.891초에 완료했고 실패 0건이었다. T-122 대비 preparation은 848.988초에서 0.059초로 분리됐고, C11은 1284.931초에서 1244.657초로 줄었다. C11 bundle ↔ 전자지도 full key는 intersection 6,405,305건, left overlap 0.992367, right overlap 0.999943, 거리 p95/max 0.0m다. C12~C17은 모두 validation-only로 확정했다.

**결정**: C11은 조건부 serving 후보로 유지하지만 ADR-051은 accepted로 전환하지 않는다. 기존 `mv_geocode_target` 대표점 대비 impact, C3/C4/C6/C7 회귀, feature flag rollback 검증이 아직 없으므로 T-119는 보류한다.

**검증**: WSL ext4 테스트 미러에서 focused unit test 26건, 관련 파일 `ruff check`, 관련 loader `mypy`를 통과했다. 전체 검증은 PR 전 최종 단계에서 다시 수행한다.

## 2026-06-14 (T-122 phase ① 보강 성능평가·벤치)

**작업**: T-121 전국 실행 runner를 재사용해 C11~C17 보강 검증 harness의 wall-time, runner process RSS, process I/O를 case별로 측정하는 T-122 benchmark script를 추가했다. 원천 materialization 비용은 `preparation` phase로 분리해 case 실행시간과 섞이지 않게 했다.

**반영**:
- `scripts/benchmark_phase1_augment_performance.py`를 추가했다. C11~C17 case 선택, 시도 선택, smoke limit, 전자지도 ZIP materialization, C17 7z materialization, PostgreSQL statement timeout, RSS sampling interval, Windows Git metadata 기록을 지원한다.
- `scripts/run_phase1_augment_reports.py`의 case 실행 함수를 `run_phase1_case()`로 공개 재사용 지점화했다.
- `tests/unit/test_t122_phase1_benchmark.py`로 parser, `/proc` parser, I/O delta, human byte formatter, benchmark JSON/Markdown 출력 계약을 고정했다.
- `docs/t122-phase1-augment-benchmark.md`, `docs/tasks.md`, `docs/resume.md`, `CHANGELOG.md`를 갱신했다.

**실행 결과**: WSL ext4 테스트 미러 `artifacts/perf/t122-phase1-live/`에서 전체 3961.937초에 완료됐다. `preparation`은 848.988초, materialized cache 약 17GiB, local write 16.0GiB를 기록했다. C11~C17은 모두 실패 0건이며, case별 wall-time은 C11 1284.931초, C12 270.358초, C13 307.343초, C14 378.739초, C15 17.534초, C16 624.866초, C17 229.178초다. Peak RSS는 C12가 2.2GiB로 가장 높았다. 측정 범위는 runner process `/proc/self/status`와 `/proc/self/io`이며 PostgreSQL server I/O는 제외된다.

**검증**: NTFS worktree와 WSL ext4 테스트 미러에서 `pytest tests/unit/test_t122_phase1_benchmark.py tests/unit/test_t121_phase1_runner.py -q`, 관련 파일 `ruff check`, `mypy scripts/benchmark_phase1_augment_performance.py scripts/run_phase1_augment_reports.py`를 통과했다. WSL smoke로 C14 제한 실행 artifact 생성을 확인한 뒤 전국 full run을 완료했다.

## 2026-06-14 (T-121 phase ① 전국 라이브데이터 보강 실행)

**작업**: T-111~T-117 prototype을 fixture가 아니라 `F:\dev\kor-travel-geo\data\juso` 전국 실 원천으로 실행하는 T-121 runner를 추가하고, C11~C17 `AugmentReport`와 `source_yyyymm`을 산출했다. ADR-051은 아직 `proposed` 상태이므로 T-119 serving 좌표 scoring은 포함하지 않았다.

**반영**:
- `scripts/run_phase1_augment_reports.py`를 추가했다. C11~C17 case 선택, 시도 선택, sample limit, C14~C17 smoke limit, 전자지도 ZIP materialization, C17 `match_jibun_*.txt` 7z materialization, PostgreSQL statement timeout, Windows Git metadata 기록을 지원한다.
- `tests/unit/test_t121_phase1_runner.py`로 parser, source plan, 전자지도 materialization, summary JSON/Markdown 계약을 고정했다.
- 실제 `TL_SGCO_RNADR_DONG`에 `MULTIPOLYGON`이 포함되어 있어 C13 polygon staging geometry type을 `Geometry`로 넓혔다.
- C15 staging SQL type validator 계약에 맞춰 `source_x_5179`/`source_y_5179`를 `float8`로 고정했다.
- `docs/t121-phase1-live-augment.md`, `docs/tasks.md`, `docs/resume.md`, `CHANGELOG.md`를 갱신했다.

**실행 결과**: WSL ext4 테스트 미러 `artifacts/augment/t121-live/`에서 전체 4305.836초에 완료됐다. C11~C13은 17개 시도 모두 `used=17`, C14~C17은 전국 단일 묶음 `used=1`, 실패 0건이다. C11 bundle ↔ 전자지도 full key는 intersection 6,405,305건, left overlap 0.992367, 거리 p95/max 0.0m다. C12 road key overlap은 0.999850이고 dangling connection ratio는 0.005790이다. C13 출입구 point containment는 0.964754, C14 formatter parent mismatch는 0건, C15 geocode match ratio는 0.976742다. C16/C17 `bd_mgt_sn` 직접 비교 0% 교집합은 T-123에서 key 계약/파서 차이를 재검토한다.

**검증**: NTFS worktree와 WSL ext4 테스트 미러에서 `pytest tests/unit/test_t121_phase1_runner.py tests/unit/test_c13_detail_dong.py tests/unit/test_c15_civil_service_poi.py -q` 및 관련 파일 `ruff check` 통과. WSL smoke로 세종/제한 실행 C11~C17 전체가 실패 0건임을 확인한 뒤 전국 full run을 완료했다. 최신 `origin/main` rebase 후 최종 WSL 검증은 `pytest -q` → 620 passed, 30 skipped, 24 warnings, `ruff check .`, `mypy src/kortravelgeo`, `lint-imports` 통과다.

## 2026-06-14 (T-120 epost 우편번호 수동 적재·검증)

**작업**: epost 사서함·다량배달처 파일을 DB COPY 전에 검증하는 공통 모듈을 추가했다. T-207 server-fetch/RustFS register 흐름에서 같은 검증을 재사용할 수 있도록 파일 검증과 CLI 출력, 로더 hard gate를 분리했다.

**반영**:
- `src/kortravelgeo/loaders/epost_validation.py`를 추가했다. `utf-8-sig`/`cp949` 인코딩, 한글/영문 컬럼 alias, 행수, 필수 컬럼·값, 5자리 우편번호, `PO`/`PG` 사서함 종류, 사서함 번호 정수, 중복 key sanity를 검증한다.
- `pobox_loader.py`와 `bulk_loader.py`가 검증을 통과한 파일만 COPY하도록 했다. `copy_*_rows()`는 기존 row iterable 경로를 유지하고, 파일 기반 `load_*()` 진입점에서만 검증한다.
- `ktgctl load pobox`, `ktgctl load bulk`, `ktgctl load epost`, 선택 `load all-sidos --pobox/--bulk` 경로가 검증 요약을 출력한 뒤 적재한다.
- `download_epost_zip()`은 공공데이터포털 응답이 직접 ZIP이거나 `fileLocplc` XML인 경우를 모두 처리한다.
- GitHub Actions fresh dependency에서 최신 FastAPI가 lifespan 시작 전 `app.routes`를 flatten하지 않아도 route 계약 테스트가 `app.openapi()["paths"]`로 전체 path를 확인하도록 `tests/unit/test_api_app_contract.py`를 보강했다.
- `docs/t120-epost-postal-validation.md`, `docs/tasks.md`, `docs/resume.md`, `CHANGELOG.md`, `docs/external-apis.md`를 갱신했다.

**검증**: NTFS worktree에서 `pytest tests/unit/test_epost_validation.py tests/unit/test_epost_downloader.py tests/unit/test_cli_contract.py -q` → 16 passed. WSL ext4 테스트 미러에서 `pytest -q` → 513 passed, 30 skipped, 24 warnings. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` 통과.

## 2026-06-14 (T-118 phase 1 go/no-go 종합 + serving 편입 ADR 게이트)

**작업**: T-111~T-117 보강 검증 prototype 결과를 종합해 C11~C17의 phase ② registry 입력과 serving 편입 gate를 문서화했다. C11 출입구 계열만 조건부 serving 후보로 남기고, C12~C17은 검증 전용으로 판정했다.

**반영**:
- `docs/t118-phase1-go-no-go.md`를 추가했다.
- C11~C17 source별 판정, `source_yyyymm` evidence 요구, T-206 registry seed 입력, skip 조건, 주요 metric을 정리했다.
- 전자지도 잔여 layer `TL_SPBD_EQB`는 구조 검증 필수 evidence지만 C11~C17 어느 prototype에도 독립 귀속되지 않았으므로 serving 후보가 아니며, 필요하면 C18 또는 C13 확장으로 분리한다고 정리했다.
- `docs/decisions.md`에 ADR-051(proposed)을 추가했다. C11 serving 편입은 전국 metric, 기준월 gate, C3/C4/C6/C7 악화 없음, feature flag 기본 off, v1 호환 노출 정책을 통과하고 ADR이 accepted로 전환된 뒤에만 진행한다.
- `docs/tasks.md`, `docs/resume.md`를 갱신하고 다음 작업을 T-120으로 넘겼다. T-119는 사용자 승인 전까지 보류한다.

**검증**: `git diff --check` 통과. WSL ext4 테스트 미러에서 `pytest -q` → 465 passed, 30 skipped, 24 warnings. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports` 통과.

## 2026-06-14 (T-117 C17 내비 지번 member coverage 검증 prototype)

**작업**: `navi_full` archive 내부 optional member인 `match_jibun_*.txt`를 독립 category가 아니라 `navi_full.match_jibun` 검증 member로 다루는 C17 prototype을 구현했다. `tl_juso_parcel_link`와의 PNU/link coverage를 측정하고 좌표 적재나 serving 후보 승격은 하지 않는다.

**반영**:
- `src/kortravelgeo/loaders/c17_navi_jibun_coverage.py`를 추가했다.
- `match_jibun_*.txt` CP949 pipe text에서 `bjd_cd`, `mntn_yn`, 지번 본/부번, `rncode_full`, 건물번호, `bd_mgt_sn`을 streaming parser로 추출한다.
- PNU는 기존 `infra.pnu.build_pnu()`로 조립한다.
- staging table `_ktg_c17_navi_jibun`에 COPY한 뒤 `tl_juso_parcel_link`와 `bd_mgt_sn+pnu`, `pnu+rncode_full+buld_se_cd+buld_mnnm+buld_slno` key coverage를 비교한다.
- `match_jibun_*` member가 없으면 실패가 아니라 `skipped` report로 기록한다.
- 7z는 C17 모듈이 직접 subprocess로 풀지 않고, T-109/T-203 materialization 단계에서 풀린 디렉터리를 입력으로 받는 계약을 유지했다.
- `tests/unit/test_c17_navi_jibun_coverage.py`와 `tests/integration/test_optional_real_postgres_c17_navi_jibun_coverage.py`를 추가했다. 실제 PostGIS smoke는 `KTG_SLOW_REAL_DATA=1` + `KTG_TEST_PG_DSN` 선택형이며, `.7z`만 있으면 WSL `7z`로 `match_jibun_sejong.txt` 한 member만 임시 materialize한다.
- `docs/t117-navi-jibun-coverage.md`, `docs/tasks.md`, `docs/resume.md`를 갱신했다.

**검증**: WSL ext4 테스트 미러에서 `pytest -q` → 465 passed, 30 skipped, 24 warnings. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` 통과. 실제 `202604_내비게이션용DB_전체분.7z`에서 `match_jibun_sejong.txt` 한 member를 임시 materialize해 앞 3행 parser smoke를 확인했다.

## 2026-06-14 (T-116 C16 주소DB/건물DB row·key drift 검증 prototype)

**작업**: `주소DB_전체분`과 `건물DB_전체분`을 serving 정본이 아니라 row/key drift 검증 원천으로 다루는 C16 prototype을 구현했다. 좌표 적재 없이 text key만 staging하고, `tl_juso_text`, `tl_juso_parcel_link`, `tl_spbd_buld_polygon`과 distinct key overlap 및 left/right-only sample을 비교한다.

**반영**:
- `src/kortravelgeo/loaders/c16_address_building_drift.py`를 추가했다.
- 주소DB ZIP member 이름이 mojibake로 보이는 문제를 `cp437` bytes → `cp949` 복원으로 처리했다.
- `주소_*.txt`, `부가정보_*.txt`, `지번_*.txt`, `build_*.txt`, `jibun_*.txt`에서 비교에 필요한 key만 streaming parser로 추출한다.
- PNU는 기존 `infra.pnu.build_pnu()`를 사용한다.
- staging table `_ktg_c16_*`에 COPY한 뒤 `tl_juso_text`/`tl_juso_parcel_link`/`tl_spbd_buld_polygon`과 `bd_mgt_sn`, `bd_mgt_sn+pnu`, 건물 natural key, `pnu+road key`를 비교한다.
- `key_drift_sample_sql()`은 `EXCEPT` 기반 `left_only`/`right_only` sample을 산출한다.
- `C16AddressBuildingDriftComparison.metrics()`에 `coordinate_load=False`, `serving_promotion=False`를 고정했다.
- `tests/unit/test_c16_address_building_drift.py`와 `tests/integration/test_optional_real_postgres_c16_address_building_drift.py`를 추가했다. 실제 PostGIS smoke는 `KTG_SLOW_REAL_DATA=1` + `KTG_TEST_PG_DSN` 선택형이다.
- `docs/t116-address-building-drift.md`, `docs/tasks.md`, `docs/resume.md`를 갱신했다.

**검증**: WSL ext4 테스트 미러에서 `pytest -q` → 432 passed, 29 skipped, 24 warnings. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` 통과. 실제 ZIP parser smoke로 `202605_주소DB_전체분.zip`/`202605_건물DB_전체분.zip` 각각 17개 시도 member와 road-code member를 확인하고 앞 1행 key parsing을 확인했다.

## 2026-06-14 (T-115 C15 민원행정기관 POI 거리 검증 prototype)

**작업**: `민원행정기관전자지도`를 주소 정본이 아닌 POI 검증 원천으로 다루는 C15 prototype을 구현했다. SHP point와 `도로명주소`를 기존 geocoder exact road lookup 계약으로 얻은 대표점과 비교해 거리 분포와 이상치 sample을 산출한다. 기관명/기관 좌표는 일반 주소 후보나 vworld 호환 응답에 섞지 않는다.

**반영**:
- `src/kortravelgeo/loaders/shape_dbf.py`와 `augment_harness.py`에 DBF field name encoding 선택 인자를 추가했다. 기본값은 `ascii`로 유지하고 C15에서만 `cp949` 한글 field name을 사용한다.
- `src/kortravelgeo/loaders/c15_civil_service_poi.py`를 추가했다. ZIP member 파일명이 mojibake로 보일 수 있어 layer name 대신 단일 `.shp`/`.dbf` suffix를 찾는다.
- C15 staging table `_ktg_c15_civil_service_poi`에 기관 context, 원천 point, 파싱된 도로명주소 key를 COPY한다.
- `civil_service_poi_geocode_distance_sql()`은 `mv_geocode_target`을 batch exact road lookup 조건으로 join하고 `ST_Distance` p50/p95/max, geocode missing, geocode point missing, parse failed, outlier sample을 집계한다.
- `tests/unit/test_c15_civil_service_poi.py`와 `tests/integration/test_optional_real_postgres_c15_civil_service_poi.py`를 추가했다. 실제 PostGIS smoke는 `KTG_SLOW_REAL_DATA=1` + `KTG_TEST_PG_DSN` 선택형이다.
- `docs/t115-civil-service-poi.md`, `docs/tasks.md`, `docs/resume.md`를 갱신했다.

**검증**: WSL ext4 테스트 미러에서 `pytest -q` → 424 passed, 28 skipped, 24 warnings. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` 통과. 실제 ZIP parser smoke로 `민원행정기관전자지도_240124.zip` 앞 3행을 읽어 `청운중학교`/`창의문로` 파싱을 확인했다. PostGIS 거리 smoke는 `KTG_SLOW_REAL_DATA=1` + `KTG_TEST_PG_DSN` 선택형으로 추가했다.

## 2026-06-14 (T-114 C14 국가지점번호 grid/center 검증 harness)

**작업**: `국가지점번호 도형` SHP/DBF와 `국가지점번호 중심점` TXT를 상시 적재 없이 검증하는 C14 harness를 구현했다. 목적은 `core/sppn.py` parser/formatter 회귀, prefix 중심점 일치, resolution별 grid coverage 확인이며, 10m 좌표 정확도 개선 원천으로 승격하지 않는다.

**반영**:
- `src/kortravelgeo/loaders/c14_national_point_grid.py`를 추가했다.
- 100km/10km/1km/100m grid prefix를 EPSG:5179 bbox/center로 해석하는 `parse_grid_code()`와 formatter parent prefix 검증 helper를 추가했다.
- `TL_SPPN_GRID_100M` 1천만 polygon도 ZIP member 전체를 inflate하지 않도록 C14 전용 SHP/DBF record streaming iterator를 추가했다.
- 중심점 TXT(`prefix|x_5179|y_5179`) parser와 center 좌표 mismatch, formatter parent mismatch, resolution별 row count coverage metric을 추가했다.
- `C14NationalPointGridComparison.metrics()`에 `serving_promotion=False`와 제한 실행 여부를 나타내는 `coverage_count_basis`를 고정했다.
- `tests/unit/test_c14_national_point_grid.py`와 `tests/integration/test_optional_real_c14_national_point_grid.py`를 추가했다. 실제 ZIP smoke는 `KTG_SLOW_REAL_DATA=1` 선택형이다.
- `docs/t114-national-point-grid.md`, `docs/tasks.md`, `docs/resume.md`를 갱신했다.

**검증**: WSL ext4 테스트 미러에서 `pytest -q` → 374 passed, 27 skipped, 19 warnings. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports` 통과. `KTG_SLOW_REAL_DATA=1 pytest tests/integration/test_optional_real_c14_national_point_grid.py -q` → 1 passed.

## 2026-06-14 (T-113 C13 상세주소 동 containment 검증 prototype)

**작업**: `건물군 내 상세주소 동 도형` bundle의 상세주소 동 polygon/동 출입구 point와 `상세주소DB_전체분` `adrdc_*.txt`를 연결하는 C13 prototype을 구현했다. TXT에는 좌표가 없으므로 `ST_Covers` containment는 `TL_SGCO_RNADR_DONG` polygon이 같은 `SIG_CD + BUL_MAN_NO`의 `TL_SPBD_ENTRC_DONG` point를 덮는지 측정하고, 상세주소DB는 key overlap과 address-matched coverage context로만 쓴다.

**반영**:
- `src/kortravelgeo/loaders/c13_detail_dong.py`를 추가했다.
- `상세주소DB 활용가이드` 기준 16컬럼 MS949 pipe parser를 추가하고 시도별 `adrdc_*.txt` member 매핑을 고정했다.
- `BD_MGT_SN` ↔ `building_management_no`, 도로명주소 연계키(`SIG_CD`, `RN_CD`, `BULD_SE_CD`, `BULD_MNNM`, `BULD_SLNO`) ↔ TXT 도로명주소 key, 동 출입구 `SIG_CD + BUL_MAN_NO` ↔ polygon `SIG_CD + BUL_MAN_NO` overlap을 측정한다.
- polygon/entrance `ST_Covers` coverage와 상세주소DB key가 match된 pair의 coverage를 별도 metric으로 남긴다.
- `tests/unit/test_c13_detail_dong.py`와 `tests/integration/test_optional_real_postgres_c13_detail_dong.py`를 추가했다. 실제 PostGIS smoke는 `KTG_SLOW_REAL_DATA=1` + `KTG_TEST_PG_DSN` 선택형이다.
- `docs/t113-detail-dong-containment.md`, `docs/tasks.md`, `docs/resume.md`를 갱신했다.

**검증**: WSL ext4 테스트 미러에서 `pytest -q` → 365 passed, 26 skipped, 19 warnings. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` 통과.

## 2026-06-14 (T-112 C12 건물 도형 connection line 검증 prototype)

**작업**: `도로명주소 건물 도형` bundle의 `TL_SPOT_CNTC` polyline을 전자지도 `TL_SPRD_MANAGE` 도로 관리선과 비교하는 C12 prototype을 구현했다. 이번 작업은 measurement-only이며 운영 C8 SQL, serving 좌표, API 응답은 변경하지 않는다.

**반영**:
- `src/kortravelgeo/loaders/c12_connection_lines.py`를 추가했다.
- bundle `TL_SPOT_CNTC`와 전자지도 `TL_SPRD_MANAGE`를 staging 적재하고, `RDS_SIG_CD + RDS_MAN_NO` ↔ `SIG_CD + RDS_MAN_NO` key overlap을 측정한다.
- key가 match된 connection/road line 간 `ST_Distance` p50/p95/max를 산출한다.
- road key가 없거나, key가 있어도 line 간 최단거리가 tolerance(기본 1m)를 넘는 connection을 dangling으로 집계하고 sample을 남긴다.
- T-040의 connection ↔ bundle entrance 참조 overlap도 C12 payload에 포함한다.
- `tests/unit/test_c12_connection_lines.py`와 `tests/integration/test_optional_real_postgres_c12_connection_lines.py`를 추가했다. 실제 PostGIS smoke는 `KTG_SLOW_REAL_DATA=1` + `KTG_TEST_PG_DSN` 선택형이다.
- `docs/t112-c12-connection-lines.md`, `docs/tasks.md`, `docs/resume.md`를 갱신했다.

**검증**: WSL ext4 테스트 미러에서 `pytest -q` → 359 passed, 25 skipped, 19 warnings. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` 통과.

## 2026-06-14 (T-111 C11 출입구 원천 간 거리 검증 prototype)

**작업**: 건물 도형 bundle `TL_SPBD_ENTRC`를 staging에 올려 기존 출입구 원천과 key overlap 및 거리 분포를 측정하는 C11 prototype을 구현했다. 이번 작업은 measurement-only이며 serving 좌표 ranking이나 API 응답은 변경하지 않는다.

**반영**:
- `src/kortravelgeo/loaders/augment_harness.py`에 staging/운영 테이블 간 key overlap 측정 helper(`KeyOverlapMeasurement`, `key_overlap_sql`, `measure_key_overlap`)를 추가했다.
- `src/kortravelgeo/loaders/c11_entrance_sources.py`를 추가했다. bundle/electronic `TL_SPBD_ENTRC`를 staging 적재하고 `ST_Distance` p50/p95/max와 key overlap을 산출한다.
- bundle ↔ 전자지도는 `ENTRANCE_KEY_FIELDS` full key(`SIG_CD`, `BUL_MAN_NO`, `ENT_MAN_NO`, `EQB_MAN_SN`)로 비교한다.
- bundle ↔ `tl_locsum_entrc` / `tl_roadaddr_entrc`는 운영 테이블이 `BUL_MAN_NO`/`EQB_MAN_SN`을 보존하지 않으므로 `sig_cd + ent_man_no` weak key로 측정하고, 결과에 `key_contract`/`note`를 남긴다.
- `tests/unit/test_c11_entrance_sources.py`와 `tests/integration/test_optional_real_postgres_c11_entrance_sources.py`를 추가했다. 실제 PostGIS smoke는 `KTG_SLOW_REAL_DATA=1` + `KTG_TEST_PG_DSN` 선택형이다.
- `docs/t111-c11-entrance-sources.md`, `docs/tasks.md`, `docs/resume.md`를 갱신했다.

**검증**: WSL ext4 테스트 미러에서 `pytest -q` → 329 passed, 24 skipped, 14 warnings. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` 통과.

## 2026-06-14 (T-110 보강 검증 공통 harness)

**작업**: Codex 담당 phase ① 첫 작업인 T-110을 구현했다. 특정 보강 원천의 결론을 넣지 않고, T-111~T-117 prototype이 공유할 시도별 순회·SHP geometry·staging·PostGIS 측정 기반만 추가했다.

**반영**:
- `src/kortravelgeo/loaders/augment_harness.py` 신규 추가.
- 17개 시도 `SidoSourceGroup` discovery, `AugmentReport`/`AugmentGroupResult`/`AugmentGroupPayload` 집계 모델을 추가했다.
- SHP body parser가 `Point`, `PolyLine`, `Polygon` record를 읽고 DBF row와 맞춘 `ShapeFeature` iterator를 제공한다. ZIP 내부 layer도 직접 읽을 수 있다.
- PostGIS staging table 생성 SQL, `COPY FROM STDIN` helper, key join 기반 `ST_Distance`/`ST_Covers` 측정 helper를 추가했다.
- `tests/unit/test_augment_harness.py`로 synthetic SHP/DBF parser, 시도 group discovery, report 집계, SQL 계약을 검증한다.
- `tests/integration/test_optional_real_postgres_augment_harness.py`는 `KTG_SLOW_REAL_DATA=1` + `KTG_TEST_PG_DSN`이 있을 때만 실제 PostGIS COPY/측정을 smoke 검증한다.
- 전체 테스트를 위해 `tests/integration/test_real_roadaddr_entrance_files.py`가 현재 원천 배치인 `도로명주소 출입구 정보/<YYYYMM>/*.zip`도 찾도록 보정했다.
- `docs/t110-augment-harness.md`, `docs/tasks.md`, `docs/resume.md`를 갱신했다.

**검증**: WSL ext4 테스트 미러에서 `pytest -q` → 325 passed, 23 skipped, 14 warnings. `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` 통과. Windows CodeGraph `sync`/`status`도 up-to-date 확인.

## 2026-06-14 (PR #131 — 각 phase 끝에 라이브 적재·벤치·튜닝·최종검증 task 추가)

**작업**: 사용자 요청으로 phase ①·②의 마지막에 "전국 라이브데이터 실행/로딩 → 성능평가·벤치 → 튜닝·최종 검증 평가"를 task로 추가했다. 기존 T-118(prototype go/no-go)·T-210(fixture 통합·기능 검증)과 중복되지 않도록, 새 task는 fixture가 아닌 **전국 production 규모 실데이터** 실행과 벤치·튜닝·최종 acceptance로 범위를 구분했다.

**추가**:
- phase ①: T-121(전국 라이브데이터 보강 실행) → T-122(보강 성능평가·벤치) → T-123(튜닝·최종 검증 평가, T-118 go/no-go 최종 확정).
- phase ②: T-213(전국 라이브데이터 로딩 — T-109 신규 파이프라인으로 full load, T-027 행수와 동치 확인) → T-214(성능평가·벤치, T-047/T-035 harness) → T-215(튜닝·최종 검증 평가 — geocode/reverse 정확도·v1/v2 회귀·C1~C17 정합성, N150/Odroid 실측은 T-063 연계, T-109 전체 acceptance).
- ADR-050 #8 범위를 `T-200~T-215`로, resume.md를 `T-110~T-123`/`T-200~T-215`로 동기화.

**검증**: 문서/백로그-only 변경. `git diff --check`로 공백 오류 확인.

## 2026-06-14 (PR #131 Task 재점검 — T-212 추가)

**작업**: PR #131 최신 conversation/review/thread를 다시 읽고(`review_threads` 0건), `docs/tasks.md`의 T-110~T-120 / T-200~T-211 / T-105·T-106을 PR 리뷰 항목과 교차 점검했다. `f3c4c93`에서 잔여 L 4건과 T-211 관측성은 이미 반영되어 있었지만, 리뷰 초반부터 반복된 RustFS 무기한 보존·용량 정책은 T-211 metric만으로는 닫히지 않는 별도 운영 정책/관리 표면으로 판단했다.

**반영**:
- 신규 **T-212**를 추가했다. scope는 RustFS 원천 archive 보존·정리 정책 ADR + 관리 표면이다.
- 기본 원칙은 등록 완료 원천 archive 자동 삭제 금지, 사용자 수동 admin UI 삭제, destructive_admin typed confirmation, audit/metric/UI 경고 유지로 고정했다.
- capacity threshold, archive tier, `soft_deleted`/`quarantined` retention, 미등록 stored object SLA, bulk hard-delete/restore, 삭제 전 manifest/export 확인을 T-212 산출물로 묶었다.
- ADR-050과 resume의 phase ② 범위를 `T-200~T-212`로 동기화했다.

**검증**: 문서/백로그-only 변경. `git diff --check`로 공백 오류 확인.

## 2026-06-14 (PR #131 L 폴리시 + Task 완전성 보강)

**작업**: (1) head `4142570` 재리뷰의 잔여 L 4건을 닫고, (2) T-110~T-120 / T-200~T-211 / T-105·T-106 백로그를 4축(phase② 설계 커버리지·phase①/ADR·cross-cutting glue·의존성/시퀀싱) 멀티에이전트 + 적대 검증으로 점검해 확정 gap을 task에 반영했다. 설계 자체는 머지 가능 상태이고, 이번 변경은 전부 문서/백로그 정합이다.

**L 폴리시(4)**:
- `recompute_group_aggregates` 계약표 입력 예시에 `child_soft_delete`/`child_hard_delete` 트리거를 추가해 인접 prose 호출자 목록과 일치시켰다.
- upload-session 목록 API 재개 상태 예시에 `failed_storage_state`를 넣어 slot 재업로드 복구 흐름을 목록에서 찾을 수 있게 했다.
- T-204에 RustFS bucket 전체 손실/prefix 대량 손상 시 전수 `source_file_unavailable`+active `integrity_alert`/비-active `validated` `invalid` 전파를 명시했다.
- `validator_version_change` 재검증 트리거를 T-203(recompute) / T-206(run-validation)에 명시했다.

**Task 보강(확정 gap, 적대 검증 통과)**:
- T-200: full-prefix rename은 breaking change이므로 `CHANGELOG.md`(BREAKING)+migration-guide(전체 ID 매핑표·admin route 변경·재생성 안내)를 산출물로 포함.
- T-201: `/v1/admin/uploads` 폐기로 깨지는 공개 `AsyncAddressClient` upload-set 메서드와 `ktgctl load full-set` CLI 제거를 Python 라이브러리(ADR-039)·CLI breaking change로 명시.
- T-202: 신규 source 관리 액션의 audit `event_type` 집합 정의 + `actor_type` CHECK가 `system:<job_kind>`를 수용하는지 확인.
- T-203: upload-session SSE events endpoint(`source_upload.progress`·polling fallback)를 명시.
- T-209: 의존을 `T-201~T-208`로 확장하고 "epost 받기" 버튼+fetch SSE 상태(T-207), 현재 구성 탭 복원 파생 표시(T-208)를 scope에 추가.
- T-210: 의존을 `T-205·T-206·T-207·T-208·T-209`로 보정하고 백엔드 fixture 27 + 백엔드 openapi.json/api.gen.ts drift, 장비 비종속 성능(T-063 분리)으로 경계 명확화.
- **신규 T-211**(source registry 관측성): upload/reconcile/janitor/저장소 용량 prometheus metric + admin UI 용량 카드(의존: T-203·T-204·T-209).
- T-106: wire 100% 채택 시 `x_extension.*` 비표준 필드 처리 정책을 RFC에 포함.
- T-118: 미사용 전자지도 layer `TL_SPBD_EQB` 검증 대상화 여부 판정 포함.

**적대 검증으로 기각(보강 안 함)**: legacy DB backfill(ADR-049 #18로 read-only fallback이 의도된 동작), 신규 ktgctl source 명령(설계가 API+UI로만 routing), phase① 문서 정합 단일 owner(표준 워크플로가 소유), T-208↔T-206 의존(도메인 불일치).

**검증**: 문서/백로그-only 변경. `git diff --check`로 공백 오류 확인.

## 2026-06-14 (PR #131 리뷰 재반영 — 누락 시나리오 정밀화)

**작업**: PR #131 최신 리뷰에서 지적된 운영 시나리오 누락을 `docs/t109-backup-source-upload-management.md`·ADR-049·`docs/tasks.md`·`docs/resume.md`에 재반영했다. 문서 방향은 호환성/최소수정보다 확장성·완성도·일관성·성능을 우선하고, 외부 인터페이스 변경은 구현 task에서 OpenAPI/문서/프론트 타입 동기화까지 포함하도록 고정했다.

**반영**:
- RustFS multipart DB/storage 불일치 경로를 `failed_storage_state`로 명시하고, resume 시 RustFS `ListParts` 또는 호환 API로 multipart upload id 존재를 먼저 확인하도록 했다.
- janitor는 PostgreSQL advisory lock 기반 admin service/CLI periodic job으로 두고, 미완 multipart abort와 session 만료 전이만 자동 처리하며 저장 완료 object는 자동 삭제하지 않는 경계로 고정했다.
- active match set의 `integrity_alert` 해제는 `POST /validate` active validate-in-place로만 확정하고, rollback은 source match set one-active invariant 안에서 current retire + target active restore + quick reconcile 재계산을 수행하도록 정리했다.
- `forced_promotion=true`는 consistency ERROR 승격 차단만 우회하며, source archive integrity gate·unavailable group·selected match set `integrity_alert=true`는 우회할 수 없다고 명시했다.
- epost 수동 server-fetch의 fetch 실패, ZIP 구조 불일치, 기준월 mismatch를 별도 session/report 상태로 드러내고 핵심 rebuild와 분리했다.
- `restored_from_backup` stub의 `manifest.group_sha256`은 신뢰값이 아니라 비교 대상이며, storage SHA-256/size와 group hash를 재계산하고 구조 validator가 통과한 뒤에만 `available`로 전이하게 했다.
- 통합 fixture 시나리오를 27개로 확장하고 T-210 범위를 맞췄다.

**검증**: 문서-only 변경. `git diff --check`로 공백 오류 확인.

## 2026-06-14 (PR #131 최종 정합성 sweep — 최적안 반영)

**작업**: head ab38693에 대해 정합성 sweep(상태머신 + t109↔ADR-049/050↔tasks.md 교차)을 한 번 더 돌려, 확정된 7건(0 기각) 중 doc-정합 항목을 각각 최적안으로 반영했다. 직전 M-A 옵션2 전파 이후 단일 출처(recompute 계약·ADR·테스트)에 restored_from_backup 복구 경로가 일부 누락돼 있던 것을 통일했다.

**반영**:
- recompute_group_aggregates 상향 전파 계약(L345)에 `restored_from_backup → revalidatable`(선-hash 산출)과 **이 전이의 소유자(=recompute, restore 같은 transaction)**를 명시. 요약(L1932)·구현 순서 4단계(L1929)도 동일하게 보강.
- 통합 테스트 #23(L2057)을 정본 시퀀스(group/file `missing→validating→available`, match set `restored_from_backup→revalidatable→validate→validated`, 선-hash)로 정정.
- ADR-049 결정12를 "invalid는 비-active 중 `validated`만(pre-hash 제외), revalidatable은 invalid·restored_from_backup(선-hash 후)"로 본문/결정14와 정합화.
- tasks.md T-204 `issue_type` 개수 11→**12**, 약식 `group_incomplete`→`source_file_group_incomplete`로 정본 표와 일치.

**검증**: 문서-only 변경. `git diff --check`로 공백 오류 확인. H/블로커 0건, 잔여는 운영 hardening(구현 PR 이관)뿐.

## 2026-06-14 (PR #131 코멘트 반영 — M-A 옵션2 전파 / M-B / L-A 마무리)

**작업**: PR #131 코멘트(issuecomment, head b85e0d5 리뷰)의 M-A/M-B/L-A를 `docs/t109-backup-source-upload-management.md`·`docs/tasks.md`에 반영했다. M-A 옵션 2(restored_from_backup→revalidatable 진입 전 hash 선산출)를 택했으면서 일부 문구가 "비-active=invalid"로 일반화돼 남아 있던 것을 전 문서에 통일했다.

**반영**:
- **M-A 전파**: `state='invalid'` 전이를 "비-active **중 `validated`만**, `draft`/`restored_from_backup` 같은 pre-hash 상태는 유지"로 모든 산문·커버리지 표·테스트·구현순서·tasks.md T-205까지 통일(L343/345/788/1516/1548/1580/1931/2042/2045 + tasks L33). pre-hash(NULL hash) 상태가 hash NOT NULL을 요구하는 invalid로 가서 CHECK 충돌 나던 문제 제거.
- **M-B**: `source_set_hash` 일반 lifecycle 문단(validate에서 산출)에 "단, `restored_from_backup`은 revalidatable 진입 전 canonical hash 선산출(옵션 2), validate에서 재검산·확정" 예외를 명시.
- **L-A**: 커버리지 표 'active match set 활성화' 행의 "active 0건 창"을 본문과 같이 "외부 관찰 가능한 active gap/unique 위반 없음(내부 순간 상태 무관)"으로 통일.

**검증**: 문서-only 변경. `git diff --check`로 공백 오류 확인.

## 2026-06-14 (T-109 후속 작업 분해 — T-110~/T-200~ 등록 + ADR-050 + T-105/T-106)

**작업**: PR #131 문서·코드를 다시 정독한 결과로 후속 구현 task를 잘게 나눠 `docs/tasks.md`에 등록하고 ADR-050으로 순서·번호 체계를 고정했다. 4영역(v1 vworld 호환 / v2 audit / T-109 적재·백업 구현 / 원천 보강) 병렬 정독 + 누락 critic을 거쳐 작성했다.

**반영**:
- 작업 순서 = ① 데이터 원천 보강·검증(**T-110~T-120**) → ② 데이터 적재/백업 구현·검증(**T-200~T-210**) → (최하위) **T-105 v2 재audit** · **T-106 v1 vworld 100% 호환**. T-105/T-106은 ID는 낮지만 순위 최하위. T-109(이 PR)는 ②의 설계 문서이며 구현을 T-200대로 분할.
- phase ① prototype은 ops registry 없이 로컬 디스크 경로로 독립 수행(역의존 금지), C11~C17은 phase ①에서 prototype·phase ②(T-206)에서 DB case registry 정식화. 보강 자료 serving 편입(T-119)은 별도 ADR 게이트(T-118) 승인 후에만.
- critic이 짚은 누락(prototype↔registry seed bridge, pobox/bulk 공유 검증 모듈, v1 NOT_FOUND status spike, fresh init-db drift 게이트)을 해당 task에 흡수.
- `docs/tasks.md` 대기 섹션 재구성 + `docs/decisions.md` ADR-050 추가 + `docs/resume.md` 갱신.

**검증**: 문서-only 변경. `git diff --check`로 공백 오류 확인. (PR까지만 진행 — 구현 착수는 안 함.)

## 2026-06-14 (PR #131 신규 코멘트 반영 — M-A 옵션2 / L-A / L-B)

**작업**: PR #131 코멘트(issuecomment-4700672694)의 M-A(사용자 지시: 옵션 2)·L-A·L-B를 `docs/t109-backup-source-upload-management.md`·`docs/decisions.md`에 반영했다.

**반영**:
- **M-A (옵션 2)**: `restored_from_backup → revalidatable` 전이가 `source_set_hash` CHECK(`revalidatable`은 hash NOT NULL 요구)와 충돌하던 문제를, **revalidatable 진입 전 canonical hash 산출을 선행 조건**으로 두어 해소했다. revalidatable 정의/전이 규칙/복원 절차 step 9/커버리지 표/ADR-049 결정 14를 모두 "hash 산출 후 전이"로 통일. 더불어 NULL-hash pre-hash 상태(`draft`/`restored_from_backup`)는 hash를 요구하는 `invalid`로 가지 않도록 invalid 전이 대상을 `validated`로 한정(같은 CHECK 충돌 제거). DDL CHECK 자체는 변경 불필요(NULL 허용은 draft/restored_from_backup뿐, 옵션 2와 정합).
- **L-A**: activate atomic swap 문구를 "advisory lock + 단일 transaction, retire→activate 순서, **외부 관찰 가능한 active gap/unique 위반** 금지(transaction 내부 순간 상태는 무관)"로 완화.
- **L-B**: `duplicate_object` 보호 문구의 모호한 "integrity_alert=false active source"를 "active match set이 참조하는 object(integrity_alert 무관) + draft/validated 참조 정본"으로 명확화.

**검증**: 문서-only 변경. `git diff --check`로 공백 오류 확인.

## 2026-06-14 (PR #131 재리뷰 M 3건 문서 정합 반영)

**작업**: head 189729e 재리뷰에서 남은 Medium 3건(전부 문서 정합)을 `docs/t109-backup-source-upload-management.md`·`docs/decisions.md`에 반영했다. H/블로커는 없었고 직전 잔여는 거의 다 닫힌 상태였다.

**반영**:
- **M-A**: `restored_from_backup → revalidatable → validated` 전이를 match set 상태 전이 규칙 본문에 정식 추가하고, `revalidatable` 정의를 "`invalid` 또는 `restored_from_backup`에서 복구"로 확장했다(정본 규칙 vs restore 절차/ADR 불일치 해소).
- **M-B**: ADR-049 결정 14와 커버리지 표의 압축 화살표(`validating→passed/warning→available→revalidatable→validated`)가 group state·validation_state·match set state 3개 머신을 한 체인에 섞던 것을 group/file 머신과 match set 머신 2단계로 분리 표기했다.
- **M-C**: `last_deep_verified_at` 컬럼만 있고 정기 강제 deep 정책이 없던 것을, "경과 object는 quick에서도 강제 deep(또는 rolling deep)"으로 명문화했다(same-size/etag 변조 안전망). reconcile 절·커버리지 표에 반영.

**남김**: Low 잔여(group/file state 전이 그래프, 용량 임계 1차 동작, transient 재시도, validator_version 하향 전파, env case_def seed drift, portable match-set export, forced_promotion batch terminal state 등)는 운영 hardening이라 T-200대 구현 PR/후속 ADR로 이관 권장.

**검증**: 문서-only 변경. `git diff --check`로 공백 오류 확인.

## 2026-06-14 (PR #131 잔여 운영 시나리오 재반영)

**작업**: PR #131 conversation comment를 다시 확인했다. 최신 신규 코멘트는 `IC_kwDOSW_crs8AAAABGCx8WQ`, `IC_kwDOSW_crs8AAAABGCyhBA`, `IC_kwDOSW_crs8AAAABGCzORQ`였고, review thread는 0건이었다. 원격의 `d9ae209`, `999fac3`를 fast-forward로 받은 뒤 잔여 M/L 시나리오를 문서에 추가 반영했다.

**반영**:
- ADR-049의 옛 표현(active match set이 object 결손 시 `invalid`)을 `state='active'` 유지 + `integrity_alert=true`로 정정했다.
- `soft_deleted` source group/file을 `restore` action으로 되살리는 절차와 RustFS head/hash 검증, `validating -> available` 전이를 추가했다.
- upload session 중복 생성 `409`, register 전 완료 slot `replace`, `expires_at`/`registration_deadline_at` 기본 정책, `registration_expired` issue, janitor 동작을 추가했다.
- restore hot-swap 직후 source quick reconcile과 `restored_from_backup` stub의 `unknown -> validating -> available -> revalidatable -> validated` 순서를 명시했다.
- `recompute_group_aggregates()`가 하향 invalid/alert 전파뿐 아니라 복구 시 `revalidatable`/alert 해제 후보 전파도 담당하도록 구현 지침과 테스트 계획을 갱신했다.

**검증**:
- 문서-only 변경. `git diff --check`로 공백 오류를 확인한다.

## 2026-06-14 (T-109 시나리오 재검 H1 정정 — active match set integrity_alert 분리)

**작업**: 시나리오 재검에서 발견된 H1 자기모순(active match set이 `invalid`로 전환된다는 규칙 ↔ one-active 슬롯 유지가 양립 불가; one-active index가 `WHERE state='active'`라 state를 invalid로 바꾸면 슬롯이 빔)을 `docs/t109-backup-source-upload-management.md`에 정정했다.

**반영**:
- `ops.source_match_sets`에 `integrity_alert BOOLEAN`/`integrity_alert_at`/`integrity_alert_detail`을 추가해 원천 무결성 결손을 `state`와 분리했다.
- 상태 전이 규칙을 active/비-active로 분기: **active**는 결손 시 `state='active'` 유지 + `integrity_alert=true`(슬롯·serving 유지, 재구성만 불가), **비-active**(draft/validated/restored_from_backup)만 `state='invalid'`. 복구 시 active는 validate 성공으로 `integrity_alert=false`, 비-active는 `invalid→revalidatable→validate→validated`.
- 이 구분이 reconcile/rebuild 게이트/run-validation 등 group이 missing/quarantined가 되는 모든 경로에 동일 적용됨을 명문화. group 집계 규칙·state 표·커버리지 표·구현 순서·테스트(backend/통합)도 일관되게 갱신.

**검증**: 문서-only 변경. `git diff --check`로 공백 오류 확인.

## 2026-06-14 (T-109 추가 결정 2건 — 자동탐지 제거 / epost 수동 server-fetch)

**작업**: 사용자 결정 2건을 `docs/t109-backup-source-upload-management.md`에 반영했다.

**반영**:
- **자동탐지(`guess_source_kind`) 제거**: "충돌 지점 #1"을 "호환 유지" migration에서 **자동탐지 기능 제거 + 명시 category 업로드 단일화**로 변경했다. source kind는 추정하지 않고 사용자가 고른 category에서 결정론적으로 전개한다. 기존 `/v1/admin/uploads` upload set 흐름은 폐기하고 `/v1/admin/source-files/upload-sessions`로 단일화(admin breaking change, OpenAPI/DTO/CLI/changelog 명시). 요구사항 매트릭스 #1도 갱신했다. 서비스 전이라 호환 alias를 쌓지 않는다.
- **epost 우편번호 자료 수동 server-fetch**: `epost_pobox_full`/`epost_bulk_full`을 "epost 받기" 클릭 → 서버측 다운로드 → RustFS register → `pobox_load`/`bulk_load`로 DB 반영 → 우편번호 검증, 의 별도 수동 흐름으로 정리했다("epost 우편번호 자료" 절 신설). 우편번호는 보조 자료라 `source_match_set` 핵심 rebuild에는 넣지 않고 독립 적재한다. 이 server-fetch는 "자동 다운로드 제외"의 명시적 예외(사용자 클릭 트리거 전용, 자동·스케줄 없음)임을 범위 절에 명시했다.

**검증**: 문서-only 변경. `git diff --check`로 공백 오류 확인.

## 2026-06-14 (PR #131 시나리오 누락 집중 리뷰 반영)

**작업**: PR #131의 최신 conversation comment `IC_kwDOSW_crs8AAAABGCujRg`를 확인했다. review thread는 여전히 0건이고, 새 코멘트는 head `281bc82` 기준 end-to-end 운영 시나리오 누락 집중 리뷰였다.

**반영**:
- `docs/t109-backup-source-upload-management.md`에 진행 중 upload session 목록/재개 API와 UI "재개 가능한 업로드"를 추가했다.
- RustFS object가 registry 등록 대기 중인 정상 상태를 `pending_registration`으로 분리하고, `registration_deadline_at` 전에는 deletion 후보가 아니라고 명시했다.
- match set state에 `revalidatable`을 추가하고, `activate` atomic swap, active match set invalid의 의미(serving 장애가 아니라 재구성 가능성 결손), invalid 복구 전이를 문서화했다.
- `rebuild-db`에 전역 advisory lock, stale running job 실패 마감, staging 재초기화, consistency ERROR 승격 차단, `forced_promotion=true` 강제 승격 감사 규칙을 추가했다.
- 백업 복원 후 `restored_from_backup` match set은 manifest item별 `missing` stub group/file을 생성하고, source object availability 확인 전에는 rebuild 입력으로 활성화하지 않는 lifecycle을 추가했다.
- ADR-049, `docs/tasks.md`, `docs/resume.md`, 테스트 계획을 새 시나리오 계약에 맞춰 갱신했다.

**검증**:
- 문서-only 변경. `git diff --check`로 공백 오류를 확인한다.

## 2026-06-14 (PR #131 추가 코멘트 재확인 — T-109 시나리오 누락 검토)

**작업**: PR #131의 최신 conversation comment와 review thread 상태를 다시 확인했다. unresolved review thread는 없고, 원격 head `281bc82`의 rebuild 적재 전 무결성 게이트 반영이 최신 추가 코멘트의 핵심이었다. 이 반영을 기준으로 T-109 설계에서 운영 시나리오 누락이 있는지 다시 검토했다.

**반영**:
- `docs/t109-backup-source-upload-management.md`에 "운영 시나리오 커버리지 점검" 표를 추가했다. 업로드 세션 생성, multipart 중단/재개, registry insert 실패, multi-part 누락, RustFS 직접 변경, match set 활성화, rebuild, run-validation, 백업/복원, current source `알수없음`, admin role gate, active 참조 hard-delete 차단까지 구현자가 놓치기 쉬운 분기를 한 표에 묶었다.
- `run-validation`도 optional 자료가 존재하면 materialize 직후와 validator 실행 직전 registry hash/size를 대조하고, mismatch는 `skipped`가 아니라 `failed/source_integrity_mismatch`로 기록하도록 명시했다.
- 백업 복원 후 reconstructed match set은 read-only이며, RustFS source archive 존재와 hash를 확인하기 전까지 rebuild 입력으로 바로 활성화할 수 없다고 보강했다.
- ADR-049에 `rebuild-db`/`run-validation` 사용 직전 무결성 게이트를 확정 결정으로 추가했다.
- `docs/tasks.md`와 `docs/resume.md`에 이번 시나리오 커버리지 검토 결과를 반영했다.

**검증**:
- 문서-only 변경. `git diff --check`로 공백 오류를 확인한다.

## 2026-06-14 (PR #131 잔여 finding 반영 — rebuild 적재 전 무결성 게이트)

**작업**: PR #131 head `94188b0` 검토 결과 직전 forward-looking 리뷰(H1~H5, M1~M7, L1~L6)는 거의 모두 반영돼 있었고, 한 가지 남은 finding을 보강했다.

**반영**:
- `docs/t109-backup-source-upload-management.md`의 `rebuild-db` 처리 흐름에 **적재 전 무결성 게이트**(3단계)를 추가했다. 업로드(`register`)와 rebuild 사이 시간차 동안 RustFS object가 교체·손상될 수 있으므로, 다운로드한 archive의 SHA-256/size를 registry `ops.source_files.sha256`/`group_sha256`와 적재 직전 재대조하고, 불일치 시 rebuild 중단 + `quarantined`/`invalid` 전환한다. reconciliation 정기 full 재해시와 별개로 rebuild가 자체 보장한다.
- 같은 원칙을 `run-validation`에도 적용(불일치 시 검증 입력을 `skipped`가 아니라 `failed`로 기록)하도록 명시했다.
- 통합 테스트 목록에 "object 교체 후 rebuild → 무결성 게이트가 mismatch를 잡아 적재 중단" 케이스를 추가했다.

**배경**: 업로드/매칭/적재 3단계가 비연속(업로드만 하고 나중에 적재)인 운영 모델에서, 적재 직전 무결성 재대조가 없으면 시간차 동안 변조된 object가 그대로 적재될 수 있다는 리뷰 지적을 반영한 것이다.

**검증**:
- 문서-only 변경. `git diff --check`로 공백 오류를 확인한다.

## 2026-06-14 (PR #131 추가 리뷰 반영 — T-109 구현 지침 보강)

**작업**: PR #131 head `3e223a4` 기준 추가 리뷰 코멘트의 H1~H5, M1~M7, L1~L8을 `docs/t109-backup-source-upload-management.md`에 반영했다.

**반영**:
- fresh `ktgctl init-db`가 Alembic head와 drift 나지 않도록 `infra/sql.py` `SCHEMA_SQL`/`INDEX_SQL`, `sql/ddl/001_schema.sql`, Alembic을 함께 갱신하라는 구현 지침과 테스트를 추가했다.
- C11+ case registry schema를 기존 `ConsistencyCaseDefinition` DTO에서 seed 가능한 컬럼으로 재정렬하고 `ops.consistency_case_inputs` link table을 추가했다.
- `user_yyyymm`은 group 단일 정본으로 두고 child/item 중복 기준월을 제거했다.
- `sido_file_set` 고정 모델을 `multi_part` + `part_kind`/`part_key`로 일반화했다.
- upload session/part 진행 상태를 `ops.source_upload_sessions`/`ops.source_upload_session_parts`로 영속화하고 orphaned multipart reconciliation을 추가했다.
- admin role gate의 신원 source를 trusted proxy header 기반 `RequestContext`로 구체화했다.
- RustFS reconciliation은 정기 `quick` scan과 손상 의심/수동 `deep` scan으로 나누고, register 단계의 중복 본문 재읽기를 줄이도록 정리했다.
- rebuild-db 흐름은 download/materialize 병렬·파이프라인과 DB COPY 직렬 유지로 구분했다.

**검증**:
- 문서-only 변경. `git diff --check`로 공백 오류를 확인한다.

## 2026-06-14 (ADR-049 — T-109 구현 방향 확정)

**작업**: 사용자 결정에 따라 T-109의 미결정 선택지를 확정하고 문서에 반영했다. 호환성·최소수정보다 확장성, 완성도, 일관성, 성능을 우선하는 방향으로 고정했다.

**반영**:
- `docs/decisions.md`에 ADR-049를 추가했다.
- C11+ case metadata는 DB registry 기반 동적 catalog로 확정했다.
- match set과 운영 snapshot 연결은 `ops.dataset_snapshots.source_match_set_id` FK로 확정했다.
- source file 검증 상태는 `state`와 `validation_state` 분리로 확정했다.
- upload/register 흐름은 storage-first로 확정하되, upload session 생성 시 `user_yyyymm`은 반드시 사용자가 직접 입력·확정한 값으로 받는다. UI는 추정값 또는 현재 날짜 기준 `YYYYMM`을 입력 필드의 사전 입력값으로만 제안하고, 값이 없으면 백엔드가 세션 생성을 거부한다.
- admin role gate, full-prefix `ops` ID rename, `ops.source_file_groups`, multipart/resumable upload, RustFS full object rehash를 구현 기준으로 확정했다.
- `docs/t109-backup-source-upload-management.md`, `docs/tasks.md`, `docs/resume.md`를 ADR-049 기준으로 갱신했다.

**검증**:
- 문서-only 변경. `git diff --check`로 공백 오류를 확인한다.

## 2026-06-14 (PR #131 리뷰 반영 — T-109 source group 모델 보강)

**작업**: PR #131 리뷰 코멘트의 M1~M12와 L1~L11을 `docs/t109-backup-source-upload-management.md`에 반영했다. SHP 3종(`electronic_map_full`, `roadaddr_entrance_full`, `zone_shape_full`)은 묶음 ZIP이 아니라 시도별 개별 ZIP 17개를 하나의 group으로 관리하는 모델로 확정했다.

**반영**:
- `ops.source_file_groups`를 match set 참조 단위로 추가하고, `sido_file_set` category는 group 하나 아래 child `ops.source_files` 17행을 보존하도록 정리했다.
- 전자지도 구조 검증은 11개 layer 필수, serving load는 현행 9개 layer로 분리했다.
- C11+ case CHECK 완화, RustFS client 확장, upload session 상태 매핑, SSE event schema, destructive admin action 권한/감사, 운영 용량 관리, 백업 manifest group 구조를 문서에 추가했다.
- 권고안 선택지가 있는 항목은 장단점 표로 남기고, 최종 결정이 필요한 항목을 후속 ADR 후보로 분리했다.
- `docs/tasks.md`와 `docs/resume.md`의 T-109 대기/재개 설명도 `source_file_group` 모델 기준으로 갱신했다.

**검증**:
- 문서-only 변경. `git diff --check`로 공백 오류를 확인한다.

## 2026-06-14 (백업 원천 파일 업로드·매칭·검증 관리 고도화 설계)

**작업**: 백업/리스토어 고도화의 원천 파일 관리 흐름을 구현 전에 문서화했다. 사용자 요구사항에 따라 파일 업로드는 category별 명시 slot으로 나누고, 기준년월은 사용자가 직접 확정하며, 정상 업로드 파일 metadata는 DB registry에서 관리하고, RustFS object와 DB row의 정합성 검증/복구를 admin UI에서 처리하는 방향으로 설계했다.

**반영**:
- `docs/t109-backup-source-upload-management.md`를 추가했다.
- `docs/tasks.md`에 T-109 구현 대기 항목을 등록했다.
- `docs/resume.md`에 문서화 완료와 구현 대기 상태를 추가했다.
- `docs/backup-restore-source-inventory.md`에서 T-109 설계 문서를 참조하게 했다.

**핵심 결정/주의**:
- 사용자 요청의 기본 category 목록은 맞지만, `도로명주소 한글_전체분`은 내부적으로 `juso`와 `parcel_link` 두 source kind를 만들고, `도로명주소 출입구 정보`와 `구역의도형`은 현행 코드에서는 optional이므로 `serving_minimal`과 `serving_recommended` profile을 분리하도록 제안했다.
- `건물군 내 상세주소 동 도형`, `도로명주소 건물 도형`, `국가지점번호 도형/중심점`, `민원행정기관전자지도`는 match set의 optional 검증/보강 자료로 관리하고 C11+ 검증 케이스를 추가하는 방향으로 정리했다.
- incremental 업데이트 파일 업로드는 T-109 범위에서 명시적으로 제외했다.

**검증**:
- 문서-only 변경. `git diff --check`로 공백 오류를 확인한다.

## 2026-06-14 (미사용 원천 데이터 정확도 개선 검토)

**작업**: `F:\dev\kor-travel-geo\data\juso` 현재 배치에서 기본 full-load가 쓰지 않거나 선택/조건부로만 쓰는 원천을 대상으로, 직접 정확도 개선 가능성·검증용 가치·도입 위험을 문서화했다.

**반영**:
- `docs/source-data-accuracy-review.md`를 추가했다.
- 국가지점번호 도형/중심점은 현 10m 국가지점번호 parser보다 더 정밀한 좌표 원천은 아니지만, 100m 이하 prefix 검증·formatter regression·grid overlay에는 가치가 있음을 정리했다.
- `도로명주소 건물 도형`은 출입구 point/연결선 검증과 후보 scoring 개선에는 가치가 있지만 `TL_SPBD_BULD` 대체재가 아니므로 별도 analysis table부터 시작해야 한다고 정리했다.
- `건물군 내 상세주소 동 도형`과 `상세주소DB`는 일반 주소 geocode가 아니라 상세주소 기능/검증 후보로 분리했다.
- `주소DB`, `건물DB`, `민원행정기관전자지도`, 과거 snapshot, 전자지도 내부 미사용 layer, 내비 `match_jibun_*`의 활용 가능성과 검증용 가치를 함께 정리했다.

**검증**:
- PowerShell/Python ZIP·DBF header 스캔과 WSL `7z` 조회로 파일 구조, record count, 중심점 분포를 확인했다.

## 2026-06-14 (원본 디렉터리 사용/미사용 구분)

**작업**: `F:\dev\kor-travel-geo\data\juso` 현재 배치 기준으로 full-load 사용, 선택/조건부 사용, 기본 서빙 load 미사용 파일을 구분해 백업/리스토어 원천 인벤토리에 추가했다.

**반영**:
- `202605_도로명주소 한글_전체분.zip`, `202604_위치정보요약DB_전체분.zip`, `202604_내비게이션용DB_전체분.7z`, `도로명주소 전자지도\202604\<시도>.zip`을 기본 full-load 사용 원천으로 정리했다.
- `도로명주소 출입구 정보\202604\<시도>.zip`과 `구역의도형\202603\<시도>.zip`을 선택/조건부 사용 원천으로 분리했다.
- 상세주소DB, 주소DB, 건물DB, 도로명주소 건물 도형, 건물군 내 상세주소 동 도형, 국가지점번호 grid/중심점, 민원행정기관전자지도는 현행 기본 서빙 load에서 쓰지 않는 원천으로 명시했다.

**검증**:
- 문서-only 변경. `git diff --check`로 공백 오류를 확인한다.

## 2026-06-14 (로컬 원본 파일 재스캔과 전자지도 ZIP 확인)

**작업**: `F:\dev\kor-travel-geo\data\juso`에 추가 정리된 원본 파일을 다시 스캔해, full-load 필수 원천과 선택 원천의 압축파일 기준 위치와 기준년월 추출 가능성을 갱신했다.

**반영**:
- `도로명주소 전자지도\202604\<시도>.zip` 17개 안에 serving 대상 9개 SHP layer의 `.shp/.shx/.dbf` sidecar가 모두 있음을 확인하고 문서화했다.
- `TL_SPRD_MANAGE`, `TL_SPRD_INTRVL`, `TL_SPRD_RW`, `TL_SPBD_BULD`의 원본이 `도로명주소 전자지도\202604\<시도>.zip`임을 명시했다.
- `도로명주소 출입구 정보\202604`의 내부 파일은 `RNENTDATA_2605_*`라서 내부 파일명 기준월은 `202605`임을 주의사항으로 남겼다.

**검증**:
- PowerShell/.NET ZIP 리더와 WSL `7z` 목록 조회로 압축파일 내부 member 수를 확인했다.

## 2026-06-14 (백업/리스토어 원천 데이터 인벤토리 문서화)

**작업**: 백업/리스토어 로직 고도화를 위해 현재 로더가 사용하는 파일 원천, 외부 API 소스, 파생 MV/accelerator, manifest 권장 필드를 별도 문서로 정리했다.

**반영**:
- `docs/backup-restore-source-inventory.md`를 추가했다.
- full-load 필수 source kind(`juso`, `parcel_link`, `locsum`, `navi`, `shp`)와 선택 source kind(`roadaddr_entrance`, `sppn_makarea`, `pobox`, `bulk`)의 파일 패턴과 적재 테이블을 정리했다.
- VWorld/Juso는 조회 폴백, epost는 오프라인 ZIP 원천 생성 API, RustFS는 source provider가 아니라 upload set 저장소라는 경계를 명시했다.

**검증**:
- 문서-only 변경. 별도 테스트는 실행하지 않았다.

## 2026-06-13 (로컬·Docker API/UI 포트 1250x 통일)

**작업**: 사용자 지시에 따라 로컬 단독 실행 포트를 Docker 실행·`kor-travel-docker-manager` scrape target과 같은 `12501`/`12505`로 맞췄다.

**반영**:
- FastAPI 기본 실행 포트와 API Dockerfile `PORT`/`EXPOSE`를 `12501`로 변경했다.
- `kor-travel-geo-ui` 기본 실행 포트, UI Dockerfile `PORT`/`EXPOSE`, Playwright 기본 `baseURL`, UI proxy 기본 `KTG_API_INTERNAL_URL`을 `12505`/`12501` 기준으로 변경했다.
- `scripts/docker_app.sh`, `scripts/deploy_app.py`, `scripts/benchmark_api_latency.py`의 기본 포트를 `12501`/`12505`로 변경했다.
- `docs/ports.md`, `docs/dev-environment.md`, README, UI README, API reference, `docs/resume.md`를 현재 실행 기준으로 갱신하고 ADR-048을 추가했다. ADR-046은 superseded로 남겼다.
- 주변 서비스 포트도 `kor-travel-docker-manager`의 `docs/ports.md`, `AGENTS.md`, `docker-compose.yml`을 기준으로 맞췄다. PostgreSQL `5432`, RustFS API/console `12101`/`12105`, Grafana/cAdvisor/Prometheus `12205`/`12301`/`12401`, concierge `12601`/`12602`/`12605`, map `12701`/`12702`/`12705`, Pinvi `12801`/`12805`, manager `12901`/`12905`를 `docs/ports.md`에 정리했다.
- RustFS 관련 테스트 fixture의 예시 endpoint도 이전 `9003`에서 manager 기준 `12101`로 변경했다.

**검증**:
- Windows/NTFS: `python -m pytest tests/unit/test_deploy_app.py tests/unit/test_rustfs_uploads.py -q` → `orjson` 미설치로 `test_rustfs_uploads.py` 수집 실패. WSL ext4 미러 가상환경 검증을 기준으로 삼았다.
- Windows/NTFS: `python -m ruff check scripts/deploy_app.py scripts/benchmark_api_latency.py tests/unit/test_deploy_app.py` → pass
- Windows/NTFS: `git diff --check` → pass
- WSL ext4 mirror: `.venv/bin/python -m pytest -q` → 298 passed, 25 skipped
- WSL ext4 mirror: `.venv/bin/python -m ruff check .` → pass
- WSL ext4 mirror: `.venv/bin/python -m mypy src/kortravelgeo` → pass
- WSL ext4 mirror: `.venv/bin/lint-imports` → Layered architecture kept
- WSL ext4 mirror: `.venv/bin/python -m pytest tests/unit/test_deploy_app.py tests/unit/test_rustfs_uploads.py -q` → 13 passed
- WSL ext4 mirror: `.venv/bin/python -m ruff check scripts/deploy_app.py scripts/benchmark_api_latency.py tests/unit/test_deploy_app.py` → pass
- WSL ext4 mirror `kor-travel-geo-ui`: `npm run lint`, `npm run test`, `npm run build` → pass
- WSL ext4 mirror `kor-travel-geo-ui`: `npx react-doctor@latest . --offline --verbose --json` → score 100, warning 0
- 실제 서버: API `http://127.0.0.1:12501/v1/healthz` → `{"status":"ok"}`
- 실제 서버: UI `http://127.0.0.1:12505/debug/geocode` → HTTP 200
- 실제 서버: UI proxy `http://127.0.0.1:12505/api/proxy/v1/healthz` → `{"status":"ok"}`
- CodeGraph: `codegraph sync`, `codegraph status` → `disk I/O error`로 실패

## 2026-06-13 (T-108 운영 배포 자동화)

**작업**: 사용자 지시에 따라 `pinvi`의 T-108을 이 저장소 작업 항목으로 가져오고, API/UI 운영 배포 자동화 표면을 구현했다.

**반영**:
- `docs/tasks.md` 완료 섹션에 T-108을 등록하고, `docs/t108-deploy-automation.md`에 `pinvi` 원문을 보존했다.
- `scripts/deploy_app.py`를 추가했다. `plan`은 build/deploy 계획 JSON·Markdown을 만들고, `build`는 API/UI `docker buildx build` 멀티플랫폼 명령을 실행하며, `deploy`는 N150/Odroid 같은 원격 노드에 SSH로 API/UI 컨테이너를 배포한다.
- 원격 배포는 노드의 `--env-file`을 사용해 `KTG_PG_DSN`, `KTG_RUSTFS_*`, `KTG_VWORLD_API_KEY`를 주입하며 secret 값을 명령행에 펼치지 않는다.
- PostgreSQL/RustFS 생명주기는 이 저장소에서 관리하지 않으며, 사용자 추가 지시에 따라 streaming replication은 이번 범위에서 제외했다.
- `docs/t108-deploy-automation.md`, `docs/resume.md`, `CHANGELOG.md`를 갱신했다.

**검증**:
- Windows/NTFS: `python -m pytest tests/unit/test_deploy_app.py -q` → 6 passed
- Windows/NTFS: `python -m ruff check scripts/deploy_app.py tests/unit/test_deploy_app.py` → pass
- Windows/NTFS: `python scripts/deploy_app.py plan --tag test --output-dir .tmp\t108-plan` → plan 생성 확인
- Windows/NTFS: `git diff --check` → pass
- WSL ext4 mirror: `python -m pytest -q` → 298 passed, 25 skipped
- WSL ext4 mirror: `python -m ruff check .` → pass
- WSL ext4 mirror: `python -m mypy src/kortravelgeo` → pass
- WSL ext4 mirror: `lint-imports` → Layered architecture kept
- WSL ext4 mirror: `python scripts/deploy_app.py plan --tag test --output-dir /tmp/ktg-t108-plan` → JSON/Markdown 생성 확인

## 2026-06-13 (Prometheus 상세 계측 범위 확장)

**작업**: 사용자 요청에 맞춰 API, Next.js admin UI, provider/load batch job 단계, DB query별 성능 측정을 추가했다.

**반영**:
- SQLAlchemy event hook 기반 DB query counter/duration histogram을 추가하고, query 원문 대신 operation과 fingerprint를 label로 사용한다.
- load job 전체 duration과 stage별 duration histogram을 추가했다.
- `kor-travel-geo-ui`에 `/api/metrics` Prometheus endpoint, `/api/metrics/web-vitals` 수집 endpoint, Web Vitals reporter, Next.js route handler/proxy upstream duration 계측을 추가했다.
- `kor-travel-docker-manager` Prometheus scrape target을 `kor-travel-geo-api:12501/metrics`, `kor-travel-geo-ui:12505/api/metrics` 기준으로 맞췄다.

**검증**:
- WSL ext4 mirror: `.venv/bin/python -m pytest -q` → 292 passed, 25 skipped
- WSL ext4 mirror: `.venv/bin/python -m ruff check .` → pass
- WSL ext4 mirror: `.venv/bin/python -m mypy src/kortravelgeo` → pass
- WSL ext4 mirror: `.venv/bin/lint-imports` → Layered architecture kept
- WSL ext4 mirror `kor-travel-geo-ui`: `npm run lint`, `npm run type-check`, `npm run test`, `npm run build` 통과
- WSL ext4 mirror `kor-travel-geo-ui`: `npx react-doctor@latest . --offline --verbose --json` → score 100, warning 0

## 2026-06-13 (Prometheus 성능 모니터링 보강)

**작업**: `kor-travel-docker-manager`의 관측 스택 포트 정책을 확인해 `kor-travel-geo` API `/metrics`의 성능 메트릭을 보강했다. Prometheus는 앱이 능동 연결하지 않고 외부 scraper가 `/metrics`를 가져가는 pull 구조로 유지한다. Docker manager 기준 Prometheus/Grafana/cAdvisor host 포트는 `12401`/`12205`/`12301`이고, compose 내부 API scrape target은 `kor-travel-geo-api:12501/metrics`다.

**반영**:
- `kor_travel_geo_api_requests_total`, `kor_travel_geo_api_slow_requests_total`, `kor_travel_geo_api_requests_in_progress`를 추가했다.
- SQLAlchemy pool 상태 gauge `kor_travel_geo_pg_pool_size`, `kor_travel_geo_pg_pool_checked_in`, `kor_travel_geo_pg_pool_checked_out`, `kor_travel_geo_pg_pool_overflow`를 추가했다.
- `/metrics` 요청 시 cache/load job gauge와 함께 DB pool gauge를 갱신한다.
- `README.md`, `.env.example`, `docs/architecture.md`, `docs/ports.md`, `CHANGELOG.md`에 Prometheus/Grafana 포트와 pull 방식 scrape target을 문서화했다.

**검증**:
- WSL ext4 mirror: `python -m pytest -q` → 290 passed, 25 skipped
- WSL ext4 mirror: `python -m ruff check .` → pass
- WSL ext4 mirror: `python -m mypy src/kortravelgeo` → pass
- WSL ext4 mirror: `lint-imports` → Layered architecture kept

## 2026-06-13 06:20 (T-077 `kor-travel-geo` 식별자 전환 구현)

**작업**: 사용자 확정값에 맞춰 프로젝트 식별자를 `kor-travel-geo` 계열로 통일했다. Python import root는 `kortravelgeo`, 권장 alias는 `import kortravelgeo as ktg`, CLI는 `ktgctl`, 환경변수 prefix는 `KTG_*`, PostgreSQL 기본 DB명은 `kor_travel_geo`, RustFS bucket/prefix 기본값은 `kor-travel-geo`다.

**반영**:
- backend package를 `src/kortravelgeo/`로 옮기고 전체 import, import-linter, mypy, Alembic, OpenAPI export, Docker/uvicorn entrypoint를 갱신했다.
- `pyproject.toml` 배포명은 `kor-travel-geo`, console script는 `ktgctl`로 고정했다.
- `kortravelgeo.__init__`에서 `AsyncAddressClient`, 주요 v2 DTO, `Point`, `ZipSource`, `RegionHint`를 공개해 `import kortravelgeo as ktg` 사용을 고정했다.
- 환경변수는 `KTG_*`로 통일하고 `.env.example`, Settings, Docker 실행 스크립트, UI proxy/runtime config, 문서 예시를 갱신했다.
- PostgreSQL 서비스 DB를 `kor_travel_geo`로 rename하고, Docker API/UI를 새 기본 DB명과 RustFS `kor-travel-geo` 기본값으로 재기동했다.
- API request duration Prometheus histogram과 `KTG_API_PERFORMANCE_LOGGING_ENABLED` opt-in 성능 로그를 추가했다. 로그는 route template/method/status/elapsed_ms만 기록하고 query string과 주소 입력값은 남기지 않는다.
- `kor-travel-geo-ui` package로 UI 경로를 옮기고 누락된 `scripts/`, `tests/`, `types/` 파일을 복구했다. React Doctor 지적에 따라 Query 결과 객체 전체 구독을 제거하고 `vitest`를 `4.1.8` 계열로 갱신했다.
- `docs/t077-kor-travel-geo-rename.md`, `docs/tasks.md`, `docs/resume.md`, `CHANGELOG.md`, ADR-047을 갱신했다.

**검증**:
- 이전 이름 계열 내용 검색 2회 → 0건
- 이전 이름 계열 파일/디렉터리명 검색 2회 → 0건
- 잘못된 CLI 실행 예시 검색 2회 → 0건
- WSL ext4 mirror: `python -m pytest -q` → 289 passed, 25 skipped
- WSL ext4 mirror: `python -m ruff check .` → pass
- WSL ext4 mirror: `python -m mypy src/kortravelgeo` → pass
- WSL ext4 mirror: `lint-imports` → Layered architecture kept
- WSL ext4 mirror UI: `npm run gen:types`, `lint`, `type-check`, `test`, `build` → pass
- WSL ext4 mirror UI: `npx react-doctor@latest . --offline --verbose --json` → score 100, diagnostics 0
- Docker: `scripts/docker_app.sh build && scripts/docker_app.sh up` → API `12201`, UI `12205`
- Smoke: `GET /v1/healthz` → `ok`; `/v2/geocode` 인사동 → `OK` 후보 10건; `/v2/reverse` 인사동 좌표 → `OK` 후보 10건; UI runtime VWorld key non-empty; API/UI restart policy `unless-stopped`

## 2026-06-12 09:55 (T-077 배포명·임포트명 전환 Task 문서화)

**작업**: 사용자 지시에 따라 Python 배포명 `kor-travel-geo`, import root `kortravelgeo`, 권장 alias `import kortravelgeo as ktg` 전환을 후속 Task로 정리했다.

**반영**:
- `docs/tasks.md`의 대기 항목에 T-077을 추가했다.
- `docs/t077-kor-travel-geo-rename.md`를 추가해 목표 식별자, 범위, 범위 밖, 호환성 원칙, 구현 체크리스트, 검증 기준, 남은 결정을 정리했다.
- 현재 코드와 실행 문서는 아직 `kor-travel-geo`/`kortravelgeo` 기준으로 유지한다. 실제 rename은 후속 구현 PR에서 원자적으로 처리한다.

**검증**:
- 문서-only 변경으로 `git diff --check`를 실행한다.

## 2026-06-12 09:20 (로컬 고정 포트 재정의와 Docker 재기동)

**작업**: 사용자 지시에 따라 PostgreSQL `5432`, RustFS API `12101`, 이 저장소 API `12201`, Web UI `12205`를 현재 고정 포트로 정리했다.

**반영**:
- `scripts/docker_app.sh`의 API/UI host/container 기본 포트를 `12201`/`12205`로 변경했다.
- API/UI Dockerfile의 내부 `PORT`/`EXPOSE`를 각각 `12201`/`12205`로 변경했다.
- `.env.example`, UI proxy 기본값, Playwright 기본 base URL, API reference, README, 현재 운영 문서를 새 포트 기준으로 갱신했다.
- `/admin/settings` RustFS endpoint placeholder를 `http://127.0.0.1:12101`로 변경했다.
- ADR-046을 추가하고 ADR-042의 `9001`/`9002` 결정은 superseded 처리했다.

**검증**:
- `bash -n scripts/docker_app.sh && bash -n scripts/fullload_test.sh`
- `scripts/docker_app.sh build` — API image build와 UI `next build`/TypeScript 통과
- `scripts/docker_app.sh up` — API `12201`, UI `12205`로 재생성
- Docker port/status: PostgreSQL `5432` healthy, RustFS API `12101` healthy, API `12201`, UI `12205`, API/UI restart policy `unless-stopped`
- `GET http://<legacy-api-host>:12201/v1/healthz` → `ok`
- `POST http://<legacy-api-host>:12201/v2/geocode` `"서울특별시 종로구 인사동"` → `OK`, 후보 10건
- `POST http://<legacy-api-host>:12201/v2/reverse` 인사동 좌표(`126.986`, `37.574`, 반경 200m) → `OK`, 후보 10건
- `GET http://<legacy-ui-host>:12205/debug/geocode` → HTTP 200
- `GET http://<legacy-ui-host>:12205/api/runtime-config` → VWorld key non-empty
- `npm run test -- tests/unit/runtime-config.test.ts` → 5 passed
- API image 안에서 `python -m pytest tests/unit/test_settings.py -q` → 5 passed
- API image 안에서 `python -m ruff check alembic/versions/0013_t061_text_search_mv.py scripts/benchmark_api_latency.py src/kortravelgeo/settings.py` → pass

## 2026-06-12 07:45 (WSL 재설치 후 주소 DB 복원과 API/UI 재시작 정책)

**작업**: WSL 재설치 뒤 빈 `kor_travel_geo` DB로 API만 기동되어 다른 에이전트의 reverse/geocode 보강이 모두 결측 처리될 위험을 해소했다.

**반영**:
- `/mnt/f/dev/kor-travel-geo/artifacts/perf/t047-operational-impact-20260528/pgdump-dir.tar.zst` 백업을 임시 DB `kor_travel_geo_restore_t047_20260612`에 복원했다.
- 복원 DB를 Alembic head(`0015_t075_region_radius_parts`)까지 올린 뒤 smoke test를 통과시켜 현재 `kor_travel_geo`로 승격했다. 기존 빈 DB는 `kor_travel_geo_empty_20260612_073529` 이름으로 보존했다.
- `scripts/docker_app.sh`의 API/UI 컨테이너에 기본 Docker restart policy `unless-stopped`를 적용했다. 필요하면 `KTG_DOCKER_RESTART_POLICY=no`로 끌 수 있다.
- `alembic/versions/0013_t061_text_search_mv.py`가 최신 `TEXT_SEARCH_MV_SQL` 상수를 참조해 과거 revision 복원 DB에서 깨지던 문제를 고쳤다. `0013`은 T-061 당시의 MV 정의를 자체 보관하고, `0014`가 T-065 컬럼 추가 후 최신 MV를 재생성한다.

**검증**:
- `bash -n scripts/docker_app.sh`
- `scripts/docker_app.sh build-api`
- 복원 DB에서 `alembic upgrade head` 통과
- DB row count: `tl_juso_text=6,416,637`, `mv_geocode_target=6,416,637`, `mv_geocode_text_search=6,416,637`, `region_radius_parts=54,316`
- API 컨테이너 `restart=unless-stopped`, UI 컨테이너 `restart=unless-stopped`
- `GET /v1/healthz` → `{"status":"ok"}`
- `POST /v2/reverse` 인사동 좌표(`126.986,37.574`, 반경 200m) → `OK`, 후보 반환
- `POST /v2/geocode` `"서울특별시 종로구 인사동"` → `OK`, 후보 반환

**참고**:
- 이번 복원은 최신 full-load가 아니라 T-047 시점 백업을 최신 schema로 올린 운영 복구다. T-073 이후 최신 daily/국가지점번호 재측정 DB가 필요하면 별도 최신 백업 또는 full-load를 다시 적용한다.

## 2026-06-10 21:45 (PostgreSQL/RustFS 구동 책임 제거)

**작업**: 사용자 지시에 따라 이 저장소에서 PostgreSQL/PostGIS와 RustFS의 직접 구동·정지·재시작 책임을 제거했다. 이제 이 프로젝트는 이미 동작 중인 DB와 bucket에 접속해 사용하며, 필요한 접속 정보는 `.env`, 환경변수, 또는 admin UI 설정 파일에 저장한다.

**반영**:
- `docker-compose.yml`을 삭제했다.
- `scripts/docker_app.sh`에서 RustFS 구동/정지/로그 명령을 제거하고, API/UI 컨테이너에 `KTG_PG_DSN`, `KTG_RUSTFS_*` 접속 설정을 주입하는 역할만 남겼다.
- README, AGENTS, SKILL, 개발 환경/포트/복구/작업 재개 문서를 "이미 동작 중인 DB와 bucket 접속 설정" 기준으로 갱신했다.
- ADR-045를 추가하고 ADR-044의 RustFS 구동 책임 내용을 superseded 처리했다.

**검증**:
- `bash -n scripts/docker_app.sh`
- `scripts/docker_app.sh help`

## 2026-06-03 09:16 (RustFS 업로드 저장소와 접속 설정 표준)

**작업**: 업로드 파일을 로컬 디렉터리 대신 RustFS(S3 호환)에 저장할 수 있는 옵션을 추가했다. 당시 포함됐던 RustFS 직접 구동 책임은 2026-06-10 ADR-045로 폐기됐고, 현재 기준은 이미 동작 중인 bucket 접속 설정만 저장하는 것이다.

**반영**:
- `rustfs://<bucket>/<prefix>/...` URI와 `storage_kind="local" | "rustfs"`를 upload set manifest/DTO/API에 추가했다.
- `/v1/admin/storage/rustfs/config`, `/check`, `/import-prefix`, `/sync-local` API를 추가했다. secret은 설정 조회 응답에 원문으로 노출하지 않는다.
- `/admin/settings`에서 RustFS 사용 여부, endpoint, bucket, prefix, region, access/secret key, retention을 설정하고 연결 확인을 실행할 수 있게 했다.
- `/admin/load`에서 업로드 저장소를 선택하고, RustFS prefix import와 기존 로컬 파일 RustFS sync를 실행할 수 있게 했다.
- `kor-travel-geo`/`python-krtour-map`/`tripmate` prefix 분리, 무기한 보존 기본값, Chrome/Firefox Playwright e2e 원칙을 문서화했다.

**검증**:
- ext4 테스트 미러에서 backend `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `pytest -q`를 통과했다. pytest는 `303 passed, 7 skipped`다.
- ext4 테스트 미러에서 frontend `scripts/frontend_check.sh --install`을 통과했다. `gen:types`, lint, type-check, Vitest 42개, build가 모두 성공했다.
- React Doctor `npx react-doctor@latest . --offline --verbose --json` → score `100`, warning `0`.
- `scripts/docker_app.sh build`로 API/UI image를 다시 빌드했고, API build에서 `libgdal=3.10.3`, `python_gdal=GDAL 3.10.3, released 2025/04/01`를 확인했다.
- 실제 API + RustFS 접속 테스트에서 `/data/juso/도로명주소 전자지도/서울특별시/11000/TL_SCCO_LI.shp`와 `/data/juso/202604_사서함주소DB_전체분.zip`을 RustFS로 sync하고 prefix import를 확인했다. 직접 `PUT /v1/admin/uploads/{id}/files` RustFS 업로드도 `state=uploaded`로 확인했다.
- Windows Playwright Docker UI `http://<legacy-ui-host>:9002`: Chromium 전체 e2e 16 passed, Firefox 전체 e2e 16 passed. 메뉴 반복 이동 테스트는 `This page couldn`, `Reload to try again`, `_rsc` client routing 요청 부재를 확인하고, VWorld 지도 테스트는 실제 WMTS 타일과 MapLibre canvas를 확인한다.

**발견**:
- RustFS는 여러 프로젝트가 공유할 수 있으므로 이 저장소는 구동 책임을 갖지 않고 bucket/prefix 접속 설정만 유지하는 편이 안전하다.

## 2026-06-03 09:15 (antigravity-readme-cleanup)

**작업**: README.md의 가독성과 레이아웃을 GFM 스타일에 맞추어 정돈하였고, docs/agent-guide.md에 포함된 절대경로에서 특정 로컬 사용자명(digit)을 제거하여 개인정보를 마스킹했습니다. 또한 tripmate 등의 특정 프로젝트명 언급 여부를 조사하여 해당 명칭이 저장소에 없음을 확인했습니다.

**반영**:
- `README.md`의 현재 상태(Status Note) 문단을 GFM 리스트 형태로 개조하여 가독성을 향상시켰습니다.
- `README.md` 개발 환경 경로 안내 예시의 텍스트 줄바꿈 정렬 어긋남을 수정했습니다.
- `docs/agent-guide.md`에서 로컬 윈도우 사용자가 노출되던 절대경로 `Users/digit`을 `Users/<user>`로 일반화하여 마스킹했습니다.
- 저장소 전체에서 `tripmate`를 대소문자 구분 없이 검색하였으며, 사용 흔적이 전혀 발견되지 않음을 검증 및 보고합니다.

**검증**:
- 변경사항에 대해 `git diff`를 실행하여 텍스트 포맷과 경로 수정 결과가 안전함을 확인했습니다.
- 변경된 파일은 마크다운(.md) 문서 파일들로, 백엔드 및 프론트엔드의 실행 로직에는 영향을 주지 않습니다.

## 2026-06-03 01:30 (admin UI 메뉴 이동 Next 전역 오류 화면 보정)

**작업**: 좌측 메뉴를 클릭하다가 Chrome/Firefox 모두에서 Next 기본 전역 오류 화면(`This page couldn’t load`, `Reload to try again, or go back.`)으로 떨어지는 현상을 재현·보정했다.

**반영**:
- 좌측 메뉴와 Consistency report 목록의 internal link를 `DocumentNavLink`로 교체했다. `next/link`는 유지하되 `prefetch={false}`와 명시적 document navigation을 사용해 Next App Router client transition/RSC fetch 실패 화면으로 새지 않게 했다.
- 긴 좌측 메뉴가 데스크톱에서 viewport 아래로 밀리는 문제를 막기 위해 sidebar에 `100dvh` 높이와 내부 스크롤을 적용했다.
- VWorld 타일 요청이 페이지 이동 중 브라우저에 의해 취소될 때(`ERR_ABORTED`, `NS_BINDING_ABORTED`) 지도 불안정 overlay 카운트와 warning 로그에 반영하지 않도록 했다.
- 좌측 메뉴 반복 이동 e2e를 추가했다. 이 테스트는 메뉴 15개를 4회 순회하며 Next 전역 오류 문구, page error, 비정상 request failure, `_rsc` client routing 요청 부재를 확인한다.

**검증**:
- `scripts/docker_app.sh build-ui && scripts/docker_app.sh up-ui`로 UI image를 다시 빌드하고 `http://<legacy-ui-host>:9002` 컨테이너를 교체했다.
- Windows Playwright Chromium/Firefox: `tests/e2e/navigation.spec.ts` → 각 1 passed.
- Windows Playwright Chromium/Firefox: `tests/e2e/vworld-map.spec.ts` → 각 2 passed.
- ext4 테스트 미러 Linux Node에서 `npm run lint`, `npm run type-check`, `npm run test`를 통과했다. unit test는 11 files / 42 tests 통과다.
- React Doctor `npx react-doctor@latest . --offline --verbose --json` → score `100`, warning `0`.

**발견**:
- 해당 문구는 앱 코드가 아니라 Next 16 기본 `global-error` 화면에서 나온다. 메뉴 전환 중 발생하는 client routing/RSC fetch 실패 화면을 피하려면 내부 운영 UI에서는 안정적인 document navigation이 더 적합하다.

## 2026-06-02 23:58 (`/v2/regions/within-radius` DB 튜닝)

**작업**: 행정구역 반경조회가 큰 polygon을 레벨별로 직접 훑으며 tail latency가 커지는 문제를 줄이기 위해 `region_radius_parts` serving accelerator를 추가했다.

**반영**:
- `region_radius_parts` 테이블과 Alembic `0015_t075_region_radius_parts` migration을 추가했다. `tl_scco_ctprvn/sig/emd`를 `ST_Subdivide(geom, 256)`으로 쪼개고 `level`, `code`, parent code, `part_no`, `geom`을 보관한다.
- `GeometryRepository.regions_within_radius()`는 레벨별 3회 query loop 대신 단일 SQL을 실행한다. 입력점은 한 번만 EPSG:5179로 변환하고, 후보 검색은 `region_radius_parts.geom` GiST index + `ST_DWithin`을 사용한다.
- `contains` 관계는 accelerator 조각이 아니라 원본 `tl_scco_ctprvn/sig/emd`의 `ST_Covers`로 코드 기준 계산한다.
- 시군구 후보는 반경 안의 시도 parent code로, 읍면동 후보는 반경 안의 시군구 parent code로 좁힌다.
- `load shp`, `load shp-all`, `load all-sidos`, `refresh mv` 경로가 accelerator를 다시 채우도록 했다.
- ADR-043, `docs/data-model.md`, v2 API reference, CHANGELOG, resume, task tracker를 갱신했다.

**검증**:
- ext4 테스트 미러에서 `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `pytest -q`를 통과했다. pytest는 `297 passed, 7 skipped`다.
- Docker API image build에서 `libgdal=3.10.3`, `python_gdal=GDAL 3.10.3, released 2025/04/01`를 확인했다.
- 실제 T-027 최종 DB는 Alembic table이 없던 운영 적재 DB라 `alembic stamp 0014_t065_navi_name_search` 후 `alembic upgrade head`로 `0015`만 적용했다.
- 실제 DB accelerator row count는 `sido=10,607`, `sigungu=14,686`, `emd=29,023`이고 GiST/parent index 3개와 PK를 확인했다.
- `KTG_TEST_PG_DSN=postgresql+psycopg://addr:addr@localhost:15434/kor_travel_geo pytest tests/integration/test_optional_real_postgres_regions.py -q` → `1 passed`. 이 테스트는 accelerator 결과와 원본 `tl_scco_*` 직접 `ST_DWithin` 결과를 비교한다.
- `scripts/docker_app.sh up`으로 API `9001`, UI `9002`를 새 이미지로 다시 올렸다. `/v1/healthz`, `/debug/geocode`, `/api/runtime-config`가 200을 반환했고 VWorld 키는 길이만 확인했다.
- REST benchmark 40회 반복:
  - `seoul_3km`: p50 `13.10ms → 13.68ms`, p95 `22.00ms → 20.89ms`, count 동일(`sido=1`, `sigungu=6`, `emd=190`).
  - `seoul_20km`: p50 `39.09ms → 22.80ms`, p95 `122.05ms → 28.61ms`, count 동일(`sido=3`, `sigungu=49`, `emd=645`).
  - `busan_10km`: p50 `38.75ms → 12.28ms`, p95 `45.80ms → 14.89ms`, count 동일(`sido=2`, `sigungu=17`, `emd=138`).

**발견**:
- 기존 T-027 최종 DB는 schema objects는 최신이지만 `alembic_version` table이 없었다. 운영 적재 DB에 migration을 적용할 때는 기존 schema level을 확인한 뒤 stamp 후 upgrade해야 한다.

## 2026-06-02 21:49 (Docker 실행 스크립트, 9001/9002 포트 원칙, Firefox VWorld 지도 보정)

**작업**: API/UI Docker 이미지를 GDAL 버전 매칭 상태로 빌드·실행하는 표준 스크립트를 추가하고, 로컬 API/UI 포트 원칙을 `9001`/`9002`로 갱신했다. Firefox에서 VWorld 지도가 보이지 않는 원인을 확인해 `vworld://` custom protocol fallback을 쓰지 않도록 보정했다.

**반영**:
- `docker/api.Dockerfile`과 `kor-travel-geo-ui/Dockerfile`을 추가·갱신해 API는 `9001`, UI는 `9002`로 실행한다. API image build 중 `gdal-config --version`과 Python `gdal` wheel 버전을 맞추고 불일치 시 실패한다.
- `scripts/docker_app.sh`를 추가해 `build-api`/`build-ui`/`build`/`up-api`/`up-ui`/`up`/`down`/`status`/`logs`/`cli`/`load`/`load-full-set`을 제공한다. 기본 실행은 Docker bridge network이며, `.env`/`kor-travel-geo-ui/.env.local`의 VWorld 키를 컨테이너 환경변수로 주입하되 키 값은 출력하지 않는다.
- `scripts/docker_app.sh up` 계열은 API `9001`, UI `9002` host 포트를 점유한 기존 Docker 컨테이너와 listen 프로세스를 종료한 뒤 새 컨테이너를 올린다.
- Firefox에서 `maplibre-vworld`의 `unsupportedTileFallback`이 타일 URL을 `vworld://...`로 바꾸면 CORS `not http`로 차단되는 것을 확인했다. `CoordinateMap`은 해당 fallback prop을 전달하지 않고 HTTPS WMTS를 직접 사용한다.
- `vworld-map.spec.ts`는 Firefox에서 `/debug/geocode` 반복 진입, runtime VWorld 키, 실제 WMTS tile fetch, MapLibre canvas, 지도 스크린샷 색상 다양성, `vworld://`/CORS 콘솔 오류 부재를 검증한다.
- README, `kor-travel-geo-ui/README.md`, `docs/ports.md`, `docs/dev-environment.md`, `docs/agent-workflow.md`, `docs/frontend-package.md`, `docs/external-apis.md`, `docs/decisions.md`, `docs/resume.md`, API reference 예시를 새 포트 원칙으로 갱신했다.

**검증**:
- ext4 테스트 미러에서 `bash -n scripts/docker_app.sh`, `scripts/docker_app.sh --help`, `kor-travel-geo-ui` `npm run type-check`, `npm run lint`, `npm run test`, `npm run build`를 통과했다. unit test는 11 files / 42 tests 통과다.
- React Doctor `npx react-doctor@latest . --offline --verbose --json` → score `100`, warning `0`.
- `scripts/docker_app.sh build`로 API/UI 이미지를 빌드했고, API build/runtime에서 `libgdal=3.10.3`, `python_gdal=GDAL 3.10.3, released 2025/04/01`를 확인했다.
- `scripts/docker_app.sh up`으로 API `http://<legacy-api-host>:9001`, UI `http://<legacy-ui-host>:9002`를 올렸다. `/v1/healthz`, `/debug/geocode`, `/api/runtime-config`가 200을 반환했고 VWorld 키는 길이만 확인했다.
- `/debug/geocode` 20회 반복 HTTP load에서 `This page couldn`와 `지도 타일 로딩이 불안정합니다` 문자열이 나오지 않았다.
- UI proxy `POST /api/proxy/v2/geocode` 실제 DB smoke가 `status=OK`, 후보 1건을 반환했다.
- Windows Firefox Playwright: `PLAYWRIGHT_BASE_URL=http://<legacy-ui-host>:9002`, `PLAYWRIGHT_BROWSER=firefox`, `tests/e2e/vworld-map.spec.ts` → 2 passed.
- Python `ruff`는 ext4 미러에 Python dev venv가 없어 실행하지 못했다. 이번 Python 변경(`scripts/benchmark_api_latency.py`)은 기본 URL 문자열 변경이며 `python3 -m compileall -q scripts/benchmark_api_latency.py`는 통과했다.

## 2026-06-02 23:20 (PR #114~#115 리뷰 감사와 실제 DB 테스트 보강)

**작업**: PR #114부터 최신 PR #115까지 conversation comment, review body, inline review thread를 모두 확인하고, 사용자 지시에 맞춰 PR #114 기능의 실제 PostgreSQL 회귀 테스트를 추가했다.

**반영**:
- `docs/postmerge-review-fixups-pr114-pr115.md`에 PR별 리뷰 표면 확인 결과를 기록했다. 두 PR 모두 conversation comment 0건, review body 0건, review thread 0건이었다.
- `tests/integration/test_optional_real_postgres_regions.py`를 추가했다. `KTG_TEST_PG_DSN`이 설정된 실제 DB에서 `tl_scco_emd`의 `ST_PointOnSurface` 좌표를 사용해 `AsyncAddressClient.regions_within_radius()`가 `sido`/`sigungu`/`emd` contains 후보를 반환하는지 검증한다.
- `docs/resume.md`, `docs/tasks.md`에 이번 감사와 테스트 보강 상태를 반영했다.

**검증**:
- ext4 테스트 미러에서 `python -m pytest tests/integration/test_optional_real_postgres_regions.py -q` → `1 skipped`.
- `KTG_TEST_PG_DSN=postgresql+psycopg://addr:addr@localhost:15434/kor_travel_geo`로 T-027 최종 DB 대상 새 테스트 실행 → `1 passed`.
- `python -m ruff check .`, `python -m mypy src/kortravelgeo`, `lint-imports`, `python -m pytest -q` → 통과(`294 passed, 9 skipped`).

**발견**:
- PR #114와 PR #115는 GitHub의 세 리뷰 표면 모두에 남은 코멘트가 없었다.

## 2026-06-02 22:05 (세션 실행 실수 복기와 재발 방지 런북 보강)

**작업**: 이번 세션에서 반복된 CLI 접근, npm 서버 파라미터, WSL/Windows 실행 분리, 환경 설정, 서버 정리 실수를 복기해 문서화했다. 같은 명령을 여러 번 반복하지 않도록 실패 유형별 전환 규칙을 추가했다.

**반영**:
- `docs/agent-failure-patterns.md`에 `gh --repo` 사용, WSL Linux Node 초기화, npm script 인자 `--` 전달, Windows Playwright env var 전달, CodeGraph sync/status 순서, generated `next-env.d.ts` 복구, long-running server PID 종료, 반복 시도 제한 규칙을 추가했다.
- `docs/agent-workflow.md`에 WSL production UI 서버 실행, Windows Playwright 접속, VWorld runtime config 확인, 서버 종료, GitHub CLI, CodeGraph 표준 명령을 붙여넣기 가능한 형태로 추가했다.
- `docs/dev-environment.md`, `docs/resume.md`, `CHANGELOG.md`에 같은 운영 기준을 요약 반영했다.

**검증**:
- 문서-only 변경이다. `git.exe diff --check`로 whitespace를 확인한다.

**발견**:
- `gh`는 GitHub API 도구지만 로컬 repository context를 생략하면 WSL에서 Windows Git metadata를 읽으려 한다. PR 조회·머지에는 `--repo digitie/kor-travel-geo`를 붙이는 것이 안정적이다.
- Next.js 서버 인자는 npm script 구분자 `--` 뒤에 둬야 하며, 실제 지도 e2e는 WSL `next start --hostname 0.0.0.0` 서버에 Windows Playwright를 붙이는 방식이 가장 재현성이 높았다.

## 2026-06-02 21:10 (`/v2/regions/within-radius`와 VWorld 지도 실키 검증)

**작업**: `krtourmap` ADR-045 방향에 맞춰 POI 좌표 기준 반경 `n km` 안에 포함되는 시도·시군구·읍면동을 반환하는 v2 API와 Python client 함수를 추가하고, admin/debug UI에서 해당 함수를 직접 디버깅할 수 있게 했다. VWorld 지도 키는 Python API `.env`의 `KTG_VWORLD_API_KEY`를 우선 읽도록 바꿨고, 확보한 키로 실제 MapLibre/VWorld WMTS 로딩을 검증했다.

**반영**:
- `RegionsWithinRadiusInput`/`Response` DTO, `AsyncAddressClient.regions_within_radius()`, `POST /v2/regions/within-radius`, PostGIS raw SQL repository 함수를 추가했다.
- SQL은 입력 POI를 EPSG:5179로 한 번만 변환하고, `tl_scco_ctprvn`, `tl_scco_sig`, `tl_scco_emd`의 원본 geometry에 `ST_DWithin`/`ST_Covers`를 적용해 index 사용 방향을 유지했다.
- `/debug/geocode`에 `RegionsWithinRadiusDebugger`를 추가했다. 폼은 React Hook Form/Zod, 요청은 TanStack Query mutation, 마지막 초안/결과는 Zustand store, UI primitive는 shadcn/ui source component로 구성했다.
- `kor-travel-geo-ui` runtime config가 프로세스 환경 또는 저장소 루트 `.env`의 `KTG_VWORLD_API_KEY`를 먼저 읽고, 없을 때만 `NEXT_PUBLIC_VWORLD_API_KEY`를 사용하도록 했다.
- `openapi.json`, frontend generated type/schema, v2 API reference, frontend/backend 문서, CHANGELOG, resume를 갱신했다. 프론트엔드 실행은 WSL Linux Node/npm, Playwright 실행과 브라우저는 Windows로 분리한다는 정책도 문서에 보강했다.
- MapLibre 자체는 `maplibre-vworld` package 경계를 유지하고, 별도 지도 fallback 구현을 만들지 않는다고 문서 경계를 정리했다.

**검증**:
- Backend ext4 mirror: `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `TMPDIR=/tmp TMP=/tmp TEMP=/tmp pytest -q` → `294 passed, 8 skipped`.
- Frontend ext4 mirror: `npm run lint`, `npm run type-check`, `npm run test`, `npm run build` → 통과.
- React Doctor: `npx react-doctor@latest . --offline --verbose --json` → score `100`, warning `0`.
- Windows Playwright: WSL production UI 서버(`next start --hostname 0.0.0.0 --port 13090`)를 대상으로 `PLAYWRIGHT_BASE_URL=http://<WSL_IP>:13090 npx playwright test --config playwright.config.ts --project chromium --workers 1` → `14 passed`.
- 실제 지도 테스트: `vworld-map.spec.ts`가 runtime config에서 Python `.env` VWorld 키가 비어 있지 않음을 확인하고, `/debug/geocode`의 MapLibre canvas와 `https://api.vworld.kr/req/wmts/1.0.0/` 타일 응답을 확인했다. 키 값 자체는 로그에 남기지 않았다.

**발견**:
- Windows `cmd.exe`에서 WSL 서버 대상 e2e를 실행할 때는 `cmd.exe /V:ON /C "set PLAYWRIGHT_BASE_URL=http://<WSL_IP>:<PORT>&& npx playwright test ..."` 형태가 안정적이었다.
- CodeGraph MCP 도구는 현재 세션에 노출되지 않아 CLI `codegraph sync/status/impact`로 UI 영향 범위를 임시 확인했다.

## 2026-06-01 19:52 (`/admin` 기본 라우트와 React Doctor 후속 규칙)

**작업**: `/admin/` 진입 시 404가 나오지 않도록 기본 admin 라우트를 추가하고, 모든 프론트엔드 작업 뒤 React Doctor를 실행해 경고를 수정·재실행하는 규칙을 문서화했다.

**반영**:
- `kor-travel-geo-ui/app/admin/page.tsx`를 추가해 `/admin` 기본 진입을 `/debug/geocode`로 redirect한다.
- `AGENTS.md`, `SKILL.md`, `docs/frontend-package.md`, `docs/resume.md`, `kor-travel-geo-ui/README.md`, `kor-travel-geo-ui/SKILL.md`에 React Doctor 실행·수정·재실행 규칙을 추가했다.
- 루트 `CHANGELOG.md`와 `kor-travel-geo-ui/CHANGELOG.md`에 사용자 가시 변경을 기록했다.

**검증**:
- fresh ext4 mirror `/home/digitie/dev/kor-travel-geo-codex-test-admin-redirect`에서 `npx react-doctor@latest . --offline --verbose --json` → score 100, warning 0.
- 같은 mirror에서 `scripts/frontend_check.sh` → `gen:types`, `lint`, `type-check`, unit test 37개, `next build` 통과.
- `next start --port 13089` 후 `curl -i http://<temporary-ui-host>:13089/admin` → `307 Temporary Redirect`, `location: /debug/geocode` 확인. `/admin/`은 Next.js canonical `308` 뒤 `/admin`으로 이동한다.

**발견**:
- 기존 공용 ext4 미러에는 root 소유 `node_modules/.vite`와 `.next` 생성물이 남아 있어 Vitest/Next build write가 막혔다. 검증은 새 mirror에서 `npm ci`부터 다시 실행해 통과시켰다.

## 2026-06-01 13:25 (반복 실패 패턴 원인 정리와 재발 방지 문서화)

**작업**: 이번 세션에서 반복된 에이전트 작업 실패 패턴을 원인별로 정리하고, 다음 세션이 같은 함정을 다시 밟지 않도록 운영 문서를 보강했다.

**반영**:
- `docs/agent-failure-patterns.md`를 추가해 NTFS worktree의 WSL `git` 실패, `exec_command`의 `CreateProcess ... os error 2`, NTFS 경로에서 `apply_patch` 실패, inline rewrite escape 손상을 각각 증상/원인/재발 방지/표준 대응으로 정리했다.
- `docs/agent-guide.md`, `docs/dev-environment.md`, `SKILL.md`에 새 문서 링크와 핵심 우회 원칙을 추가했다.
- `docs/resume.md`와 `CHANGELOG.md`에 이번 문서화 상태를 반영했다.

**발견**:
- NTFS worktree의 Git metadata는 정책상 Windows 경로를 유지하므로 WSL `git` 실패는 버그가 아니라 설계 결과다. 같은 증상이 보이면 즉시 Windows `git.exe -C F:/...`로 전환하는 것이 정답이다.
- `CreateProcess ... os error 2`는 저장소 파일 문제보다 Codex 명령 런처의 quoting/heredoc/workdir 처리 한계일 가능성이 높았다. 단순 명령(`sed`, `rg`, `cd ... && npm run ...`)은 안정적으로 재현됐다.
- NTFS 파일을 inline script로 편집할 때 `\n`, regex backslash, Windows path가 쉽게 손상돼, fallback edit 뒤 재열기와 lint/type-check가 필수다.

**다음**:
- 같은 패턴이 다시 보이면 먼저 `docs/agent-failure-patterns.md` 절차를 적용하고, 새 변종이면 이 문서에 추가한다.

## 2026-06-01 12:50 (React Doctor 잔여 경고 0건 마무리)

**작업**: admin 구조 분해 이후 남아 있던 debug/common React Doctor 경고를 모두 정리했다.

**반영**:
- `kor-travel-geo-ui/components/vworld/CoordinateMap.tsx`에서 prop JSX를 static fallback/skeleton으로 고정하고 click handler 이름을 구체화했다.
- `kor-travel-geo-ui/components/debug/GeocodeDebugger.tsx`는 `useReducer`로 state를 묶고, `NormalizeDebugger`는 `normalizeFormSchema`를 실제 입력 검증에 연결했다.
- `kor-travel-geo-ui/app/page.tsx`, `app/debug/*/page.tsx`에 page metadata를 추가했다.
- `kor-travel-geo-ui/lib/sido.ts`는 regex matcher + escape helper로 정리했고, `lib/schemas.ts`, `lib/consistency.ts`, `tests/unit/schemas.test.ts`를 정리해 dead-code 경고를 줄였다.
- `kor-travel-geo-ui/scripts/gen-types.mjs`는 `openapi-typescript` CLI 경로 호출 대신 Node API import 방식으로 정리했다.

**검증**:
- fresh ext4 mirror `/home/digitie/dev/kor-travel-geo-codex-test-reactdoctor`에서 `npm run lint`, `npm run type-check`, `npm run test`, `npm run build`를 다시 통과했다.
- `npx react-doctor@latest . --offline --verbose --json` 재실행 결과 score `96 → 100`, warning `15 → 0`이 됐다.

## 2026-06-01 10:55 (React Doctor admin 구조 분해 마무리)

**작업**: 남아 있던 admin React Doctor 구조 경고를 마저 정리하고, ext4 테스트 미러에서 전체 frontend 검증을 다시 수행했다.

**반영**:
- `kor-travel-geo-ui/components/admin/LoadConsole.tsx`를 workflow/controller + upload/review/jobs/dialog 섹션으로 분리하고 UI state를 `useReducer`로 묶었다.
- `kor-travel-geo-ui/components/admin/BackupsPanel.tsx`를 controller hook과 backup/restore/jobs/artifacts 패널로 나눠 giant component 경고를 제거했다.
- `kor-travel-geo-ui/components/admin/ConsistencyPanel.tsx`를 query/controller hook과 reports/workbench/layout 섹션으로 분리해 admin 쪽 마지막 `no-giant-component` 경고를 제거했다.

**검증**:
- fresh ext4 mirror `/home/digitie/dev/kor-travel-geo-codex-test-reactdoctor`에서 `npm run lint`, `npm run type-check`, `npm run test`, `npm run build`를 다시 통과했다.
- `npx react-doctor@latest . --offline --verbose --json` 재실행 결과 score `95 → 96`, warning `19 → 15`로 감소했고 admin 관련 경고는 0건이 됐다. 남은 항목은 debug page metadata, `CoordinateMap`, `GeocodeDebugger`, dead-code 계열이다.

## 2026-06-01 08:45 (React Doctor 기반 admin UI 정리)

**작업**: `react-doctor`를 다시 실행하고 admin UI 경고 중 동작/구조상 바로 고칠 수 있는 항목을 수정했다.

**반영**:
- `kor-travel-geo-ui/lib/vworld-key.tsx`를 TanStack Query 기반 runtime-config 로딩으로 바꿔 `fetch` in `useEffect`를 제거했다.
- `/admin/settings`는 prop 동기화 effect와 derived `useState`를 없애고 브라우저 override 입력 흐름을 draft 값으로 재구성했다.
- `/admin/consistency`는 invalid case 보정을 effect/setState 대신 렌더 시점 파생 선택으로 바꾸고, stale sample selection이 bulk action에 남지 않도록 정리했다.
- `/admin/load`는 병렬 업로드 + multi-XHR cancel, semantic `<dialog>`, lazy ref init, proxy `cache: "no-store"`로 정리했다.
- `/admin/ops`, `/admin/backups`는 관련 state를 묶어 `useState` 남용 경고를 줄였고, `tests/unit/vworld-key.test.tsx`는 QueryClientProvider fixture를 추가했다.

**검증**:
- fresh ext4 mirror `/home/digitie/dev/kor-travel-geo-codex-test-reactdoctor`에서 `npm run lint`, `npm run type-check`, `npm run test`, `npm run build`를 통과했다.
- `npx react-doctor@latest . --offline --verbose --json` 재실행 결과 score `90 → 95`, warning `59 → 19`로 감소했다. 남은 항목은 주로 giant component, debug page metadata, dead-code 계열 경고다.

## 2026-06-01 02:40 (T-027/T-047 국가지점번호 포함 재적재와 튜닝 재측정)

**작업**: 사용자 지시에 따라 새 Docker DB `kor-travel-geo-t027-retune`(port `15435`)에서 T-027 전체 적재를 다시 수행하고, 국가지점번호(`tl_sppn_makarea`)를 포함한 T-047 SQL benchmark를 재측정했다. 기존 T-027 최종 DB(port `15434`)는 보존했다.

**반영**:
- `scripts/benchmark_query_performance.py`가 Q11 `sppn_geocode`와 `sppn_reverse`를 모두 측정하도록 보강했다.
- `/v2/reverse` 변환 경로가 v1 `x_extension.sppn_makarea`를 `CandidateV2(match_kind="sppn")` 후보로 승격하도록 했다.
- `scripts/fullload_test.sh` smoke를 최신 v2 Python client 계약(`candidates`, `reverse()`)에 맞췄다.
- `docs/t027-t047-sppn-retune-20260601.md`에 full-load, 전체 daily 적용, 정합성 변화, benchmark 전후 차이, 데이터 보강 의견을 상세 기록했다.

**검증**:
- full-load: `tl_juso_text=6,416,642`, `tl_sppn_makarea=24,204`, `mv_geocode_target=6,416,642`까지 적재 완료. 초기 script는 구형 smoke 계약 때문에 exit 1이었지만 적재는 완료됐고, smoke script를 고친 뒤 수동 smoke를 통과했다.
- daily: 20260402~20260506 daily ZIP 35개를 추가 적용했다. 실제 daily 데이터가 충분해 synthetic delta는 만들지 않았다. 최종 `mv_geocode_target=6,418,735`, `mv_geocode_text_search=6,418,735`.
- consistency: 최종 report `consistency_770acd176f564141abadf95de0009773`, `severity_max=ERROR`. C1/C2/C3은 개선됐고 C4/C6/C7/C8은 기준월 혼합과 direct 출입구 변화 영향으로 증가했다.
- T-047: `t047-retune-standard-20260601-012814`, 2,000 case, 18,000 measurement, error 0. Q11 c64 p95는 `sppn_geocode=90.22ms`, `sppn_reverse=87.45ms`.
- unit smoke: `pytest tests/unit/test_query_performance_benchmark.py tests/unit/test_cli_contract.py tests/unit/test_v2_api.py tests/unit/test_sppn_core.py -q` → 37 passed.

## 2026-05-31 22:44 (VWorld 최신 wrapper 동기화와 PR #108 문서 기준 반영)

**작업**: 사용자 지시에 따라 로컬 git secret 파일에서 VWorld 키 존재 여부만 확인하고, PR #108의 당시 인프라 설정 파일 `./data/*` 기본 볼륨 기준이 현재 코드에 이미 반영되어 있음을 확인했다. `maplibre-vworld-js` upstream `main` 최신 commit `2f8ef8c59f2ff6d6360a16db038841473ea1dc41`과 package version `0.1.2`를 확인한 뒤 `kor-travel-geo-ui` dependency/lockfile을 갱신했다.

**반영**:
- `kor-travel-geo-ui/components/vworld/CoordinateMap.tsx`를 직접 `maplibregl.Map` lifecycle 소유 방식에서 upstream `VWorldMap`/`Marker`/`useMap`/`useMapLoaded`를 감싸는 domain wrapper로 전환했다.
- `kor-travel-geo-ui/lib/vworld.ts`의 `getVWorldRasterStyle`, `redactVWorldTileUrl` local alias를 제거하고 upstream 이름인 `getVWorldStyle()`, `redactVWorldUrl()`로 호출자를 옮겼다.
- `README.md`, `docs/architecture.md`, `docs/decisions.md`, `docs/external-apis.md`, `docs/frontend-package.md`, `docs/resume.md`, `kor-travel-geo-ui/README.md`, `kor-travel-geo-ui/CHANGELOG.md`에 최신 SHA, npm registry 미출시 상태, `VWorldMap` wrapper 전환을 반영했다.
- CodeGraph MCP는 현재 세션 도구로 노출되지 않아 CLI `codegraph sync/status/impact`로 `CoordinateMap.tsx` 영향도를 확인했다.

**검증**:
- ext4 테스트 미러: `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `pytest -q` → 통과.
- Docker Node(ext4 mirror): `npm ci && npm run gen:types && npm run lint && npm run type-check && npm run test && npm run build` → 통과.
- T-027 최종 DB pgdata(`/home/digitie/kor-travel-geo-data/pgdata-final-20260529`)를 유지한 채 `kor-travel-geo-t027-final` DB 컨테이너를 재기동했고, API를 `0.0.0.0:8888`로 다시 띄웠다.
- 기존 UI 컨테이너를 내리고 `docker build --no-cache -t kor-travel-geo-ui:vworld-pr108 ./kor-travel-geo-ui`로 클린 빌드한 뒤 `kor-travel-geo-ui-vworld-pr108`을 `13088` 포트에 재기동했다.
- `/v1/healthz`, UI proxy `/api/proxy/v1/healthz`, `/debug/geocode`, `/api/runtime-config` VWorld key 주입, `/v2/geocode`, `/api/proxy/v2/geocode`, `/api/proxy/v2/reverse` smoke를 확인했다.

## 2026-05-31 19:35 (Windows Git 기준과 T-027 DB 재사용 고정)

**작업**: 사용자 지시에 따라 WSL 테스트 미러에서 실행하더라도 Git metadata는 Windows Git과 Windows repo 경로를 기준으로 읽도록 정리했고, PostgreSQL 검증 DB는 새 클린 DB가 아니라 T-027 최종 적재 DB를 재사용하도록 복구했다.

**반영**:
- `scripts/benchmark_api_latency.py`, `scripts/benchmark_query_performance.py`, `scripts/capture_deployment_envelope.py`가 `KTG_GIT_REPO` 또는 ext4 미러 이름에서 `F:/dev/kor-travel-geo-*` 경로를 만들고 Windows `git.exe`로 branch/commit을 수집하도록 바꿨다.
- NTFS worktree의 `.git`/`gitdir` 포인터를 Windows Git 기준 `F:/dev/...`로 되돌렸다. WSL `git` 편의를 위해 `/mnt/f/...`로 바꾸지 않는 규칙을 문서화했다.
- `AGENTS.md`, README, `SKILL.md`, `docs/dev-environment.md`, `docs/agent-guide.md`, `docs/resume.md`에 Windows Git 기준과 T-027 DB 재사용 원칙을 추가했다.
- `kor-travel-geo-codex-clean` DB 컨테이너를 내리고, T-027 최종 pgdata(`/home/digitie/kor-travel-geo-data/pgdata-final-20260529`)를 쓰는 `kor-travel-geo-t027-final` DB를 port `15434`로 다시 올렸다.

**검증**:
- Windows Git: `git.exe -C F:/dev/kor-travel-geo-codex status --short --branch`가 `agent/codex-idle` worktree와 현재 변경 파일을 정상 표시했다.
- ext4 미러에서 세 스크립트의 Git helper가 모두 `agent/codex-idle`을 반환했다.
- T-027 DB row count: `mv_geocode_target=6,416,642`, `mv_geocode_text_search=6,416,642`, `tl_sppn_makarea=24,204`.
- `git.exe -C F:/dev/kor-travel-geo-codex diff --check` → 통과.

## 2026-05-31 14:10 (NTFS main repo와 에이전트 worktree 전환)

**작업**: 사용자 지시에 따라 Git source of truth를 NTFS main repo로 두고, 테스트는 WSL ext4 미러에서 수행하는 정책으로 전환했다.

**반영**:
- NTFS `/mnt/f/dev/kor-travel-geo`를 main repo 기준으로 두고 `/mnt/f/dev/kor-travel-geo-codex`, `/mnt/f/dev/kor-travel-geo-claude`, `/mnt/f/dev/kor-travel-geo-antigravity` worktree를 생성했다.
- 각 worktree에 `.env`, `kor-travel-geo-ui/.env.local`, `.claude/settings.local.json`, `backend/.env.local`, `web/.env.local`을 복사했다. secret 값은 출력하지 않았다.
- `kor-travel-geo-ui/.env.local`의 `KTG_API_INTERNAL_URL`은 당시 공식 API 포트 `8888`에 맞춰 placeholder host로 정리했다.
- 세 worktree에서 `codegraph init -i`와 `codegraph status`를 실행했다. NTFS `/mnt` 경로에서는 CodeGraph live watch가 비활성화되므로 이후 branch 전환·pull·merge 뒤 수동 `codegraph sync`가 필요하다.
- `.claude/`를 `.gitignore`에 추가하고, `AGENTS.md`, `SKILL.md`, README, 개발 환경/아키텍처/에이전트 가이드, ADR-041, resume, tasks를 갱신했다.

**검증**:
- `git worktree list`에서 `/mnt/f/dev/kor-travel-geo-codex`, `/mnt/f/dev/kor-travel-geo-claude`, `/mnt/f/dev/kor-travel-geo-antigravity` 등록을 확인했다.
- 세 NTFS worktree의 `git status --short --branch`가 각각 `agent/*-idle...origin/main` clean 상태임을 확인했다.
- 세 NTFS worktree에서 `codegraph sync` → already up to date, `codegraph status` → 249 files, 4,042 nodes, 9,841 edges, `Index is up to date`를 확인했다.
- `rg`로 현재 운영 문서의 예전 ext4 source-of-truth 문구를 점검했다. 남은 `geo-*`/ext4 중심 문구는 superseded ADR-034와 과거 journal/검증 로그로 확인했다.
- `git diff --check` → 통과.

## 2026-05-31 11:40 (API 공식 포트 8888 전환)

**작업**: 사용자 지시에 따라 PC/WSL 개발 환경의 FastAPI 공식 host 포트를 `8000`에서 `8888`로 조정했다.

**반영**:
- README, `docs/ports.md`, `docs/dev-environment.md`, ADR-040의 공식 API 포트를 `8888`로 갱신했다.
- `KTG_API_INTERNAL_URL` 예시와 `kor-travel-geo-ui` 프록시 기본 backend URL을 당시 공식 API 포트 `8888` 기준 placeholder host로 바꿨다.
- API reference curl 예시와 REST latency benchmark 기본 `--base-url`도 `8888`로 맞췄다.

**검증**:
- `npm run type-check` → 통과
- `npm run test` → `36 passed`
- `npm run build` → 통과
- `python -m ruff check scripts/benchmark_api_latency.py` → 통과
- `git diff --check` → 통과
- `curl http://<legacy-api-host>:8888/v1/healthz` → `{"status":"ok"}`
- `curl http://<legacy-ui-host>:13088/api/proxy/v1/healthz` → `{"status":"ok"}`

## 2026-05-31 08:15 (PR #97~#102 리뷰 감사, C1~C10 가로 탭, 포트 공식화)

**작업**: PR #97부터 최신 PR #102까지 상세 리뷰 표면을 확인하고, `/admin/consistency`의 C1~C10 case 선택 UX와 로컬 포트 정책을 정리했다.

**반영**:
- `gh pr view`와 GraphQL `reviewThreads`로 PR #97~#102를 확인했고 unresolved review thread는 전부 0건이었다. PR #98은 #97과 중복되어 close된 상태라 별도 반영 대상이 없었다. 상세 기록은 `docs/postmerge-review-fixups-pr97-pr102.md`에 남겼다.
- `/admin/consistency`의 세로 case rail을 `role=tablist` 기반 가로 스크롤 탭으로 바꿨다. C1~C10은 표본 분석 영역 위에서 좌우 스크롤로 선택하며, 선택 case는 `aria-selected`와 `tabpanel`로 연결된다.
- consistency unit/e2e mock을 C1~C10 전체로 확장하고, C10 탭 존재와 선택 탭 상태를 회귀 테스트로 고정했다.
- 공식 로컬 포트를 PostgreSQL `15434`, FastAPI `8000`, UI `13088`로 문서화했다. `.env.example`, 당시 인프라 설정 파일, README, `kor-travel-geo-ui/README.md`, `docs/ports.md`, `docs/dev-environment.md`, ADR-040을 갱신했다.
- Playwright e2e는 Windows Node/브라우저에서만 실행한다고 문서화했다. WSL에서는 반복적으로 `libasound.so.2` 누락이 발생하므로 `npm run test:e2e`를 실행하지 않는다.

**검증**:
- `npm run lint` → 통과
- `npm run type-check` → 통과
- `npm run test -- consistency-panel` → `3 passed`
- `npm run test` → `36 passed`
- `npm run build` → 통과
- `git diff --check` → 통과
- 공식 UI 포트 `13088` dev server에서 `/admin/consistency` HTML에 `case-tab-list`가 포함됨을 확인했다.
- WSL Playwright는 `libasound.so.2` 누락으로 실패했다. 이 경로는 더 이상 검증 루틴으로 쓰지 않는다.

## 2026-05-31 01:10 (에이전트별 MCP 설정 추가)

**작업**: Claude Code, GPT Codex, Antigravity 에이전트의 로컬 설정 파일에 `playwright` 및 `sequential-thinking` MCP 서버를 추가했다.

**반영**:
- `.codex/config.toml`에 `playwright` 및 `sequential-thinking` MCP 서버 구성을 TOML 형식으로 반영했다.
- `claude.json`과 `antigravity.json`을 새로 생성하여 해당 MCP 구성을 JSON 형식으로 반영했다.
- 생성/변경된 3가지 설정 파일을 git staging 영역에 등록했다.

## 2026-05-30 11:45 (T-067 v2 geocode point+geometry overlay)

**작업**: `/v2/geocode`와 디버그 UI에서 기존 대표점(`point`)을 유지하면서 행정구역/도로/건물 도형을 함께 확인할 수 있도록 보강했다.

**반영**:
- `GeocodeV2Input.include_geometry`와 `CandidateV2.geometry`/`GeometryV2`를 추가했다. 기본값은 `false`이며, 디버그 UI는 기본으로 `true`를 보낸다.
- 건물 주소는 기존 geocode 후보의 `point`를 그대로 유지하고 `tl_spbd_buld_polygon` polygon을 추가한다. `bd_mgt_sn` 직접 lookup이 실패하면 `rncode_full + bjd_cd + 건물번호` natural key로 도형을 찾는다.
- 상세번호 없는 도로명 입력은 district fallback 전에 `tl_sprd_manage` 도로 line 후보를 먼저 반환한다.
- 행정구역 후보는 `tl_scco_ctprvn/sig/emd/li` 도형을 후보에 붙인다.
- `/debug/geocode`와 `/debug/reverse`는 응답 JSON을 입력 아래에 두고, 지도 패널을 크게 분리했다. `CoordinateMap`은 point marker와 GeoJSON overlay를 동시에 표시하며, viewport는 `bbox`와 `point`를 함께 포함한다.

**실제 DB 확인**:
- `성복동` → `match_kind=region`, point `(127.05932949615165, 37.319558336433374)`, `geometry=region/MultiPolygon`
- `성복1로` → `match_kind=road`, point `(127.0610437873178, 37.32091740399021)`, `geometry=road/MultiLineString`
- `성복1로 35` → 기존 point `(127.07430262108355, 37.31347098160811)` 유지, `geometry=building/MultiPolygon`

**검증**:
- `pytest tests/unit/test_v2_api.py -q` → `10 passed`
- `ruff check ...` → 통과
- `mypy --strict src/kortravelgeo/dto/v2.py src/kortravelgeo/core/protocols.py src/kortravelgeo/core/v2.py src/kortravelgeo/infra/geometry_repo.py src/kortravelgeo/client.py src/kortravelgeo/api/routers/v2.py` → 통과
- `npm run gen:types`, `npm run lint`, `npm run type-check`, `npm run test` → 통과

## 2026-05-30 10:10 (T-066 Consistency 탭 진입 프리즈 완화)

**작업**: `/admin/consistency` 진입 시 브라우저 탭이 멈추는 현상을 우선 확인하고, 초기 렌더에서 무거운 지도 컴포넌트가 자동 로드되지 않도록 수정했다.

**반영**:
- 백엔드 consistency list/detail/sample/summary API는 Docker DB 기준 모두 정상 응답함을 확인했다.
- 기존 UI는 sample을 고르기 전에도 첫 `point` 샘플을 자동으로 지도에 넣어 `LazyCoordinateMap`과 MapLibre/VWorld 타일 요청을 즉시 시작했다.
- `selectedSampleId`가 없으면 `selectedSample=null`로 유지하고, sample 선택 전에는 지도 대신 가벼운 placeholder를 표시한다.
- `tests/unit/consistency-panel.test.tsx`를 추가해 샘플 목록 로드만으로는 `LazyCoordinateMap`이 호출되지 않고, 사용자가 sample을 클릭한 뒤에만 지도 컴포넌트가 로드되는지 고정했다.

**검증**:
- `PATH=/home/digitie/.cache/parking-radar-node-v22.15.0/bin:$PATH npm run test -- consistency-panel consistency` → `2 passed`, `4 tests`
- WSL Playwright headless Chromium은 `libasound.so.2` 누락으로 실행하지 못했다. 최종 브라우저 회귀는 사용자가 지정한 Windows Playwright 환경에서 확인한다.

## 2026-05-30 08:45 (T-065 내비게이션용DB 시군구용건물명 검색 반영)

**작업**: `내비게이션용DB_전체분/match_build_*.txt`의 `시군구용건물명`을 적재·정규화하고 검색 후보에 반영했다.

**반영**:
- 실제 202604 전국 파일에서 `시군구용건물명`이 20번째 컬럼(`row[19]`)임을 확인했다. non-empty row는 `773,407 / 10,721,310`, distinct 값은 `77,790`개였다.
- `tl_navi_buld_centroid`에 `sigungu_buld_nm`과 generated column `sigungu_buld_nm_nrm`을 추가하고, loader COPY/upsert 경로에 연결했다.
- `mv_geocode_target`과 `mv_geocode_text_search`가 `sigungu_buld_nm_nrm`을 포함하도록 확장했다.
- `/v2/search` exact preflight와 broad trigram fallback에서 `sigungu_buld_nm_nrm`을 점수화한다.
- 실제 검증 중 shadow swap 후 `ANALYZE` transaction이 기본 statement timeout에 걸려, `shadow_swap_mv()`의 후속 ANALYZE transaction에도 `SET LOCAL statement_timeout = 0`을 추가했다.
- 두 번째 검증에서는 release metadata 기록 중 `SELECT max(source_yyyymm) FROM tl_navi_buld_centroid`가 기본 statement timeout에 걸려, `record_mv_refresh_release()`에도 운영 작업용 `SET LOCAL statement_timeout = 0`을 추가했다.

**실제 DB 검증**:
- Docker DB `localhost:15434`에 새 컬럼을 적용하고 NAVI를 재적재했다. 결과는 `tl_navi_buld_centroid=10,687,317`, `tl_navi_entrc=12,830`, 소요 `457초`.
- `mv_geocode_target`/`mv_geocode_text_search`를 새 컬럼 포함 상태로 재생성했다. 수동 `SET statement_timeout=0` 후 `ANALYZE`는 `12초`에 완료됐다.
- timeout 보강 뒤 release metadata 기록 경로를 직접 재호출해 active release `7b3455b6-e682-4d16-92f7-65fcad33e219` 생성을 확인했다.
- 변경 전 `NOT_FOUND`였던 `/v2/search` `엄마집`, `sig_cd=26110`은 부산광역시 중구 영주로 58 후보를 반환했다. 20회 API 측정 p50 `6.03ms`, p95 `7.42ms`.
- 변경 전 `NOT_FOUND`였던 `/v2/search` `P-101동`, `sig_cd=26110`은 부산광역시 중구 초량상로 13 등 후보 4건을 반환했다. 20회 API 측정 p50 `16.53ms`, p95 `20.12ms`.

**검증**:
- `pytest tests/unit/test_navi_loader.py tests/unit/test_infra_repo_sql.py tests/unit/test_infra_engine_pnu_sql.py tests/unit/test_alembic_migrations.py -q` → `34 passed`
- `pytest tests/integration/test_real_juso_text_loaders.py::test_actual_navi_files_load_building_centroid_and_entrance_rows -q` → `1 passed`
- `ruff check ...` → 통과
- Docker UI proxy `/api/proxy/v2/search` `엄마집`, `sig_cd=26110` → `OK`

## 2026-05-30 02:20 (상위 주소 geocode 후보와 내비 검색 후속 문서화)

**작업**: 별도 geocode 경로를 만들지 않고, 상세번호 없는 상위 주소 입력을 기존 `/v2/geocode` 후보 흐름 안에서 처리하도록 보강했다.

**반영**:
- `/v2/geocode`에서 도로명/지번 parser가 번호 부재로 실패하면 같은 입력을 `search(type="district")` 후보로 승격한다.
- `district` 검색은 `tl_scco_ctprvn`, `tl_scco_sig`, `tl_scco_emd`, `tl_scco_li` polygon을 사용하고 대표점은 `ST_PointOnSurface`로 계산한다.
- 실제 Docker DB에서 `수지구` 입력의 첫 후보가 `용인시 수지구(sig_cd=41465)`와 대표점 `(127.08875165616607, 37.3327969096687)`를 반환함을 확인했다.
- 사용자 지시에 따라 `내비게이션용DB_전체분`의 `시군구용건물명` 컬럼을 후속 T-065 검색 보강으로 등록하고, 적재/정규화/검색 helper MV/성능 기록 요구사항을 문서화했다.

**검증**:
- `pytest tests/unit/test_infra_repo_sql.py tests/unit/test_v2_api.py -q` → `27 passed`
- `/v2/geocode` `{"road_address":"수지구"}` smoke `OK`
- `/v2/search` `{"query":"수지구","type":"district"}` smoke `OK`

## 2026-05-30 01:40 (외부 API fallback 인증키 오류 명시화)

**작업**: `fallback="api"` 요청에서 외부 API fallback이 실패할 때 인증키/설정 문제와 단순 미검색이 구분되도록 보강했다.

**반영**:
- 백엔드 fallback은 `KTG_VWORLD_API_KEY` 또는 `KTG_JUSO_API_KEY`를 사용한다. UI 지도용 `NEXT_PUBLIC_VWORLD_API_KEY`만 있으면 fallback 키로 보지 않는다.
- `fallback="api"`인데 provider 키가 하나도 없으면 `E0503` 설정 오류와 함께 필요한 환경변수 hint를 반환한다.
- VWorld `INVALID_KEY`, Juso `E0001`/KEY 오류는 `E0501` 외부 API 인증 오류로 명시해 반환한다.
- 로컬 `.env`에는 사용자 제공 VWorld 키를 `KTG_VWORLD_API_KEY`로 추가하고 권한을 `600`으로 조정했다. `.env`는 gitignore 대상이라 커밋하지 않는다.

**검증**:
- 키 없음 상태 `/v2/geocode fallback=api` → HTTP 500, `E0503`, `KTG_VWORLD_API_KEY` hint 확인
- 잘못된 VWorld 키 상태 `/v2/geocode fallback=api` → HTTP 502, `E0501`, `VWorld API authentication failed`, `INVALID_KEY` hint 확인
- 사용자 제공 키로 `ExternalGeocodeClient` live VWorld geocode `OK`
- `pytest tests/unit/test_external_api.py -q` → `6 passed`

## 2026-05-30 00:55 (단독 구 이름 도로명주소 조회 보정)

**작업**: `수지구 성복1로 35`처럼 시군구가 복합명(`용인시 수지구`)으로 저장되어 있지만 사용자가 단독 구 이름만 입력한 도로명주소 조회를 보정했다.

**반영**:
- 기본 도로명 exact lookup은 기존처럼 `sgg_nm = :sgg` 조건을 유지한다.
- 정확 조회가 실패하고 입력 시군구가 공백 없는 단독 `구` 이름일 때만 별도 suffix retry를 1회 수행한다.
- suffix retry는 선행 와일드카드 `LIKE`를 쓰지 않고, `rn_nrm`/건물번호 exact 조건으로 후보를 좁힌 뒤 `right(sgg_nm, char_length(:sgg_suffix))`를 적용한다.

**검증**:
- `수지구 성복1로 35`, `용인시 수지구 성복1로 35`, `경기도 용인시 수지구 성복1로 35`, `성복1로 35` 모두 실제 Docker DB에서 `OK` 확인
- fallback query `EXPLAIN (ANALYZE, BUFFERS)` → `idx_mv_rn_nrm_exact` index scan, execution time 약 0.49ms
- `ruff check src/kortravelgeo/infra/geocode_repo.py tests/unit/test_infra_repo_sql.py`
- `pytest tests/unit/test_infra_repo_sql.py tests/unit/test_core_geocoder.py -q` → `23 passed`

## 2026-05-30 00:15 (VWorld 인증키 런타임 설정 UI)

**작업**: VWorld 인증키를 `.env`에서 런타임으로 읽고, UI에서 저장·수정할 수 있도록 보강했다.

**반영**:
- `/api/runtime-config`가 서버 런타임의 `NEXT_PUBLIC_VWORLD_API_KEY`를 `no-store` JSON으로 반환한다.
- `VWorldKeyProvider`가 `.env` 기본값을 읽고, 브라우저 localStorage override가 있으면 그 값을 우선 적용한다.
- `/admin/settings`에서 인증키 입력, 저장, `.env` 기본값 복원을 지원한다.
- `CoordinateMap`은 기존 build-time `process.env` 직접 참조 대신 provider의 런타임 키를 사용한다.

**검증**:
- `npm run lint`
- `npm run type-check`
- `npm run test` → `33 passed`
- `npm run build`
- `docker build -t kor-travel-geo-ui:debug-v2 ./kor-travel-geo-ui`
- Docker UI `/api/runtime-config` → 사용자 제공 VWorld 키 반환 확인
- Docker UI `/api/proxy/v2/geocode` smoke `OK`
- Windows Playwright: `8 passed`

## 2026-05-29 23:20 (디버그 UI v2 REST 전환과 Windows Playwright e2e)

**작업**: 디버그 UI의 geocode/reverse 화면이 v2 REST API를 직접 사용하는지 재확인하고, v1 기반 호출을 v2 요청 body 중심으로 전환했다.

**반영**:
- `/debug/geocode`는 `/v2/geocode`에 `road_address` 또는 `jibun_address`, `fallback`, `limit`을 POST한다.
- `/debug/reverse`는 `/v2/reverse`에 `lon`, `lat`, `crs`, `include_region`, `include_zipcode`, `radius_m`을 POST한다.
- 프론트엔드 proxy와 `backendPath()`가 `/v1/*`와 `/v2/*`를 모두 보존하되, non-versioned path는 기존처럼 `/v1`로 보낸다.
- `kor-travel-geo-ui` Dockerfile을 추가하고, Docker 이미지 실행 runbook을 README에 보강했다.
- Playwright e2e 6개를 추가해 도로명/지번 geocode body, 빈 주소 차단, reverse 기본 body, reverse 입력 변경, 범위 밖 좌표 차단을 검증한다.

**검증**:
- `npm run lint`
- `npm run type-check`
- `npm run test` → `30 passed`
- Windows Playwright: `6 passed`
- `npm run build`
- `docker build -t kor-travel-geo-ui:debug-v2 ./kor-travel-geo-ui`
- Docker UI `http://<legacy-ui-host>:13088`에서 `/api/proxy/v2/geocode`, `/api/proxy/v2/reverse` POST smoke `OK`

**후속**:
- 실제 백엔드와 연결한 UI e2e는 Docker UI + Windows Playwright 조합을 기준으로 실행한다.

## 2026-05-29 21:37 (Python 라이브러리 API v2 단일화)

**작업**: 사용자 요청에 따라 Python 라이브러리 주소 조회 API에서 v1-style 공개 메서드를 제거하고 v2 후보 schema를 접미사 없는 기본 메서드로 승격했다.

**반영**:
- `AsyncAddressClient.geocode()`, `reverse()`, `search()`가 각각 `GeocodeV2Response`, `ReverseV2Response`, `SearchV2Response`를 반환한다.
- 공개 Python API에서 `geocode_v2()`, `reverse_v2()`, `search_v2()`, `reverse_geocode()`를 제거했다.
- REST `/v1/*` 라우터는 내부 `_geocode_v1`, `_reverse_geocode_v1`, `_search_v1` adapter를 호출해 vworld 호환 응답을 유지한다.
- REST `/v2/*` 라우터는 접미사 없는 Python 메서드를 호출한다.
- ADR-039, README, API reference, backend/reverse/external API 문서를 갱신했다.

**검증 예정**:
- v2/client 단위 테스트, v1/v2 라우터 contract 테스트, ruff/mypy/lint-imports를 실행한다.

**후속**:
- 기존 Python 사용자가 vworld 호환 DTO를 직접 기대하는 경우 REST `/v1/*` 또는 별도 migration 문서를 안내한다.

## 2026-05-29 18:45 (PR #69~#86 post-merge 리뷰 audit/fixup)

**작업**: 사용자 지시에 따라 T-027 PR merge 뒤 PR #69부터 최신 PR #86까지 conversation/review/latestReview/reviewThreads를 다시 확인했다.

**반영**:
- PR #69~#86 모두 merged 상태, conversation comment 0건, GraphQL review thread 0건임을 확인했다.
- PR #84 사후 리뷰를 반영해 GeoIP gate가 admission control보다 바깥에서 먼저 실행되도록 middleware 설치 순서를 바꿨다.
- `classify_ip()`의 `testclient` 호스트명 특별 허용을 제거해 잘못된 client host는 `invalid_client_ip`로 deny되게 했다.
- `X-Forwarded-For` 항목이 `1.2.3.4:port` 또는 `[IPv6]:port` 형태여도 마지막 untrusted client IP를 추출하도록 보강했다.
- `docs/postmerge-review-fixups-pr69-pr86.md`와 `docs/t054-korea-only-geoip.md`에 반영/보류 항목을 정리했다.

**검증**:
- `ruff check src/kortravelgeo/api/app.py src/kortravelgeo/infra/geoip.py tests/unit/test_geoip_gate.py`
- `pytest tests/unit/test_geoip_gate.py tests/unit/test_api_admission_control.py tests/unit/test_api_app_contract.py -q` → `14 passed`
- `mypy --no-incremental src/kortravelgeo/api/app.py src/kortravelgeo/infra/geoip.py src/kortravelgeo/api/middleware/geoip_gate.py`

**후속**:
- v2 `distance_m`/confidence/precision, C1~C10 전수 export, callback receiver 예제, release ledger repair, table 단위 shared lock은 후속 후보로 유지한다.

## 2026-05-29 18:05 (T-027 최종 실 데이터 클린 재적재 검증)

**작업**: 남은 튜닝/증분/보조 로더 작업을 모두 반영한 최신 코드로 실제 전국 데이터를 빈 Docker PostGIS DB에 처음부터 다시 적재했다.

**반영**:
- `scripts/fullload_test.sh`에 선택 `DAILY_JUSO_ZIP`/`DAILY_YYYYMM` phase를 추가해 full snapshot 뒤 실제 daily MST/LNBR delta를 함께 검증할 수 있게 했다.
- 새 compose project `kor-travel-geo-t027-final`, port `15434`, 전용 `pgdata-final-20260529`로 기존 DB와 분리해 클린 로드를 실행했다.
- 전체 3,963초, `mv_geocode_target=6,416,642`, `mv_geocode_text_search=6,416,642`, `tl_sppn_makarea=24,204`, active serving release `faa1f42b-f5b9-4ef0-af0b-1a422d938ed3`를 확인했다.
- `20260401_dailyjusukrdata.zip`은 `daily-juso` 422건 처리/upsert 242/delete 180, `daily-parcel-links` 204건 처리/upsert 74/delete 82로 적용됐다.
- C1~C10은 `severity_max=ERROR`이며 C2/C4/C6/C7은 기존 실제 원천 품질 이슈로 남았다. C2/C4/C6/C7 data-quality CSV 8개와 DB size snapshot을 남겼다.

**검증**:
- `PLAN_ONLY=1` preflight 통과
- `bash scripts/fullload_test.sh` → exit status 0, wall clock 1:06:02
- `ktgctl validate consistency --scope full` → `consistency_163e89acfb4a41e0a8c19599c2faa678`
- smoke: geocode/reverse/search/zipcode `OK`
- `ktgctl validate data-quality-samples --cases C2,C4,C6,C7 --limit 20` → CSV 8개 생성

**후속**:
- 즉시 실행 가능한 대기 task는 없다.
- N150/Odroid 실제 장비가 준비되면 T-063 실측을 진행한다.

## 2026-05-29 16:20 (T-055 N150/Odroid 운영 환경 비교 준비)

**작업**: 실제 N150/Odroid 장비 도착 전 수행 가능한 측정 준비를 완료했다.

**반영**:
- `scripts/capture_deployment_envelope.py`를 추가해 OS/CPU/메모리/NVMe/Docker/GDAL/PostgreSQL/fio/sysbench/zstd 정보를 `system-envelope.json`과 `system-envelope.md`로 캡처한다.
- 기본 실행은 부하가 낮은 시스템 정보만 수집하고, `fio`/`sysbench`는 `--run-probes`를 명시한 경우에만 실행하게 했다.
- T-027 full-load, T-047 SQL benchmark, REST e2e benchmark, MV refresh/swap benchmark를 같은 `artifacts/perf/n150-vs-odroid-*` 구조로 남기는 runbook을 `docs/t055-deployment-n150-odroid.md`에 고정했다.
- 실제 장비 실측은 하드웨어가 있어야 의미가 있으므로 T-063으로 보류하고, 다음 실행 가능 작업을 T-027 최종 클린 적재 검증으로 정리했다.

**검증**:
- `ruff check scripts/capture_deployment_envelope.py tests/unit/test_capture_deployment_envelope.py`
- `pytest tests/unit/test_capture_deployment_envelope.py -q` → `5 passed`
- `python scripts/capture_deployment_envelope.py --env-label wsl-smoke --data-dir data --output-dir /tmp/kortravel-t055-envelope-smoke`
- `ruff check .`
- `pytest -q` → `273 passed, 8 skipped`
- `mypy --no-incremental src/kortravelgeo`
- `lint-imports`

**후속**:
- PR merge 후 T-027 최종 실 데이터 클린 적재 검증으로 이어간다.
- N150/Odroid 장비가 준비되면 T-063에서 T-055 runbook으로 최소 3회 반복 실측한다.

## 2026-05-29 15:35 (T-054 한국 IP GeoIP gate)

**작업**: 외부 공용 IP에서 호출되는 REST API를 대한민국 IP로 제한하는 1차 middleware를 구현했다.

**반영**:
- `infra.geoip`에 IP/CIDR 분류, MaxMind country reader, trusted proxy `X-Forwarded-For` 처리, open path 판정을 추가했다.
- FastAPI middleware가 `/v1/healthz`, `/metrics`를 제외한 REST 표면에서 내부/loopback은 허용하고 공용 IP는 country `KR`만 허용한다.
- strict/permissive/off mode, allow/deny CIDR, trusted proxy, audit 설정을 `Settings`와 `.env.example`에 추가했다.
- deny 응답은 `E0403/403`이며, `geoip.denied` audit event에는 IP 원문을 payload에 넣지 않고 `AdminRepository`의 hash 경로를 사용한다.
- `ktgctl geoip check <ip>` 진단 명령과 단위/middleware 테스트를 추가했다.

**검증**:
- `ruff check src/kortravelgeo/infra/geoip.py src/kortravelgeo/api/middleware/geoip_gate.py src/kortravelgeo/api/app.py src/kortravelgeo/cli/main.py src/kortravelgeo/settings.py tests/unit/test_geoip_gate.py tests/unit/test_settings.py`
- `pytest tests/unit/test_geoip_gate.py tests/unit/test_settings.py tests/unit/test_api_app_contract.py -q` → `14 passed`
- `mypy --no-incremental src/kortravelgeo/infra/geoip.py src/kortravelgeo/api/middleware/geoip_gate.py src/kortravelgeo/api/app.py src/kortravelgeo/cli/main.py src/kortravelgeo/settings.py`
- CLI smoke: `ktgctl geoip check 8.8.8.8` → `geoip_db_unavailable` deny
- `ruff check .`, `pytest -q` → `268 passed, 8 skipped`, `mypy --no-incremental src/kortravelgeo`, `lint-imports`

**후속**:
- 이 PR merge 후 T-055 N150/Odroid 실측 준비로 이어간다.

## 2026-05-29 14:45 (PR #69~#82 post-merge 리뷰 audit/fixup)

**작업**: 사용자 지시에 따라 PR #82 merge 뒤 PR #69부터 최신 PR #82까지 formal review와 review thread를 다시 확인했다.

**반영**:
- 모든 대상 PR의 GraphQL `reviewThreads.totalCount`는 0이었다.
- PR #81 리뷰에서 발견된 실제 런타임 버그를 수정했다. `replace_current` restore의 `maintenance_window.authorize` audit event가 `ops.audit_events.actor_type` CHECK에 없는 `job`을 쓰지 않도록 `system`으로 바꿨다.
- table stats scheduler 호출부에 `skip_if_locked=True`를 명시해 scheduler는 lock 충돌 시 조용히 skip하고, 수동 capture만 `409 E0409`로 실패한다는 의도를 고정했다.
- 상세 리뷰별 반영/보류 표는 `docs/postmerge-review-fixups-pr69-pr82.md`에 정리했다.

**검증**:
- `ruff check src/kortravelgeo/infra/backup.py src/kortravelgeo/api/app.py tests/unit/test_ops_metadata.py`
- `pytest tests/unit/test_ops_metadata.py tests/unit/test_backup_restore.py -q` → `22 passed`
- `mypy --no-incremental src/kortravelgeo/infra/backup.py src/kortravelgeo/api/app.py`
- `ruff check .`, `pytest -q` → `261 passed, 8 skipped`, `mypy --no-incremental src/kortravelgeo`, `lint-imports`

**후속**:
- 이 PR merge 후 T-054 한국 IP 외부 접근 차단으로 이어간다.

## 2026-05-29 13:45 (T-059 CLI/Job 동시 실행 보호 표준화)

**작업**: PostgreSQL advisory lock 기반 cross-process 실행 보호를 CLI와 API job handler에 표준 적용했다.

**반영**:
- `src/kortravelgeo/infra/concurrency.py`를 추가해 `AdvisoryLockNamespace`, `AdvisoryLockKey`, `ConcurrentExecutionError(E0409/409)`, `cross_process_lock()`을 제공한다.
- 주요 CLI 운영 명령(`init-db`, `load *`, `refresh mv`, `validate consistency`, `uploads cleanup`, `backup create`, `restore create`)이 명령별/path별/target별 lock key를 잡고 중복 실행 시 exit code 2로 fail-fast한다.
- FastAPI `JobQueue` 기본 handler도 같은 lock key를 잡도록 등록해 CLI와 API job이 같은 자원을 동시에 만지는 것을 막는다.
- PR #82 리뷰 후속으로 미사용 `wait` 경로와 혼동 가능한 `OPS_TABLE_STATS` enum 멤버를 제거하고, API queue의 lock 충돌은 `lock_conflict` progress event 후 `failed`로 닫는다고 문서화했다.
- 실제 Docker PostgreSQL에서 같은 `MV_REFRESH` key를 두 connection으로 잡아 두 번째 connection이 `E0409/409`로 막히는 smoke를 확인했다.
- CLI 단독 실행을 `load_jobs` row로 노출하는 운영 가시화는 후속으로 남겼다.

**검증**:
- `ruff check src/kortravelgeo/infra/concurrency.py src/kortravelgeo/cli/main.py src/kortravelgeo/api/app.py tests/unit/test_concurrency.py tests/unit/test_api_app_contract.py`
- `pytest tests/unit/test_api_app_contract.py tests/unit/test_concurrency.py -q` → `6 passed`
- `pytest tests/unit/test_concurrency.py tests/unit/test_client_submit_load_batch.py tests/unit/test_backup_restore.py -q` → `23 passed`
- Docker PostgreSQL smoke: 같은 `MV_REFRESH` key의 두 번째 connection이 `E0409/409`로 차단됨
- `ruff check .`, `pytest -q` → `261 passed, 8 skipped`, `mypy --no-incremental src/kortravelgeo`, `lint-imports`

**후속**:
- 이 PR merge 후 T-054 한국 IP 외부 접근 차단으로 이어간다.

## 2026-05-29 12:35 (PR #69~#80 post-merge 리뷰 audit/fixup)

**작업**: 사용자 지시에 따라 현재 작업 PR #80 merge 뒤 PR #69부터 최신 PR #80까지 상세 리뷰와 review thread를 다시 확인했다.

**반영**:
- PR #69~#75는 기존 `docs/postmerge-review-fixups-pr69-pr75.md`와 PR #76 반영 상태를 재확인했다.
- 모든 대상 PR의 GraphQL `reviewThreads.totalCount`는 0이었다.
- PR #77 후속으로 수동 table stats capture가 scheduler lock 충돌을 `[]` 성공처럼 반환하지 않고 `409 E0409`로 보고하도록 했다. scheduler만 기존처럼 `skip_if_locked=True`로 조용히 건너뛴다.
- PR #78 후속으로 `replace_current` restore가 active maintenance window를 통과할 때 `ops.audit_events(action='maintenance_window.authorize')`를 남기게 했다. window는 기간 gate로 유지하며 자동 소비하지 않는다고 문서화했다.
- PR #79와 #80은 머지 전 반영된 리뷰 후속이 main에 포함됐음을 재확인했다.

**검증**:
- `ruff check src/kortravelgeo/infra/admin_repo.py src/kortravelgeo/client.py src/kortravelgeo/infra/backup.py tests/unit/test_ops_metadata.py`
- `pytest tests/unit/test_ops_metadata.py tests/unit/test_backup_restore.py -q` → `22 passed`
- `mypy --no-incremental src/kortravelgeo/infra/admin_repo.py src/kortravelgeo/client.py src/kortravelgeo/infra/backup.py`
- `ruff check .`, `pytest -q` → `257 passed, 8 skipped`, `mypy --no-incremental src/kortravelgeo`, `lint-imports`

**후속**:
- 이 PR merge 후 T-059 CLI/Job 동시 실행 보호 표준화로 이어간다.

## 2026-05-29 11:40 (PR #80 리뷰 후속 — restore hot-swap plan 보강)

**작업**: PR #80 formal review에서 나온 restore hot-swap plan의 edge case를 반영했다.

**반영**:
- 자동 `previous_alias` 생성 시 `datetime.now(UTC)`를 한 번만 고정해 DB 존재 확인과 반환 plan이 같은 alias를 보도록 했다.
- `existing_databases=None`은 미확인, 빈 set은 실제 확인 결과 0건으로 구분해 missing DB blocker를 보고한다.
- 현재 DB 이름이 긴 경우 `_previous_YYYYMMDD_HHMMSS` suffix를 보존하고 prefix를 잘라 PostgreSQL 63자 identifier 제한을 지킨다.
- managed/hardened cluster에서 `postgres` DB 접속이 제한될 수 있으므로 `maintenance_database`를 API/CLI 요청으로 지정할 수 있게 했다.

**검증**:
- `scripts/export_openapi.py`, `kor-travel-geo-ui npm run gen:types`
- `ruff check src/kortravelgeo/dto/admin.py src/kortravelgeo/infra/hotswap.py src/kortravelgeo/client.py src/kortravelgeo/api/routers/admin.py src/kortravelgeo/cli/main.py tests/unit/test_restore_hotswap.py`
- `pytest tests/unit/test_restore_hotswap.py tests/unit/test_dto_search_zipcode_pobox_admin.py tests/unit/test_openapi_export.py -q` → `13 passed`
- `mypy --no-incremental src/kortravelgeo/infra/hotswap.py src/kortravelgeo/dto/admin.py src/kortravelgeo/client.py src/kortravelgeo/api/routers/admin.py src/kortravelgeo/cli/main.py`
- CLI smoke: `ktgctl serving hot-swap-plan --restore-db kor_travel_geo_restore_missing --maintenance-db postgres`
- `ruff check .`, `pytest -q` → `257 passed, 8 skipped`, `mypy --no-incremental src/kortravelgeo`, `lint-imports`
- `kor-travel-geo-ui` Linux npm gate: `lint`, `type-check`, `test`, `build`

**후속**:
- PR #80 CI 완료 후 5분 대기, 리뷰 재확인, merge를 진행한다.

## 2026-05-29 11:05 (T-058 restore hot-swap plan/preflight)

**작업**: T-058의 restore hot-swap 패턴을 실제 rename 실행 전 plan/preflight 표면으로 구현했다.

**반영**:
- `RestoreHotSwapPlanRequest`/`RestoreHotSwapPlan` DTO를 추가했다.
- `infra/hotswap.py`에서 current DB, restore DB, previous alias, maintenance DB, typed confirmation, rollback confirmation, blocker, SQL/steps를 산출한다.
- `/v1/admin/restores/hot-swap-plan` API와 `AsyncAddressClient.restore_hot_swap_plan()`을 추가했다.
- `ktgctl serving hot-swap-plan` CLI를 추가했다.
- OpenAPI와 `kor-travel-geo-ui` 생성 타입을 갱신했다.
- 실제 `ALTER DATABASE ... RENAME` 실행은 ops metadata 위치와 worker별 engine refresh/rollback round-trip 검증이 더 필요해 후속 실행 표면으로 분리하고, T-058 문서에 명시했다.

**검증 예정**:
- hot-swap plan 단위 테스트, DTO/API/OpenAPI drift, backend/frontend gate를 실행한 뒤 PR을 올린다.

**후속**:
- 이 PR merge 후 T-059 CLI/Job 동시 실행 보호 표준화로 이어간다.

## 2026-05-29 09:45 (T-050 운영 hardening 7차 — 실제 PostgreSQL 제약 통합 테스트)

**작업**: T-050 마지막 항목인 실제 PostgreSQL FK/trigger/partial unique integration test를 추가했다.

**반영**:
- `tests/integration/test_optional_real_postgres_ops_constraints.py`를 추가했다.
- `KTG_TEST_PG_DSN`이 없으면 skip하고, 설정되면 `SCHEMA_SQL`/`INDEX_SQL`을 실제 DB에 적용한 뒤 운영 메타데이터 제약을 검증한다.
- `ops.audit_events.job_id` FK가 감사 이벤트가 붙은 `load_jobs` 삭제를 막는지 확인한다.
- `ops.audit_events` append-only trigger가 `UPDATE`와 `DELETE`를 모두 막는지 확인한다.
- `ops.serving_releases` active partial unique index가 active release 1건만 허용하고 pending release는 허용하는지 확인한다.
- `ops.table_stats_snapshots.snapshot_id` FK가 잘못된 dataset snapshot 참조를 막고 유효한 참조는 허용하는지 확인한다.
- PR #79 리뷰 Low 제안에 따라 DSN 대상 DB 이름 guard와 필수 extension package 사전 skip을 추가했다.
- T-050/resume/tasks/CHANGELOG 문서를 T-050 완료 상태로 갱신했다.

**검증**:
- `ruff check tests/integration/test_optional_real_postgres_ops_constraints.py`
- DSN 미설정: `pytest tests/integration/test_optional_real_postgres_ops_constraints.py -q` → `1 skipped`
- 실제 Docker PostgreSQL 별도 DB `kor_travel_geo_t050_ops_constraints`: `KTG_TEST_PG_DSN=postgresql+psycopg://addr:addr@localhost:15432/kor_travel_geo_t050_ops_constraints pytest tests/integration/test_optional_real_postgres_ops_constraints.py -q` → `1 passed`
- 테스트 완료 후 별도 DB를 삭제했다.

**후속**:
- 이 PR merge 후 T-058 restore hot-swap으로 이어간다.

## 2026-05-29 09:15 (T-050 운영 hardening 6차 — destructive confirmation flow)

**작업**: T-050 남은 항목 중 destructive confirmation flow를 기존 `db_restore` 위험 경로에 연결했다.

**반영**:
- `AdminRepository.require_active_maintenance_window()`를 추가해 active window, 유효 기간, confirmation hash를 함께 확인한다.
- `db_restore`의 `replace_current` 모드는 `target_dsn`을 받지 않고 target DB 이름이 현재 설정 DB 이름과 같아야 하며, 확인 문구 `RESTORE <현재 DB 이름>`이 일치해야 하고, 같은 확인 문구 hash를 가진 active `restore` maintenance window가 있어야 한다.
- 잘못된 target DB로 `replace_current`를 지정해 빈 DB preflight를 우회하는 경로를 차단했다.
- T-046/T-050/T-058/backend/frontend/resume/tasks/CHANGELOG 문서를 갱신했다.

**검증 예정**:
- backup/restore 단위 테스트와 ops metadata source contract를 실행한 뒤 전체 backend gate를 확인한다.

**후속**:
- 이 PR merge 후 실제 PostgreSQL FK/trigger/partial unique integration test로 T-050을 마무리한다.

## 2026-05-29 08:25 (T-050 운영 hardening 5차 — table stats 주기 capture)

**작업**: T-050 남은 항목 중 `ops.table_stats_snapshots` 주기 capture를 구현했다.

**반영**:
- `KTG_OPS_TABLE_STATS_CAPTURE_INTERVAL_MINUTES`, `KTG_OPS_TABLE_STATS_CAPTURE_LIMIT`, `KTG_OPS_TABLE_STATS_CAPTURE_ON_STARTUP` 설정을 추가했다.
- FastAPI lifespan에서 interval이 1 이상일 때만 background task를 띄워 `AdminRepository.capture_table_stats_snapshots()`를 주기 실행한다.
- 여러 API worker의 동시 capture 중복을 줄이기 위해 `pg_try_advisory_xact_lock(0x4B4700A0)`을 capture transaction 앞에 추가했다.
- 수동/주기 capture에서 `snapshot_id`를 생략하면 현재 active serving release의 `snapshot_id`에 자동 연결한다.
- 연결 방식은 각 row의 `stats.snapshot_link`에 `explicit`, `active_serving_release`, `unlinked`로 남긴다.
- T-050/T-049/backend/frontend/data-model/resume/tasks/CHANGELOG 문서를 갱신했다.

**검증 예정**:
- backend targeted gate와 전체 backend gate를 실행한 뒤 PR을 열어 CI 완료 후 5분 대기/리뷰 확인/머지한다.

**후속**:
- 이 PR merge 후 T-050 destructive confirmation flow 통합으로 이어간다.

## 2026-05-29 07:20 (PR #69~#75 post-merge 리뷰 audit/fixup)

**작업**: 사용자 지시에 따라 PR #69부터 최신 PR #75까지 conversation/review/latestReview/reviewThreads를 재확인하고, formal review에서 바로 반영 가능한 항목을 코드와 문서로 보강했다.

**반영**:
- `kor-travel-geo-ui/package-lock.json`의 `maplibre-vworld` resolved URL을 `git+https`로 맞췄다.
- `AsyncAddressClient.list_consistency_case_samples()`가 표본 결과가 있을 때는 report 존재 확인 쿼리를 추가 실행하지 않도록 줄였다.
- `SizeProgressProbe`가 directory size sample을 interval 안에서 캐시해 backup/restore hot path의 반복 `rglob/stat` 부하를 줄였다.
- `mv_refresh`의 load-batch ERROR gate를 swap 이전으로 옮기고, release hook의 post-swap gate raise와 `mv_geocode_target` 중복 count를 제거했다.
- T-053 표본/전수 범위, callback retry 멱등성, helper MV raw refresh 금지, T-055 helper sizing, T-050 release ledger transaction 경계를 문서화했다.
- 상세 리뷰별 반영/보류 표는 `docs/postmerge-review-fixups-pr69-pr75.md`에 정리했다.

**검증 예정**:
- backend 전체 gate와 frontend gate를 실행한 뒤 PR을 열어 CI 완료 후 5분 대기/리뷰 확인/머지한다.

**후속**:
- 이 PR merge 후 T-050 `ops.table_stats_snapshots` 주기 capture로 이어간다.

## 2026-05-29 06:27 (T-050 운영 hardening 4차 — snapshot/release hook)

**작업**: full-load/MV refresh/restore 성공 지점을 `ops.dataset_snapshots`와 `ops.serving_releases`에 자동 연결하는 hook을 추가했다.

**반영**:
- `mv_refresh` 성공 후 active serving release와 released dataset snapshot을 기록한다.
- full-load batch에서 온 refresh는 root `source_set`과 최신 consistency gate를 연결하고, 단독 refresh는 `manual_rebuild` release로 기록한다.
- 새 active release 생성 전 기존 active release는 `superseded`로 전환한다.
- restore 성공 후에는 hot-swap 전 단계의 `validated` snapshot과 `pending` restore release 후보를 만들고 restore artifact manifest에 `snapshot_id`/`release_id`를 연결한다.
- `docs/t050-ops-hardening.md`, backend/frontend 문서, resume/tasks/CHANGELOG를 갱신했다.
- 사용자 최신 지시에 따라 이 PR merge 후 다음 작업은 PR #69부터 최신 PR까지 review audit/fixup을 먼저 진행한다.

**검증**:
- 대상 `ruff check src/kortravelgeo/infra/admin_repo.py src/kortravelgeo/api/app.py src/kortravelgeo/infra/backup.py src/kortravelgeo/cli/main.py tests/unit/test_ops_metadata.py`
- 대상 `mypy --no-incremental src/kortravelgeo/infra/admin_repo.py src/kortravelgeo/api/app.py src/kortravelgeo/infra/backup.py src/kortravelgeo/cli/main.py`
- 대상 `pytest tests/unit/test_backup_restore.py tests/unit/test_ops_metadata.py tests/unit/test_infra_repo_sql.py -q`
- `lint-imports`

**후속**:
- T-050 4차 PR merge 후 PR #69부터 최신 PR까지 review audit/fixup을 진행한다.
- 이후 `ops.table_stats_snapshots` 주기 capture로 이어간다.

## 2026-05-29 05:17 (T-050 운영 hardening 3차 — backup/restore sub-progress)

**작업**: backup/restore의 대용량 단계가 멈춘 것처럼 보이지 않도록 file/archive size 기반 sub-progress를 추가했다.

**반영**:
- `SizeProgressProbe`와 byte formatter를 추가해 진행 중인 파일 또는 디렉터리 크기를 주기적으로 샘플링한다.
- `pg_dump` 실행 중 dump 디렉터리 크기를 `log_tail`에 남기고, dump checksum 생성 구간을 `0.65~0.70` progress로 분리했다.
- `tar.zst` archive 생성 전에 입력 크기를 계산하고, `.part` archive 파일 성장량을 보조 진행률로 기록한다.
- archive SHA256 계산 중 읽은 byte/전체 byte를 기록한다.
- restore extract 구간에서 extract 디렉터리 성장량을 archive 크기와 함께 기록하고, `pg_restore` 시작 메시지에는 dump 디렉터리 총량을 포함한다.
- `docs/t050-ops-hardening.md`, `docs/t046-db-backup-restore.md`, resume/tasks/CHANGELOG를 갱신했다.

**검증**:
- 대상 `ruff check src/kortravelgeo/infra/backup.py tests/unit/test_backup_restore.py`
- 대상 `pytest tests/unit/test_backup_restore.py -q`
- 대상 `mypy --no-incremental src/kortravelgeo/infra/backup.py`

**후속**:
- PR merge 후 T-050 4차로 full-load/MV/restore 완료 hook의 `ops.dataset_snapshots`/`ops.serving_releases` 자동 생성을 진행한다.

## 2026-05-29 04:29 (T-050 운영 hardening 2차 — backup/restore callback)

**작업**: T-046 backup/restore callback을 1회 단순 전송에서 HMAC 서명, retry/backoff, replay 판별 가능한 전송 계약으로 보강했다.

**반영**:
- `KTG_BACKUP_CALLBACK_MAX_ATTEMPTS`, `KTG_BACKUP_CALLBACK_BACKOFF_MS`, `KTG_BACKUP_CALLBACK_SECRET` 설정을 추가했다.
- callback payload는 `callback_id`, `timestamp`, `attempt`, `max_attempts`를 포함하고, compact JSON byte를 기준으로 HMAC-SHA256 서명한다.
- header는 `x-kor-travel-geo-event`, `x-kor-travel-geo-callback-id`, `x-kor-travel-geo-timestamp`, `x-kor-travel-geo-signature`를 보낸다.
- 각 retry attempt마다 새 `callback_id`를 발급하고, delivery 결과를 `ops.artifacts.callback_state`와 `manifest.callback_delivery`에 기록한다.
- callback 실패는 backup/restore artifact 자체의 성공/실패를 뒤집지 않는다.
- `docs/t050-ops-hardening.md`와 `docs/t046-db-backup-restore.md`에 실제 payload/header/운영 기록 방식을 갱신했다.

**검증**:
- 대상 `ruff check`
- 대상 `pytest tests/unit/test_backup_restore.py tests/unit/test_settings.py -q`
- 대상 `mypy --no-incremental src/kortravelgeo/infra/backup.py src/kortravelgeo/settings.py`

**후속**:
- PR merge 후 T-050 3차로 backup/restore file/archive size 기반 sub-progress를 진행한다.

## 2026-05-29 03:35 (T-050 운영 hardening 1차 — upload set cleanup)

**작업**: T-050을 여러 PR로 나누기로 하고, 첫 단위로 upload set cleanup TTL과 실행 중 job 참조 보호를 구현했다.

**반영**:
- `kortravelgeo.infra.uploads.cleanup_upload_sets()`를 추가했다. `loader_data_dir/uploads/upload_*`를 스캔하고 TTL이 지난 upload set을 삭제한다.
- `load_jobs.state IN ('queued','running')` payload에서 `upload_set_id` 또는 upload set 경로가 발견되면 삭제하지 않는다.
- manifest가 깨졌거나 없는 `upload_*` 디렉터리는 orphan으로 보되 TTL과 active grace가 모두 지난 경우에만 삭제한다.
- `AsyncAddressClient.cleanup_upload_sets()`와 `ktgctl uploads cleanup` CLI를 추가했다.
- 기본 설정 `KTG_UPLOAD_SET_TTL_DAYS=30`, `KTG_UPLOAD_SET_ACTIVE_GRACE_MINUTES=360`을 추가했다.
- `docs/t050-ops-hardening.md`에 T-050 전체 분할 순서와 1차 cleanup 운영 규칙을 정리했다.

**검증 예정**:
- `tests/unit/test_source_set_plan.py`, `tests/unit/test_settings.py`, `tests/unit/test_infra_repo_sql.py` targeted test 후 전체 backend gate를 실행한다.

**후속**:
- PR merge 후 T-050 2차로 backup/restore callback HMAC, retry/backoff, replay protection을 진행한다.

## 2026-05-29 02:30 (T-061 Q3 fuzzy slim text-search 구조)

**작업**: `mv_geocode_target`에서 재생성 가능한 read-only helper MV `mv_geocode_text_search`를 추가하고, Q3 fuzzy geocode와 Q4 broad search fallback 후보 추출에 연결했다.

**반영**:
- `alembic/versions/0013_t061_text_search_mv.py`와 `TEXT_SEARCH_MV_SQL`을 추가했다.
- `GeocodeRepository.fuzzy_roads()`는 helper MV에서 candidate를 먼저 뽑고 `bd_mgt_sn`으로 `mv_geocode_target`에 join한다.
- `SearchRepository.search()`는 Q4 exact preflight를 기존 target index 경로로 유지하고, exact가 없을 때 broad fallback만 helper MV를 사용한다.
- shadow swap은 `mv_geocode_target_next`와 `mv_geocode_text_search_next`를 함께 만들고 같은 rename window에서 교체한다.
- backup materialized-view 제외 옵션은 `mv_geocode_target`과 `mv_geocode_text_search` data를 함께 제외한다.
- `scripts/benchmark_query_performance.py`와 `scripts/benchmark_mv_refresh.py`가 helper MV row/size와 refresh/swap cost를 기록하도록 보강했다.

**실측**:
- T-057 corpus 기준 Q3 fuzzy c64 p95는 359.25ms → 227.57ms, `sig_cd` hint는 193.36ms → 182.27ms, wide는 255.36ms → 200.69ms.
- helper MV는 6,416,637행, heap 854MiB, index 1,572MiB, total 2,426MiB.
- helper-only rebuild는 채택 DDL 기준 82.77초.
- helper 포함 shadow swap은 497.54초, helper text-search build/index phase는 약 85.37초, rename/drop/index rename lock window는 약 1.06초.
- 실제 DB semantic parity test는 `tests/integration/test_optional_real_postgres_text_search.py`로 통과했다.

**검증**:
- targeted unit/ruff, 실제 DB parity test, T-057 corpus before/after benchmark, generated `search_fuzzy` benchmark, helper 포함 shadow swap benchmark.

**후속**:
- T-061 PR merge 후 사용자 최신 순서에 따라 T-050 운영 hardening을 진행한다.

## 2026-05-28 23:58 (T-053 Admin UI C1~C10 상세 분석/수동 판정 콘솔)

**작업**: 사용자 재확인 의도를 먼저 문서에 구체화한 뒤 C1~C10 sample 분석/판정용 backend API와 admin UI를 구현했다.

**반영**:
- `docs/t053-admin-ui-ops-statistics.md`에 C1~C10 기준 설명, 지도 overlay, table 비교, 단건/bulk 승인·거절·보류, recheck, v1/v2 API 경계를 정리했다.
- `ops.consistency_case_samples` DDL/Alembic을 추가하고 `run_all_cases()`가 report JSONB 요약과 sample row를 함께 저장하도록 바꿨다. 기존 report는 sample 조회 시 lazy backfill한다.
- `/v1/admin/consistency/case-definitions`, sample list/summary, 단건·bulk decision, recheck, CSV export API와 `AsyncAddressClient` 메서드를 추가했다.
- `/admin/consistency/[report_id]` 상세 화면을 추가하고 TanStack Query, TanStack Table, Zustand, `maplibre-vworld-js` wrapper 기반 지도 preview를 연결했다.
- OpenAPI와 `kor-travel-geo-ui` 생성 타입을 갱신했고, Zustand/query helper 테스트를 추가했다.

**검증**:
- `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `pytest -q`
- `scripts/export_openapi.py --check --output openapi.json`
- `kor-travel-geo-ui`: `npm run lint`, `npm run type-check`, `npm run test`, `npm run build`

**후속**:
- T-053 PR merge 후 사용자 최신 지시에 따라 T-061 Q3 fuzzy slim text-search 구조를 먼저 진행한다.

## 2026-05-28 22:39 (PR #69 리뷰 반영 — v2 candidate distance/precision 보강)

**작업**: PR #69 formal review의 provider 비교 코멘트를 T-052 PR에 바로 반영했다.

**반영**:
- `CandidateV2.distance_m`을 first-class 필드로 추가하고 reverse 변환에서 `metadata.distance_m`와 함께 채운다.
- reverse v2 `confidence`를 고정 `1.0`에서 `1 - distance_m / radius_m` 기반 근접도 점수로 바꿨다.
- `CandidateV2.point_precision` enum을 추가하고, 현재 채움 범위와 후속 `pt_source` 연결 필요성을 API reference에 명시했다.
- `V2Source`가 현재 구현 가능한 `local`/`vworld`/`juso`/`cache`만 허용하며 Kakao/Naver/Google live adapter는 별도 task/ADR에서 확장한다는 문구를 보강했다.

**검증**:
- PR #69 commit 갱신 전 targeted/unit/OpenAPI/frontend type 검증을 다시 수행한다.

## 2026-05-28 20:43 (T-052 API v1/v2 분리와 AI-friendly 문서화)

**작업**: vworld 호환 v1 표면을 유지하면서 신규 v2 candidate schema와 API reference를 추가했다.

**반영**:
- 사용자 재확인에 따라 v2는 Kakao/Naver/Google/VWorld 직접 wrapper가 아니라 각 API 스타일의 장점을 참고한 `kor-travel-geo` 자체 API로 정리했다.
- `src/kortravelgeo/dto/v2.py`, `core/v2.py`, `api/routers/v2.py`를 추가하고 `/v2/geocode`, `/v2/reverse`, `/v2/search`를 연결했다.
- `AsyncAddressClient.geocode_v2()`, `reverse_v2()`, `search_v2()`를 추가했다.
- `docs/api-reference/`와 LLM 요약 문서를 추가했고, `openapi.json` 및 `kor-travel-geo-ui` 생성 타입을 갱신했다.
- v1 외부 fallback은 기존 ADR-019의 vworld/juso만 유지하고, Kakao/Naver/Google 호출과 새 API key는 추가하지 않았다.

**후속**:
- T-052 PR merge 후 T-053 코딩 전에 먼저 C1~C10 분석/판별/승인 UI 요구를 문서에 상세화한다.
- T-053 완료 뒤에는 사용자 최신 지시에 따라 T-061 Q3 fuzzy slim text-search를 먼저 진행한다.

## 2026-05-28 19:48 (T-052/T-053 선행 정리 — PR #67 리뷰 후속)

**작업**: PR #67 리뷰 후속과 사용자 확인사항을 T-052/T-053 본작업 전 선행 정리로 반영했다.

**반영**:
- 사용자 확인에 따라 T-056 RFC의 "조합/분리"는 주소 문자열 parse/compose가 아니라 코드 식별자의 조합·분해·정규화 의도였음을 문서화했다.
- 엄밀하지 않은 `clean-room` 표현을 "공개 주소 코드 규칙 기반 독립 구현, GPL 원본 코드 미복사"로 바로잡았다.
- Juso 검색 결과에 `admCd`/`rnMgtSn` 등 좌표 API 필수 코드가 없으면 coord API를 호출하지 않고 graceful `None`으로 끝나는 회귀 테스트를 추가했다.

**후속**:
- 이 선행 정리 PR을 머지한 뒤 T-052 v1/v2 API/provider 작업을 시작한다.

## 2026-05-28 19:20 (T-056 `python-legacy-address-base` Address 코드 helper 정리)

**작업**: `~/dev/python-legacy-address-base`의 실제 Address 표면을 확인하고, 본 저장소에서 필요한 주소 코드 helper를 clean-room으로 구현했다.

**확인**:
- `/home/digitie/dev/python-legacy-address-base`는 Git checkout이 아니었다. `.git`이 없어 `git rev-parse HEAD`는 실패했다.
- package license는 `GPL-3.0-or-later`였고, 본 저장소는 MIT이므로 원본 코드를 복사하지 않았다.
- 실제 Address 표면은 예상했던 `legacy.address_base.address.*` package가 아니라 `src/legacy/address-base/addresses.py` 단일 파일이었다.

**반영**:
- `src/kortravelgeo/core/address/codes.py`에 `SigunguCode`, `LegalDongCode`, `RoadNameCode`, `RoadNameAddressCode`, `AddressCodeSet`과 mapping/정규화 helper를 추가했다.
- Juso fallback 좌표 API 호출은 `AddressCodeSet`으로 `admCd`, `rnMgtSn`, `udrtYn`, `buldMnnm`, `buldSlno`를 정규화한 뒤 요청한다.
- `docs/t056-legacy-address-base-address-merge.md`, ADR-035, 백엔드/아키텍처 문서, resume/tasks/CHANGELOG를 갱신했다.

**후속**:
- 사용자 최신 지시에 따라 T-056 이후에는 T-052/T-053 선행 정리 → T-052 → T-053 순서로 진행한다.

## 2026-05-28 18:26 (T-044 `maplibre-vworld-js` 0.1.0 문서-only 재확인)

## 2026-05-28 18:26 (T-044 `maplibre-vworld-js` 0.1.0 문서-only 재확인)

**작업**: 사용자 지시에 따라 `maplibre-vworld-js` 0.1.0 기준으로 upstream code/API를 재확인하고, upstream 코드는 직접 수정하지 않은 채 이 저장소 문서에만 T-044 보완점을 반영했다.

**확인**:
- GitHub tag `v0.1.0`은 commit `8559bf4f8d5a32011a51669552bb7e1aedd42cfb`이고, commit message는 `chore: release v0.1.0`이다.
- GitHub release는 없었고, npm registry에서도 `maplibre-vworld@0.1.0`과 `maplibre-vworld-js@0.1.0`은 `E404`였다.
- package name/version은 `maplibre-vworld`/`0.1.0`이며, `dist/`, `exports`, `types`, `style.css`, `VWorldMap`, marker/layer primitive, VWorld helper가 포함되어 있었다.
- 현재 `kor-travel-geo-ui` dependency는 여전히 `7947b2e170ddb36ab28a7a9034dd4dbf8f18370b`에 고정되어 있고, 이번 작업에서는 dependency를 갱신하지 않았다.

**결론**:
- T-044는 0.1.0 기준 문서-only 재확인으로 완료한다.
- 실제 `CoordinateMap` 전환은 별도 구현 PR에서 `VWorldMap`/`Marker`/`PolygonArea` 소비를 검토한다.
- upstream 범용 기능 보강이 필요하면 이번 T-044 안에서 수정하지 않고 별도 upstream task/PR로 분리한다.

**문서**:
- `docs/t044-maplibre-vworld-010-review.md`
- `docs/tasks.md`
- `docs/frontend-package.md`
- `docs/external-apis.md`
- `docs/decisions.md`
- `docs/resume.md`

**검증**:
- `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `pytest -q`, `git diff --check`, `codegraph sync`를 통과했다.
- 전체 pytest 결과는 216 passed, 6 skipped, 3 warnings다.

## 2026-05-28 17:42 (T-062 PR #53~#64 리뷰 audit/fixup)

**작업**: T-057 merge 직후 사용자 지시에 따라 PR #53부터 #64까지 아직 별도 audit하지 않은 PR 리뷰를 모두 재확인했다.

**확인**:
- 각 PR의 conversation comment, formal review, inline review thread, GraphQL `reviewThreads`를 확인했다.
- 모든 PR의 unresolved review thread는 0건이었다.

**직접 반영**:
- PR #53: search exact preflight의 Python/SQL 정규화 규칙을 문서화하고, shadow MV index 문서 오타를 수정했다. exact preflight가 없는 broad trigram fallback을 계속 측정하도록 `search_fuzzy` benchmark case와 REST 변환 case를 추가했다.
- PR #55: `pg_stat_statements` 조회/reset을 `x_extension` schema-qualified SQL로 고정했다.
- PR #59: reverse 좌표 bounds validation을 `PydanticCustomError("kor_travel_geo.coordinate_bounds", ...)` 기반 structured mapping으로 바꿔 문자열 전체 매칭 의존을 제거했다.
- PR #62: REST admission repeat 문서에 c64 tail 중심 비교 이유를 추가했다.
- PR #63: `tar.zst` SHA256 checksum 시간을 측정하고, backup envelope와 `tar.zst`의 의미를 단일 artifact 포장/checksum 단순화 중심으로 보강했다.

**후속**:
- 다음 작업은 사용자 추가 지시에 따라 T-044를 `maplibre-vworld-js` 0.1.0 기준으로 다시 확인하는 문서-only PR이다. upstream 코드는 직접 수정하지 않고 `kor-travel-geo` 문서에 보완점을 남긴다.

**검증**:
- `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `pytest -q`, `git diff --check`, `codegraph sync`를 통과했다.
- 전체 pytest 결과는 216 passed, 6 skipped, 3 warnings다.

## 2026-05-28 16:20 (T-057 행정구역 hint 기반 검색 가속)

**작업**: `sig_cd`/`bjd_cd` 명시 hint를 라이브러리와 REST API, raw SQL repository, T-047 SQL/REST benchmark harness에 연결했다.

**반영 상세**:
- `RegionHint` DTO를 추가했다. `sig_cd`는 2자리 시도 prefix 또는 5자리 시군구 코드, `bjd_cd`는 8자리 법정동 prefix 또는 10자리 법정동 코드를 받는다.
- `/v1/address/geocode`, `/v1/address/search`, `/v1/address/reverse`는 선택 `sig_cd`/`bjd_cd` query parameter를 받는다.
- 응답 구조는 vworld 호환 그대로 유지한다. hint가 있는 geocode 요청에서 로컬 `NOT_FOUND`가 나오면 외부 fallback은 호출하지 않는다.
- 현재 `mv_geocode_target`에는 물리 `sig_cd`가 없으므로 `sig_cd`는 `bjd_cd` prefix filter로 적용한다.
- OpenAPI와 프론트엔드 생성 타입을 갱신했다.

**측정**:
- SQL standard artifact: `artifacts/perf/t057-region-hint-standard-20260528`.
- SQL corpus SHA: `e38bff5631a3b68fe6094e9124641a22f24770b9a040e8a70d067f1ea651d61f`.
- SQL run: 900 case, 8,100 measurement, error 0.
- SQL Q3 fuzzy c64 p95: 307.45ms → 267.99ms.
- REST smoke artifact: `artifacts/perf/t057-region-hint-rest-smoke-20260528`.
- REST run: 320 case, 1,920 measurement, error 0.
- REST Q3 fuzzy c64 p95: 651.62ms → 520.43ms.

**결론**:
- 명시 region hint는 유지할 가치가 있다.
- Q3 fuzzy는 hint로 개선되지만 충분한 종결 조건은 아니다. wide no-hint 경로가 일부 더 낮게 나와 trgm 후보 폭 자체를 줄이는 구조가 필요하다.
- 후속은 T-061 `mv_geocode_text_search` 또는 동등한 slim text-search 후보 테이블로 분리한다.
- T-057 PR merge 뒤에는 사용자 지시에 따라 최근 PR 중 리뷰를 아직 확인하지 않은 항목을 모두 audit/fixup한 뒤 다음 task로 넘어간다.

## 2026-05-28 14:56 (T-047 backup archive 압축 측정)

**작업**: T-047 인덱스 운영 영향 측정에서 남겨 둔 `tar.zst` archive 단계를 실제 `zstd` CLI로 측정했다.

**측정**:
- `apt download zstd` 후 `/tmp/codex-zstd/usr/bin/zstd`를 사용했다.
- zstd: `v1.5.5`.
- 입력: `artifacts/perf/t047-operational-impact-20260528/pgdump-dir`.
- 출력: `artifacts/perf/t047-operational-impact-20260528/pgdump-dir.tar.zst`.
- 명령: `tar --use-compress-program=/tmp/codex-zstd/usr/bin/zstd\ -T0\ -3`.
- archive wall time: 33.31초.
- max RSS: 112,768KiB.
- dump directory bytes: 4,313,361,824.
- archive bytes: 4,308,457,630.
- SHA256: `94f404bdf9a4a3956009f961f966e7bca3b90f42eecfc083e83add7b1ea87883`.

**결론**:
- `pg_dump -Fd` directory 내부의 대형 table data는 이미 `.dat.gz`라 `zstd` 포장 단계에서 크기 감소는 거의 없었다.
- archive 단계 자체는 33.31초로 짧았다. 전국 DB 백업 envelope는 `pg_dump -Fd` 2분 21.60초 + archive 33.31초 + checksum 단계로 보면 된다.
- T-047 자체 잔여였던 backup archive 측정은 완료했다. Q3 fuzzy 후보 축소는 T-057 region hint 또는 text-search slim MV 후속으로 넘긴다.

## 2026-05-28 14:35 (T-047 REST admission candidate 반복 측정)

**작업**: REST worker/pool/admission exploratory grid에서 후보로 남긴 `w2/p8/a8`, `w4/p4/a4`를 기본 profile과 함께 `iterations=3`으로 반복 측정했다.

**측정**:
- corpus SHA: `ef460f8fbddaddfc4a0318009beeac3b9ff093f55b7d14a45aec163eb40e798f`.
- 각 run은 REST case 1,000건, measurement 16,000건, `iterations=3`, `warmup=1`, concurrency `1/4/16/64`, error 0이었다.
- artifacts:
  - `artifacts/perf/t047-rest-repeat-default-20260528`
  - `artifacts/perf/t047-rest-repeat-w2-p8-a8-20260528`
  - `artifacts/perf/t047-rest-repeat-w4-p4-a4-20260528`

**결론**:
- `w2/p8/a8`은 Q1 road/Q4 search의 c64 p95와 Q1~Q4 p99가 더 안정적이었다. Q4 search p95는 default 873.12ms에서 596.35ms로 줄었다.
- `w4/p4/a4`는 Q7 zipcode, Q8 no-result, Q11 SPPN에서 가장 안정적이었다. Q8 no-result p95는 default 703.92ms에서 542.88ms로 줄었다.
- Q3 fuzzy는 p95 기준 default가 654.86ms로 가장 낮았고, p99 기준으로만 `w2/p8/a8`이 가장 낮았다. worker/pool/admission 조합만으로 Q3를 해결했다고 보지 않는다.

**후속**:
- T-047 안에서 pool 기본값을 더 바꾸지 않고, Q3 fuzzy 후보 축소는 T-057 region hint 또는 text-search slim MV 실험으로 넘긴다.
- 남은 T-047 자체 작업은 `zstd` 준비 후 backup `tar.zst` archive 측정 정도다.

## 2026-05-28 14:06 (T-047 REST worker/pool/admission grid)

**작업**: REST API c64 tail을 줄이기 위해 `/v1/address/*` 전용 optional admission control을 추가하고, worker/pool/admission 조합을 exploratory benchmark로 비교했다.

**반영 상세**:
- `KTG_API_MAX_CONCURRENCY`가 설정된 경우에만 주소 API 요청을 process-local semaphore로 제한한다. 기본값은 unset이라 기존 동작은 유지된다.
- `KTG_API_ADMISSION_TIMEOUT_MS`는 semaphore 대기 timeout이다. timeout 시 HTTP 429 + `E0200`을 반환한다.
- health/admin/metrics 경로는 admission control 대상에서 제외했다.

**측정**:
- 기준 corpus SHA: `ef460f8fbddaddfc4a0318009beeac3b9ff093f55b7d14a45aec163eb40e798f`.
- 각 run은 REST case 1,000건, measurement 8,000건, `iterations=1`, `warmup=1`, concurrency `1/4/16/64`, error 0이었다.
- artifacts:
  - `artifacts/perf/t047-rest-grid-w1-p16-a16-20260528`
  - `artifacts/perf/t047-rest-grid-w2-p8-a8-20260528`
  - `artifacts/perf/t047-rest-grid-w4-p4-a4-20260528`

**결론**:
- `w4/p4/a4`는 Q4 search c64 p95를 753.25ms에서 435.63ms로, Q3 fuzzy를 810.53ms에서 550.35ms로 낮췄다. Q1/Q2/Q7도 개선됐다.
- `w2/p8/a8`은 Q6 reverse radius, Q8 no-result, Q11 SPPN reverse에서 더 안정적이었다.
- Q5 reverse nearest와 일부 p99는 아직 악화 구간이 있어 운영 권장값으로 확정하지 않는다.

**후속**:
- `w4/p4/a4`와 `w2/p8/a8`을 `iterations=3` 이상으로 재측정한다.
- Q3 fuzzy 후보 축소는 T-057 region hint 또는 `mv_geocode_text_search` 후보와 함께 이어간다.

## 2026-05-28 13:19 (T-047 REST API pool64 비교)

**작업**: REST API e2e latency에서 DB pool만 64로 키웠을 때 c64 tail이 개선되는지 확인했다.

**측정**:
- artifact: `artifacts/perf/t047-rest-e2e-pool64-20260528`.
- 비교 기준: `artifacts/perf/t047-rest-e2e-standard-20260528-r2`.
- corpus SHA: `ef460f8fbddaddfc4a0318009beeac3b9ff093f55b7d14a45aec163eb40e798f`.
- uvicorn 단일 process, `KTG_PG_POOL_SIZE=64`, `KTG_PG_MAX_OVERFLOW=0`.
- REST case 1,000건, measurement 8,000건, error 0.

**결론**:
- Q3 fuzzy c64 p95는 810.53ms에서 557.25ms로 개선됐고, Q6 reverse radius p95는 773.89ms에서 757.39ms로 소폭 개선됐다.
- Q1/Q2/Q4/Q5/Q7/Q8은 대부분 악화됐다. 예를 들어 Q4 search c64 p95는 753.25ms에서 864.84ms로, Q1 도로명 geocode c64 p95는 581.42ms에서 850.38ms로 커졌다.
- REST 단일 process에서는 pool64가 checkout 대기만 줄이는 해법이 아니라 DB 동시 실행과 Python/HTTP scheduling 경합을 키울 수 있다. 운영 기본 pool을 64로 단순 상향하지 않고, 다음 실험은 worker 수, pool size, admission control 조합 grid로 진행한다.

**후속**:
- Q3 fuzzy 후보 축소는 T-057 region hint 또는 `mv_geocode_text_search` 후보와 함께 SQL/REST 전후를 비교한다.
- API worker/pool/admission control grid를 같은 REST corpus로 측정한다.

## 2026-05-28 12:57 (T-047 REST API e2e latency)

**작업**: SQL benchmark corpus를 실제 `/v1/address/*` HTTP 요청으로 변환하는 REST API benchmark harness를 추가하고, 표준 corpus e2e latency를 측정했다.

**반영 상세**:
- `scripts/benchmark_api_latency.py`를 추가했다. 저장 corpus를 geocode/reverse/search/zipcode 요청으로 변환하고 `benchmark.json`, `summary.md`, `api-cases.json`, `environment.json`을 남긴다.
- SQL-only invalid reverse case `(0, 0)`은 public REST DTO에서 한국 밖 좌표로 거절되는 것이 맞으므로 REST latency corpus에서 제외했다.
- 내부 `pydantic.ValidationError`가 FastAPI exception handler를 지나 HTTP 500이 되던 문제를 보정했다. 한국 밖 reverse 좌표는 이제 HTTP 400 + `E0102`로 응답한다.

**측정**:
- artifact: `artifacts/perf/t047-rest-e2e-standard-20260528-r2`.
- corpus SHA: `ef460f8fbddaddfc4a0318009beeac3b9ff093f55b7d14a45aec163eb40e798f`.
- REST case 1,000건, measurement 8,000건, error 0.
- c1 p95는 6.95~16.18ms, c16 p95는 43.79~97.13ms였다.
- c64 p95는 Q3 fuzzy 810.53ms, Q6 reverse radius 773.89ms, Q4 search 753.25ms, Q7 zipcode point 734.30ms 순이었다.

**후속**:
- API worker 수, DB pool size, admission control 조합을 e2e로 비교한다.
- Q3 fuzzy는 REST tail도 가장 크므로 T-057 region hint 또는 `mv_geocode_text_search` 후보 실험을 유지한다.

## 2026-05-28 12:26 (T-047 stress corpus benchmark)

**작업**: PR #51/#52 후속 액션 중 `stress` 10,000건 이상 corpus 조건을 실제 T-027 Docker DB에서 측정했다.

**측정**:
- corpus: `artifacts/perf/t047-stress-20260528/corpus.json`, SHA `2123e09e41f96760b4a8451d98518a87aee6289cc8b238b8a8b2896b51665f23`, 11,000건.
- run: 기본 pool `size=10`, `max_overflow=5`, `iterations=1`, `warmup=1`, concurrency `1/4/16/64`.
- measurement 88,000건, error 0, `pg_stat_statements=true`.
- c16까지는 모든 query군 p95가 34ms 이하로 들어왔다.
- c64 tail은 대부분 checkout 대기였다. Q3 fuzzy p95 335.01ms 중 checkout p95 304.91ms, execute p95 32.07ms였고, Q4 search p95 302.21ms 중 checkout p95 280.41ms, execute p95 27.77ms였다.
- `pg_stat_statements` delta top은 Q3 fuzzy 계열 40,910.80ms/8,000 calls, Q1 road exact 21,453.97ms/8,000 calls, Q4 search 18,161.25ms/8,000 calls 순이었다.

**후속**:
- 다음 T-047 측정은 REST API e2e latency에서 HTTP overhead와 DB checkout/execute split을 대조한다.
- Q3 fuzzy 총 execution time이 가장 크므로 T-057 region hint 또는 `mv_geocode_text_search` 후보 실험은 유지한다.

## 2026-05-28 12:06 (T-047 인덱스 운영 영향 측정)

**작업**: T-047 exact btree index 3개(`idx_mv_jibun_name_exact`, `idx_mv_rn_nrm_exact`, `idx_mv_buld_nm_nrm_exact`)가 MV refresh/swap, 디스크, 백업 단계에 주는 운영 영향을 실측했다.

**측정**:
- DB: Docker PostGIS `localhost:15432`, `mv_geocode_target=6,416,637`.
- 첫 shadow `swap`은 기본 statement timeout 5초에 걸려 실패했다. `mv_geocode_target_next`/`mv_geocode_target_old` 잔여 객체는 없었고 live MV row count는 유지됐다.
- `KTG_PG_STATEMENT_TIMEOUT_MS=1800000`으로 재실행한 결과, `CONCURRENTLY` refresh는 133.28초, shadow `swap`은 352.85초였다.
- T-035 기준선 대비 `CONCURRENTLY`는 +21.64초, shadow `swap`은 +215.70초다.
- shadow `swap` 중 exact index 3개 build phase 합계는 180.35초였다. live rename/drop/index rename 구간은 0.03초 수준으로 lock window는 여전히 짧았다.
- DB 전체는 31.90GiB, `mv_geocode_target` total은 4.78GiB, MV index total은 2.93GiB, exact index 3개 합계는 1.43GiB였다.
- `pg_dump -Fd --jobs=4` dump directory 생성은 2분 21.60초, 4.02GiB, max RSS 32,200KiB였다.

**산출물**:
- `artifacts/perf/t047-operational-impact-20260528/mv-concurrent.json`
- `artifacts/perf/t047-operational-impact-20260528/mv-swap.json`
- `artifacts/perf/t047-operational-impact-20260528/pgdump.time`

**후속**:
- 현재 WSL 환경에는 `zstd` CLI가 없어 최종 `tar.zst` archive 측정은 수행하지 못했다. 다음 backup archive 측정 전 `zstd` 설치 또는 backup helper fallback 압축 경로를 검증한다.
- T-047 다음 순서는 `stress` 10,000건 이상 corpus, REST API e2e latency, Q3 fuzzy 후보 축소다.

## 2026-05-28 11:20 (T-047 active observability run)

**작업**: T-047 관측성 보강이 머지된 뒤, 실제 Docker DB에 `pg_stat_statements`를 활성화하고 저장 corpus로 반복 benchmark를 수행했다.

**DB 조치**:
- `kor-travel-geo-t027-db-1` 컨테이너를 `shared_preload_libraries=pg_stat_statements` 설정으로 재생성했다. bind mount `/home/digitie/kor-travel-geo-data/pgdata`는 유지했다.
- 기존 DB는 Alembic version table이 없어 `alembic upgrade head`가 0001부터 시작했고, 33자 revision ID `0005_t039_roadaddr_entrance_table`가 기본 `varchar(32)`에 걸리는 문제가 드러났다.
- revision ID를 `0005_t039_roadaddr_entrc`로 줄이고, 모든 revision/down_revision 길이 32자 이하 테스트를 추가했다.
- 이 실측 DB는 이미 스키마 객체가 존재하는 수동 full-load DB라 `pg_stat_statements` extension을 직접 만든 뒤 `alembic stamp head`로 현재 상태를 기록했다.

**측정**:
- corpus: `artifacts/perf/t047-search-exact-split-20260528/corpus.json`, SHA `ef460f8fbddaddfc4a0318009beeac3b9ff093f55b7d14a45aec163eb40e798f`, 1,100건.
- 기본 pool run: `iterations=3`, `warmup=1`, concurrency `1/4/16/64`, measurement 17,600건, error 0, `pg_stat_statements=true`.
- pool64 run: 같은 corpus, `pool_size=64`, `max_overflow=0`, concurrency 64, measurement 4,400건, error 0.
- 기본 pool c64는 Q4 search p95 330.80ms 중 checkout p95 307.88ms, execute p95 28.09ms로 대부분 connection checkout 대기였다.
- pool64 c64는 Q4 search p95 162.50ms, checkout p95 28.12ms, execute p95 128.11ms로 pool 대기는 줄었지만 DB 실행 시간이 커졌다. Q3 fuzzy는 pool64 c64 p95 167.87ms, execute p95 128.72ms로 다음 후보 축소 대상이다.

**산출물**:
- `artifacts/perf/t047-active-observability-20260528`
- `artifacts/perf/t047-active-observability-pool64-20260528`

**후속**:
- T-047 인덱스 3개의 운영 영향(MV refresh/swap, backup archive, 디스크 envelope)을 측정한다.
- Q3 fuzzy 후보 축소는 T-057 region hint 또는 `mv_geocode_text_search` 후보와 함께 비교한다.

## 2026-05-28 10:35 (T-047 관측성 benchmark 보강)

**작업**: PR #51/#52 후속 액션 중 `pg_stat_statements`와 pool wait/DB execution 분리를 benchmark harness에 반영했다.

**반영 상세**:
- `scripts/benchmark_query_performance.py`의 artifact schema를 2로 올리고, measurement에 `checkout_ms`와 `execute_ms`를 추가했다.
- summary에는 `p95_checkout_ms`와 `p95_execute_ms`를 추가해 동시성 tail에서 connection pool 대기와 SQL 실행 시간을 분리해 볼 수 있게 했다.
- `pg-stat-statements-before.json`, `pg-stat-statements-after.json`, `pg-stat-statements-delta.json` artifact를 추가하고, `--reset-pg-stat-statements`, `--pg-stat-limit` 옵션을 넣었다.
- 당시 인프라 설정 파일, fresh schema SQL, Alembic `0011_t047_pg_stat_statements`에 `pg_stat_statements` preload/extension 경로를 추가했다.

**검증**:
- T-027 클린 DB(`localhost:15432`, `mv_geocode_target=6,416,637`, `tl_sppn_makarea=24,204`)에서 `cases_per_group=1`, `iterations=1`, `warmup=0`, `concurrency=1` smoke benchmark를 실행했다.
- smoke 11개 query군은 모두 error 0이었다. 현재 기존 DB는 `pg_stat_statements` extension 미설치 상태라 snapshot artifact는 `available=false`, `error=pg_stat_statements extension is not installed`를 기록했다.

**후속**:
- Docker DB를 restart/upgrade한 뒤 `--reset-pg-stat-statements`와 저장 corpus로 `standard --iterations 3`를 다시 실행한다.
- T-047 인덱스 3개(`idx_mv_jibun_name_exact`, `idx_mv_rn_nrm_exact`, `idx_mv_buld_nm_nrm_exact`)의 MV refresh/swap, backup archive, 디스크 envelope 영향을 별도 PR에서 측정한다.

## 2026-05-28 09:45 (PR #51/#52 post-merge 리뷰 반영)

**작업**: 사용자 지시에 따라 PR #51과 PR #52의 post-merge 리뷰 코멘트를 다시 확인하고, 후속 액션을 진행 가능한 문서 상태로 정리했다.

**확인 결과**:
- PR #51: conversation comment 1건, review 0건, review thread 0건.
- PR #52: conversation comment 1건, review 0건, review thread 0건.
- 두 PR 모두 unresolved inline thread는 없었다.

**반영 상세**:
- `docs/postmerge-review-fixups-pr51-pr52.md`를 추가해 리뷰 항목별 처리 상태를 정리했다.
- `docs/t047-query-performance-tuning.md`에 corpus 생성 알고리즘, 후보 확정 run profile, PR #51/#52 후속 액션 표를 보강했다.
- `docs/tasks.md`에서 T-060을 완료로 옮기고, 남은 T-047 후속을 `pg_stat_statements`, `standard --iterations 3`, stress corpus, pool wait/DB execution 분리, T-047 index 운영 영향, Q3 fuzzy/T-057 region hint로 명확히 정리했다.
- `docs/resume.md`와 `CHANGELOG.md`를 동기화했다.

**후속**:
- 다음 T-047 측정 PR은 관측성/운영 영향 묶음으로 시작하는 것이 자연스럽다. 단, 운영 안전성 우선순위를 더 엄격히 적용하면 T-056부터 진행한다.

## 2026-05-28 08:55 (T-047 Q4 search exact preflight 튜닝)

**작업**: Q4 통합 search의 broad trigram 병목을 줄이기 위해 exact preflight 경로와 전용 btree index를 추가했다.

**반영 상세**:
- `src/kortravelgeo/infra/search_repo.py`: search repository가 공백 제거 query로 `rn_nrm`/`buld_nm_nrm` exact preflight를 먼저 실행하고, exact 결과가 있으면 그 결과 집합만 반환한다. exact 결과가 없을 때만 기존 broad trigram search로 fallback한다.
- `src/kortravelgeo/infra/sql.py`, `alembic/versions/0010_t047_search_exact_indexes.py`: `idx_mv_rn_nrm_exact`, `idx_mv_buld_nm_nrm_exact`를 추가했다.
- `scripts/benchmark_query_performance.py`: Q4 search benchmark가 raw `_SEARCH_SQL`만 직접 실행하지 않고 운영 repository와 같은 exact preflight를 재현하도록 수정했다.
- `tests/unit/test_infra_repo_sql.py`, `tests/unit/test_query_performance_benchmark.py`: SQL/index 계약과 benchmark search preflight 파라미터를 고정했다.

**측정**:
- 실제 T-027 클린 DB에서 index build time/size: `idx_mv_rn_nrm_exact` 120.45초/389MiB, `idx_mv_buld_nm_nrm_exact` 51.90초/316MiB.
- standard corpus Q4 100건은 모두 exact preflight로 처리됐다(`min_exact_total=13`, `max_exact_total=1,562`).
- `Q4-search-038`(`퇴계로88나길`) plan execution은 broad trigram 42.39ms → exact preflight 0.56ms로 감소했다.
- Q4 p95: default pool c1/c4/c16은 62.12/70.62/116.06ms → 12.23/22.39/52.27ms, pool64 c64는 481.22ms → 295.85ms. default pool c64는 pool 대기와 다른 query군 경합이 섞여 421.36ms → 622.38ms로 악화되어 SQL 효과 판단값으로 쓰지 않는다.

**후속**:
- 사용자 지시에 따라 현재 PR 머지 후 PR #51/#52 리뷰 코멘트를 다시 확인하고, actionable 항목 또는 후속 액션을 문서화한다.
- T-047 남은 항목은 `pg_stat_statements`, REST API e2e latency, stress 10,000건 corpus, Q3 fuzzy 후보 축소, T-057 region hint 비교다.

## 2026-05-28 00:45 (T-047 standard corpus와 pool 비교)

**작업**: PR #51 머지 후 최신 `origin/main`에서 T-047 benchmark harness를 사용해 1,100건 standard corpus와 동시성 64 pool 비교를 수행했다.

**반영 상세**:
- `scripts/benchmark_query_performance.py`에 `--pool-size`, `--max-overflow` 옵션을 추가했다. `environment.json`과 `summary.md`에는 실제 pool 설정을 기록한다.
- 같은 corpus로 기본 pool(`pool_size=10`, `max_overflow=5`)과 pool 64(`pool_size=64`, `max_overflow=0`) 동시성 64를 비교했다.
- `docs/t047-query-performance-tuning.md`, `docs/tasks.md`, `docs/resume.md`, `CHANGELOG.md`에 결과와 후속 후보를 기록했다.

**측정**:
- `t047-standard-20260528`: 1,100 cases, concurrency 1/4/16/64, warmup 1, measured iteration 1, error 0.
- 기본 pool에서 동시성 16까지는 모든 query군 p95가 ADR-031 1차 목표 안에 들어왔다. 동시성 64에서는 Q1/Q2/Q3/Q4/Q5/Q7/Q8 tail이 크게 증가했다.
- `t047-standard-pool64-20260528`: 같은 corpus, concurrency 64, pool 64, error 0. Q2 지번 exact p95는 339.66ms → 156.76ms, Q8 no-result road p95는 222.18ms → 122.75ms로 개선됐다. 반면 Q3 fuzzy p95는 353.92ms → 417.46ms, Q4 search p95는 421.36ms → 481.22ms로 악화됐다.

**검증**:
- `ruff check scripts/benchmark_query_performance.py tests/unit/test_query_performance_benchmark.py` 통과.
- `mypy scripts/benchmark_query_performance.py` 통과.
- `pytest tests/unit/test_query_performance_benchmark.py -q` 6건 통과.

**후속**:
- Q3/Q4는 pool 확대가 답이 아니므로 query split, `UNION ALL`, text-search slim MV 후보를 별도 trial로 검증한다.
- `pg_stat_statements` 활성화 또는 DB execution aggregate 대체 방식을 마련해 pool wait와 DB 실행 시간을 더 명확히 나눈다.
- REST API e2e latency와 T-057 region hint 비교를 이어간다.

## 2026-05-27 23:45 (T-047 1차 query benchmark harness + 지번 exact 튜닝)

**작업**: T-047 중단 지점을 최신 `main`(#50) 위로 복구하고, query benchmark harness와 첫 번째 실제 튜닝을 완료했다.

**반영 상세**:
- `scripts/benchmark_query_performance.py`를 추가했다. `mv_geocode_target`/`tl_sppn_makarea`에서 deterministic corpus를 만들고, geocode/reverse/search/zipcode raw SQL을 실행해 `corpus.json`, `benchmark.json`, `environment.json`, `summary.md`, slow sample `EXPLAIN` JSON을 `artifacts/perf/<run-id>/`에 저장한다.
- `tests/unit/test_query_performance_benchmark.py`를 추가해 percentile, warmup 제외 summary, parser 기본값, corpus JSON round-trip을 검증했다.
- T-027 최종 클린 DB(`mv_geocode_target=6,416,637`, `tl_sppn_makarea=24,204`)에서 smoke benchmark를 실행했다.
- Q2 지번 exact가 기존 `idx_mv_jibun(bjd_cd, ...)` 경로에서 느린 것을 확인하고, `idx_mv_jibun_name_exact(si_nm, sgg_nm, mntn_yn, lnbr_mnnm, lnbr_slno, emd_nm, li_nm, pt_source, bd_mgt_sn)`를 추가했다. 기존 DB용 Alembic `0009_t047_jibun_name_exact_index`와 fresh MV SQL을 함께 갱신했다.
- CodeGraph MCP 설정(`.codex/config.toml`)과 관련 문서 보강을 최신 `main` 위에 보존했다.

**측정**:
- index build: 56.03초, 761MiB.
- 같은 corpus smoke 전후: Q2 지번 exact client latency 2830.59ms → 5.58ms, plan execution 333.417ms → 0.100ms.
- post-index small concurrency run: `cases_per_group=5`, `iterations=3`, `warmup=1`, 동시성 1/4/16. 단일 동시성의 모든 query군 p95가 ADR-031 1차 목표 안에 들어왔고, 동시성 16에서는 Q1/Q3/Q4 tail이 90~110ms 구간으로 증가했다.

**검증**:
- `ruff check scripts/benchmark_query_performance.py tests/unit/test_query_performance_benchmark.py` 통과.
- `pytest tests/unit/test_query_performance_benchmark.py -q` 6건 통과.
- 실제 DB smoke benchmark와 post-index concurrency benchmark 실행 완료. artifact는 ignore 대상인 `artifacts/perf/`에 보관했다.

**후속**:
- `standard`/`stress` corpus, 동시성 64, REST API end-to-end latency, `pg_stat_statements`, T-057 region hint 비교를 다음 T-047 후속 PR에서 진행한다.

## 2026-05-27 (사용자 RFC 반영 — T-052~T-059 백로그 + ADR-035~ADR-038)

**작업**: 사용자 RFC(restore hot-swap, vworld/kakao/naver multi-provider + v1/v2 API + AI-friendly 문서, Web UI 통계/유지보수/관리/튜닝 + C1~C10 분석 UI/CSV, CLI 동시 실행 보호, 한국 IP만 허용, N150/Odroid 환경 검토, `python-legacy-address-base` Address 부분 병합 + 외부 라이브러리 삭제, 행정구역 hint 검색 가속)를 task 8건과 ADR 4건으로 문서화했다. 코드는 작성하지 않았다.

**반영 상세**:
- `docs/tasks.md`에 T-052~T-059 신규 항목 추가 + 우선순위 재정렬. 운영 안전성(T-056, T-058, T-059, T-054)을 먼저, 기능 보강(T-057, T-053, T-052) 다음, 운영 환경 비교(T-055)는 하드웨어 도착 후.
- `docs/decisions.md`에 ADR-035(`python-legacy-address-base` Address 흡수 + 외부 라이브러리 삭제), ADR-036(restore hot-swap `ALTER DATABASE RENAME` 기반), ADR-037(외부 IP 한국만 허용), ADR-038(API v1/v2 분리 + 외부 provider 흡수 + AI-friendly 문서)을 추가했다.
- 각 task별 design doc 8건 신규: `docs/t052-api-providers-v1-v2.md`, `docs/t053-admin-ui-ops-statistics.md`, `docs/t054-korea-only-geoip.md`, `docs/t055-deployment-n150-odroid.md`, `docs/t056-legacy-address-base-address-merge.md`, `docs/t057-region-hint-search.md`, `docs/t058-restore-hot-swap.md`, `docs/t059-concurrent-job-protection.md`.
- 각 design doc은 "상태/목적/현황/결정/구현 sketch/검증/남은 위험/관련 ADR-Task" 구조로 작성해 사람과 AI agent 모두가 cold start로 진입할 수 있게 했다.
- `CHANGELOG.md`/`docs/resume.md`에 같은 내용을 동기화했다.

**현황 확인 결과 (사용자가 "반영되어 있으면 스킵" 조건을 건 항목)**:
- restore hot-swap: 현 시점 `docs/t046-db-backup-restore.md`/ADR-030은 "기본 새 빈 DB + `replace_current` 위험 경로"만 명문화. hot-swap 절차 자체는 미반영 → **스킵하지 않고 T-058로 등록**.
- CLI 중복 실행 보호: in-process semaphore + `load_jobs` advisory lock + `TL_SPBD_BULD` staging lock + `ops.serving_releases` active partial unique는 이미 있음. cross-process 표준화는 일부만 적용 → **T-059로 인벤토리 + 표준화 등록**.

**다음 작업**: 우선순위에 따라 T-056부터 또는 T-027 베이스라인 활용 가능한 T-057/T-059부터 구현 PR을 만든다. 본 PR은 문서/계획만 포함하므로 코드/DDL은 후속 PR에서 처리한다.

**검증**:
- `git diff --check` 통과 예정(문서 전용).
- `pytest -q`, `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`는 본 PR이 코드 변경이 없으므로 회귀 차원에서 baseline만 통과 확인.

## 2026-05-27 (T-047 중단 기록 — CodeGraph MCP 설정과 벤치마크 harness 초안)

**작업**: 사용자 지시에 따라 T-047 진행 중 Codex Desktop 재시작을 위해 작업을 중단하고 현재 상태를 기록했다. 이 시점에는 PR/commit/push를 하지 않았다.

**현재 branch/worktree**:
- worktree: `~/dev/geo-codex`
- branch: `agent/codex-t047-query-performance`
- 기준: `origin/main`

**반영된 미커밋 변경**:
- `.codex/config.toml`: CodeGraph MCP stdio 서버 설정 추가. `codegraph install --print-config codex`가 제안한 `command = "codegraph"`, `args = ["serve", "--mcp"]` 방식을 사용했다. WSL에서 `npx -y @colbymchenry/codegraph mcp`는 Windows npm shim/UNC 경로 경고가 발생할 수 있어 기본값으로 쓰지 않았다.
- `README.md`, `AGENTS.md`, `SKILL.md`, `docs/dev-environment.md`, `docs/agent-guide.md`, `docs/decisions.md`: CodeGraph `init -i`/`status`, MCP 재시작 필요성, 컴포넌트 수정 전 `codegraph_explore` 영향도 확인 규칙을 보강했다.
- `scripts/benchmark_query_performance.py`: T-047 query benchmark harness 초안 추가. `mv_geocode_target`, `tl_sppn_makarea`, zipcode/search/reverse/geocode SQL을 대상으로 corpus 생성, 반복 측정, summary/JSON/plan artifact 저장 구조를 작성했다.
- `tests/unit/test_query_performance_benchmark.py`: percentile, summary aggregation, corpus JSON round-trip 단위 테스트 추가.

**검증된 것**:
- `codegraph sync && codegraph status` 실행 결과 `Index is up to date`를 확인했다. sync 당시에는 새 Python 파일 2개가 인덱스에 반영됐다.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp PYTHONPATH=... /home/digitie/dev/kor-travel-geo/.venv/bin/python -m pytest tests/unit/test_query_performance_benchmark.py -q` 실행 결과 6건 통과.
- `ps` 확인 시 benchmark/pytest/ruff/gh/당시 인프라 명령 장기 실행 프로세스는 없었다.

**아직 끝나지 않은 것**:
- `scripts/benchmark_query_performance.py`와 테스트는 ruff를 한 차례 보정했지만, 마지막 상태에서 전체 `ruff`, `mypy`, 실제 Docker DB smoke benchmark를 아직 다시 실행하지 않았다.
- 실제 DB 스모크 benchmark, `EXPLAIN` plan artifact 생성, `docs/t047-query-performance-tuning.md` 구현 결과 보강, `docs/resume.md` 최종 완료 토글, `CHANGELOG.md` 갱신, commit/push/PR 생성은 남아 있다.
- Codex Desktop 재시작 전이므로 현재 세션에는 CodeGraph MCP 도구가 아직 노출되지 않는다. 재시작 후 `codegraph_explore` 도구가 보이면 UI 컴포넌트 작업 때 먼저 사용한다.

**재개 순서**:
1. Codex Desktop 재시작 후 `~/dev/geo-codex`에서 `git status --short --branch` 확인.
2. `codegraph sync && codegraph status` 실행.
3. `ruff check scripts/benchmark_query_performance.py tests/unit/test_query_performance_benchmark.py`를 venv Python으로 재실행.
4. 같은 단위 테스트를 다시 실행.
5. Docker DB `localhost:15432` 상태를 확인한 뒤 작은 T-047 smoke benchmark를 실행한다.

## 2026-05-27 (T-051 — 에이전트별 worktree와 CodeGraph 운용 문서화)

**작업**: 사용자 요청에 따라 ChatGPT Codex, Claude Code, Google Antigravity 2.0이 같은 checkout을 공유하지 않고 에이전트별 고정 Git worktree를 유지하는 정책을 문서화했다.

**반영 상세**:
- ADR-034를 추가해 `~/dev/geo-codex`, `~/dev/geo-claude`, `~/dev/geo-antigravity` worktree와 `agent/<agent>-*` branch prefix를 확정했다.
- `docs/dev-environment.md`에는 최초 `git worktree add` 절차, 새 작업 branch 생성 절차, CodeGraph `init -i`/`sync`/`status` 운용 절차를 상세히 적었다.
- `AGENTS.md`, `SKILL.md`, `README.md`, `docs/agent-guide.md`, `docs/tasks.md`, `docs/resume.md`, `CHANGELOG.md`에 핵심 규칙을 동기화했다.
- `.codegraph/`를 `.gitignore`에 추가해 로컬 SQLite 인덱스가 PR diff에 섞이지 않게 했다.

**검증**:
- CodeGraph 원문 문서에서 `codegraph init -i`가 `.codegraph/` 생성과 즉시 인덱싱을 수행하고, 기존 인덱스는 `codegraph sync`로 증분 갱신한다는 점을 확인했다.
- 최초 확인 시 로컬 WSL PATH에는 Windows npm shim(`/mnt/c/Users/digit/AppData/Roaming/npm/codegraph`)이 먼저 잡히며 `node: not found`로 실패했다. CodeGraph Linux installer로 `v0.9.6`을 `~/.codegraph`/`~/.local/bin`에 설치한 뒤 `codegraph --version`이 정상 동작함을 확인했다.
- `~/dev/geo-codex`, `~/dev/geo-claude`, `~/dev/geo-antigravity` worktree를 생성했다. 각 worktree에서 `codegraph init -i && codegraph status`를 실행했고, 201 files, 2,796 nodes, 6,251 edges, DB size 5.58 MB, `node:sqlite`/WAL, `Index is up to date` 상태를 확인했다.
- `git diff --check`, `.venv/bin/ruff check .`, `.venv/bin/mypy src/kortravelgeo`, `.venv/bin/lint-imports`, `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest -q`를 실행했다. 결과는 `191 passed, 6 skipped`다.

**후속**:
- 이후 모든 새 작업은 해당 에이전트 고정 worktree에서 branch만 새로 따고, branch 전환 뒤 `codegraph sync`로 인덱스를 맞춘다.

## 2026-05-27 (PR #34~#47 리뷰 코멘트 audit/fixup)

**작업**: 사용자 지시에 따라 PR #34부터 #47까지 GitHub conversation comment, formal review body, inline review thread, GraphQL `reviewThreads`를 다시 확인했다. PR #34~#43에는 post-merge 리뷰 코멘트가 있었고, PR #44는 Windows Playwright 확인 메모, PR #45~#47은 확인 시점 기준 신규 코멘트가 없었다. unresolved current review thread는 0개였다.

**반영 상세**:
- `docs/postmerge-review-fixups-pr34-latest.md`를 추가해 PR별 코멘트, 이번 반영, 후속 이관 항목, 재사용할 GraphQL query template을 기록했다.
- PR #35 M3 반영: `LoadJobStatus.source_set`, `ConsistencyReport.source_set`, 내부 row protocol, `run_all_cases(source_set=...)` 타입을 `dict[str, Any]`로 넓혀 `SourceSetPlan`의 nested JSON을 보존한다. `openapi.json`, `kor-travel-geo-ui/types/api.gen.ts`, `kor-travel-geo-ui/lib/api.ts`도 함께 갱신했다.
- PR #43 M5 반영: `ops.audit_events.job_id` FK를 `ON DELETE SET NULL`에서 `ON DELETE NO ACTION`으로 변경했다. fresh DDL과 Alembic `0008_pr34_review_followups`를 추가해 감사 이벤트와 job 연결이 조용히 끊기지 않게 했다.
- PR #38/PR #42 후속 반영: `maplibre-vworld-js` upstream `main` 최신 SHA `7947b2e170ddb36ab28a7a9034dd4dbf8f18370b`를 확인해 `kor-travel-geo-ui` dependency/lockfile과 문서를 갱신하고, Windows `npm` 오사용을 막는 `scripts/frontend_check.sh`를 추가했다.

**검증 계획**:
- 백엔드: `pytest`, `ruff`, `mypy`, `lint-imports`, OpenAPI drift check.
- 프론트엔드: WSL Linux Node/npm으로 `scripts/frontend_check.sh` 실행. Playwright는 사용자 지시에 따라 Windows Node/브라우저에서만 수행한다.

**후속**:
- T-050 운영 hardening을 백로그에 추가했다. upload set cleanup TTL/lock, callback HMAC/retry, backup/restore sub-progress, snapshot/release 자동 생성 hook, table stats cron, destructive confirmation flow, 실제 PostgreSQL constraint integration test를 묶어 처리한다.

## 2026-05-27 (T-027 — 최종 실 데이터 클린 적재와 same-month direct 출입구 gate)

**작업**: PR #46 머지 후 최신 main에서 Docker PostGIS DB를 비우고 실제 `data/juso` 원천을 처음부터 적재했다. `scripts/fullload_test.sh`를 T-038/T-039/T-042 이후 원천까지 포함하도록 보강하고, 전체 실행 로그·시스템 상태·row count·정합성 결과·data-quality export를 `artifacts/fullload/20260527_135155/`에 남겼다.

**반영 상세**:
- full-load script는 `tl_juso_parcel_link`, `tl_roadaddr_entrc`, `tl_sppn_makarea`를 함께 적재하고, source별 기준월(`JUSO=202603`, `LOCSUM/NAVI/SHP=202604`, `ROADADDR/SPPN=202605`)을 PLAN_ONLY와 로그에 명시한다.
- 실제 적재는 총 3,934초가 걸렸다. 주요 단계는 텍스트 825초, SHP 1,525초, direct 출입구 216초, SPPN 의무지역 33초, geometry link 140초, MV swap 159초였다.
- 최종 row count는 `tl_juso_text=6,416,637`, `tl_juso_parcel_link=1,769,370`, `tl_roadaddr_entrc=6,404,697`, `tl_sppn_makarea=24,204`, `mv_geocode_target=6,416,637`이다.
- direct 출입구를 기존 T-039 설계대로 1순위 serving 좌표로 쓰면 기준월 차이 때문에 C4/C6/C7이 악화됐다. `roadaddr` 우선 결과는 C4 12,225건(`over_500m=91`), C6 3,593건, C7 9,827건이었다.
- `tl_locsum_entrc`만 임시 비교하면 기존 기준선인 C4 3,415건(`over_500m=16`), C6 803건, C7 6,817건으로 돌아왔다. 이에 MV와 C3/C4/C6/C7/C8 serving CTE를 `locsum` 우선 + same-month `roadaddr` fallback으로 보정했다.
- C10은 `load_manifest`만 보던 한계를 수정해 row-level `source_yyyymm` 집계를 우선하고 manifest를 fallback으로 쓰게 했다. 현재 로컬 혼합 세트는 `distinct_months=3`, `severity=WARN`으로 기록된다.

**검증**:
- Targeted unit tests: `tests/unit/test_consistency_sql.py`, `tests/unit/test_infra_engine_pnu_sql.py` 통과.
- 보강 후 MV swap refresh 성공. `pt_source` 분포는 `centroid=3,496,182`, `entrance=2,906,372`, `NULL=14,083`이다.
- 보강 후 전체 C1~C10 재검증은 611.71초, 최대 RSS 82,424KB로 완료했다. `severity_max=ERROR`는 기존 C2/C4/C6/C7 원천 품질 이슈 때문이다.
- smoke test는 geocode/reverse/search/zipcode 모두 `OK`.
- data-quality export는 C2/C4/C6/C7 CSV 8개를 86.18초, 최대 RSS 82,292KB로 생성했다. C4 bucket은 `0-50=2,887,827`, `50-100=2,847`, `100-500=552`, `500+=16`이다.

**후속**:
- T-027 보강 PR을 열고 리뷰 대기 후 main에 머지한다.
- T-047은 이 클린 DB를 기준으로 query latency baseline과 튜닝 전후 차이를 기록한다.
- Playwright가 필요한 UI 검증은 사용자 지시에 따라 Windows Node/브라우저에서 수행한다.

## 2026-05-27 (T-042 — `TL_SPPN_MAKAREA` 국가지점번호 보조 데이터 적재/조회 구현)

**작업**: ADR-027의 `TL_SPPN_MAKAREA` 설계를 실제 DDL, loader, CLI/API job, source set optional child, geocode/reverse 보조 조회로 구현했다.

**반영 상세**:
- `tl_sppn_makarea` DDL과 Alembic `0007_t042_sppn_makarea`를 추가했다. 원천 `Polygon`은 운영 `MultiPolygon 5179`로 정규화한다.
- `load_sppn_makarea()`를 추가했다. `구역의 도형` ZIP, 디렉터리, 추출된 SHP 입력을 탐지하고 GDAL Python binding으로 staging table에 적재한 뒤 `SIG_CD + MAKAREA_ID` 기준으로 upsert한다.
- `ktgctl load sppn-makarea`, API queue kind `sppn_makarea_load`, source set optional `sppn_makarea` child를 연결했다.
- `core.sppn`에 국가지점번호 parser와 EPSG:5179 좌표 formatter를 추가했다.
- geocode는 국가지점번호 문자열을 좌표로 변환한 뒤 `ST_Covers(tl_sppn_makarea.geom, point)`로 검증하고, `x_extension.national_point_number`와 `x_extension.sppn_makarea`를 반환한다.
- reverse geocode는 도로명/지번 후보가 없어도 polygon 포함 여부가 있으면 `status="OK"`와 `x_extension.sppn_makarea`를 반환한다.
- 실제 적재 중 `REPLACE(col, chr(0), '')`가 PostgreSQL에서 `null character not permitted`를 유발하는 문제를 발견해 `NULLIF(BTRIM(col::text), '')`로 수정했다.

**검증**:
- Targeted unit/contract pytest 48건을 통과했다.
- Docker PostGIS `kor_travel_geo_t042_sppn`에 세종 `구역의 도형/구역의도형_전체분_세종특별자치시.zip`을 실제 적재했다. 결과는 146행, 146 distinct key, source_yyyymm `202605`, 전체 valid MultiPolygon이었다.
- timed load는 `elapsed_s=1.35`, `max_rss_kb=131092`였다.
- `금이산` polygon 내부 `ST_PointOnSurface()`를 formatter로 `다바 7363 4856`으로 변환했고, geocode/reverse 보조 조회가 모두 `makarea_id=29`, `makarea_nm=금이산`을 반환했다.
- optional integration test `test_real_postgres_can_load_sppn_makarea_and_lookup_when_dsn_is_set`를 실제 DB DSN으로 실행해 통과했다.

**후속**:
- T-027 최종 클린 로드에서 `sppn_makarea` optional source를 포함할지 결정하고, 포함 시 전국 row count와 시간을 기록한다.
- T-047 성능 벤치마크에 국가지점번호 geocode/reverse Q11을 포함한다.
- T-044에서 최신 `maplibre-vworld-js` wrapper 기반 `TL_SPPN_MAKAREA` polygon overlay를 추가한다.

## 2026-05-27 (T-046 — 적재 완료 DB 백업/복원 및 UI 구현)

**작업**: ADR-030의 적재 완료 DB 백업/복원 설계를 실제 DTO, 설정, 실행 로직, REST API, CLI, 관리 UI, 테스트, 대구광역시 부분 DB 검증으로 구현했다.

**반영 상세**:
- `db_backup`, `db_restore` job kind와 `BackupCreateRequest`, `RestoreCreateRequest`, `BackupArtifact` DTO를 추가했다.
- `KTG_BACKUP_ALLOWED_DIRS`, 임시 디렉터리, 병렬 jobs, 압축 level, TTL, callback allowlist, download token secret 설정을 추가했다.
- `infra.backup`에서 allowlist/symlink escape 검증, `pg_dump -Fd --jobs`, `.part` 기반 `tar.zst` archive, manifest/checksum, `pg_restore -Fd --jobs`, target DB empty/current DB guard, callback, HMAC download token을 구현했다.
- `pg_dump`/`pg_restore` password는 argv에 넣지 않고 `PGPASSWORD` 환경변수로 넘기도록 해 process argument와 log 노출을 줄였다.
- `ops.artifacts` helper를 확장해 `db_backup` artifact metadata를 저장하고, backup/restore 작업을 기존 영속 `load_jobs` 큐에 연결했다.
- `/v1/admin/backups`, `/v1/admin/restores`, `/v1/admin/jobs/{job_id}/events`, `ktgctl backup/restore`, `/admin/backups` UI를 추가했다.
- OpenAPI와 `kor-travel-geo-ui` 생성 타입/schema를 갱신했다.

**검증**:
- Backend targeted pytest 32건, `ruff`, `mypy`를 통과했다.
- Frontend `eslint`, `tsc --noEmit`, `vitest`, `next build`를 통과했다.
- Playwright 검증은 사용자 지시에 따라 Windows Node에서 수행했다. `/admin/backups` 화면에서 백업 시작, 복원 시작, 다운로드 링크 노출을 API mock으로 확인했고 screenshot은 `C:\Users\digit\AppData\Local\Temp\t046-admin-backups-windows.png`에 저장했다.
- Docker PostGIS에서 대구광역시 부분 원천을 실제 적재한 뒤 `/tmp/kortravel-t046/backups/t046_daegu_backup.tar.zst` 백업과 새 DB 복원을 수행했다. 원본/복원 row count는 `tl_juso_text=228,875`, `tl_juso_parcel_link=26,594`, `tl_locsum_entrc=228,610`, `tl_navi_buld_centroid=291,281`, `mv_geocode_target=228,875`로 일치했고, `대구광역시 중구 공평로 88` geocode/reverse smoke test가 모두 `OK`였다.

**후속**:
- callback retry/backoff, restore 취소 시 target DB drop/quarantine 정책, 디스크 여유 공간 사전 추정, PostgreSQL/PostGIS major mismatch hard-fail은 hardening task로 남긴다.
- 전국 full-load 재실행과 전체 쿼리 성능 벤치마크는 T-027/T-047에서 진행한다.
- 다음 작업은 T-042 `TL_SPPN_MAKAREA` 국가지점번호 보조 데이터 적재/조회 구현이다.

## 2026-05-27 (T-045 — source set 기준월 선택과 대용량 업로드/적재 UX 구현)

**작업**: ADR-029의 source set 설계를 실제 DTO, 탐지/계획 helper, upload set 저장소, REST, 라이브러리, CLI, `/admin/load` UI와 테스트로 구현했다.

**반영 상세**:
- `SourceCandidate`, `SourceSetDiscovery`, `SourceSetPlan`, `UploadSetStatus`, `UploadFileStatus` DTO를 추가했다.
- `infra.source_set`에서 원천 후보를 자동 탐지하고, source kind별 기준월과 명시 `children` batch payload를 만드는 helper를 추가했다.
- `infra.uploads`에서 upload set을 JSON manifest로 영속화하고, raw stream 파일 저장, `*.part` atomic rename, sha256, 기준월/source kind 추론, 크기 제한 실패 상태, 취소를 구현했다.
- `/v1/admin/uploads/*`와 `/v1/admin/load-sources/*`를 추가하고, `/v1/admin/loads kind=full_load_batch`가 명시 child job 목록을 받도록 UI/라이브러리/CLI를 연결했다.
- `ktgctl load full-set`은 자동 발견 후 기준월이 섞이면 정확한 확인 문구 없이는 plan을 만들지 않는다.
- `/admin/load`는 다중 파일 선택과 DND, XHR upload progress, upload set cancel, source set review, 기준월 mismatch modal, 적재 진행률과 root job cancel을 제공한다.

**검증**:
- `tests/unit/test_source_set_plan.py`에서 source 탐지, optional 제외, 같은 기준월 plan, 혼합 기준월 확인, upload 저장/취소, 크기 제한 실패를 검증했다.
- `kor-travel-geo-ui/tests/unit/load-workflow.test.ts`에서 상태 전이, 확인 token 생성, 진행률 계산을 검증했다.
- 중간 검증으로 backend targeted pytest, backend ruff/mypy, frontend lint/type-check/load-workflow test를 통과했다. 최종 PR 검증에서는 전체 backend/frontend gate와 OpenAPI drift 검사를 다시 수행한다.

**후속**:
- C10 정합성 severity 조정은 `source_set.mixed_yyyymm_acknowledged`를 더 읽도록 별도 보강한다.
- `ops.dataset_snapshots`에 source set 확정 정보를 자동 연결하는 일은 T-027/T-047 full-load gate 보강 때 이어간다.
- 다음 작업은 T-046 백업/복원 구현이다.

## 2026-05-27 (T-049 — 운영 메타데이터·감사·릴리스 스키마 구현)

**작업**: ADR-033의 `ops` 운영 메타데이터 설계를 실제 DDL, Alembic migration, DTO/API/client, 관리 UI, 테스트로 구현했다.

**반영 상세**:
- `ops.audit_events`, `ops.dataset_snapshots`, `ops.serving_releases`, `ops.artifacts`, `ops.maintenance_windows`, `ops.table_stats_snapshots`를 `sql/ddl/001_schema.sql`과 `src/kortravelgeo/infra/sql.py`에 추가하고, 기존 DB upgrade용 Alembic `0006_t049_ops_metadata_schema.py`를 작성했다.
- `ops.audit_events`는 append-only trigger로 UPDATE/DELETE를 막고, `ops.serving_releases`는 `state='active'` partial unique index로 active release 한 건만 허용한다.
- `kortravelgeo.core.redaction`을 추가해 API key, DSN, password, token, callback secret, 주소 원문을 audit payload에 평문 저장하지 않도록 했다.
- `AdminRepository`, `AsyncAddressClient`, `/v1/admin/ops/*` API를 추가했다. audit event/snapshot/release/artifact/maintenance/table stats 조회, rollback plan, maintenance window 생성/종료, table stats snapshot capture를 제공한다.
- `kor-travel-geo-ui`에 `/admin/ops` 화면을 추가했다. release, snapshot, artifact, audit event, maintenance window, table stats snapshot을 조회하고 maintenance window 생성과 stats capture를 실행할 수 있다.
- OpenAPI와 frontend generated type/schema 목록을 갱신했다.

**검증**:
- `.venv/bin/python -m pytest -q` → 155 passed, 5 skipped.
- `.venv/bin/python -m ruff check .` 통과.
- `.venv/bin/python -m mypy src/kortravelgeo scripts/export_openapi.py` 통과.
- `.venv/bin/lint-imports` 통과.
- `PATH=/home/digitie/.cache/parking-radar-node-v22.15.0/bin:$PATH npm run lint` 통과.
- `PATH=/home/digitie/.cache/parking-radar-node-v22.15.0/bin:$PATH npm run type-check` 통과.
- `PATH=/home/digitie/.cache/parking-radar-node-v22.15.0/bin:$PATH npm run test` → 22 passed.
- `PATH=/home/digitie/.cache/parking-radar-node-v22.15.0/bin:$PATH npm run build` 통과.

**남은 연결**:
- T-045/T-027에서 source set 확정과 full-load/daily completion을 `ops.dataset_snapshots`에 연결한다.
- T-046에서 backup/restore 산출물을 `ops.artifacts`에 등록한다.
- T-047에서 성능 리포트와 전후 table stats snapshot을 `ops.artifacts`/`ops.table_stats_snapshots`에 연결한다.
- MV swap 성공 시 `ops.serving_releases` active row 교체는 T-027/T-047 gate와 함께 보강한다.

## 2026-05-27 (T-043 — PR #23~#41 리뷰 코멘트 audit/fixup)

**작업**: 사용자 지시에 따라 PR #23부터 최신 PR #41까지 GitHub 리뷰 표면을 thread-aware로 다시 확인하고, 반영 가능한 항목을 코드/문서로 보강했다.

**반영 상세**:
- GraphQL `pullRequest.comments`, `reviews`, `reviewThreads`와 REST review comment API를 함께 조회했다. 대상 PR 전체에서 unresolved review thread는 0개였다.
- `kor-travel-geo-ui/lib/vworld.ts`의 `redactVWorldTileUrl` alias 수명 주석과 redaction test의 API key 누설 방지 assert를 추가했다.
- `kor-travel-geo-ui/README.md`에 WSL ext4에서는 Linux Node/npm을 사용하라는 검증 경고를 추가했다.
- `docs/t035-mv-refresh-benchmark.md`에 session/wait event metadata 해석 가이드를 보강했다.
- `docs/t028-daily-juso-delta.md`에 신규 `MVM_RES_CD` 대응 절차, dedup 정렬 전제, `No Data` sentinel, checksum, queue 직렬화, daily 후 MV refresh 정책을 추가했다.
- CLI의 `--limit-per-file` 옵션 사용 시 stderr 경고를 출력하도록 했다.
- `TL_SPBD_BULD` projection staging 경로에 advisory lock을 추가하고, staging row count 대비 insert row count 차이를 skip metric으로 출력하도록 했다.
- ADR-027에 `TL_SPPN_MAKAREA` 원천 `Polygon` → 운영 `MultiPolygon` 변환 원칙과 T-042 진입 전 남은 위험을 추가했다.
- 상세 audit 표와 후속 이관 항목은 `docs/postmerge-review-fixups-pr23-latest.md`에 남겼다.

**검증**:
- `git diff --check` 통과.
- `.venv/bin/python -m pytest -q` → 150 passed, 5 skipped.
- `.venv/bin/python -m ruff check .` 통과.
- `.venv/bin/python -m mypy src/kortravelgeo` 통과.
- `.venv/bin/lint-imports` 통과.
- 프론트엔드 로컬 검증은 Linux Node가 없고 Windows `npm`만 잡혀 UNC 경로 오류가 나므로 실행하지 않았다. GitHub Actions frontend job에서 확인한다.

## 2026-05-27 (문서 정합성 재검토와 task 순서 재정렬)

**작업**: 사용자 지시에 따라 `main` 최신 문서와 실제 CLI/최근 ADR 사이의 불일치를 전체적으로 재검토하고 문서에 반영했다. 코드는 작성하지 않았다.

**반영 상세**:
- README/SKILL의 현재 상태와 quick start를 갱신했다. `load all-sidos` 예시는 실제 CLI 옵션(`--juso`, `--jibun`, `--locsum`, `--navi`, `--shp-root`, `--yyyymm`) 기준으로 바꿨다.
- 현재형 문서의 브랜치 표현을 `master`에서 `main`으로 바로잡았다. 단, `master table` 같은 DB 도메인 용어와 과거 작업 일지의 역사적 표현은 유지했다.
- `SKILL.md`의 “백엔드만 다룬다” 설명을 같은 저장소 안의 별도 Node.js 패키지 `kor-travel-geo-ui`를 함께 관리한다는 설명으로 정리했다.
- T-046 백업 artifact metadata는 신규 구현에서 `ops.artifacts`로 수렴한다는 ADR-033 방향을 `docs/architecture.md`, `docs/t046-db-backup-restore.md`, `docs/decisions.md`에 맞췄다.
- `docs/tasks.md`와 `docs/resume.md`의 후속 순서를 T-043 → T-049 → T-045 → T-046 → T-042 → T-027 → T-047 → T-044로 재정렬했다. 데이터·운영 gate를 먼저 안정화한 뒤 지도 UI 경계화를 진행하는 순서다.
- 점검표와 남겨 둔 범위는 `docs/doc-consistency-audit-20260527.md`에 기록했다.

**검증**:
- `git diff --check` 통과.
- 현재 환경에는 `python` alias, `pytest`, `ruff`, `uv`가 없어 `pytest`/`ruff` 게이트는 실행하지 못했다. 후속 구현 작업 전 가상환경 복구가 필요하다.

## 2026-05-27 (README 법적 고지 — AI 활용 학습 목적과 데이터 준수 표기)

**작업**: 사용자 지시에 따라 README의 법적 고지에 프로젝트 목적과 데이터 사용 준수 원칙을 명시했다.

**반영 상세**:
- 이 프로젝트가 한국 주소 지오코딩 도메인을 대상으로 AI 활용 방식과 개발 워크플로를 학습·검증하기 위한 기술 연구 프로젝트임을 추가했다.
- 외부 원천 데이터와 API는 제공 기관의 이용약관, 저작권, 재배포 조건, 호출 한도를 준수하는 것을 전제로 사용하며 원천 데이터 자체를 저장소에 포함하지 않는다고 명시했다.
- 사용자 가시 문서 변경이므로 `CHANGELOG.md`에도 같은 요지를 남겼다.

## 2026-05-27 (T-049 등록 — 운영 메타데이터·감사·릴리스 스키마)

**작업**: 사용자 지시에 따라 유지보수와 관리 관점에서 추가해야 할 운영 기능, 테이블, 스키마를 ADR과 Task로 정리했다. 코드는 작성하지 않았다.

**반영 상세**:
- ADR-033을 추가했다. 운영 메타데이터 전용 `ops` 스키마를 두고, 감사 이벤트, 데이터셋 snapshot, serving release, artifact registry, maintenance window, table stats snapshot을 관리하도록 결정했다.
- `docs/t049-ops-metadata-schema.md`를 추가했다. 각 테이블의 목적, 핵심 컬럼, API/UI 범위, 구현 순서, 검증 기준을 상세히 정리했다.
- `docs/tasks.md`에 T-049를 추가했다. destructive restore, schema migration, full reset은 active maintenance window와 typed confirmation 없이는 실패해야 한다는 요구도 포함했다.
- `docs/data-model.md`, `docs/architecture.md`, `README.md`, `CHANGELOG.md`, `docs/resume.md`를 같은 방향으로 갱신했다.

**결정**:
- `public`은 주소 원천·serving 객체, `x_extension`은 PostGIS 보조 extension, `ops`는 운영 제어면으로 분리한다.
- T-046의 `db_backup_artifacts`는 신규 구현에서는 `ops.artifacts`의 `artifact_type='db_backup'`으로 수렴한다.
- 감사 테이블에는 API key, DSN password, token, callback secret, 주소 원문을 평문 저장하지 않는다.

## 2026-05-27 (T-048 — `maplibre-vworld-js` 최신 동기화와 책임 경계 재정의)

**작업**: 사용자 지시에 따라 `maplibre-vworld-js` 사용 시 항상 최신 버전을 확인하고, 이 라이브러리의 특화 기능은 upstream `vworld.js`가 아니라 `kor-travel-geo-ui` 쪽에서 구현한다는 원칙을 문서와 dependency에 반영했다.

**반영 상세**:
- `git ls-remote https://github.com/digitie/maplibre-vworld-js.git refs/heads/main`으로 upstream `main` 최신 commit `1a28b1099ab6c9c03e892e469974aee8c07deda1`을 확인했다.
- `kor-travel-geo-ui/package.json`과 `package-lock.json`의 `maplibre-vworld` dependency를 최신 확인 SHA로 갱신했다. CI에서 SSH key 없이 설치되도록 dependency와 lockfile `resolved`는 `git+https` 형식을 유지한다.
- ADR-032를 추가했다. VWorld layer/style, marker/popup/cluster primitive, tile error redaction, package export/type/CSS처럼 범용 기능은 `digitie/maplibre-vworld-js`에서 보강하고, geocode/reverse 입력 연결, API 응답 overlay, 정합성/성능/적재 상태 표시, 이 프로젝트 fallback UX는 `kor-travel-geo-ui` domain wrapper에서 구현한다.
- `README.md`, `docs/architecture.md`, `docs/frontend-package.md`, `docs/external-apis.md`, `docs/tasks.md`, `docs/resume.md`, `docs/t036-maplibre-vworld-sync.md`, `CHANGELOG.md`를 같은 방향으로 갱신했다.

**결정**:
- `maplibre-vworld` dependency를 건드리는 PR은 최신 `main` 또는 stable release 확인 결과를 남긴다.
- upstream에 보낼 것은 범용 VWorld/MapLibre 기능이며, 주소 지오코딩 디버그/관리 UI에만 의미가 있는 기능은 이 저장소에서 구현한다.
- SHA 갱신 후에는 `kor-travel-geo-ui`에서 `npm ci`, lint, type-check, test, build를 재검증한다.

## 2026-05-26 (T-047 등록 — 전국 적재 후 쿼리 성능 벤치마크와 튜닝 설계)

**작업**: 사용자 지시에 따라 전국 전체 적재 이후 지오코딩/역지오코딩/검색 쿼리 속도를 다수 반복 측정하고, 병목이 있으면 보조 view/materialized view까지 적극 도입하는 성능 튜닝 계획을 문서화했다. 코드는 작성하지 않았다.

**반영 상세**:
- ADR-031을 추가했다. T-047은 p50/p95/p99, timeout, buffer, plan, 동시성 결과를 운영 준비 gate로 둔다.
- `docs/t047-query-performance-tuning.md`를 추가했다. benchmark corpus, 측정 방법, 초기 latency 목표, 튜닝 루프, 최소 실험 수, 보조 view/MV 후보, 산출물 구조, 후속 PR 순서를 상세히 정리했다.
- `docs/backend-package.md`, `docs/frontend-package.md`, `docs/architecture.md`, `docs/data-model.md`, `docs/t027-fullload-plan.md`, `docs/tasks.md`, `docs/resume.md`, `README.md`, `CHANGELOG.md`를 같은 방향으로 갱신했다.

**결정**:
- 속도는 정합성 이후 별도 gate로 관리한다. 전국 DB에서 목표를 초과하는 query군은 반드시 후보 실험을 수행한다.
- 보조 view/MV는 source of truth가 아니라 master table 또는 `mv_geocode_target`에서 재생성 가능한 read-only serving accelerator로만 허용한다.
- 튜닝 PR은 변경 전/후 p95/p99, plan, buffer, full-load/MV refresh/backup 부작용을 함께 기록해야 한다.

## 2026-05-26 (T-046 등록 — 적재 완료 DB 백업/복원 설계)

**작업**: 사용자 지시에 따라 완전히 적재한 PostgreSQL/PostGIS DB를 압축 artifact로 백업하고 새 DB로 복원하는 운영 설계를 문서화했다. 코드는 작성하지 않았다.

**반영 상세**:
- ADR-030을 추가했다. 대용량 운영 기본값은 plain SQL/DDL dump가 아니라 `pg_dump -Fd --jobs` directory dump와 `tar.zst` 압축 아카이브다.
- `docs/t046-db-backup-restore.md`를 추가했다. 백업 profile, manifest, checksum, callback, 진행률 phase, 복원 안전장치, `/admin/backups` UI, 취소/실패 처리, 보안 allowlist를 상세히 정리했다.
- `docs/backend-package.md`, `docs/frontend-package.md`, `docs/architecture.md`, `docs/data-model.md`, `docs/tasks.md`, `docs/resume.md`, `docs/agent-guide.md`, `README.md`, `CHANGELOG.md`를 같은 방향으로 갱신했다.

**결정**:
- `db_backup`과 `db_restore`는 백그라운드 job으로 실행하고, 상태 조회·취소·SSE는 중립 `/v1/admin/jobs/*` 표면을 우선 사용한다.
- 백업 파일은 브라우저 로컬 경로가 아니라 서버 allowlist 하위 경로에 저장한다. UI 다운로드 링크는 완료 artifact를 로컬로 받기 위한 부가 경로다.
- 구현 검증은 전국 full-load가 아니라 대구광역시 부분 적재 DB `kor_travel_geo_t046_daegu` → `kor_travel_geo_t046_daegu_restore` backup/restore로 먼저 수행한다.

## 2026-05-26 (T-045 등록 — source set 기준월 선택과 업로드/적재 UX)

**작업**: 사용자 지시에 따라 원천 자료별 기준월이 다를 수 있음을 전제로 한 적재 UX와 API/CLI 함수 분리 설계를 문서화했다. 코드는 작성하지 않았다.

**반영 상세**:
- ADR-029를 추가했다. 원천 묶음은 단일 `yyyymm`이 아니라 `source_set.yyyymm_by_kind`로 기록하고, 혼합 기준월은 사용자 확인을 거쳐야 한다.
- `docs/t045-source-set-load-ux.md`를 추가했다. CLI 대화형 확인, 비대화형 confirmation token, `discover_load_sources()`와 `build_full_load_source_set_plan()` 함수 분리, upload set API, UI 다중 파일/DND 업로드, 업로드/적재 진행률과 취소 UX를 상세히 정리했다.
- `docs/backend-package.md`, `docs/frontend-package.md`, `docs/architecture.md`, `docs/data-model.md`, `docs/tasks.md`, `docs/resume.md`, `CHANGELOG.md`를 같은 방향으로 갱신했다.

**결정**:
- API/라이브러리는 사용자 prompt를 띄우지 않고 발견/계획/등록을 분리한다.
- CLI와 UI는 기준월 mismatch를 사용자에게 표로 보여 주고, 명시 확인 없이는 적재를 시작하지 않는다.
- 업로드는 DB 적재와 분리한다. 모든 파일 저장과 checksum/기준월 분석이 끝난 뒤에만 `full_load_batch`를 등록한다.

## 2026-05-26 (T-044 등록 — `maplibre-vworld-js` 완전 포팅)

**작업**: 사용자 지시에 따라 디버그 UI를 `maplibre-vworld-js`로 완전히 포팅하는 작업을 백로그와 ADR에 추가했다.

**반영 상세**:
- `docs/tasks.md`에 T-044를 추가했다. 범위는 `CoordinateMap.tsx`의 직접 MapLibre wiring을 upstream `VWorldMap` 또는 동등한 Hook/component로 대체하는 것이다.
- ADR-028을 추가했다. 부족한 click callback, marker 제어, `flyToOptions`, tile error hook/redaction, key 미설정 fallback, SSR-safe 사용법, 타입/패키징 문제는 `kor-travel-geo`에서 우회하지 않고 `digitie/maplibre-vworld-js`를 직접 수정한다.
- `docs/frontend-package.md`, `docs/architecture.md`, `docs/t036-maplibre-vworld-sync.md`, `docs/resume.md`, `CHANGELOG.md`를 같은 방향으로 갱신했다.

**결정**:
- T-044는 두 저장소 작업으로 본다. 필요한 upstream 보강은 `maplibre-vworld-js` PR/commit으로 남기고, 그 검증된 SHA를 `kor-travel-geo-ui` dependency로 소비한다.
- 완료 조건에는 upstream test/build와 `kor-travel-geo-ui`의 `npm ci`, lint, type-check, test, build 검증을 포함한다.

## 2026-05-26 (T-043 등록 — PR #23~#33 리뷰 audit/fixup)

**작업**: 사용자 지시에 따라 PR #23부터 최신 PR #33까지의 리뷰 코멘트를 다시 읽고 반영하는 후속 작업을 백로그에 추가했다.

**반영 상세**:
- `docs/tasks.md` 대기 목록 최상단에 T-043을 추가했다.
- 대상 범위는 PR #23~#33이다. PR #33은 먼저 main에 merge한 뒤 이 작업을 등록했다.
- 확인 표면은 `comments`, `reviews`, `latestReviews`, pull request review comments, GraphQL `reviewThreads`를 모두 포함한다.
- 완료 산출물은 `docs/postmerge-review-fixups-pr23-pr33.md`로 지정했다.
- `docs/resume.md`의 다음 작업을 T-043으로 갱신했다.

**다음 작업**: T-043을 실제로 수행할 때 PR별 코멘트/스레드 표를 만들고, 반영 가능한 변경은 후속 fixup PR로 올린다.

## 2026-05-26 (T-041 후속 — `TL_SPPN_MAKAREA` 문서 보강)

**작업**: 사용자 설명을 반영해 `TL_SPPN_MAKAREA`를 단순 overlay 후보가 아니라 국가지점번호 표기 의무지역 polygon으로 문서화했다. 코드는 작성하지 않았다.

**반영 상세**:
- `docs/t041-detail-zone-shape-layers.md`에 `TL_SPPN_MAKAREA`의 네이밍(`SPPN`, `MAKAREA`), 업무 의미, 지점번호표기 의무지역 개념, geocode/reverse geocode 활용 방식을 상세히 추가했다.
- ADR-027을 추가했다. `TL_SPPN_MAKAREA`는 `mv_geocode_target`에 union하지 않고, 후속 `tl_sppn_makarea` 별도 테이블과 `x_extension.sppn_makarea` 또는 `type='sppn_area'` 후보로 노출한다.
- `docs/data-model.md`, `docs/backend-package.md`, `docs/t030-extra-shape-sources.md`, `docs/t027-fullload-plan.md`, `docs/tasks.md`, `docs/resume.md`, `CHANGELOG.md`를 같은 방향으로 갱신했다.

**결정**:
- `TL_SPPN_MAKAREA`는 개별 국가지점번호판 point 목록이 아니라 표기 의무지역 polygon이다.
- geocode는 국가지점번호 문자열 parser/generator가 좌표를 계산한 뒤 해당 좌표가 의무지역에 속하는지 검증하는 enrichment로 사용한다.
- reverse geocode는 도로명/지번 주소 후보가 없거나 confidence가 낮은 비거주지역에서 `ST_Covers` 기반 보조 후보로 사용한다.
- 구현 후속 작업은 T-042로 등록했다.

**검증**:
- 문서 변경만 수행했다. `git diff --check`로 whitespace를 확인한다.

## 2026-05-26 (T-037 — SHP geometry 포함 대형 레이어 적재 튜닝)

**작업**: PR #31 merge 이후 `codex/t037-shp-geometry-tuning` 브랜치에서 `TL_SPBD_BULD` 직접 GDAL append 병목을 projection staging table 경로로 보강했다.

**반영 상세**:
- `src/kortravelgeo/loaders/shp/polygons_loader.py`에서 `TL_SPBD_BULD`만 `_ktg_stage_spbd_buld_polygon` staging table로 분기한다.
- staging 생성은 `accessMode="overwrite"`, `PG_USE_COPY=YES`, `SHAPE_ENCODING=CP949`, 기존 `plan.sql_statement` projection을 함께 사용한다.
- 운영 테이블 insert는 `SET LOCAL search_path = public, x_extension` 후 `INSERT ... SELECT`로 수행하고, `ST_Multi(geom)::geometry(MultiPolygon, 5179)`와 문자열 trim/NULL 정규화, 건물번호 integer cast를 명시했다.
- staging table은 시작 전과 종료 `finally`에서 모두 drop한다.
- `docs/t037-shp-geometry-tuning.md`를 추가하고 `docs/backend-package.md`, `docs/t034-shp-append-tuning.md`, `docs/t027-fullload-plan.md`, `docs/tasks.md`, `docs/resume.md`를 갱신했다.

**실제 파일 검증**:
- 세종 단일 `TL_SPBD_BULD`: 기존 append 38.36초 → projection staging 18.59초, 55,819행, source 추적 컬럼 전량 채움, staging table 없음.
- 경기도 raw staging은 원본 DBF 전체 속성을 복사해 22분 58.46초 동안 끝나지 않아 `pg_terminate_backend()`로 중단했다. 중단 지점은 GDAL feature 617,214 부근이었다.
- 경기도 projection staging: 1,649,975행, 40분 17.15초, source 추적 컬럼 전량 채움, staging table 없음.
- 세종 public CLI `ktgctl load shp ... --mode full --yyyymm 202604`: 9개 레이어 적재 성공, 1분 19.54초, `tl_spbd_buld_polygon=55,819`, `tl_sprd_intrvl=100,009`, `tl_sprd_rw=7,429`.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest tests/unit/test_shp_loader_gdal.py -q` → 17 passed.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m ruff check src/kortravelgeo/loaders/shp/polygons_loader.py tests/unit/test_shp_loader_gdal.py` → 통과.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m mypy src/kortravelgeo/loaders/shp/polygons_loader.py` → 통과.

**다음 작업**: 전체 검증 후 PR을 열어 약 20분 리뷰 대기한다. 리뷰가 없거나 반영이 끝나면 main에 merge하고 T-027 최종 실 데이터 클린 적재 검증으로 진행한다.

## 2026-05-26 (T-041 — 상세주소 동 도형/구역 추가 레이어 검토)

**작업**: PR #30 merge 이후 `codex/t041-extra-shape-layer-review` 브랜치에서 `건물군 내 상세주소 동 도형`과 `구역의 도형`을 실제 세종/경남 파일로 전자지도와 비교했다.

**반영 상세**:
- `src/kortravelgeo/loaders/shape_dbf.py`를 추가해 DBF/SHP layer summary와 key set overlap helper를 공용화했다.
- T-040 `building_shape_bundle.py`는 공용 helper를 사용하도록 정리했다.
- `src/kortravelgeo/loaders/extra_shape_layers.py`와 `scripts/compare_extra_shape_layers.py`를 추가했다.
- ADR-026을 추가했다. 상세주소 동 도형과 구역 추가 레이어는 기본 `full_load_batch`/`mv_geocode_target`에 섞지 않고, 필요 시 별도 overlay/분석 테이블로 둔다.

**실제 파일 검증**:
- 세종 상세주소 동 polygon은 40,478행이고 전자지도 `TL_SPBD_BULD` 55,819행의 부분집합이었다. `BD_MGT_SN + EQB_MAN_SN` 교집합은 40,478, detail only 0, 전자지도 only 15,341이다.
- 경남 상세주소 동 polygon은 923,702행이고 전자지도 `TL_SPBD_BULD` 1,269,029행의 부분집합이었다. 교집합은 923,702, detail only 0, 전자지도 only 345,327이다.
- 세종 `구역의 도형` 중 `TL_SCCO_CTPRVN`, `TL_SCCO_SIG`, `TL_SCCO_EMD`, `TL_SCCO_LI`, `TL_KODIS_BAS`는 전자지도와 key 기준 완전 중복이었다. 경남도 같은 결과다.
- `TL_SCCO_GEMD`는 기존 `TL_SCCO_EMD`와 key 교집합이 0건이고, `TL_SPPN_MAKAREA`는 `SIG_CD + MAKAREA_ID`가 distinct key였다.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest tests/unit/test_building_shape_bundle.py tests/unit/test_extra_shape_layers.py tests/integration/test_real_extra_shape_sources.py -q` → 11 passed, 2 skipped.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp KTG_SLOW_REAL_DATA=1 .venv/bin/python -m pytest tests/integration/test_real_extra_shape_sources.py::test_actual_detail_and_zone_gyeongnam_key_overlap_slow -q` → 1 passed in 16.74s.
- `scripts/compare_extra_shape_layers.py`로 세종 실제 파일 JSON 출력을 확인했다.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest -q` → 148 passed, 5 skipped.
- `ruff check .`, `mypy src/kortravelgeo scripts/compare_extra_shape_layers.py scripts/compare_building_shape_bundle.py`, `lint-imports`, `git diff --check` → 통과.

**다음 작업**: 전체 검증 후 PR을 열어 약 20분 리뷰 대기한다. 리뷰가 없으면 main에 merge하고 T-037 geometry 포함 SHP 대형 레이어 적재 튜닝으로 진행한다.

## 2026-05-26 (T-040 — `도로명주소 건물 도형` bundle 비교)

**작업**: PR #29 merge 이후 `codex/t040-building-shape-bundle` 브랜치에서 `도로명주소 건물 도형` bundle과 기존 전자지도 건물/출입구 레이어의 natural key overlap을 실제 파일로 비교했다.

**반영 상세**:
- `src/kortravelgeo/loaders/building_shape_bundle.py`를 추가했다. ZIP 내부 `TL_SGCO_RNADR_MST`, `TL_SPBD_ENTRC`, `TL_SPOT_CNTC`와 전자지도 `TL_SPBD_BULD`, `TL_SPBD_ENTRC`의 DBF key set을 순수 Python으로 비교한다.
- `scripts/compare_building_shape_bundle.py`를 추가해 세종/경남 비교 결과를 JSON으로 재현할 수 있게 했다.
- ADR-025를 추가했다. `도로명주소 건물 도형`은 단순 중복이 아니지만 현행 `tl_spbd_buld_polygon`/serving MV에는 섞지 않고, 후속 loader가 필요하면 `tl_roadaddr_buld_polygon`, `tl_roadaddr_buld_entrc`, `tl_roadaddr_spot_cntc` 같은 별도 테이블로 둔다.
- 세종 실제 비교는 기본 integration test로 넣고, 경남 full key scan은 `KTG_SLOW_REAL_DATA=1` 선택 테스트로 분리했다.

**실제 파일 검증**:
- 세종 address polygon key: bundle 27,792 distinct, 전자지도 `TL_SPBD_BULD` 55,819 distinct, 교집합 15,339, bundle only 12,453, 전자지도 only 40,480.
- 경남 address polygon key: bundle 656,230 distinct, 전자지도 `TL_SPBD_BULD` 1,269,029 distinct, 교집합 345,290, bundle only 310,940, 전자지도 only 923,739.
- 세종 출입구 key: bundle 28,111, 전자지도 27,787, 교집합 27,766, bundle only 345, 전자지도 only 21.
- 경남 출입구 key: bundle 661,416, 전자지도 656,133, 교집합 656,114, bundle only 5,302, 전자지도 only 19.

**검증**:
- `python -m pytest tests/unit/test_building_shape_bundle.py tests/integration/test_real_extra_shape_sources.py -q` → 7 passed, 1 skipped.
- `KTG_SLOW_REAL_DATA=1 python -m pytest tests/integration/test_real_extra_shape_sources.py::test_actual_building_shape_bundle_gyeongnam_key_overlap_slow -q` → 1 passed in 18.48s.
- `python -m pytest -q` → 144 passed, 4 skipped.
- `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` → 통과.

## 2026-05-26 (T-039 — PR 전 검증 보강)

**작업**: T-039 PR 생성 전 전체 검증을 돌리며 문서/DDL/테스트 계약을 보강했다.

**반영 상세**:
- 기본 DDL 문자열(`sql/ddl/001_schema.sql`, `infra/sql.py`)에서 `tl_roadaddr_entrc.ent_man_no`를 Alembic 0005와 동일하게 nullable로 맞췄다. 반대로 기존 `tl_locsum_entrc.ent_man_no`는 `sig_cd + ent_man_no` PK이므로 `NOT NULL`을 유지한다.
- `tests/unit/test_consistency_sql.py`는 T-039의 `serving_entrc` CTE와 `source_kind` sample을 검증하도록 갱신했다.
- `docs/backend-package.md`, `docs/t039-roadaddr-entrance-loader.md`, `README.md`에 T-039 이전 MV가 있는 DB에서는 direct 출입구 적재 뒤 `ktgctl refresh mv --swap`을 권장한다고 명시했다.

**검증**:
- `python -m pytest -q` → 141 passed, 3 skipped.
- `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `scripts/export_openapi.py --check --output openapi.json`, `git diff --check` → 통과.
- Docker PostGIS `localhost:15432`의 새 `kor_travel_geo_t039` DB에서 `tests/integration/test_optional_real_postgres_load.py` → 1 passed in 2.86s.
- `kor-travel-geo-ui`에서 `npm run lint`, `npm run type-check`, `npm run test`, `npm run build` → 통과.

## 2026-05-26 (T-039 — `도로명주소 출입구 정보` direct entrance loader)

**작업**: PR #28 merge 이후 `codex/t039-direct-entrance-loader` 브랜치에서 `RNENTDATA_2605_*.txt` direct entrance 원천을 적재하는 T-039를 구현했다.

**반영 상세**:
- `tl_roadaddr_entrc` 테이블과 Alembic `0005_t039_roadaddr_entrance_table`을 추가했다. 실제 파일에서 `ent_man_no`가 비는 행이 있어 PK는 `bd_mgt_sn` 단독으로 두고, `ent_man_no`는 nullable 원천 보존 필드로 둔다.
- `src/kortravelgeo/loaders/text/roadaddr_entrance_loader.py`를 추가했다. 디렉터리 입력 시 17개 ZIP 내부의 `RNENTDATA_*.txt` member를 직접 발견하고, 좌표 결측/`0/0` sentinel row는 skip한다.
- CLI `ktgctl load roadaddr-entrances`와 API job kind `roadaddr_entrance_load`를 추가했다.
- `mv_geocode_target` 대표 좌표 선택 순서를 `tl_roadaddr_entrc` → `tl_locsum_entrc` → `tl_navi_buld_centroid`로 바꿨다. 응답 호환성을 위해 direct entrance도 기존 `pt_source='entrance'`로 둔다.
- C3/C4/C6/C7/C8 정합성 SQL은 `tl_roadaddr_entrc`와 `tl_locsum_entrc`를 합친 대표 출입구 CTE를 사용하게 했고, C10 기준월 비교에 `tl_roadaddr_entrc`를 포함했다.

**실제 파일/DB 검증**:
- 전국 17개 ZIP을 직접 읽어 총 6,418,169행, 모든 행 19컬럼, `ent_source_cd='RM'`, `ent_detail_cd='01'`을 확인했다.
- 세종 ZIP은 원천 27,868행, distinct `bd_mgt_sn` 27,868, 빈 `ent_man_no` 9건, 유효 좌표 적재 대상 27,779행이었다.
- 경남 ZIP은 원천 657,845행, distinct `bd_mgt_sn` 657,845, 빈 `ent_man_no` 100건이었다.
- Docker PostGIS `localhost:15432`에 `kor_travel_geo_t039` DB를 만들고 선택형 실제 적재 테스트를 실행했다. 결과는 `1 passed in 2.74s`이며 세종 RNENTDATA 3행이 `tl_roadaddr_entrc`와 `load_manifest`에 반영됐고, MV의 `pt_5179`가 direct entrance 좌표를 사용함을 확인했다.
- 대상 테스트 `tests/unit/test_roadaddr_entrance_loader.py`, `tests/integration/test_real_roadaddr_entrance_files.py`, schema/batch/CLI 계약 테스트 → 29 passed.
- 대상 `ruff check`와 `mypy src/kortravelgeo` → 통과.

**다음 작업**: 전체 검증과 frontend/OpenAPI drift 확인 후 PR을 열어 20분 리뷰 대기한다.

## 2026-05-26 (T-038 — `tl_juso_parcel_link` DDL/로더 구현)

**작업**: PR #27 merge 이후 `codex/t038-parcel-link-loader` 브랜치에서 ADR-022의 보조 지번 1:N 테이블을 실제 구현했다.

**반영 상세**:
- `tl_juso_parcel_link` 테이블, 인덱스 3종, Alembic `0004_t038_parcel_link_table`을 추가했다. `bd_mgt_sn`은 `tl_juso_text` FK + `ON DELETE CASCADE`, PK는 `(bd_mgt_sn, pnu)`다.
- `src/kortravelgeo/loaders/text/parcel_link_loader.py`를 추가했다. `jibun_rnaddrkor_*` full snapshot은 기본 `TRUNCATE` 후 UPSERT하고, daily `LNBR`은 `MVM_RES_CD` mapping에 따라 UPSERT/DELETE한다.
- CLI `ktgctl load parcel-links`, `ktgctl load daily-parcel-links`를 추가했다.
- API job kind `juso_parcel_link_load`, `juso_parcel_link_delta`를 추가했고, `full_load_batch` 기본 child 순서에 `juso_text_load` 직후 `juso_parcel_link_load`를 넣었다.
- `kor-travel-geo-ui` `/admin/load` 기본 payload에도 `juso_parcel_link_load`를 추가했다.
- `daily_juso_delta`는 MST 전용으로 유지하고, 같은 ZIP의 LNBR은 `juso_parcel_link_delta`로 별도 적용한다.

**실제 파일/DB 검증**:
- 실제 `jibun_rnaddrkor_seoul.txt`를 새 iterator로 파싱해 PNU `1111012000101500000`, `1114010300100680000`을 확인했다.
- 실제 `20260401_dailyjusukrdata.zip`의 LNBR 204행을 새 iterator로 파싱하고 첫 행 PNU `4148025326100310007`, `mvmn_de=20260402`, `MVM_RES_CD=31`을 확인했다.
- Docker PostGIS `localhost:15432`에 `kor_travel_geo_t038` DB를 만들고 선택형 실제 적재 테스트를 실행했다. 결과는 `1 passed in 2.81s`이며 snapshot 2행, daily LNBR 5행이 `tl_juso_parcel_link`와 `load_manifest`에 반영됐다.
- 전체 `pytest -q` → 133 passed / 3 skipped.
- `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `scripts/export_openapi.py --check`, `git diff --check` → 통과.
- frontend `npm run lint`, `npm run type-check`, `npm run test`, `npm run build` → 통과.

**다음 작업**: PR을 열어 20분 리뷰 대기한다. 리뷰 코멘트가 있으면 최대한 반영하고, 없으면 main에 merge한 뒤 T-039로 진행한다.

## 2026-05-26 (T-030 — 별도 도형/출입구 자료 검토)

**작업**: PR #26 merge 이후 `codex/t030-extra-shape-sources` 브랜치에서 별도 도형/출입구 ZIP 4종을 실제 세종특별자치시 파일로 확인했다.

**실제 파일 확인**:
- `건물군내동도형_전체분_세종특별자치시.zip`: `TL_SGCO_RNADR_DONG` Polygon 40,478행, `TL_SPBD_ENTRC_DONG` Point 4,098행.
- `구역의도형_전체분_세종특별자치시.zip`: 기존 전자지도와 중복되는 `TL_SCCO_*`, `TL_KODIS_BAS` 외에 `TL_SCCO_GEMD` 24행, `TL_SPPN_MAKAREA` 146행이 있다.
- `건물도형_전체분_세종특별자치시.zip`: `TL_SGCO_RNADR_MST` Polygon 27,792행, `TL_SPBD_ENTRC` Point 28,111행, `TL_SPOT_CNTC` PolyLine 27,776행.
- `도로명주소출입구_전체분_세종특별자치시.zip`: `RNENTDATA_2605_36110.txt` 19컬럼 텍스트이며 direct `bd_mgt_sn`, 도로명주소 키, 출입구 관리번호, EPSG:5179 X/Y를 제공한다.

**결정**:
- 네 자료를 현재 full-load 기본 source child에는 즉시 추가하지 않는다.
- `도로명주소 출입구 정보`는 direct `bd_mgt_sn + 5179 point`라 T-039 후보로 둔다.
- `도로명주소 건물 도형`은 전자지도 `TL_SPBD_BULD` 단순 중복이 아니므로 T-040에서 bundle 비교를 진행한다.
- 상세주소 동 도형과 구역 추가 레이어는 T-041에서 디버그 UI/상세주소/품질 분석 용도를 따로 검토한다.
- ADR-023과 `docs/t030-extra-shape-sources.md`에 근거와 후속 순서를 기록했다.

**검증 진행**:
- `pytest tests/integration/test_real_extra_shape_sources.py -q` → 4 passed.
- `pytest -q` → 128 passed / 3 skipped.
- `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `scripts/export_openapi.py --check`, `git diff --check` → 통과.

**다음 작업**: 전체 검증 후 PR을 열어 20분 리뷰 대기한다.

## 2026-05-26 (T-029 — `jibun_rnaddrkor_*` 활용 결정)

**작업**: PR #25 merge 이후 `codex/t029-jibun-rnaddrkor-decision` 브랜치에서 `jibun_rnaddrkor_*`와 daily `TH_SGCO_RNADR_LNBR.TXT`의 실제 구조와 cardinality를 확인했다.

**실제 파일 확인**:
- `jibun_rnaddrkor_seoul.txt` 첫 행은 14컬럼이며, daily `LNBR`도 같은 14컬럼 구조를 쓰되 마지막 컬럼에 `MVM_RES_CD`가 들어간다.
- 전국 `jibun_rnaddrkor_*`: 1,769,370행, distinct `bd_mgt_sn` 986,309, 2개 이상 보조 지번을 가진 건물 334,789건, 한 건물 최대 545행.
- 서울 `jibun_rnaddrkor_seoul.txt`: 89,290행, distinct `bd_mgt_sn` 52,280, 2개 이상 보조 지번을 가진 건물 13,318건.
- 서울 `jibun_rnaddrkor` PNU와 `rnaddrkor` 대표 PNU 비교: 89,290행 중 89,289행이 대표 PNU와 다르고, `rnaddrkor`에서 찾지 못한 `bd_mgt_sn`은 0건이었다.
- daily `20260401` LNBR: 204행, distinct `bd_mgt_sn` 72, 2개 이상 변경 지번을 가진 건물 31건, 코드 분포 `31=74`, `63=130`.

**결정**:
- `jibun_rnaddrkor_*`와 daily `LNBR`는 `tl_juso_text.pnu`에 덮어쓰지 않는다.
- 후속 T-038에서 `tl_juso_parcel_link` 별도 1:N 테이블을 도입한다.
- `mv_geocode_target`은 계속 `bd_mgt_sn` unique를 유지하고, 보조 지번은 지번 검색 후보 확장/디버그 표시/정합성 검증에 단계적으로 연결한다.
- ADR-022와 `docs/t029-jibun-rnaddrkor-decision.md`에 근거와 테이블 초안을 기록했다.

**검증 진행**:
- `pytest tests/integration/test_real_jibun_rnaddrkor_files.py -q` → 2 passed.
- 전체 `pytest -q` → 124 passed / 3 skipped.
- `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `scripts/export_openapi.py --check`, `git diff --check` → 통과.

**다음 작업**: 전체 검증 후 PR을 열어 20분 리뷰 대기한다.

## 2026-05-26 (T-028 — 도로명주소 일변동 ZIP 로더)

**작업**: PR #24 merge 이후 `codex/t028-daily-delta-loader` 브랜치에서 `data/juso/daily/*.zip` 일변동 ZIP 로더를 구현했다.

**반영 상세**:
- `src/kortravelgeo/loaders/text/daily_juso_loader.py`를 추가했다. `AlterD.JUSUKR.*.TH_SGCO_RNADR_MST.TXT`를 읽어 `tl_juso_text`에 UPSERT/DELETE로 반영한다.
- `MVM_RES_CD`는 `Settings.mvm_res_code_actions`를 사용한다. 기본값은 `31/33=insert`, `34/35/36=update`, `63/64=delete`이며, 알 수 없는 코드는 `LoaderError`로 중단한다.
- 한 batch 안의 동일 `bd_mgt_sn`은 `mvmn_de DESC`, `source_file DESC`, `staging_seq DESC` 기준 최신 1건만 master에 반영한다.
- `TH_SGCO_RNADR_LNBR.TXT`는 현재 master table에 쓰지 않고 `unsupported_lnbr_rows`로 집계해 `load_manifest.source_set`에 남긴다. T-029에서 `jibun_rnaddrkor_*`와 함께 1:N 지번 관계 테이블 여부를 결정한다.
- member 내용이 `No Data`인 경우 컬럼 수 오류로 보지 않고 skip하며 `skipped_no_data_sources`에 기록한다.
- CLI `ktgctl load daily-juso`와 API job kind `daily_juso_delta`를 추가했고, `openapi.json` 및 `kor-travel-geo-ui/types/api.gen.ts`를 갱신했다.
- ADR-021과 `docs/t028-daily-juso-delta.md`를 추가해 MST/LNBR 분리, manifest watermark, 실제 파일 검증 수치를 문서화했다.

**실제 파일 확인**:
- `/mnt/f/dev/kor-travel-geo/data/juso/daily/20260401_dailyjusukrdata.zip`의 MST member는 422행이며 코드 분포는 `31=185`, `34=57`, `63=180`이었다.
- 같은 ZIP의 LNBR member는 204행이며 이번 구현에서는 manifest에 미지원 행 수로만 기록한다.
- `/mnt/f/dev/kor-travel-geo/data/juso/daily/20260404_dailyjusukrdata.zip`은 MST/LNBR 모두 `No Data`였다.

**검증 진행**:
- `pytest tests/unit/test_daily_juso_loader.py tests/integration/test_real_juso_text_loaders.py::test_actual_daily_juso_zip_loads_mst_rows_and_skips_no_data_members tests/unit/test_cli_contract.py -q` → 11 passed.
- `pytest tests/integration/test_real_juso_text_loaders.py -q` → 실제 NTFS `data/juso` fallback으로 5 passed.
- Docker PostGIS `localhost:15432`에 전용 DB `kor_travel_geo_t028`을 생성하고 `KTG_TEST_PG_DSN=postgresql+psycopg://addr:addr@localhost:15432/kor_travel_geo_t028 pytest tests/integration/test_optional_real_postgres_load.py -q` → 1 passed. 이 검증은 daily sample 3행 적용 뒤 `load_manifest.last_mvmn_de=20260402`, `row_count=3`, `unsupported_lnbr_rows=204`까지 확인한다.
- 대상 `ruff check`와 대상 `mypy` → 통과.
- `scripts/export_openapi.py`와 frontend `npm run gen:types` 실행.
- 전체 `pytest -q` → 122 passed / 3 skipped.
- `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `scripts/export_openapi.py --check`, `git diff --check` → 통과.
- frontend `npm run lint`, `npm run type-check`, `npm run test`, `npm run build` → 통과.

**다음 작업**: 전체 검증과 실제 PostgreSQL sample daily load를 실행한 뒤 PR을 열어 리뷰 대기한다.

## 2026-05-26 (PR #20~#22 post-merge 리뷰 반영)

**작업**: T-036 PR #23이 main에 merge된 뒤, 사용자 지시 순서대로 PR #22 → PR #21 → PR #20 리뷰 코멘트를 thread-aware 방식으로 확인했다. 세 PR 모두 merged 상태였고 conversation comment 1개씩만 있었으며 formal review와 inline review thread는 없었다.

**PR #22 반영**:
- `postload.rename_mv_next_indexes_for_conn(conn)` public helper를 추가해 benchmark script가 `_rename_mv_next_indexes` private helper를 직접 import하지 않게 했다.
- `scripts/benchmark_mv_refresh.py`에 `schema_version=2`, `metadata`(`trial_index`, `cache_warm_hint`, `notes`, active session 수, wait event snapshot)를 추가했다.
- `_optional_int()`는 `ProgrammingError`만 잡고 rollback한 뒤 `None`을 반환한다.
- benchmark와 production `shadow_swap_mv()`의 `ANALYZE` transaction에도 `SET LOCAL lock_timeout = '2s'`를 적용했다.
- `docs/data-model.md` shadow swap 예시는 실제 `idx_mv_next_*` → `idx_mv_*` index rename 단계를 보여주도록 보강했다.

**PR #21 반영**:
- `TL_SPRD_INTRVL` COPY row를 `RoadIntervalRow` dataclass로 묶고, `ROAD_INTERVAL_COPY_COLUMNS`와 tuple shape를 같은 코드 표면에 둔다.
- CP949 decode 실패와 truncated record 오류 메시지에 파일, record, field, byte size 문맥을 포함한다.
- psycopg COPY connection은 `autocommit=False`를 명시하고 explicit commit 의도를 주석으로 남겼다.
- deleted record skip, CP949 decode error, truncated record error 단위 테스트를 추가했다.

**PR #20 반영**:
- `scripts/fullload_test.sh`에 DDL, juso, locsum, navi, SHP, link, MV, total timer를 추가했다.
- `docs/t033-full-load-revalidation.md`에 SHP 시간 출처, 단발 측정 한계, C10 `OK 0` 의미, `tl_navi_entrc` 원천 cross-check 필요성을 명시했다.
- `TL_SPBD_BULD` 등 geometry 포함 대형 SHP 튜닝을 T-037 후보로 등록했다.

**검증 진행**:
- `pytest tests/unit/test_mv_refresh_benchmark.py tests/unit/test_postload_mv.py -q` → 8 passed.
- `pytest tests/unit/test_shp_loader_gdal.py -q` → 16 passed.
- 대상 `ruff check` → 통과.
- 전체 `pytest -q` → 113 passed / 7 skipped.
- `ruff check .`, `mypy src/kortravelgeo scripts/benchmark_mv_refresh.py`, `lint-imports`, `bash -n scripts/fullload_test.sh`, `git diff --check` → 통과.

**다음 작업**: PR을 열어 20분 리뷰 대기 후, 코멘트가 있으면 반영하고 없으면 main에 merge한다.

## 2026-05-26 (T-036 — `maplibre-vworld-js` main 동기화)

**작업**: PR #22 merge 이후 `codex/t036-maplibre-vworld-sync` 브랜치에서 `kor-travel-geo-ui`의 `maplibre-vworld` dependency를 `digitie/maplibre-vworld-js` 최신 main commit `c91c9f304669ce3f5fc4915f21186b23731d5816`로 갱신했다.

**반영 상세**:
- `kor-travel-geo-ui/package.json`과 lockfile의 `maplibre-vworld` GitHub SHA를 `11321fe8b8f4da849ee5c24ba18a27206a55e26e`에서 `c91c9f304669ce3f5fc4915f21186b23731d5816`로 올렸다. CI에서 SSH key 없이 설치되어야 하므로 dependency와 `resolved`는 모두 `git+https`를 유지한다.
- 최신 upstream은 `redactVWorldTileUrl()`가 아니라 `redactVWorldUrl()`를 export하고, redaction 표기는 `[redacted]` 대신 `***`를 사용한다.
- `kor-travel-geo-ui/lib/vworld.ts`는 `redactVWorldUrl as redactVWorldTileUrl` alias를 둬 기존 `CoordinateMap` import 계약을 유지한다.
- VWorld helper 테스트는 최신 upstream redaction 표기 `***`를 검증하도록 갱신했다.
- `docs/t036-maplibre-vworld-sync.md`에 upstream 확인 SHA, API 변경, WSL Linux Node 검증 명령, 남은 작업 순서를 기록했다.

**검증**:
- `PATH=/home/digitie/.cache/parking-radar-node-v22.15.0/bin:$PATH npm ci --ignore-scripts` → 통과. 기존 moderate advisory 7건은 유지.
- `PATH=/home/digitie/.cache/parking-radar-node-v22.15.0/bin:$PATH npm run lint` → 통과.
- `PATH=/home/digitie/.cache/parking-radar-node-v22.15.0/bin:$PATH npm run type-check` → 통과.
- `PATH=/home/digitie/.cache/parking-radar-node-v22.15.0/bin:$PATH npm run test` → 7 files / 22 tests 통과.
- `PATH=/home/digitie/.cache/parking-radar-node-v22.15.0/bin:$PATH npm run build` → 통과.

**다음 작업**: PR을 열어 20분 리뷰 대기 후 코멘트가 없거나 반영 완료되면 main에 merge한다. 이후 사용자 지시대로 PR #22, PR #21, PR #20 순서로 신규 리뷰 코멘트를 확인하고 반영 가능한 항목을 처리한다.

## 2026-05-26 (T-035 — MV refresh/swap 벤치마크)

**작업**: PR #21 merge 이후 `codex/t035-mv-refresh-benchmark` 브랜치에서 `mv_geocode_target` 갱신 전략을 실제 전국 DB `kor_travel_geo_t033`에서 비교했다. 재현 가능한 계측을 위해 `scripts/benchmark_mv_refresh.py`를 추가하고, `CONCURRENTLY`와 shadow swap의 phase별 시간, temp file/byte 증가, index 크기를 JSON으로 남겼다.

**실행 환경**:
- Docker PostGIS: `kor-travel-geo-t027-db-1`, `localhost:15432`, DB `kor_travel_geo_t033`.
- 데이터 상태: T-033 전국 full-load 결과, `mv_geocode_target=6,416,637`, DB size 약 26GB.
- 시스템: WSL2 Linux `6.6.87.2-microsoft-standard-WSL2`, 16 logical cores, RAM 29GiB, 실행 시 available 약 27GiB.
- artifact: `artifacts/t035-mv-refresh-20260526_045339/` (git ignore).

**측정 결과**:
- `CONCURRENTLY`: `/usr/bin/time` wall clock 1분 49.64초. phase는 `refresh_concurrently=106.68초`, `analyze=4.96초`. temp는 +91 files, +12,309,605,099 bytes. 실행 중 `BufFileWrite` I/O wait가 관측됐다.
- `swap`: `/usr/bin/time` wall clock 2분 16.28초. `rebuild.create_next=68.79초`, index build 합계 약 63.29초, `swap.analyze_live=4.89초`. temp는 +44 files, +9,150,995,144 bytes.
- swap의 rename/index rename 구간(`drop_old_pre`, `rename_live_to_old`, `rename_next_to_live`, `drop_old_post`, `rename_indexes`) 합계는 약 0.016초였다.

**반영 상세**:
- `scripts/benchmark_mv_refresh.py`는 `--strategy concurrent|swap`와 `--output`을 받아 phase별 JSON을 출력한다.
- `postload.build_mv_next_sql()`을 공개 helper로 분리해 실제 swap SQL과 benchmark script가 같은 SQL 생성 경로를 공유한다.
- 기존 `shadow_swap_mv()`가 rename/drop 이후 `ANALYZE`까지 같은 transaction에서 실행하던 점을 확인하고, rename transaction과 `ANALYZE` transaction을 분리했다. 이로써 swap lock-sensitive 구간에 약 4.9초짜리 통계 갱신을 포함하지 않는다.
- 최종 검증에서 `mv_geocode_target_next`, `mv_geocode_target_old`는 남지 않았고, 운영 index 이름은 `idx_mv_*`로 정상 정규화됐다.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest tests/unit/test_mv_refresh_benchmark.py tests/unit/test_postload_mv.py -q` → 8 passed.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m ruff check scripts/benchmark_mv_refresh.py tests/unit/test_mv_refresh_benchmark.py tests/unit/test_postload_mv.py src/kortravelgeo/loaders/postload.py` → 통과.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m mypy scripts/benchmark_mv_refresh.py src/kortravelgeo/loaders/postload.py` → 통과.

**다음 작업**: PR을 열어 20분 리뷰 대기 후 코멘트가 없거나 반영 완료되면 main에 merge한다. 이후 T-036에서 `maplibre-vworld-js` upstream main과 UI dependency를 동기화한다.

## 2026-05-26 (T-034 — SHP append 병목 튜닝)

**작업**: PR #20 merge 이후 `codex/t034-shp-append-tuning` 브랜치에서 T-033의 최우선 병목이었던 `TL_SPRD_INTRVL` 적재 경로를 보강했다. geometry가 없는 DBF 속성 레이어는 GDAL `VectorTranslate` append를 우회해 직접 DBF scan + `psycopg COPY`로 적재하도록 분기했다.

**실행 환경**:
- Docker PostGIS: `kor-travel-geo-t027-db-1`, `localhost:15432`.
- 데이터: ext4 mirror `/home/digitie/kor-travel-geo-data/juso/도로명주소 전자지도`.
- 시스템: WSL2 Linux `6.6.87.2-microsoft-standard-WSL2`, 16 logical cores, RAM 29GiB, 실행 시 available 약 27GiB.
- 디스크: ext4 `/dev/sdd` 1007G 중 758G available, NTFS `/mnt/f` 932G 중 267G available.

**반영 상세**:
- `polygons_loader._load_plans_sync()`에서 `TL_SPRD_INTRVL`만 `_copy_road_interval_dbf()`로 라우팅한다.
- DBF parser는 `SIG_CD`, `RDS_MAN_NO`, `BSI_INT_SN`, `ODD_BSI_MN`, `EVE_BSI_MN`만 추출하고, 기존 추적 컬럼 `source_file`, `source_yyyymm`을 유지한다.
- 도형 레이어(`TL_SPBD_BULD`, `TL_SPRD_RW`, 행정경계 등)는 기존 GDAL 경로를 그대로 사용한다.
- synthetic DBF unit test를 추가해 필드 순서, 숫자 필드 공백 trim, 빈 값 `None` 처리, COPY row projection을 고정했다.

**측정 결과**:
- 세종 `TL_SPRD_INTRVL` 100,009행 단일 레이어: 기존 GDAL 경로 36.12초 → 새 COPY 경로 1.59초.
- 경기도 `TL_SPRD_INTRVL` 2,677,715행 단일 레이어: 새 COPY 경로 15.88초. T-033 관찰상 기존 경기도 레이어는 약 24분 이상이었다.
- 세종 9개 SHP 레이어 전체 CLI 적재: 31.69초, `tl_sprd_intrvl=100,009`, `tl_spbd_buld_polygon=55,819`, `tl_sprd_rw=7,429`.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest tests/unit/test_shp_loader_gdal.py -q` → 12 passed.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m ruff check src/kortravelgeo/loaders/shp/polygons_loader.py tests/unit/test_shp_loader_gdal.py` → 통과.
- 실제 Docker DB `kor_travel_geo_t034_before`, `kor_travel_geo_t034_after`, `kor_travel_geo_t034_sejong`에서 기준선/개선 후/9개 레이어 전체 적재를 확인했다.

**다음 작업**: PR을 열어 20분 리뷰 대기 후 코멘트가 없거나 반영 완료되면 main에 merge한다. 이후 T-035에서 MV refresh/swap benchmark를 진행한다. `TL_SPBD_BULD` GDAL append 병목은 도형 포함 대형 레이어라 이번 PR에서는 유지하고, 별도 튜닝 후보로 남긴다.

## 2026-05-26 (T-033 — 전국 full-load 성능 재검증)

**작업**: PR #19 merge 이후 `codex/t033-full-load-revalidation` 브랜치에서 빈 Docker DB `kor_travel_geo_t033`를 만들고 실제 전국 `data/juso` full-load를 다시 실행했다. 사용자 지시에 따라 로그와 시스템 상태를 상세히 남기고, T-034/T-035 튜닝 전 기준선으로 문서화했다.

**실행 환경**:
- Docker PostGIS: `kor-travel-geo-t027-db-1`, `localhost:15432`, DB `kor_travel_geo_t033`.
- 데이터: ext4 mirror `/home/digitie/kor-travel-geo-data`, 원본 `/mnt/f/dev/kor-travel-geo/data/juso`.
- 로그: `artifacts/t033-full-load-20260525_224643/` (git ignore).

**결과**:
- full-load 전체 wall clock 4시간 8분 2초, 최대 RSS 187,964KB, exit status 0.
- 텍스트 3종은 1,098초에 완료했다. `tl_juso_text=6,416,637`, `tl_locsum_entrc=6,405,091`, `tl_navi_buld_centroid=10,687,317`, `tl_navi_entrc=12,830`.
- SHP 17개 시도 × 9개 레이어 총 153 layers를 완료했다. `tl_sprd_intrvl=16,993,167`, `tl_sprd_rw=1,482,679`, `tl_spbd_buld_polygon=10,687,732`.
- `resolve_text_geometry_links()`는 약 2분 32초, `refresh mv --swap`은 약 2분 28초에 완료했다. `mv_geocode_target=6,416,637`.
- Smoke test는 geocode/reverse/search/zipcode 모두 `OK`.
- C1~C10 정합성은 `severity_max=ERROR`로 완료했다. 기존 실제 데이터 품질 이슈인 C2 34,699건, C4 over_500m 16건, C6 803건, C7 6,817건이 재현됐다.
- C2/C4/C6/C7 data-quality CSV 8개를 1분 20.41초에 export했다.

**관찰**:
- `TL_SPRD_INTRVL`은 geometry 없는 interval 테이블인데도 GDAL `VectorTranslate` 경로에서 `INSERT INTO "tl_sprd_intrvl" ... VALUES ...`로 관측됐다. 경기도 interval 단일 레이어가 약 24분 이상 걸려 T-034의 최우선 튜닝 대상이다.
- `TL_SPBD_BULD`도 batch INSERT 형태로 관측됐다. geometry 포함 대형 레이어라 비용은 예상되지만 COPY 적용 여부 확인이 필요하다.
- SHP 적재 중 DB CPU는 대체로 30~50%, 메모리는 4~9GiB 수준이었다. C4/C5 정합성 검증에서는 메모리가 약 14GiB까지 올라갔다.
- `TL_SPRD_RW`, `TL_SPBD_BULD`, 일부 행정경계 SHP에서 winding order 자동 보정 경고가 반복됐지만 적재는 계속 진행됐다.

**다음 작업**: PR #20으로 T-033 문서 PR을 열고 20분 리뷰 대기 후, 코멘트 반영 또는 무코멘트면 main에 merge한다. 이후 T-034에서 `TL_SPRD_INTRVL` 전용 COPY 로더 또는 GDAL 옵션 분리 튜닝을 진행한다.

## 2026-05-25 (PR #19 리뷰 반영 — T-032 머지 전 보강)

**작업**: PR #19 formal review를 확인하고 머지 권장 조건(M1, M3+L1, L9)과 즉시 처리 가능한 Low 항목을 반영했다.

**반영 상세**:
- `export_data_quality_samples()`는 prepare temp table 생성과 export query를 명시적 `async with conn.begin()` 안에서 실행한다. DB transaction 뒤에 CSV를 쓰도록 해 `ON COMMIT DROP` temp table 계약과 lock 시간을 분리했다.
- `data_quality`의 로컬 SQL splitter를 제거하고 `infra.sql.iter_sql_statements()`로 통합했다. 공용 splitter는 string literal, quoted identifier, comment, dollar quote 안의 세미콜론을 보존한다.
- `resolve_text_geometry_links()`는 기본 30분 transaction-local timeout 의도를 docstring으로 설명하고, `statement_timeout_ms=None`이면 caller/session timeout을 유지하도록 열어뒀다.
- `load_shp_polygons(analyze=...)` docstring을 추가하고, `_analyze_target_tables()`는 테이블마다 별도 transaction으로 `ANALYZE`를 실행한다. 대상 테이블 dedup은 `_unique_target_tables()` helper로 의도를 고정했다.
- `docs/tasks.md`에 T-033(전국 full-load 재검증), T-034(SHP GDAL append 병목 튜닝), T-035(MV refresh/swap 벤치마크)를 추가했다.
- Alembic `0003_t032_performance_indexes.py`에는 대용량 운영 DB에서 일반 `CREATE INDEX`를 점검 창에 적용해야 한다는 주석을 남겼다.

**검증**: 리뷰 반영 뒤 대상 단위 테스트 41개 통과, 전체 `pytest -q` 104 passed / 7 skipped, `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` 모두 통과했다.

## 2026-05-25 (T-032 — 세종·경남 축소 검증 1회)

**작업**: 사용자 지시에 따라 반복 횟수를 1회로 낮추고, 세종특별시·경상남도 축소 데이터만 실제 Docker DB(`kor_travel_geo_t032`)에 적재했다. 전국 full test와 반복 trial은 수행하지 않았다.

**결과**:
- `load all-sidos --no-refresh --allow-consistency-error`는 SHP 18개 layer 적재까지 완료했으나 `resolve_text_geometry_links()` 첫 UPDATE가 기본 5초 `statement_timeout`에 걸려 실패했다. 경과 2시간 1분 13초, 최대 RSS 163,672KB.
- 실패를 반영해 `resolve_text_geometry_links()`에 transaction-local 30분 timeout을 추가했다.
- 같은 DB에서 후처리만 재실행해 28.53초, 최대 RSS 77,156KB로 성공했다.
- C4/C6/C7 data-quality export는 11.25초, 최대 RSS 79,884KB로 CSV 6개를 생성했다.
- C4/C6/C7 정합성은 14.88초, 최대 RSS 80,204KB로 완료했다. `severity_max=ERROR`이며 C4 213건(`over_500m=2`), C6 77건, C7 851건이다.

**관찰**: 두 시도 축소 검증에서도 `TL_SPRD_INTRVL` 1,960,217행, `TL_SPBD_BULD` 1,324,177행 append가 전체 시간을 지배했다. GDAL `PG_USE_COPY=YES` 설정에도 `pg_stat_activity`에서는 일부 구간이 INSERT 형태로 관측되어, 후속 PR에서 GDAL COPY 강제 여부와 `TL_SPRD_INTRVL` 전용 loader를 다시 검토한다.

**검증**: 대상 단위 테스트 38개, 전체 `pytest -q` 101 passed / 7 skipped, `ruff check .`, `mypy src/kortravelgeo`, `lint-imports`, `git diff --check` 모두 통과했다.

## 2026-05-25 (T-032 — 성능 튜닝 범위 축소)

**작업**: PR #18 merge 이후 T-032를 시작했다. 사용자 지시에 따라 성능 튜닝 반복 기준은 기존 "10회 이상"에서 "세종특별시·경상남도 축소 데이터 1회 검증"으로 낮췄다. 전체 전국 full test와 반복 trial은 후속 안정화 단계로 미룬다.

**구현 방향**:
- C4 data-quality export는 nearest polygon 거리 계산을 `_ktg_dq_c4_distances` 임시 테이블로 한 번 만들고, sample CSV와 bucket CSV가 같은 결과를 재사용하도록 바꾼다.
- C6/C7 data-quality export는 polygon mismatch 결과를 case별 임시 violation 테이블로 한 번 만들고, sample CSV와 region summary CSV가 같은 결과를 재사용하도록 바꾼다.
- C4/C6/C7 정합성 SQL은 PostgreSQL planner가 고비용 CTE를 중복 평가하지 않도록 `MATERIALIZED` CTE를 명시한다.
- `load shp-all` 및 `load all-sidos --shp-root`는 여러 시도 SHP를 연속 적재할 때 각 시도마다 통계를 갱신하지 않고 마지막 시도 뒤 1회만 `ANALYZE`한다.

**검증 계획**: `kor_travel_geo_t032` Docker DB에서 세종특별자치시·경상남도 데이터 1회만 적재/검증한다. 현재 실행 중이며, 완료 결과와 경과 시간은 이 항목 또는 후속 항목에 이어 적는다.

## 2026-05-25 (PR #18 rebase — VWorld debug helper sync)

**작업**: 사용자 지시에 따라 T-032 성능 튜닝 전에 PR #18을 먼저 처리했다. PR #17이 main에 merge되어 `CHANGELOG.md`, `docs/journal.md`, `docs/resume.md`에서 충돌이 발생했으며, PR #17 데이터 품질 기록과 PR #18 VWorld sync 기록을 모두 보존하는 방식으로 rebase했다.

**검증**:
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm ci --ignore-scripts` → 통과. high 기준 취약점 없음, moderate 7건은 기존 Next/PostCSS 및 Vitest/Vite 경로 잔여.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run lint` → 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run type-check` → 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run test` → 7 files / 22 tests 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run build` → 통과.
- `git diff --check` → 통과.

**다음 작업**: PR #18을 푸시하고 PR 본문/코멘트를 갱신한다. PR #18 안정화 후 별도 T-032 성능 튜닝 PR을 시작한다.

## 2026-05-25 (PR #17/T-031 — 데이터 품질 export와 실제 DB 검증)

**작업**: PR #16 merge 확인 후 PR #17을 최신 `main` 위로 rebase했다. 충돌은 `docs/journal.md`, `docs/resume.md`에서만 발생했고, T-031 기록과 PR #15/VWorld 기록을 모두 보존하는 방식으로 해결했다.

**구현 상세**:
- `src/kortravelgeo/loaders/data_quality.py`를 추가했다. C2/C4/C6/C7 후속 분석용 CSV 8종(`c2_samples`, `c2_missing_key_summary`, `c4_distance_samples`, `c4_distance_buckets`, `c6/c7 samples`, `c6/c7 region_summary`)을 같은 SQL로 재현할 수 있다.
- `ktgctl validate data-quality-samples` CLI를 추가했다. `--cases C2,C4,C6,C7`, `--limit`, `--output-dir`로 산출 범위를 제어한다.
- SHP 보조 로더가 GDAL `SQLStatement` projection에 `source_file=<시도>/<시군구코드>/<레이어>.shp`와 `source_yyyymm`을 넣도록 보강했다. 기존 T-027 DB는 재적재 전이라 polygon `source_file`이 NULL이지만, 이후 재적재분부터 원천 파일 역추적이 가능하다.
- C4 sample CSV에는 출입구 좌표, 가장 가까운 polygon 대표점 좌표, `delta_lon`, `delta_lat`를 함께 넣어 500m+ 이상치의 좌표계/원천 오류 패턴을 빠르게 볼 수 있게 했다.

**실제 검증**:
- Docker DB: `kor-travel-geo-t027-db-1`, `localhost:15432`.
- `ktgctl validate data-quality-samples --cases C2,C4,C6,C7 --limit 5` → CSV 8개 생성, 2분 52.45초, 최대 RSS 79,956KB.
- `ktgctl validate data-quality-samples --cases C4 --limit 20` → C4 CSV 2개 생성, 2분 22.90초, 최대 RSS 80,008KB.
- `delta_lon`/`delta_lat` 컬럼 추가 후 `ktgctl validate data-quality-samples --cases C4 --limit 3` → 2분 18.48초, 최대 RSS 80,124KB. 상위 3건의 `delta_lon`은 각각 약 `1.9998~1.9999`도였다.
- C2 `missing_resolve_key` 581건은 모두 `rds_sig_cd` 결측으로 확인했다. 기존 DB는 PR #17 이전 적재분이라 SHP `source_file`도 NULL이다.
- C4 bucket은 `0~50=2,887,827`, `50~100=2,847`, `100~500=552`, `500+=16`이었다. 500m+ 상위 7건은 출입구 경도만 polygon보다 약 `+2.0`도 동쪽으로 튄 패턴이라, 다음 지도 overlay와 원천 row 확인 대상으로 분리한다.
- C6 상위 region은 `54002=49`, `48700=23`, `54004=15`; C7 상위 region은 `48121103=216`, `28260101=167`, `41273104=165`였다.

**검증 명령**:
- `pytest tests/unit/test_data_quality_exports.py tests/unit/test_shp_loader_gdal.py tests/unit/test_cli_contract.py -q` → 21 passed.
- `ruff check` 대상 파일 묶음 → 통과.

**다음 작업**: PR #17에 푸시하고 리뷰 요청한다. 안정화 후 별도 T-032 PR에서 C4/C6/C7 export 중복 스캔 제거와 full-load/postload/MV swap 속도 튜닝을 10회 이상 trial and error로 기록한다.

## 2026-05-25 (T-031 데이터 품질 후속 PR 분리)

**작업**: PR #14가 close 예정이므로, 추가 TODO를 PR #14에 계속 쌓지 않고 별도 후속 PR에서 다룰 수 있도록 T-031 문서를 추가했다.

**반영 상세**:
- `docs/t027-data-quality-followup.md`를 추가해 C2/C4/C6/C7 잔여 `ERROR`의 현재 수치, 분석 원칙, sample 산출물, 지도 확인, 원천 파일 역추적 순서를 정의했다.
- `docs/tasks.md`에 T-031을 추가하고, `docs/resume.md`의 다음 작업을 후속 PR 기준으로 바꿨다.
- `CHANGELOG.md`에 후속 분석 문서 추가를 기록했다.

**다음 작업**: T-031 PR에서는 sample 추출 SQL, 지도 확인 경로, `source_file` 추적성 보강 전략을 구현하고 실제 산출물 요약을 PR 본문에 첨부한다.

## 2026-05-25 (후속 PR — VWorld debug 동작 upstream sync)

**작업**: `maplibre-vworld-js` PR #9를 먼저 열어 `VWorldMap`의 click/error/flyTo hook과 VWorld tile error/redaction helper를 추가했다. 이어 `kor-travel-geo-ui` 후속 브랜치에서 upstream commit `11321fe`로 dependency를 동기화하고, 디버그 UI의 tile error 분류와 URL redaction을 upstream helper로 교체했다.

**구현 상세**:
- `maplibre-vworld` dependency를 `git+https://github.com/digitie/maplibre-vworld-js.git#11321fe`로 갱신했다. lockfile의 `resolved`도 SSH가 아니라 HTTPS를 유지한다.
- `kor-travel-geo-ui/lib/vworld.ts`에서 `isVWorldTileError()`와 `redactVWorldTileUrl()`를 재수출한다.
- `components/vworld/CoordinateMap.tsx`는 로컬 `isTransientTileError()`/`redactVWorldTileUrl()` 중복 구현을 제거하고 upstream helper를 사용한다. key 미설정 fallback, overlay 임계치, marker 즉시 이동, SSR dynamic wrapper는 기존 UI 계약대로 유지한다.
- VWorld helper 단위 테스트에 tile error 분류와 key redaction 검증을 추가했다.

**검증**:
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm ci --ignore-scripts` → 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run lint` → 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run type-check` → 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run test` → 7 files / 22 tests 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run build` → 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm audit --audit-level=high` → high 기준 통과. 잔여 advisory는 Next/PostCSS와 Vitest/Vite 경로의 moderate 7건이다.
- `git diff --check` → 통과.

## 2026-05-25 (PR #15 리베이스 — maplibre-vworld package 소비)

**작업**: PR #14가 main에 merge된 뒤 `codex/maplibre-vworld-ui`를 최신 `main` 위로 rebase했다. 이후 upstream `digitie/maplibre-vworld-js` main commit `a5b3c65`를 확인하고, `kor-travel-geo-ui`가 VWorld helper/CSS를 실제 `maplibre-vworld` package에서 소비하도록 갱신했다.

**구현 상세**:
- `maplibre-vworld` dependency를 `git+https://github.com/digitie/maplibre-vworld-js.git#a5b3c65`로 고정했다. CI에서 SSH key 없이 설치되어야 하므로 package-lock의 `resolved`도 `git+https`로 유지했다.
- `kor-travel-geo-ui/lib/vworld.ts`는 로컬 구현을 제거하고 `getVWorldTileUrl()`, `getVWorldStyle()`, `getVWorldMaxZoom()`, `VWorldLayerType`를 upstream package에서 재수출한다.
- 전역 CSS는 `maplibre-vworld/style.css`를 import한다. 이 package export가 MapLibre GL 기본 CSS와 package CSS를 함께 제공한다.
- upstream style source id가 `vworld-${layerType}`이고 `Hybrid`는 `vworld-satellite`와 `vworld-Hybrid`를 함께 쓰므로, tile error source 판별을 `vworld` prefix 기준으로 바꿨다.
- Vitest/jsdom에서 upstream bundle이 `maplibre-gl` worker URL과 React `require()` 경로를 건드리는 문제를 테스트 setup shim으로 보정했다. 이 현상은 후속 `maplibre-vworld-js` 정합화 PR에서 upstream 테스트/번들 개선 후보로 추적한다.

**문서화**:
- ADR-020, `docs/frontend-package.md`, `docs/external-apis.md`, `docs/architecture.md`, README, changelog, `docs/resume.md`를 최신 package 소비 상태로 갱신했다.
- `VWorldMap` 컴포넌트 전체 대체는 이번 PR에 넣지 않고 후속 PR로 분리했다. 후속 PR은 click callback, marker 제어, tile error hook/redaction, key 미설정 fallback, SSR-safe wrapper를 `kor-travel-geo-ui`와 `maplibre-vworld-js` 사이에서 맞추는 작업이다.

**검증**:
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm ci --ignore-scripts` → 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run lint` → 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run type-check` → 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run test` → 7 files / 20 tests 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm run build` → 통과.
- `cd kor-travel-geo-ui && PATH=/tmp/node-v20.19.5-linux-x64/bin:$PATH npm audit --audit-level=high` → high 기준 통과. 잔여 advisory는 Next/PostCSS와 Vitest/Vite 경로의 moderate 7건이다.
- `git diff --check` → 통과.

## 2026-05-25 (PR #15 리뷰 보강 — VWorld MapLibre 안정화)

**작업**: PR #15 리뷰의 merge condition을 반영했다. 디버그 UI는 VWorld WMTS + MapLibre GL JS 방향을 유지하되, upstream package가 안정화되기 전까지 `maplibre-vworld` GitHub 의존성을 UI 패키지 graph에 올리지 않는 정책으로 정리했다.

**구현 상세**:
- `maplibre-vworld` 미사용 GitHub 의존성을 `kor-travel-geo-ui/package.json`과 lockfile에서 제거했다. upstream 보강은 별도 PR로 진행하고, 안정 태그 또는 SHA에서 install/build가 검증된 뒤 다시 도입한다.
- `components/vworld/LazyCoordinateMap.tsx`를 추가해 `CoordinateMap`을 `next/dynamic(..., { ssr: false })`로 지연 로딩한다. `/debug/geocode`, `/debug/reverse`는 이 wrapper만 import한다.
- `CoordinateMap.tsx`에서 VWorld tile fetch 오류를 transient로 분리했다. tile URL은 key가 드러나지 않도록 redaction한 뒤 경고 로그만 남기고, 누적 임계치 이상이거나 tile 외 오류일 때만 overlay를 표시한다.
- `lib/vworld.ts`에 레이어별 `maxZoom`을 추가했다. `Base`/`gray`/`midnight`는 z19, `Hybrid`/`Satellite`는 z18로 제한한다. attribution 표기도 `공간정보 오픈플랫폼 브이월드`로 보정했다.
- marker 위치 갱신 시 `flyTo({ animate: false, duration: 0 })`를 사용해 지도 클릭 후 불필요한 애니메이션 되튐을 줄였다.

**문서화**:
- ADR-020, `docs/frontend-package.md`, `docs/external-apis.md`, `docs/resume.md`, changelog에 dependency 미선언 정책, dynamic import, tile error 처리, zoom 한계, CSP/key 제한 주의사항을 명시했다.
- PR 리뷰를 놓치지 않도록 `docs/resume.md`의 알려진 함정에 conversation comment와 formal review를 모두 확인하는 루틴을 추가했다.

**검증**:
- `cd kor-travel-geo-ui && npm run lint` → 통과.
- `cd kor-travel-geo-ui && npm run type-check` → 통과.
- `cd kor-travel-geo-ui && npm run test` → 7 files / 18 tests 통과. `CoordinateMap` fallback과 dynamic loading skeleton 테스트를 포함한다.
- `cd kor-travel-geo-ui && npm ci --ignore-scripts` → 통과. `maplibre-vworld` GitHub dependency 없이 cold install을 확인했다.
- `cd kor-travel-geo-ui && npm run build` → 통과. `/debug/geocode`, `/debug/reverse`가 static route로 생성되고 지도 bundle은 dynamic import 경로로 분리된다.
- `cd kor-travel-geo-ui && npm audit --omit=dev --audit-level=high && npm audit --audit-level=high` → high 기준 통과. Next.js/Vitest 경로의 moderate advisory는 잔여다.
- `cd kor-travel-geo-ui && npm run dev -- --hostname 127.0.0.1 --port 3001` 후 `HEAD /debug/reverse` → 200 OK. 서버 렌더 단계에서는 skeleton이 표시되고 지도 bundle은 클라이언트 chunk로 분리됨을 HTML에서 확인했다.

## 2026-05-25 (디버그 UI 지도 VWorld/MapLibre 전환)

**작업**: 사용자 지시에 따라 `kor-travel-geo-ui`의 디버그 지도 방향을 Kakao Maps SDK에서 VWorld WMTS + MapLibre GL JS로 전환했다. 실제 VWorld API key는 저장소에 기록하지 않고, `.env.local`의 `NEXT_PUBLIC_VWORLD_API_KEY`로만 주입하는 정책을 유지했다.

**구현 상세**:
- `react-kakao-maps-sdk` 의존성을 제거하고, 직접 사용하는 `maplibre-gl`을 명시 의존성으로 추가했다.
- `components/kakao/CoordinateMap.tsx`를 `components/vworld/CoordinateMap.tsx`로 교체했다. 지도 click은 기존과 동일하게 `(lon, lat)` 순서로 callback을 호출하고, marker도 EPSG:4326 좌표를 그대로 사용한다.
- `lib/vworld.ts`에 VWorld WMTS tile URL과 MapLibre raster style helper를 추가했다. `Base`/`gray`/`midnight`/`Hybrid`는 `png`, `Satellite`는 `jpeg` 타일을 사용한다.
- `NEXT_PUBLIC_VWORLD_API_KEY`가 없거나 지도 로딩에 실패하면 기존처럼 같은 크기의 좌표 fallback preview를 보여 준다.

**문서화**:
- ADR-020을 추가했다. 디버그 UI 지도는 VWorld WMTS + MapLibre를 기준으로 하고, `digitie/maplibre-vworld-js`의 패키징·타입·Next.js 호환 문제가 나오면 해당 저장소도 적극 수정 대상에 포함한다고 명시했다.
- `docs/frontend-package.md`, `docs/external-apis.md`, `docs/architecture.md`, `README.md`, `docs/resume.md` 등에 VWorld 지도 환경변수와 upstream 보강 원칙을 반영했다.

**검증**:
- `cd kor-travel-geo-ui && npm run lint` → 통과.
- `cd kor-travel-geo-ui && npm run type-check` → 통과.
- `cd kor-travel-geo-ui && npm run test` → 6 files / 15 tests 통과. VWorld WMTS helper 단위 테스트를 포함한다.
- `cd kor-travel-geo-ui && npm ci --ignore-scripts && npm run build` → 통과. HTTPS Git dependency lockfile 재현성을 확인했다.
- `cd kor-travel-geo-ui && npm audit --omit=dev --audit-level=high && npm audit --audit-level=high` → high 기준 통과. Next.js/Vitest 경로의 moderate advisory는 잔여.
- `NEXT_PUBLIC_VWORLD_API_KEY=<local only> npm run dev -- --hostname 127.0.0.1 --port 3001` 후 `HEAD /debug/reverse` → 200 OK.

## 2026-05-25 (PR #14 추가 리뷰 반영 — L1~L6, C2/C4/C6/C7 재검토)

**작업**: PR #14의 최종 리뷰 body와 thread-aware review fetch 결과를 다시 확인했다. unresolved inline thread는 없었고, 추가 반영 대상은 N1/N2와 가능하면 L1~L6, C2/C4/C6/C7 재검토였다.

**반영 상세**:
- N1: `0002_t027_shp_schema_fixups`가 기존 `tl_sprd_rw`의 `MULTILINESTRING` row 때문에 `MULTIPOLYGON` cast에서 실패하지 않도록, non-polygon row가 있으면 `tl_sprd_rw`를 먼저 `TRUNCATE`하고 타입을 변경한다. recovery/fullload 문서에도 이 destructive-but-required 동작과 이후 SHP full reset 필요성을 명시했다.
- N2/L1: MV shadow swap 인덱스 rename은 `MV_NEXT_INDEX_RENAMES` 고정 목록이 아니라 `pg_index`/`pg_class` live catalog에서 `idx_mv_next_%`를 조회해 target name을 유도한다. stale 운영 인덱스가 있어 새 next index를 drop하는 경우에는 `logging.warning`과 `warnings.warn`을 모두 남긴다.
- L2: `copy_locsum_rows()` staging 중복 제거의 tie-breaker를 `ctid`에서 temp `staging_seq BIGSERIAL`로 바꿨다. 같은 staging batch 안에서 마지막으로 copy된 row가 명시적으로 선택된다.
- L3: navi build/entrance loader가 빈 좌표뿐 아니라 `0`/`0.0` sentinel 좌표도 skip한다. EPSG:5179에서 원점 좌표는 한국 주소 데이터로 볼 수 없으므로 실제 적재 오염을 막는다.
- L5/L6: `shp-all --mode full`의 첫 시도 full, 이후 append 시퀀스를 helper와 테스트로 분리했다. GDAL PostgreSQL conninfo에는 기본 `connect_timeout=10`을 추가하고 URL query의 `connect_timeout`을 존중한다.
- C2/C4/C6/C7: C2 metric에 `missing_resolve_key`와 `missing_text`를 분리해 남은 `ERROR`의 성격을 후속 분석할 수 있게 했다. C4 metric은 `error_count=over_500m`를 명시한다. C6/C7은 경계 위 point를 false positive로 보지 않도록 `ST_Contains`에서 `ST_Covers`로 바꿨다.

**검증**:
- 대상 단위 테스트 20개 → 통과.
- `pytest -q` → 84 passed, 7 skipped.
- `ruff check .` → 통과.
- `mypy src/kortravelgeo` → 통과.
- `lint-imports` → Layered architecture kept.
- `bash -n scripts/fullload_test.sh` → 통과.
- 실제 T-027 Docker DB(`localhost:15432`)에서 C2/C4/C6/C7만 선택 재검증했다. 경과 3분 53.82초, 최대 RSS 80,076KB, `severity_max=ERROR`.
  - C2: 34,699건 유지. 새 metric은 `missing_text=34,118`, `missing_resolve_key=581`.
  - C4: 3,415건 유지. `over_500m=16`, `error_count=16`, `p95=3.82m`, `p99=15.50m`.
  - C6: 803건 유지. `ST_Covers` 전환 후에도 `outside_polygon=803`.
  - C7: 6,817건 유지. `ST_Covers` 전환 후에도 `outside_polygon=6,817`.

**다음 작업**: PR #14는 close 예정이므로 C2/C4/C6/C7의 원천 데이터 품질 분석, sample별 지도 확인, source_file 추적성 보강은 후속 PR에서 진행한다.

## 2026-05-25 (PR #14 리뷰 반영 — schema migration, SHP natural key, 리뷰 확인 프로토콜)

**작업**: PR #14의 정식 review body(`# PR #14 리뷰 — T-027 actual full-load execution fixes`)와 마지막 Optional conversation comment를 모두 확인하고 반영했다.

**반영 상세**:
- H1: `alembic/versions/0002_t027_shp_schema_fixups.py`를 추가했다. 기존 DB에 `tl_spbd_buld_polygon` natural key 컬럼, `tl_sprd_manage.geom`, `tl_sprd_rw.geom` `MULTIPOLYGON` 타입 변경을 적용한다.
- H2: `tl_spbd_buld_polygon.bjd_cd` generated column은 `LI_CD=''`를 `00`으로 보정하고, `rncode_full`은 빈 문자열을 NULL로 취급하도록 `SCHEMA_SQL`과 `sql/ddl/001_schema.sql`을 수정했다.
- M1: stale 운영 MV index가 남아 있어 새 `idx_mv_next_*`를 drop하는 복구 경로에서 `warnings.warn`을 남기도록 했다.
- M2: SHP full reset은 `TRUNCATE` 직전 대상 테이블별 approximate row count snapshot을 출력한다. 문서에는 full mode 중단 시 9개 SHP 테이블이 비거나 일부만 적재된 상태일 수 있음을 명시했다.
- M3/L7: 내비 loader의 `limit`은 좌표 결측 skip 이후 yield row 기준임을 docstring으로 명시하고, C4 SQL에는 `resolve_text_geometry_links()` 선행 의존성을 주석으로 남겼다.
- Optional: Docker 포트 환경변수를 저장소 prefix 규칙에 맞춰 `KTG_DB_PORT`에서 `KTG_DB_PORT`로 변경했다.
- 반복 방지: `docs/agent-guide.md`에 PR 리뷰 확인 프로토콜을 추가했다. 앞으로 PR 리뷰 반영 시 conversation comments뿐 아니라 `reviews[].body`와 `review_threads[]`를 반드시 확인한다.

**검증**:
- `pytest tests/unit/test_alembic_migrations.py tests/unit/test_infra_engine_pnu_sql.py tests/unit/test_shp_loader_gdal.py tests/unit/test_postload_mv.py tests/unit/test_navi_loader.py tests/unit/test_consistency_sql.py -q` → 17 passed.
- `ruff check .` → 통과.
- `mypy src/kortravelgeo` → 통과.
- `lint-imports` → Layered architecture kept.
- `bash -n scripts/fullload_test.sh` → 통과.
- `PATH="$PWD/.venv/bin:$PATH" DATA_DIR=/home/digitie/kor-travel-geo-data KTG_DB_PORT=15432 PLAN_ONLY=1 bash scripts/fullload_test.sh` → 통과. 출력 DSN은 `localhost:15432`.
- `pytest -q` → 80 passed, 7 skipped.
- 임시 DB `kor_travel_geo_pr14_review`에서 `alembic upgrade head` → 0001, 0002 적용 성공. `LI_CD=''` 샘플 insert 시 generated `bjd_cd=1111010100`, `rncode_full=111103100012` 확인.
- 실제 T-027 DB 영향 조회: `empty_li=0`, `empty_rn=0`, `empty_rds_sig=0`, `bjd_8=0`, `bjd_10=10,687,732`.

## 2026-05-25 (PR #14/T-027 — 실제 전국 SHP 재적재와 정합성 재검증)

**작업**: `data/juso/도로명주소 전자지도` 실제 전국 SHP 17개 시도 × 9개 레이어를 새 natural-key 스키마로 Docker PostGIS에 재적재하고, C1~C10 정합성 검증을 실제 DB에서 재실행했다.

**실행 로그**:
- 상세 로그: `artifacts/fullload/20260524_173115/execution-log.md` (git ignore 산출물)
- 환경: WSL2 Ubuntu 24.04, AMD Ryzen 7 7840HS 16 vCPU, 메모리 29GiB, Docker 29.5.2, Python 3.12.3, GDAL 3.8.4
- DB: `kor-travel-geo-t027-db-1`, `localhost:15432`, `kor_travel_geo`
- SHP 재적재 경과: 3시간 10분 4초, exit status 0, 최대 RSS 187,100KB
- 종료 직후 DB 크기: 24GB
- 디스크 여유: ext4 약 796GB, C: 약 682GB, F: 약 264GB

**확정 row count**:
- `tl_scco_ctprvn`: 17
- `tl_scco_sig`: 255
- `tl_scco_emd`: 5,067
- `tl_scco_li`: 15,161
- `tl_kodis_bas`: 34,516
- `tl_sprd_manage`: 875,221
- `tl_sprd_rw`: 1,482,679
- `tl_sprd_intrvl`: 16,993,167
- `tl_spbd_buld_polygon`: 10,687,732

**발견한 문제**:
- `TL_SPBD_BULD` natural key(`rncode_full`, `bjd_cd`, 건물구분, 본번, 부번)는 중복 polygon을 많이 가진다. 같은 natural key에 polygon이 여러 개인 경우 C4/C5가 모든 후보와 다대다 거리값을 만들며 180km급 이상치를 대량 보고했다.
- `rds_sig_cd`/`rncode_full`이 NULL인 SHP 건물 polygon이 581건 있었다. 나머지 natural-key 컬럼과 geometry는 전 건 채워졌다.
- `source_file` 컬럼은 현재 GDAL append 경로에서 전 건 NULL이다. 적재 추적성 보강 후보로 남긴다.
- 대부분 시도 `TL_SPRD_RW.shp`, 일부 `TL_SPBD_BULD.shp`/행정구역 polygon에서 GDAL ring winding order 자동 보정 경고가 반복됐다. 적재는 실패 없이 완료됐다.
- 실제 smoke test에서 `geocode` SQL의 `:si IS NULL` 선택 필터가 psycopg `AmbiguousParameter`를 일으켰다. PostgreSQL은 `IS NULL`에 먼저 등장한 바인딩 파라미터의 타입을 추론하지 못할 수 있다.

**보강 상세**:
- C4는 같은 natural key SHP polygon 후보 중 `e.geom <-> p.geom` 기준 가장 가까운 polygon 1개만 평가하도록 `JOIN LATERAL ... LIMIT 1`로 수정했다.
- C5는 같은 natural key SHP polygon 후보 중 `n.centroid_5179 <-> p.geom` 기준 가장 가까운 polygon 1개만 평가하도록 수정했다.
- 단위 테스트는 C4/C5가 LATERAL nearest 후보를 사용함을 확인하도록 보강했다.
- `geocode`, `zipcode`, `pobox` raw SQL의 optional filter는 `CAST(:param AS text/integer/boolean)`로 명시해 psycopg 타입 추론 실패를 막았다.

**정합성 결과**:
- 1차 재검증: 4분 59.41초, `severity_max=ERROR`
  - C4: 257,783건, `over_500m=11,649`
  - C5: 3,277,327건
- C4/C5 nearest 보강 후 2차 재검증: 6분 27.54초, `severity_max=ERROR`
  - C1 WARN: 32,531건
  - C2 ERROR: 34,699건
  - C3 WARN: 3,510,265건
  - C4 ERROR: 3,415건, `over_500m=16`, `p95=3.82m`, `p99=15.50m`
  - C5 WARN: 202건
  - C6 ERROR: 803건
  - C7 ERROR: 6,817건
  - C8 WARN: 24,471건
  - C9 OK: 0건
  - C10 OK: 0건

**검증**:
- `ruff check src/kortravelgeo/loaders/consistency.py tests/unit/test_consistency_sql.py` 통과.
- `pytest tests/unit/test_consistency_sql.py -q`는 pytest capture 임시파일 `FileNotFoundError`로 테스트 실행 전 실패.
- `pytest -s tests/unit/test_consistency_sql.py -q` → 2 passed.
- SHP 9개 테이블 `ANALYZE` → 4.14초, 성공.
- `ruff check src/kortravelgeo/infra/geocode_repo.py src/kortravelgeo/infra/zip_repo.py src/kortravelgeo/infra/pobox_repo.py tests/unit/test_infra_repo_sql.py` 통과.
- `pytest -s tests/unit/test_infra_repo_sql.py tests/unit/test_consistency_sql.py -q` → 12 passed.
- smoke test: `서울특별시 종로구 필운대로 93` geocode OK, reverse OK(10건), search 3건, zipcode OK(3건).

**다음 작업**: C4/C5 nearest 보강을 커밋·푸시하고 PR #14에 실제 전수 적재/정합성 결과를 코멘트한다. 이어서 MV/클라이언트 smoke와 전체 테스트를 가능한 범위까지 수행하고, 남은 C2/C4/C6/C7 원천 데이터 품질 항목은 후속 분석 후보로 분리한다.

## 2026-05-24 (PR #14/T-027 — 실제 SHP 적재 중 GDAL/PostGIS 스키마 보강)

**작업**: 실제 `data/juso/도로명주소 전자지도`를 Docker PostGIS에 적재하는 과정에서 SHP 로더의 GDAL 옵션, geometry 타입, full-load overwrite 전략 문제를 확인하고 보강했다.

**발견한 문제**:
- GDAL 3.8 Python binding은 `VectorTranslateOptions(openOptions=...)`를 받지 않아 SHP 적재가 `TypeError`로 중단되었다.
- `openOptions` 제거 후에는 `accessMode="overwrite"`가 운영 테이블을 원천 DBF 스키마로 재생성하면서 `tl_scco_ctprvn.geom`이 `Polygon`으로 바뀌었고, 실제 `MultiPolygon` 삽입에서 실패했다.
- `shp-all --mode full`은 17개 시도 디렉터리를 순회하는데, 각 시도마다 overwrite/full을 그대로 적용하면 앞 시도 데이터가 뒤 시도 적재 때 사라질 수 있다.
- 실제 2026년 전자지도 17개 시도 파일을 확인한 결과 `TL_SPRD_RW.shp`는 모두 `Polygon` 레이어다. 기존 `tl_sprd_rw.geom geometry(MultiLineString, 5179)` 정의와 맞지 않았다.
- 실패 후 복구를 위해 `init-db`를 다시 실행하자, 이미 대량 텍스트 데이터가 들어간 상태에서는 MV 생성이 5초 statement timeout에 걸렸고 같은 트랜잭션의 앞선 DDL까지 롤백될 수 있음을 확인했다.

**보강 상세**:
- SHP 로더는 CP949를 `gdal.config_options({"SHAPE_ENCODING": "CP949"})`로 지정한다.
- full 모드는 대상 9개 테이블을 명시적으로 `TRUNCATE`한 뒤 GDAL은 항상 기존 PostgreSQL 테이블에 `append`한다. 원천 DBF 전체 컬럼으로 운영 테이블을 재생성하지 않는다.
- `SQLStatement`는 JOIN 키와 필요한 속성 컬럼만 alias한다. OGR SQL 결과가 geometry를 유지하므로 `GEOMETRY AS geom` 같은 가짜 문자열 필드를 만들지 않는다.
- `shp-all --mode full`과 `load all-sidos --shp-root`는 첫 시도만 full, 이후 시도는 append로 바꿔 전국 적재가 누적되도록 했다.
- `tl_sprd_rw.geom`은 실제 SHP 헤더에 맞춰 `MULTIPOLYGON 5179`로 조정하고 문서도 도로면 polygon 기준으로 갱신했다.
- `init-db`는 schema/index/MV statement를 별도 트랜잭션으로 실행해 MV 경고가 schema DDL을 롤백하지 않게 했다. 경고가 있으면 개수를 출력한다.
- `refresh mv --swap`은 복구 중 기존 `mv_geocode_target`이 없어도 `mv_geocode_target_next`를 바로 운영 이름으로 승격한다. swap 후 `ANALYZE mv_geocode_target`도 수행한다.
- `scripts/fullload_test.sh`는 기본 `KTG_PG_STATEMENT_TIMEOUT_MS`를 30분으로 높인다. 대량 링크 해소와 shadow MV 빌드가 운영 기본값 5초에 막히지 않도록 하기 위함이다.
- 실제 MV 빌드 후 `pt_source='centroid'`가 0건인 것을 확인했다. 원인은 내비게이션용DB의 `bd_mgt_sn`이 25자리이고 정본 `tl_juso_text.bd_mgt_sn`은 26자리라 직접 조인이 불가능한 점이었다. 또한 내비 `bjd_cd`는 리 코드가 `00`인 경우가 많아 10자리 법정동 완전 일치도 부적합했다. MV fallback을 `rncode_full + 건물구분 + 본번/부번 + left(bjd_cd, 8)` 대표 centroid 조인으로 변경했다.
- 두 번째 MV swap에서 `idx_mv_next_geocode_target_next_pk`가 이미 존재한다는 충돌을 확인했다. 첫 swap 때 shadow MV 인덱스명이 운영 MV에 그대로 남았기 때문이다. swap 전후에 `idx_mv_next_*` 이름을 운영명 `idx_mv_*`로 정규화하도록 보강했다. 이어 실제 재시도에서 old MV의 운영명 인덱스가 아직 있는 상태로 next 인덱스를 rename하려 하면 next 인덱스가 drop되는 것을 확인해, old MV를 먼저 drop한 뒤 next 인덱스를 rename하도록 순서를 조정했다.
- 실제 C1~C10 정합성 검증에서 C1/C2가 전량 불일치했다. `TL_SPBD_BULD.BD_MGT_SN`도 25자리이고 정본은 26자리라 건물 polygon도 직접 `bd_mgt_sn` 조인이 불가능했다. `tl_spbd_buld_polygon`에 `RDS_SIG_CD`, `RN_CD`, `BULD_SE_CD`, `BULD_MNNM`, `BULD_SLNO`, `SIG_CD`, `EMD_CD`, `LI_CD`를 함께 적재하고 C1/C2/C4/C5를 natural key 기준으로 바꿨다. C8은 `TL_SPRD_RW`에 `rds_man_no`가 없어 전량 WARN이 나므로, `TL_SPRD_MANAGE` LineString geometry를 적재해 도로 인접성 검증에 사용하도록 바꿨다.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest tests/unit/test_shp_loader_gdal.py tests/unit/test_cli_contract.py -q` → 6 passed.
- `.venv/bin/python -m ruff check src/kortravelgeo/loaders/shp/polygons_loader.py src/kortravelgeo/cli/main.py tests/unit/test_shp_loader_gdal.py tests/unit/test_cli_contract.py` → 통과.
- 실패로 오염된 SHP 보조 테이블 9개만 drop 후 `KTG_PG_DSN=...15432 .venv/bin/ktgctl init-db` 재실행. MV 생성은 timeout 경고가 났지만 SHP 테이블 스키마는 `MULTIPOLYGON 5179`로 복구됨을 확인했다.
- `세종특별자치시` 실제 SHP 9개 레이어 적재 성공: 59.09초, 최대 RSS 약 128MiB, `tl_spbd_buld_polygon` 55,819행, `tl_sprd_intrvl` 100,009행 등 9개 테이블 row count 확인.
- 전국 SHP 153개 레이어 적재 성공: 3시간 1분 34초, 최대 RSS 약 181MiB. 정확한 row count는 `tl_spbd_buld_polygon` 10,687,732행, `tl_sprd_intrvl` 16,993,167행, `tl_sprd_rw` 1,482,679행 등으로 확인했다.

**다음 작업**: 변경분을 PR #14에 푸시하고, 같은 Docker DB에서 전국 `shp-all --mode full`을 재실행한다. 이후 pobox/bulk optional 단계, 링크 해소, MV swap, C1~C10 정합성, smoke test를 순서대로 계속 진행한다.

## 2026-05-24 (PR #14/T-027 — 실제 데이터로드 실행 중 포트 충돌 방지)

**작업**: PR #13이 main에 머지된 뒤 `codex/t027-fullload-execution` 브랜치에서 실제 데이터로드를 시작했다. WSL ext4 클론(`~/dev/kor-travel-geo`)에서 Python/GDAL 환경을 만들고, `F:\dev\kor-travel-geo\data` 원본을 `~/kor-travel-geo-data` 작업 사본으로 복사했다.

**실행 로그**:
- 상세 실행 로그는 로컬 산출물 `artifacts/fullload/20260524_173115/execution-log.md`에 기록한다.
- 환경: WSL2 Ubuntu 24.04, AMD Ryzen 7 7840HS 16 vCPU, 메모리 29GiB, Docker 29.5.2, Docker Compose v5.1.4, Python 3.12.3, GDAL 3.8.4.
- `--copy-data` 시작 `2026-05-24T17:31:15+09:00`, 종료 `2026-05-24T18:35:47+09:00`, 경과 약 1시간 4분 32초.
- 복사 결과: `~/kor-travel-geo-data/juso` 약 25GB, 파일 683개. `epost`는 현재 원본 파일이 없어 빈 디렉터리다.

**발견한 문제**:
- 로컬 5432 포트가 기존 `airflow-postgres-1` 컨테이너에서 이미 사용 중이었다.
- T-027 기본 compose/스크립트가 `localhost:5432`를 그대로 사용하면 기존 DB에 DDL/적재를 실행할 위험이 있다.

**보강 상세**:
- 당시 인프라 설정 파일의 외부 포트를 `${KTG_DB_PORT:-5432}:5432`로 파라미터화했다.
- `scripts/fullload_test.sh`는 `KTG_PG_DSN`이 없을 때 `KTG_DB_PORT`를 반영한 DSN을 만든다.
- `docs/t027-fullload-plan.md`, `docs/dev-environment-recovery.md`, `CLAUDE.md`에 `KTG_DB_PORT=15432` 사용 예와 포트 충돌 주의사항을 추가했다.

**검증**:
- `bash -n scripts/fullload_test.sh` 통과.
- `DATA_DIR=/home/digitie/kor-travel-geo-data KTG_DB_PORT=15432 PLAN_ONLY=1 bash scripts/fullload_test.sh` 통과. 출력 DSN이 `localhost:15432`로 바뀌는 것을 확인했다.
- `git diff --check` 통과.

**다음 작업**: PR 생성 후 `KTG_DB_PORT=15432`로 Docker PostGIS를 기동하고 실제 적재를 계속 진행한다. 이후 발견되는 문제는 같은 PR에 누적한다.

## 2026-05-24 (PR #13/T-027 — Windows 재설치·Codex 세션 복구 문서화)

**작업**: Windows 재설치 후 `git pull`로 PR #13 작업을 문제없이 이어갈 수 있도록 복구 절차를 문서화했다. 실제 Docker 전체 적재와 `PLAN_ONLY=1` 실행은 하지 않았다.

**보강 상세**:
- `docs/windows-reinstall-recovery.md`를 추가했다. Git branch/PR을 영속 상태의 기준으로 두고, `data/`·`.env`·API 키·WSL distro·Docker volume의 백업 여부를 구분했다.
- 재설치 후 WSL/GDAL/Python 환경 복구, PR #13 브랜치 checkout, `docs/t027-fullload-plan.md` 확인, `PLAN_ONLY=1 bash scripts/fullload_test.sh` preflight 순서를 명시했다.
- Codex 레벨 복구는 repo에 넣을 내용과 로컬 세션 편의 기능을 분리했다. 문서에는 일반적인 `codex resume`, `codex fork`, `codex doctor`, `codex cloud` 확인 명령과 `CODEX_HOME`/`.codex` 백업 주의사항만 남겼다.
- `AGENTS.md`, `CLAUDE.md`, `README.md`, `docs/dev-environment.md`, `docs/dev-environment-recovery.md`, `docs/resume.md`에서 새 복구 문서를 참조하도록 연결하고, 실제 적재는 사용자 명시 전 실행하지 않는 금지선을 맞췄다.

**다음 작업**: PR #13 리뷰 후에도 실제 전체 적재는 바로 실행하지 않는다. 먼저 문서와 스크립트 syntax 확인을 거친 뒤, 사용자가 허용하면 `PLAN_ONLY=1` preflight 결과를 PR에 공유한다.

## 2026-05-24 (PR #13/T-027 — Docker full-load 계획 보강)

**작업**: 사용자 지시에 따라 실제 Docker 전체 적재 실행은 중단하고, `F:\dev\kor-travel-geo\data\juso` 전체를 대상으로 한 계획/문서/스크립트 preflight 보강만 진행했다. 로컬 파일 시스템은 목록과 용량만 확인했고 DB 적재·Docker 실행은 하지 않았다.

**확인한 데이터 인벤토리**:
- `data/juso` 전체는 약 28GB다.
- 현재 full-load에 바로 쓸 수 있는 자료는 `202603_도로명주소 한글_전체분`, `202604_위치정보요약DB_전체분.zip`, `202604_내비게이션용DB_전체분`, `도로명주소 전자지도`다.
- `daily/*.zip`, `jibun_rnaddrkor_*`, `건물군 내 상세주소 동 도형`, `구역의 도형`, `도로명주소 건물 도형`, `도로명주소 출입구 정보`는 현재 로더의 직접 적재 대상이 아니므로 후속 태스크로 분리했다.

**보강 상세**:
- `docs/t027-fullload-plan.md`를 실행 전 리뷰 가능한 계획서로 재작성했다. 실행 금지선, Docker project/volume 안전장치, 기준월 분리, phase별 중단·재개, 산출물 경로, 미지원 자료 후속 태스크를 명시했다.
- `scripts/fullload_test.sh`는 실행 산출물로 남기되 `PLAN_ONLY=1` preflight를 추가했다. 단일 `YYYYMM` 대신 `JUSO_YYYYMM`/`LOCSUM_YYYYMM`/`NAVI_YYYYMM`을 분리하고, CLI 호출은 `kor-travel-geo` console script로 맞췄다.
- 초안 스크립트의 DDL inline SQL 실행을 `alembic upgrade head`로 바꾸고, 별도 적재 명령 뒤 누락될 수 있는 `resolve_text_geometry_links()`를 명시적으로 수행하도록 정리했다. MV 갱신은 full-load에 맞게 `refresh mv --swap`을 기본으로 둔다.
- smoke test는 실제 DTO 구조(`GeocodeResponse.result.point`, `ReverseResponse.result`, `SearchResponse.result`, `ZipcodeResponse.result`)에 맞게 보정했다.

**검증**:
- `bash -n scripts/fullload_test.sh` → 통과. 실제 DB/Docker 적재 실행은 하지 않았다.

**다음 작업**: PR #13 리뷰 후 `PLAN_ONLY=1 bash scripts/fullload_test.sh`만 먼저 실행한다. 전체 적재는 Docker 볼륨/로그 경로/중단 기준을 확인한 뒤 별도 지시가 있을 때 진행한다.

## 2026-05-24 (PR #12 리뷰 보강 — 보안·CI·에러 처리)

**작업**: PR #12 top-level 리뷰 코멘트를 확인했다. inline review thread는 없었고, GitHub 기준 mergeable 상태라 Git 충돌은 없었다. 다만 backend CI가 `scripts.export_openapi` import 실패로 깨졌고, 리뷰의 C/H/M 항목과 추가 코멘트의 프록시 스트리밍 항목을 모두 코드로 반영했다.

**구현 상세**:
- C1/C2: `/v1/admin/upload/sido-zip`에서 `sido`와 `filename`을 path token으로 정규화하고, resolved path가 `loader_data_dir/uploads` 밖으로 나가면 `InvalidInputError(E0100)`로 거절한다. `api_max_upload_bytes`(기본 2GiB)를 추가해 초과 업로드는 partial file 삭제 후 실패시킨다.
- H1/L1: Next.js 프록시는 `new URL()` 정규화 이후 `/v1/` 하위 경로만 허용하고, 전달 헤더를 `accept`/`content-type`/`user-agent`로 제한한다.
- 추가 코멘트: Next.js 프록시는 더 이상 `request.arrayBuffer()`로 업로드 본문 전체를 메모리에 올리지 않는다. GET/HEAD 외 요청은 `request.body` `ReadableStream`을 그대로 넘기고 Node.js fetch 요건에 맞춰 `duplex: "half"`를 설정한다.
- H2: `ApiError`를 추가해 HTTP status를 보존하고, React Query retry가 4xx를 재시도하지 않게 했다.
- H3: `/v1/admin/explain`은 실행 전 `set_config('statement_timeout', ..., true)`를 호출한다. 기본 timeout은 `api_explain_timeout_ms=3000`.
- M1~M3/L2/L3: `LoadConsole`, `ReverseDebugger`, `ConsistencyPanel` 에러 처리를 보강하고 빈 jobs 배열 finished 전이를 막았다.
- M4: Prometheus gauge 이름을 `kor_travel_geo_cache_hits_total`에서 `kor_travel_geo_cache_hits`로 변경했다.
- M5: `ExplainDebugger`가 `explainFormSchema`를 사용해 SELECT/WITH와 세미콜론 금지를 클라이언트에서도 검증한다.
- CI: `scripts/__init__.py`를 추가하고 pytest `pythonpath`에 repository root를 명시해 GitHub Actions의 pytest 수집 환경에서도 `scripts.export_openapi` import가 안정적으로 동작하게 했다.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m ruff check .` → 통과
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m mypy src/kortravelgeo scripts/export_openapi.py` → 통과
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/lint-imports` → Layered architecture kept
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python scripts/export_openapi.py --check --output openapi.json` → drift 없음
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest -q` → 70 passed, 1 skipped
- 임시 DB `kor_travel_geo_codex_pr12_review`에서 `KTG_TEST_PG_DSN=... pytest tests/integration/test_optional_real_postgres_load.py -q` → 실제 `data/juso` 샘플 COPY + MV 생성 1 passed
- `cd kor-travel-geo-ui && npm run lint && npm run type-check && npm run test && npm run build` → 통과, Vitest 12 passed
- `cd kor-travel-geo-ui && npm audit --omit=dev --audit-level=high && npm audit --audit-level=high` → high 기준 통과, moderate advisory만 잔여

**다음 작업**: PR #12 CI 재확인과 리뷰어 코멘트 답변.

## 2026-05-23 (PR #12 — T-021~T-026 프론트엔드·관측·CI 구현)

**작업**: PR #11을 main에 머지한 뒤, PR #11 후속 의견을 PR #12로 이관했다. PR #12 범위는 T-018~T-020이 main에 이미 포함된 상태에서 T-021~T-026을 실제 코드와 테스트로 마무리하는 것이다.

**구현 상세**:
- T-021: `kor-travel-geo-ui` 패키지를 추가했다. Next.js 16(App Router), React 18, Tailwind, TanStack Query, `react-kakao-maps-sdk`, OpenAPI 타입 생성 스크립트(`npm run gen:types`)를 포함한다.
- T-022: `/debug/geocode`, `/debug/reverse`, `/debug/normalize`, `/debug/explain` 페이지를 구현했다. 모든 요청은 `/api/proxy/[...path]` Route Handler를 통해 백엔드 `/v1/*`로 전달한다. Kakao JS key가 없으면 지도는 좌표 프리뷰로 fallback한다.
- T-023: `/admin/load`, `/admin/tables`, `/admin/cache`, `/admin/logs` 페이지를 구현했다. full-load batch payload 등록, raw ZIP 업로드, MV refresh enqueue, 테이블 통계, 캐시 메트릭, `load_jobs.log_tail` 조회를 확인할 수 있다.
- T-024: 루트 `.pre-commit-config.yaml`과 `.github/workflows/ci.yml`을 추가했다. backend lint/type/import/test와 frontend type generation drift/lint/type/test/build를 분리된 job으로 검증한다.
- T-025: `infra/metrics.py`와 `/metrics` endpoint를 추가했다. 외부 API 호출 결과, cache entries/hits/expired, load job kind/state 분포를 Prometheus 포맷으로 노출한다.
- T-026: `/admin/consistency` 페이지를 추가했다. C1~C10 report 목록, 상세 case grid, 원본 JSON, 재검증 enqueue를 제공한다.
- FastAPI admin 라우터와 `AsyncAddressClient`에 `/v1/admin/tables`, `/v1/admin/explain`, `/v1/admin/cache/metrics`, `/v1/admin/logs`, `/v1/admin/upload/sido-zip`, `/v1/admin/maintenance/refresh-mv` 표면을 연결했다.

**결정**:
- ADR-019를 추가했다. 신규 프론트엔드는 Next.js 14가 아니라 Next.js 16을 보안 하한선으로 둔다. `npm audit --omit=dev --audit-level=high`가 통과해야 한다.
- `/v1/admin/upload/sido-zip`은 `python-multipart` 의존을 피하기 위해 multipart가 아닌 raw request body stream + query `filename` 형태로 구현했다. Next.js 프록시는 body를 `arrayBuffer()`로 읽어 그대로 전달한다.
- `ruff format --check`는 기존 파일 포맷 churn이 커서 PR #12 CI 범위에서 제외했다. 이번 PR은 `ruff check`, `mypy`, `lint-imports`, `pytest`를 품질 게이트로 삼는다.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m ruff check .`
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m mypy src/kortravelgeo scripts/export_openapi.py`
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/lint-imports`
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python scripts/export_openapi.py --check --output openapi.json`
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest -q`
- `KTG_TEST_PG_DSN=... .venv/bin/python -m pytest tests/integration/test_optional_real_postgres_load.py -q` — 실제 `data/juso` 샘플 COPY와 MV 생성 검증
- `cd kor-travel-geo-ui && npm ci && npm run gen:types && npm run lint && npm run type-check && npm run test && npm run build`
- `cd kor-travel-geo-ui && npm audit --omit=dev --audit-level=high`

**다음 작업**: PR #12 리뷰 대기. 후속 후보는 `/admin/load` 업로드 진행률(XHR progress), `/admin/logs` streaming tail, `/debug/reverse` 지도 클릭 즉시 조회 UX다.

## 2026-05-23 (PR #11 follow-up — batch payload fail-fast 검증)

**작업**: PR #11 후속 확인 결과 GitHub review thread/comment는 없었지만, 원격 브랜치에 `AsyncAddressClient.submit_load("full_load_batch", ...)`를 `insert_load_batch`로 라우팅하는 보강 커밋이 추가되어 있었다. 해당 방향은 REST와 라이브러리 표면을 일치시키므로 타당하다고 판단했고, 그 위에 잘못된 batch payload가 `load_jobs`에 root + 빈 child를 먼저 남기는 문제를 추가로 막았다.

**구현 상세**:
- `infra.batch.batch_children()`에서 enqueue 전 payload 검증을 수행한다. 기본 `payloads` 경로는 ADR-017 source child 5종(`juso_text_load`, `locsum_load`, `navi_load`, `shp_polygons_load`, `pobox_load`) 모두에 `path` 또는 `source_path`가 있어야 한다.
- 명시 `children`/`child_jobs` 배열은 더 이상 잘못된 entry를 조용히 버리지 않는다. entry object, non-empty `kind`, object `payload`를 요구하고, 경로 기반 로더(`bulk_load` 포함)는 `path`/`source_path`가 없으면 `InvalidInputError(E0100)`를 던진다.
- `AsyncAddressClient.submit_load("full_load_batch", ...)`는 검증 실패 시 `AdminRepository.insert_load_batch`와 `insert_load_job` 어느 쪽도 호출하지 않으므로, 불완전한 batch root가 DB에 영속되지 않는다.
- `docs/backend-package.md`에 `full_load_batch` payload 예시와 검증 정책을 자세히 추가했다. REST와 라이브러리 표면이 같은 helper를 공유한다는 점을 명시했다.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest tests/unit/test_infra_batch.py tests/unit/test_client_submit_load_batch.py -q` → 14 passed.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest -q` → 65 passed, 1 skipped.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m ruff check .` → 통과.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m mypy src/kortravelgeo scripts/export_openapi.py` → 통과.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/lint-imports` → Layered architecture kept.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python scripts/export_openapi.py --check --output openapi.json` → drift 없음.
- 임시 DB `kor_travel_geo_codex_pr11_followup`에서 `KTG_TEST_PG_DSN=... pytest tests/integration/test_optional_real_postgres_load.py -q` 실행 → 실제 `data/juso` 샘플 COPY + MV 생성 1 passed.

**다음 작업**: PR #11에 후속 의견과 검증 결과를 남긴 뒤, 리뷰어가 원하면 payload schema를 OpenAPI DTO 수준에서 더 좁히는 작업을 별도 PR로 분리한다.

## 2026-05-23 (PR #11 리뷰 fixup — 라이브러리 batch DAG 비대칭 해소)

**작업**: PR #11 리뷰에서 발견된 라이브러리/REST 비대칭 이슈를 해결했다. `AsyncAddressClient.submit_load("full_load_batch", ...)`가 `AdminRepository.insert_load_job`을 직접 호출하던 경로를 `insert_load_batch`로 라우팅하여, 라이브러리 사용자도 REST `/v1/admin/loads`와 동일하게 root + 5종 child + DAG가 즉시 적재되도록 한다.

**구현 상세**:
- `src/kortravelgeo/infra/batch.py` 신규 모듈에 `BATCH_SOURCE_KINDS`와 `batch_children()`을 이동했다. `api/_jobs.py`의 동명 private 헬퍼는 제거하고 새 모듈을 import한다.
- `AsyncAddressClient.submit_load`는 `kind == "full_load_batch"`일 때 `batch_children(payload)`로 child 구성을 결정해 `AdminRepository.insert_load_batch`를 호출한다. 비-batch kind는 종전대로 `insert_load_job`을 사용한다.
- `infra/batch.py`는 `core/dto` 의존 없는 순수 모듈이라 client / api / loaders 어느 레이어에서도 import 가능. import-linter "Layered architecture" 컨트랙트 유지.

**검증**:
- `tests/unit/test_infra_batch.py` 신규 — default kind 순서, `payloads` 매핑 키, 명시 `children` 우선, 잘못된 entry drop을 검증.
- `tests/unit/test_client_submit_load_batch.py` 신규 — `AsyncMock`으로 `insert_load_batch` / `insert_load_job` 호출 분기를 검증.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp python -m pytest tests/unit/ -q` → 51 passed.
- `python -m ruff check`, `mypy --strict src/kortravelgeo/api/_jobs.py src/kortravelgeo/infra/batch.py src/kortravelgeo/client.py`, `lint-imports` 모두 통과.
- `python scripts/export_openapi.py --check` → drift 없음 (DTO 변경 없음).

**다음 작업**: T-021 프론트엔드 패키지 `kor-travel-geo-ui` 부트스트랩.

## 2026-05-23 (codex, T-018~T-020 구현 + 신규 PR 준비)

**작업**: PR #10 리뷰 fixup 위에서 T-018~T-020을 추가 구현하고, 사용자 요청대로 P1/P2 리뷰 반영 사항과 T-005~T-020 완료 범위를 하나의 신규 PR로 등록할 준비를 진행했다.

**구현 상세**:
- T-018: CLI 운영 명령을 확장했다. `ktgctl load all-sidos`는 juso/locsum/navi 필수 경로와 선택 SHP/epost 보조 경로를 받아 직접 적재 → 링크 해소 → C1~C10 정합성 검증 → optional MV refresh까지 묶는다. `load shp`, `load shp-all`, `load pobox`, `load bulk`, `load epost --kind=full`, `refresh mv --swap`, `validate consistency --cases/--scope`도 추가했다.
- T-019: `infra/external_api.py`를 추가했다. `AsyncAddressClient.geocode(..., fallback="api")`는 로컬 DB 결과가 `NOT_FOUND`일 때만 외부 폴백을 호출한다. 호출 순서는 vworld 주소 좌표 API → juso 검색 API + 좌표 API다. 외부 응답은 기존 `GeocodeResponse`로 변환하며 공급자 출처는 `x_extension.source`에만 둔다.
- T-020: `scripts/export_openapi.py`를 추가해 `create_app().openapi()`를 `openapi.json`으로 내보낸다. `--check` 모드는 committed schema와 생성 결과가 다르면 실패한다. `.github/workflows/openapi.yml`은 PR마다 `.[api]` extra 설치 후 drift 검사를 실행한다.

**문서**:
- `docs/tasks.md`에서 T-018~T-020을 완료로 이동했다.
- `docs/resume.md`의 다음 작업을 T-021 프론트엔드 부트스트랩으로 갱신했다.
- `docs/backend-package.md`에 외부 API fallback 흐름과 OpenAPI export/CI drift 절차를 명시했다.
- `docs/external-apis.md`에 구현 위치, 호출 순서, 응답 매핑 정책을 보강했다.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest -q` → 51 passed, 1 skipped. skipped 1건은 `KTG_TEST_PG_DSN` 미설정 시 건너뛰는 선택형 실제 PostgreSQL COPY 테스트다.
- `KTG_TEST_PG_DSN='postgresql+psycopg://postgres:postgres@localhost:5432/kor_travel_geo_codex_t020_verify' .venv/bin/python -m pytest tests/integration/test_optional_real_postgres_load.py -q` → 1 passed. 검증 후 `kor_travel_geo_codex_t020_verify` DB는 삭제했다.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m ruff check .` → 통과
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m mypy src/kortravelgeo scripts/export_openapi.py` → 통과
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/lint-imports` → Layered architecture kept
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python scripts/export_openapi.py --check --output openapi.json` → 통과

## 2026-05-23 (codex, PR #10 리뷰 코멘트 반영)

**작업**: PR #10 상위 리뷰 코멘트의 P1/P2 항목을 반영했다. P1은 ADR-017 batch DAG, C1~C10 정합성 검증, PNU NULL guard이고, P2는 reverse `both`, 텍스트 인코딩 fallback, `load_jobs` 진행률/log_tail, `x_extension` ADR 문서화를 중심으로 처리했다.

**주요 변경**:
- `load_jobs`에 `load_batch_id`, `parent_job_id`를 추가하고 `full_load_batch` root job 아래 source load child 5종 → `consistency_check` → `mv_refresh(strategy='swap')` 순서로 이어지는 batch DAG를 구현했다.
- `JobQueue` handler 시그니처를 `(payload, cancel_event, progress_cb)`로 확장했다. `progress_cb`는 `progress`, `current_stage`, `heartbeat_at`, `log_tail`을 DB에 갱신한다.
- FastAPI lifespan에서 기본 handler를 등록한다. `juso_text_load`, `locsum_load`, `navi_load`, `shp_polygons_load`, `pobox_load`, `bulk_load`, `consistency_check`, `mv_refresh`가 큐에서 실제 실행된다.
- `loaders/consistency.py`를 C1~C10 전체 케이스로 확장했다. 각 케이스는 `count`, `ratio`, `threshold`, `metric`, `sample`을 채운다. C4/C6/C7/C9는 `ERROR` 판정 근거가 명시되어 batch swap gate로 쓸 수 있다.
- `tl_juso_text.pnu` generated column에 `mntn_yn IS NULL` 가드를 추가했다. 실제 `rnaddrkor_seoul.txt` 524,678건은 `bd_mgt_sn` 길이가 모두 26자리였으므로, 체크 제약은 `BETWEEN 25 AND 26`으로 좁혔다.
- reverse `type="both"`가 도로명과 지번 결과를 모두 반환하도록 보정했다.
- 텍스트 인코딩 감지는 BOM → CP949 검증 → UTF-8 검증 순서로 바꿨다.
- ADR-017(batch DAG)과 ADR-018(`x_extension` 스키마 격리)을 `docs/decisions.md`에 추가했다.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest -q` → 47 passed, 1 skipped. skipped 1건은 `KTG_TEST_PG_DSN`이 없을 때만 건너뛰는 선택형 실제 PostgreSQL COPY 테스트다.
- `KTG_TEST_PG_DSN='postgresql+psycopg://postgres:postgres@localhost:5432/kor_travel_geo_codex_pr10_fix' .venv/bin/python -m pytest tests/integration/test_optional_real_postgres_load.py -q` → 1 passed. 검증 후 `kor_travel_geo_codex_pr10_fix` DB는 삭제했다.
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m ruff check .` → 통과
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m mypy src/kortravelgeo` → 통과
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/lint-imports` → Layered architecture kept

**다음**: PR #10에 반영 요약과 검증 결과를 코멘트로 남긴다.

## 2026-05-23 (codex, T-005~T-017 일괄 구현 + 실제 파일/DB 검증)

**작업**: PR #7이 닫힌 뒤 최신 `origin/main`(`fa276dd`)에서 새 브랜치 `codex/t017-text-primary-load`를 만들고, ADR-012/ADR-016 기준으로 T-005부터 T-017까지 백엔드 1차 구현을 진행했다. 사용자의 추가 지시대로 `data/juso` 실제 파일을 반드시 열어 검증했고, 로컬 PostGIS에 별도 테스트 DB를 만들어 실제 샘플 COPY 적재와 MV 생성까지 확인했다.

**변경 파일(주요)**:
- 신규: `alembic.ini`, `alembic/env.py`, `alembic/versions/0001_text_primary_postgis_schema.py`
- 신규: `src/kortravelgeo/infra/engine.py`, `infra/sql.py`, `infra/pnu.py`, `infra/geocode_repo.py`, `infra/reverse_repo.py`, `infra/search_repo.py`, `infra/zip_repo.py`, `infra/pobox_repo.py`, `infra/admin_repo.py`
- 신규: `src/kortravelgeo/core/protocols.py`, `core/normalize.py`, `core/geocoder.py`, `core/reverse_geocoder.py`, `core/searcher.py`, `core/zipcoder.py`, `core/poboxer.py`, `core/responses.py`
- 갱신: `src/kortravelgeo/client.py`, `src/kortravelgeo/__init__.py`, `src/kortravelgeo/dto/admin.py`, `src/kortravelgeo/cli/main.py`
- 신규: `src/kortravelgeo/api/app.py`, `api/_jobs.py`, `api/deps.py`, `api/responses.py`, `api/routers/*`
- 신규: `src/kortravelgeo/loaders/text/juso_hangul_loader.py`, `locsum_loader.py`, `navi_loader.py`, `loaders/shp/polygons_loader.py`, `shp/delta_loader.py`, `loaders/postload.py`, `loaders/consistency.py`, `loaders/pobox_loader.py`, `loaders/bulk_loader.py`, `loaders/manifest.py`
- 신규 테스트: `tests/unit/test_infra_engine_pnu_sql.py`, `test_core_geocoder.py`, `test_infra_repo_sql.py`, `test_api_app_contract.py`, `tests/integration/test_real_juso_text_loaders.py`, `test_optional_real_postgres_load.py`
- 갱신 문서: `docs/tasks.md`, `docs/resume.md`, `docs/data-model.md`, `docs/backend-package.md`, `CHANGELOG.md`

**구현 상세**:
- T-005: `make_async_engine()`은 `Settings.pg_dsn` 보정을 신뢰하고, statement timeout과 `search_path=public,x_extension`를 연결 옵션에 넣는다. PostGIS/pg_trgm/unaccent는 `x_extension` 스키마에 설치한다.
- T-006/T-007: DDL은 텍스트 4 + SHP polygon/폴리라인 9 + 우편번호 보조 2 + 메타 5 = 20개 테이블을 만든다. `mv_geocode_target`은 `pt_5179`, `pt_4326`, `pt_source`를 노출하고 `pt_5179 IS NOT NULL` partial GiST index를 둔다. `tl_juso_text.pnu`는 `COALESCE(lnbr_mnnm, 0)` 없이 필수 필드 결측 시 `NULL`을 반환한다.
- T-008~T-010: 주소 정규화(`parse_address`)와 geocode core/repo를 구현했다. 도로명 fuzzy는 트랜잭션 안에서만 `SET LOCAL pg_trgm.similarity_threshold`를 사용한다.
- T-011/T-016: `AsyncAddressClient`가 실제 raw SQL repo를 연결해 geocode/reverse/search/zipcode/pobox를 호출한다. load job과 consistency report 조회/등록/취소 표면도 추가했다.
- T-012/T-015: FastAPI 앱과 `/v1/address/*`, `/v1/admin/loads`, `/v1/admin/consistency/*` 라우터를 추가했다. `JobQueue`는 DB `load_jobs`를 기준으로 상태를 영속화하고 startup에서 잔존 `running`을 `failed` 처리한다. 실행 직전 `pg_try_advisory_xact_lock` + `FOR UPDATE SKIP LOCKED`로 다중 워커 중복 실행을 막는다.
- T-013a~c: 텍스트 로더는 실제 파일 기반 인덱스를 박아 `psycopg.copy()`로 적재한다. 위치정보요약DB 실제 ZIP은 `bd_mgt_sn`을 직접 제공하지 않으므로 natural key를 보관하고 후처리에서 `tl_juso_text`와 조인해 해소한다. 일부 위치정보요약DB 행은 X/Y가 비어 있어 `geom NOT NULL` 적재에서 제외한다.
- T-013d/T-014: SHP 보조 로더는 ADR-012 대상 9개 레이어만 load plan으로 만들며, GDAL Python binding은 실제 호출 시에만 import한다. delta merge는 `settings.mvm_res_code_actions` 또는 DB `load_codes`에서 온 action map을 받도록 설계했다.
- T-017: epost 보조 우편번호용 `postal_pobox`, `postal_bulk_delivery` COPY 로더를 추가했다.

**실제 파일 검증**:
- `data/juso/202603_도로명주소 한글_전체분/rnaddrkor_seoul.txt` 첫 25행을 실제 CP949로 읽어 `bd_mgt_sn`, `rncode_full`, 건물번호, 우편번호, PNU 매핑을 검증했다.
- `data/juso/202604_위치정보요약DB_전체분.zip`의 `entrc_seoul.txt` ZIP member를 직접 스트리밍해 `sig_cd`, `ent_man_no`, `rncode_full`, `ent_se_cd`, EPSG:5179 X/Y를 검증했다.
- `data/juso/202604_내비게이션용DB_전체분/match_build_seoul.txt`와 `match_rs_entrc.txt`를 읽어 centroid/진입점 좌표와 kind 매핑을 검증했다.
- `data/juso/도로명주소 전자지도/강원특별자치도`의 SHP/DBF 파일로 ADR-012 보조 9개 레이어 load plan을 검증했다.
- 로컬 PostgreSQL(PostGIS)에서 `kor_travel_geo_codex_t017` 테스트 DB를 생성해 DDL 적용 → 실제 파일 샘플 COPY 적재 → `resolve_text_geometry_links()` → `mv_geocode_target` 생성까지 통과 확인 후 DB를 삭제했다.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest -q` → 43 passed, 1 skipped. skipped 1건은 `KTG_TEST_PG_DSN`이 없을 때만 건너뛰는 선택형 실제 PostgreSQL COPY 테스트다.
- `KTG_TEST_PG_DSN='postgresql+psycopg://postgres:postgres@localhost:5432/kor_travel_geo_codex_t017' .venv/bin/python -m pytest tests/integration/test_optional_real_postgres_load.py -q` → 1 passed.
- `.venv/bin/python -m ruff check .` → 통과
- `.venv/bin/python -m mypy src/kortravelgeo` → 통과
- `.venv/bin/lint-imports` → Layered architecture kept

**다음**:
- T-018 CLI를 운영 워크플로 수준으로 완성한다. 이번 작업에서 `load juso/locsum/navi`, `refresh mv`, `validate consistency`, `jobs` 기본 명령은 추가했지만 `load all-sidos`, `load shp-all`, `load epost`, 업로드 batch CLI는 후속이다.
- T-020 OpenAPI export 전에 FastAPI optional extra가 설치되지 않은 환경의 import 실패 정책을 정리한다.

---

## 2026-05-23 (claude, 텍스트 정본 + SHP polygon 하이브리드 전환)

**작업**: ADR-005를 부분 supersede하고 ADR-012(텍스트 정본 1차 + SHP polygon 보조 하이브리드), ADR-016(적재 진행도/정합성 API), ADR-007 복원·재정의를 묶어 사양 단계에서 전환. 사용자 지시: NTFS의 `data/juso` 텍스트 자료 3종(도로명주소 한글_전체분, 위치정보요약DB_전체분, 내비게이션용DB_전체분) 활용으로 완성도 ↑.

**변경 파일**:
- `docs/decisions.md` — ADR-005에 partial supersede 표시 / ADR-007 복원(위치정보요약DB ent_se_cd 기반) / ADR-012 신규 / ADR-016 신규
- `docs/data-model.md` — 마스터 14개 구조로 전면 재작성. 텍스트 1차 4종(`tl_juso_text`, `tl_locsum_entrc`, `tl_navi_buld_centroid`, `tl_navi_entrc`)과 SHP polygon 7종으로 분리. 텍스트 파일 포맷·컬럼 매핑 명시. MV 정의를 텍스트 정본 + 대표 출입구 + centroid fallback + `pt_source` 컬럼으로 재정의. 정합성 케이스 C1~C10 분류표와 `load_consistency_reports` 테이블 추가.
- `docs/backend-package.md` §9 — `loaders/text/`, `loaders/shp/`, `loaders/consistency.py` 분리. `juso_hangul_loader.py` 구현 예시(stdlib csv + `psycopg.copy()`, 인코딩 감지, 진행률 callback). `tl_spbd_buld_polygon` 분리 적재 전략. §9.8(진행도 API), §9.9(정합성 API), §9.10(로그/리포트 정책) 신규.
- `docs/backend-package.md` §10 CLI — `ktgctl load juso/locsum/navi/shp`, `ktgctl validate consistency`, `ktgctl jobs list/status/cancel` 추가.
- `docs/tasks.md` — T-006(18개 테이블), T-007(MV 재정의), T-011(`AsyncAddressClient` 진행도 API), T-013을 T-013a~d로 분할. T-026(정합성 검증) 신규.
- `docs/resume.md` — ADR 확인 목록 갱신 (~ADR-016).
- `CHANGELOG.md` — 정책 전환 기록.

**결정**:
- ADR-012: 적재는 행안부 텍스트 정본 1차 + SHP polygon 보조 하이브리드. GDAL은 polygon 적재에만 사용. ADR-005의 GDAL Python binding 결정은 partial supersede.
- ADR-007 재정의: 대표 출입구 선택은 위치정보요약DB의 `ent_se_cd='0'` 기반. 출입구가 0개인 건물은 내비게이션용DB centroid fallback (MV의 `pt_source` 컬럼으로 출처 노출).
- ADR-016: 적재 진행도(`load_status`/`list_load_jobs`/`submit_load`/`cancel_load`)와 정합성 리포트(`run_consistency_check`/`consistency_report`)를 라이브러리·REST·디버그 UI에 일급으로 노출. C1~C10 케이스를 `load_consistency_reports` JSONB로 영속화.
- MV `mv_geocode_target` 컬럼명: `ent_pt_5179` → `pt_5179`, `ent_pt_4326` → `pt_4326` + `pt_source ∈ {entrance, centroid}` 추가.
- PNU 매핑(`mntn_yn 0→1, 1→2`, ADR-010)을 `tl_juso_text.pnu` generated stored column으로 박음.

**검증**: 문서 전용 변경. T-013a~T-013d(텍스트/SHP 분리 로더), T-026(정합성) 구현 시 reference.

**다음**: T-005 (`infra/engine.py`). 이후 T-006(DDL)부터 ADR-012의 14개 테이블 구조로 진행.

---

## 2026-05-23 (claude, 사양 리뷰 종합 반영)

**작업**: 두 차례 리뷰 의견(v1 기반 5건 + master 기반 5건)에 사용자 보완을 더해 사양 단계에서 미리 묶어 반영.

**변경 파일**:
- `SKILL.md` — §4 DO NOT 11~13 추가: (11) 공간 술어 형변환 금지·반경은 5179 meter, (12) bulk param 한도, (13) 작업 큐 영속화.
- `docs/data-model.md` — MV에 `idx_mv_geom5179` 추가 / "MV 갱신 모드" 절 (평시 CONCURRENTLY vs 분기 shadow MV swap, lock_timeout/인덱스 이름/권한/prepared statement invalidation 주의) / "공간 쿼리 가이드" (5179 meter 기준 CTE 예시, ent_pt_4326 응답 전용) / 행정 polygon 4326 변환 view (`v_kodis_bas_4326`, `v_scco_emd_4326`) / "PNU 조립" (mntn_yn 0/1 → 1/2, infra/generated column 위치) / "MVM_RES_CD 한 배치당 PK 단일화 가정" + 깨질 시 dedup CTE.
- `docs/architecture.md` — "적재 ↔ 서빙 단일 스키마 + MV" 강조 절.
- `docs/backend-package.md` §7.1 — engine factory DSN 보정 제거, settings.pg_dsn 신뢰. §9.7 — `load_jobs` 영속 테이블, lifespan recovery, advisory lock + FOR UPDATE SKIP LOCKED 패턴.
- `docs/decisions.md` — ADR-010(PNU 매핑 + 조립 위치 infra), ADR-011(작업 큐 `load_jobs` 영속화 + 다중 워커 안전성).
- `docs/tasks.md` — T-006/T-007/T-015에 본 ADR 인용.
- `docs/resume.md` — ADR 확인 목록 갱신.
- `CHANGELOG.md` — 정책 변경 기록.

**결정**:
- ADR-010: PNU 11번째 자리 매핑은 `0→1, 1→2`. 조립은 `infra/`(또는 generated stored column). `core/`는 의미론적 `mntn_yn`만 보관.
- ADR-011: `load_jobs` 별도 테이블에 작업 상태 영속화. lifespan startup에서 잔존 running→failed, queued는 payload 존재 여부에 따라 재큐잉/failed. 다중 워커 안전성은 `pg_try_advisory_lock` + `FOR UPDATE SKIP LOCKED`.
- 공간 쿼리: 반경/nearest는 5179(meter) 기준, 4326은 응답 전용. 술어 안에 `ST_Transform(t.geom, ...)` 금지.
- MV 갱신: 평시 CONCURRENTLY, 분기 풀로드는 shadow MV + RENAME swap (lock_timeout, prepared plan invalidation 명시).

**참고**: 본 변경은 모두 문서/사양 보강이며 코드 변경 없음. T-006/T-007/T-013/T-015 진행 시 본 ADR과 가이드를 reference로 적용.

**다음**: T-005 (`infra/engine.py`). 사양상 settings.pg_dsn을 그대로 신뢰하므로 구현 비용이 줄어듦.

---

## 2026-05-23 (codex, T-004 + 실제 SHP/DBF 검사)

**작업**: T-004 DTO 6종 구현 및 `data/juso/도로명주소 전자지도` 실제 파일 읽기 테스트 추가

**변경 파일**:
- 신규: `src/kortravelgeo/dto/geocode.py`, `src/kortravelgeo/dto/reverse.py`, `src/kortravelgeo/dto/search.py`, `src/kortravelgeo/dto/zipcode.py`, `src/kortravelgeo/dto/pobox.py`, `src/kortravelgeo/dto/admin.py`
- 신규: `src/kortravelgeo/loaders/juso_map.py`
- 신규: `tests/unit/test_dto_geocode.py`, `tests/unit/test_dto_reverse.py`, `tests/unit/test_dto_search_zipcode_pobox_admin.py`
- 신규: `tests/integration/test_juso_map_files.py`
- 갱신: `src/kortravelgeo/dto/__init__.py`, `pyproject.toml`, `docs/tasks.md`, `docs/resume.md`, `CHANGELOG.md`

**결정**:
- DTO는 `docs/backend-package.md` §4의 wire contract를 우선해 pydantic v2 frozen model로 작성했다.
- `type` 필드는 vworld/API wire field이므로 DTO 파일별로 `A003` ruff ignore를 한정 적용했다.
- pydantic runtime이 nested DTO 타입을 해석해야 하므로 `GeocodeResponse`, `ReverseResultItem`, `SearchResultItem`의 address DTO imports는 runtime import로 유지하고 해당 파일에만 `TC001` ignore를 한정 적용했다.
- GDAL 적재 구현은 T-013 범위로 남긴다. 다만 이번 작업에서 순수 Python으로 SHP/DBF 헤더를 직접 열어 `강원특별자치도/51000`의 11개 마스터 레이어와 `TL_SPBD_BULD` 필드(`BD_MGT_SN`, `BULD_MNNM`, `MVM_RES_CD`, `RN_CD`, `SIG_CD` 등)를 검증했다.

**검증**:
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest -q` → 28 passed. 실제 파일 경로 `data/juso/도로명주소 전자지도/강원특별자치도/51000/*.shp|*.dbf|*.shx`를 열어 검사함.
- `.venv/bin/python -m ruff check .` → 통과
- `.venv/bin/python -m mypy src/kortravelgeo` → 통과
- `.venv/bin/lint-imports` → Layered architecture kept

**다음**: T-005 — `infra/engine.py` async engine factory + 통합 테스트 준비.

---

## 2026-05-23 (claude, epost 데이터셋 정책)

**작업**: 우편번호 외부 API 활용 정책을 ADR-009로 확정하고 관련 문서 보강.

**변경 파일**:
- `docs/decisions.md` — ADR-009 추가 (epost 15000302, `downloadKnd=1` 분기 1회 전체 적재. 실시간 lookup 15056971 미도입).
- `docs/external-apis.md` — epost 절 보강: 데이터셋 ID 15000302, `downloadKnd` 4종 표, 분기 1회 전체 적재 흐름, 미도입 API(15056971) 명시. 한눈에 표에도 데이터셋 ID + ADR 인용.
- `docs/data-model.md` — `postal_pobox`/`postal_bulk_delivery` 위에 epost 15000302 ZIP 적재 출처와 ADR-009 인용.
- `.env.example` — `KTG_EPOST_API_KEY` 위 주석에 데이터셋 ID + ADR-009 표기.
- `CHANGELOG.md` — `### Added`에 ADR-009 요약.

**결정**:
- ADR-009: 우편번호 매칭은 epost 데이터셋 15000302의 전체 ZIP(`downloadKnd=1`)을 **분기 1회** 받아 `postal_pobox`/`postal_bulk_delivery`를 TRUNCATE → INSERT. 변경분 누적 미운영. 실시간 lookup API(데이터셋 15056971) 미도입.

**검증**:
- 본 실행 환경(원격 컨테이너)은 `openapi.epost.go.kr` 외부망이 차단되어 직접 호출은 못 했다. 데이터셋 ID와 `downloadKnd` 4종 정의는 공공데이터포털 검색 결과로 확정. 사용자 WSL 환경에서 키 재발급 후 `curl ... -G --data-urlencode "downloadKnd=1"`로 응답을 마지막 점검 권장.
- 사용자가 채팅에 노출한 서비스 키는 즉시 재발급(또는 활용중지) 권장. 본 PR/문서/`.env.example`에 평문 커밋 없음.

**다음**: T-017(`pobox_loader.py`, `bulk_loader.py`) 구현 시 본 ADR을 reference로 적용. CLI에 `ktgctl load epost --kind=full` 같은 entry를 두고 운영은 systemd timer로 분기 트리거.

---

## 2026-05-23 (claude, GDAL 셋업 문서)

**작업**: PR #3 마무리 — GDAL 시스템 의존성을 문서로 못박는다.

**변경 파일**:
- 신규: `docs/dev-environment.md` (WSL ext4 기준 셋업, conda/Docker 대안)
- 갱신: `docs/geocoding-readiness.md` (체크리스트 0번 항목 — 시스템 GDAL 설치)
- 갱신: `docs/resume.md` ("알려진 함정"에 GDAL 버전 미스매치, `libgdal-dev` 누락)
- 갱신: `SKILL.md` §2 (빠른 시작에 `apt install libgdal-dev` + `gdal==$(gdal-config --version)` 핀 추가)
- 갱신: `pyproject.toml` (`loaders` extra 위 주석 — 시스템 의존성/Docker 권장)
- 갱신: `docs/decisions.md` (ADR-008 — 시스템 GDAL과 동일 버전 핀)

**결정**:
- ADR-008: `loaders` extra는 `pip install "gdal==$(gdal-config --version)"`로 시스템과 동일 버전 핀. 운영·CI는 `osgeo/gdal:*` Docker 베이스 표준화. ADR-005 보강.

**검증**: 문서 전용 변경이라 코드 테스트 영향 없음. T-013 진행 시 실제 GDAL 환경에서 `dev-environment.md` 절차로 재현 가능.

**다음**: T-004 (DTO 6종).

---

## 2026-05-23 (codex, 리뷰 3차 반영)

**작업**: PR 리뷰 반영 — 설정 싱글톤 helper 역할 분리

**변경 파일**:
- 갱신: `src/kortravelgeo/settings.py`, `tests/unit/test_settings.py`, `docs/backend-package.md`

**결정**:
- `reset_settings()`는 인자 없이 싱글톤을 비우는 역할만 맡는다.
- 테스트나 명시 주입이 필요할 때는 `set_settings(settings)`를 사용한다.

**다음**: 기존 다음 작업 유지 — T-004 나머지 DTO 작성.

---

## 2026-05-23 (codex, 리뷰 2차 반영)

**작업**: PR 리뷰 항목 5~10 반영 — DTO 필수성, validator 범위, CLI exit, ruff ignore, 예외명, namespace package 정리

**변경 파일**:
- 갱신: `src/kortravelgeo/dto/address.py`, `src/kortravelgeo/cli/main.py`, `src/kortravelgeo/exceptions.py`, `pyproject.toml`
- 갱신: `tests/unit/test_dto_address.py`, `tests/unit/test_exceptions.py`
- 갱신: `docs/backend-package.md`, `docs/decisions.md`
- 삭제: `src/kortravel/__init__.py`

**결정**:
- `RefinedAddress.structure`는 사양대로 필수 `AddressStructure`로 둔다.
- 빈 문자열 → `None` 변환 validator는 optional address fields에만 적용하고, `level0`은 빈 문자열을 명시적으로 거부한다.
- `typer.Exit`는 인스턴스(`raise typer.Exit()`)로 raise한다.
- `N815` ruff ignore는 vworld 호환 필드가 있는 `dto/address.py`에만 한정한다.
- base 예외명은 `KorTravelGeoError`로 확정한다(ADR-014).
- `kortravel` parent는 PEP 420 implicit namespace package로 둔다(ADR-015).

**다음**: 기존 다음 작업 유지 — T-004 나머지 DTO 작성.

---

## 2026-05-23 (codex)

**작업**: PR 리뷰 반영 — 설정 기본값을 사양과 맞추고 README에 법적·데이터 사용 한계 추가

**변경 파일**:
- 갱신: `src/kortravelgeo/settings.py`, `.env.example`, `tests/unit/test_settings.py`, `README.md`

**결정**:
- `epost_download_url` 기본값은 브라우저 다운로드 페이지가 아니라 공공데이터포털 OpenAPI endpoint(`http://openapi.epost.go.kr/postal/downloadAreaCodeService/downloadAreaCodeService/getAreaCodeInfo`)로 둔다.
- `pg_statement_timeout_ms` 기본값은 사양값 5초(`5000`)로 둔다. 별도 ADR 없이 사양에 맞춘다.
- `api_default_radius_m` 기본값은 역지오코딩 hit rate를 위해 사양값 `200`으로 둔다.
- `api_cors_origins` 기본값은 빈 tuple로 둔다. localhost 허용은 `.env` override에서만 명시한다.
- README에 MIT 라이선스가 코드/문서에만 적용되고 외부 데이터/API 응답은 각 제공처 약관을 따른다는 한계를 명시했다.

**다음**: 기존 다음 작업 유지 — T-004 나머지 DTO 작성.

---

## 2026-05-22 (codex)

**작업**: T-001~T-003 구현 — Python 패키지 스캐폴드, 설정, 공통/주소 DTO와 단위 테스트 추가

**변경 파일**:
- 신규: `pyproject.toml`, `.env.example`
- 신규: `src/kortravel/__init__.py`, `src/kortravelgeo/__init__.py`, `src/kortravelgeo/version.py`, `src/kortravelgeo/py.typed`
- 신규: `src/kortravelgeo/settings.py`, `src/kortravelgeo/exceptions.py`, `src/kortravelgeo/client.py`, `src/kortravelgeo/cli/main.py`
- 신규: `src/kortravelgeo/dto/common.py`, `src/kortravelgeo/dto/address.py`
- 신규: `tests/unit/test_settings.py`, `tests/unit/test_dto_common.py`, `tests/unit/test_dto_address.py`
- 갱신: `CHANGELOG.md`, `docs/tasks.md`, `docs/resume.md`

**결정**:
- import-linter는 도구 제약상 `root_package = "kortravel"`와 `containers = ["kortravelgeo"]` 조합으로 설정한다. 이는 문서의 `kortravelgeo` 계층 계약과 같은 의미이며 실제 도구 실행이 통과하는 형태다.
- `AsyncAddressClient`와 CLI는 이번 범위에서 import/install 검증을 위한 자리표시자로만 둔다. 실제 지오코딩 기능은 T-010/T-011에서 구현한다.
- 사용자가 지정한 SHP 기준 경로 `data/juso/도로명주소 전자지도`를 확인했다. 강원도 샘플의 11개 DBF 필드는 문서의 마스터 레이어(`TL_SPBD_BULD`, `TL_SPBD_ENTRC`, `TL_SPRD_MANAGE` 등)와 맞는다.

**검증**:
- `pip install -e ".[dev]"` 통과
- `pip install -e ".[api,dev]"` 통과
- `TMPDIR=/tmp TMP=/tmp TEMP=/tmp .venv/bin/python -m pytest -q` → 10 passed
- `.venv/bin/python -m ruff check .` → 통과
- `.venv/bin/python -m mypy src/kortravelgeo` → 통과
- `.venv/bin/lint-imports` → Layered architecture kept

**참고**:
- 현재 작업 디렉토리가 `/mnt/f` NTFS 위라 문서의 WSL/NTFS 경고가 그대로 적용된다. 기본 `TMP`/`TEMP`가 Windows Temp(`/mnt/c/...`)를 가리키면 pytest 캡처가 시작 전 실패하므로 검증 시 Linux `/tmp`를 명시했다.
- `loaders` extra는 현재 환경에 `gdal-config`가 없어 설치 검증하지 않았다. T-013에서 GDAL Python binding 설치 환경과 함께 별도 검증한다.

**다음**: T-004 — 나머지 DTO(`geocode`, `reverse`, `search`, `zipcode`, `pobox`, `admin`)와 단위 테스트 작성.

---

## 2026-05-22 (human, 추가 명시)

**작업**: 사용자 추가 지시 반영 — 프로젝트/패키지 식별자 정정, WSL/NTFS 개발 정책, 데이터 위치(NTFS의 `data/`) 명시

**변경 파일**:
- 갱신: `README.md`, `AGENTS.md`, `SKILL.md`, `CHANGELOG.md`, `docs/architecture.md`, `docs/backend-package.md`, `docs/code-guide-for-beginners.md`, `docs/geocoding-readiness.md`, `docs/reflection-summary.md` 외 일괄 치환 대상 전부

**결정**:
- 식별자 통일: GitHub 저장소 = `kor-travel-geo`, Python import = `kortravelgeo`, CLI = `kor-travel-geo`, env prefix = `KTG_`, PostgreSQL DB = `kor_travel_geo`, 프론트엔드 패키지 = `kor-travel-geo-ui`
- PC 개발은 WSL ext4 위에서, 작업 완료 시 NTFS로 카피. 데이터(`data/`)는 NTFS 측에만 두고 ext4 작업 디렉토리는 심볼릭 링크/절대경로로 참조
- 테스트(특히 통합/e2e/전국 검증)는 NTFS의 `data/`를 reference로 삼는다

**참고**: 이번 변경은 코드를 새로 만들기 전 사양 단계에서의 명확화이며, ADR은 추가하지 않음(향후 결정이 뒤집힐 때 ADR로 별도 기록).

**다음**: T-001 (`pyproject.toml` 신규 작성). pyproject.toml의 `name = "kor-travel-geo"`, scripts `kor-travel-geo = "kortravelgeo.cli.main:app"`, importlinter `root_package = "kortravelgeo"`로 시작.

---

## 2026-05-22 (human)

**작업**: 신규 사양(`kortravelgeo` 패키지의 PostgreSQL+PostGIS 재구현 + `kor-travel-geo-ui` 프론트엔드)을 master 문서에 반영

**변경 파일**:
- 신규: `SKILL.md`, `CHANGELOG.md`
- 신규 (`docs/`): `architecture.md`, `decisions.md`, `data-model.md`, `tasks.md`, `resume.md`, `journal.md`, `backend-package.md`, `frontend-package.md`, `agent-guide.md`, `external-apis.md`
- 갱신: `AGENTS.md`, `README.md`, `docs/address-db-schema.md`, `docs/code-guide-for-beginners.md`, `docs/geocoding-readiness.md`, `docs/reverse-geocoding.md`, `docs/spatialite-vworld-implementation.md`
- 신규: `docs/reflection-summary.md` (반영 내용 요약)

**결정**:
- ADR-001 ~ ADR-006, ADR-013을 `docs/decisions.md`에 초기 기록
- 응답 구조는 vworld와 1:1 호환, 자체 확장은 `x_extension`만 (ADR-003)
- 라이브러리 API는 async-only (ADR-002)
- 로더는 GDAL Python binding 사용, `ogr2ogr` subprocess 폐기 (ADR-005)

**참고**: 첨부받은 두 docx 사양서가 우선이며, 기존 SpatiaLite 문서와 충돌하는 부분은 모두 PostgreSQL + PostGIS / `kor-travel-geo` 기준으로 갱신함.

**다음**: T-001 (`pyproject.toml` 신규 작성).

---

## 2026-05-22 (human, 이전)

**작업**: 기존 SpatiaLite 기반 구현(`kortravelgeo`)을 `v1` 브랜치로 이관하고 master를 문서·repo 설정만 남도록 정리

**변경 파일**: 삭제 — `alembic/`, `alembic.ini`, `debug-ui/`, `pyproject.toml`, `src/`, `tests/`

**메모**: master는 새 사양으로 처음부터 다시 구현한다. 이전 구현은 `v1` 브랜치에서 참조 가능.

## 2026-10-05 common Dagster 복구·UI 채택 후보

- ADR-068: UNKNOWN 격리, run/lease CAS, 유한 keyset 순회, 멱등 verify 인프라 재시도, 공통 로그인·메뉴·운영 UI.
- WSL/ext4: backend 1782 PASS/101 SKIP, ruff·mypy·lint-imports PASS; Dagster 관련 150 PASS; frontend 231 PASS, lint/type/build/React Doctor PASS.
- 기존 PostgreSQL의 독립 임시 schema 소유권·lease 경쟁 7 PASS. DB/RustFS 서비스 lifecycle 변경 없음.
- common 후보 426de4fb의 두 독립 리뷰 PASS와 공개 타입 이관 수정 반영. geo 두 리뷰/live E2E/CI/PR 머지는 진행 중이며 아직 완료로 세지 않는다. RSS 실측은 NOT_RUN.

## 2026-10-05 공통 Dagster 복구·UI 최종 검증

[최종 리뷰·실행 증거](reviews/2026-10-05-common-dagster.md): 제품4c59efe·공통73e3ff8, 두 독립 최종 PASS·열린0. 전체1787 PASS/111 SKIP·focused153·UI231·PostgreSQL17·Linux Chromium/Firefox각13항목 PASS. 초기 코드에서 재현한 checkpoint·provider·게시 경계 결함을 수정했다. PR570의 문서 포함 최종 checks PASS 후 common26 다음에 merge한다. 기존 사용자 checkout/원천 데이터는 보존하며 운영 배포·worker kill·RSS는 후속이다.

## 2026-11-20 — 실제 사용 Python profile과 앱 wheel cache 결합

- 병합 649 cache를 상속하고 Common76 immutable 694b814 정책의 실제 사용 97개를 API·CS·기존 CI 설치에 같은 constraints로 반영했다. setuptools/wheel 및 최종 pip26.3도 실제 소비 경로로 고정한다.
- GDAL 단계/native 검사는 보존하며 앱 cache는 SOABI/GNU libc/libgdal 버전으로 분리한다. 이전 후보 거부·실제 pip resolver RED/GREEN과 ARM3.12 metadata-only 호환 해석을 확인했다. 새 운영 이미지/cache hit는 아직 주장하지 않는다.
- 기존 31ad4 운영 전체 설치 맵(API62/CS103)과 새 정책 차이를 구분했다. 자세한 범위와 한계는 docs/shared-backend-application-alignment.md에 기록했다. UI·앱 소스·schema·수집·CI 순서는 변경하지 않는다. Geo644 최종 보고서 HOLD는 별개다.
