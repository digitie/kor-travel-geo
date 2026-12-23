- [/] Common UI 0.2.10·tokens 0.1.11·toast 0.1.10 적용·프론트엔드 정책 기준 `02d08af`(Draft).
- [/] H1-B — Common 고정을 py-v0.1.0.dev7 `088fa94`(heartbeat 재시작 고리 수정 포함)로(Draft). code-server command·healthcheck는 Manager #687.

- [/] H1 — 상태 점검 interpreter 제거: API HEALTHCHECK curl 전환·UI 이미지 curl 설치(Draft PR, 리뷰·머지 대기). Manager Compose 전환과 code-server heartbeat(Common #111 머지 후 재고정)는 별도.
- [/] Pinvi650 — 공식 원천/실제COPY·MV·HTTP·두브라우저 WSL증거 완료, 최종리뷰·CI후Geo623머지. 운영0건원인은미확정이며동일endpoint/worker·DB/MV·요청입력의최종prod대조는Claude담당; 실제확인전이슈열림.
# tasks.md — 백로그

열린 `[ ]`(진행 중/대기/보류) task만 두는 백로그. 완료·종료 이력은
[`docs/tasks-done.md`](tasks-done.md), 진척·"다음 한 작업"은 [최신 일지 조각](journal-guide.md)과 [`docs/resume.md`](resume.md)가
정본이다. 작성·유지 규약(역할 표·라우팅·ID 스킴·entry 형식)은
[`docs/tasks-rule.md`](tasks-rule.md), PR/리뷰 루프·병행 운영 같은 작업 진행 규칙은
[`docs/runbooks/agent-workflow.md`](runbooks/agent-workflow.md)를 본다. 현재 상태와 세션 연속성은
[`CLAUDE.md`](../CLAUDE.md)가 정본이다.

작업 항목은 `T-NNN` 형식의 ID로 관리한다(번호 배정은 tasks-rule.md §3). 새 작업은
"대기"의 우선순위 순서대로 들어가고, 진행 중이 되면 담당자를 표시한다. 완료된 작업은
`tasks-done.md` 상단에 누적한다.

## 대기

> 번호 배정 순서·ID 스킴(ADR-050)은 [`docs/tasks-rule.md`](tasks-rule.md) §3을,
> 두 에이전트 병행 권장 순서·병행 운영 원칙(PR/리뷰 루프)은
> [`docs/runbooks/agent-workflow.md`](runbooks/agent-workflow.md)를 본다.

- [/] **T-329** — 공용 운영 콘솔(common ops console) 채택 (규모 L, **P1 — Codex 진행**; 2026-12-12 소유자가 P2에서 P1로 올림,
  같은 날 Claude → Codex 인계). **인계 안내 정본: [`docs/ops-console-adoption-guide.md`](ops-console-adoption-guide.md).**
  완료: ① #669 원장 `0033`·common py dev8 ② #670 요청 ID·로그·호출 로그·보존 ③ #671 `WS /v1/ops/live`·ticket·capabilities
  ④ #672 Dagster 브리지·실패 서명·경보 `0034` ⑤ #673 `{ops}` REST·동작 ⑥a #674 UI 계약 모델. 열린 draft: PR⑥b(관리 UI 전환·
  옛 `/v1/ops/legacy-dagster/*`·실패 sensor·`ops.run_failure_alerts` 제거 `0035`) — common 합본 릴리스(py dev9 + ui ~0.2.11)
  재핀 전 머지 금지; #676(재실행 `unchanged`·`unknown` 재확인·DB 연결 예산). 남은 일·배포·핀·반복 리뷰 지적은 안내 문서.
  **알려진 공백(후속, 지금 하지 않음)**: geo DB 역할이 `kor_travel_geo_app` 하나라(migration·runtime 공용) 설계 §5.7 "runtime
  역할은 `emit_event` EXECUTE만"이 권한으로 강제되지 않는다 — 원장 직접 쓰기, `ops_action` 감사 행 삭제(소유자 예외)·TRUNCATE·
  DISABLE TRIGGER가 막히지 않는다(관례로만 보호). 별도 runtime 역할은 Manager(역할 생성)+geo(DSN 분리·grant revision) 후속.

- [ ] **T-339** — 시군구를 적지 않은 도로명 주소의 첫 답 (규모 S, #728 후속). `infra/geocode_repo.py::_LOOKUP_ROAD`는 `중앙로 1`이나
  `충청북도 중앙로 1`처럼 시군구가 없는 주소에 같은 주소 가운데 하나를 신뢰도 1.0으로 준다. 지번은 이미 모호하다고 알린다.
  - 수용 기준: 같은 주소가 다른 시군구에도 있으면 `ambiguous`로 알리고 후보를 준다. 한 곳뿐이면 지금과 같다.

- [ ] **T-343** — 시나 구 한쪽만 적은 지번 (규모 S, #728 후속). `경남 합포구 월영동 1`은 도로명과 달리 로컬에서 찾지 못한다. 지번 조회가
  시군구 이름을 통째로 비교하기 때문이며 전부터 그랬다. 구를 빼고 시까지만 적은 지번(`경기도 용인시 포곡읍 삼계리 1`)도 옛 이름 표에
  있는 동·리만 찾는다. 구가 생긴 뒤에 그 시에 들어오거나 이름이 바뀐 곳은 표에 없다.
  - 수용 기준: 구 이름이 그 시도에 하나뿐이면 `창원시 마산합포구`로 적은 것과 같은 답을 준다. 시까지만 적었으면 그 시의 모든 구에서
    찾아 한 곳이면 그 답을, 둘 이상이면 모호하다고 알린다.

- [ ] **T-340** — PinVi가 `ambiguous`를 함께 넘기기 (규모 S, #728 후속, PinVi 저장소). PinVi의 `/geo/geocode`는 후보만 넘기고 모호하다는
  표시를 빠뜨린다. 지금 이 API를 쓰는 화면은 없다. 화면이 생기기 전에 한다.
  - 수용 기준: 응답에 `ambiguous`가 있고, 화면은 모호한 답의 첫 후보를 정답으로 쓰지 않는다.

- [ ] **T-341** — CI에서 관리 웹 이미지 시험 (규모 S, #728 후속). CI는 이미지에 담을 파일로 화면을 띄우지만 Dockerfile 빌드와 지도
  worker는 시험하지 않는다.
  - 수용 기준: CI가 Dockerfile로 이미지를 만들고, 그 이미지에서 로그인 화면과 지도 worker 파일이 열리는지 확인한다.

- [ ] **T-344** — RustFS 설정 저장 방식 정리 (규모 M, #728 후속, common T-520과 함께).

- [ ] **T-330** — **[향후]** 컨테이너 베이스 이미지를 common T-510 권장안으로 통일·발견 사항 최적화 (규모 M~L(API), 착수 시점
  미정). **권장안이며 강제가 아니다** — 정본 [common 컨테이너 베이스 이미지 권장안](https://github.com/digitie/kor-travel-common/blob/main/docs/standards/container-base-images.md)
  (§3 권장 베이스·§4 digest·§6 다단계/non-root/런타임 최소·§7 QEMU·§8.2 geo 항목)과 common T-510(조사·"geo API slim 판정"
  위험 G-1~G-5·확인 V-1~V-6). 따르지 않는 부분은 권장안 §10대로 예외 사유를 남긴다.
  - **API**(`docker/api.Dockerfile`): 지금 `python:3.12-trixie`(full, tag만)·단일 단계·root, `build-essential`/`libgdal-dev`가
    런타임에 남음 → `python:3.12-slim-trixie@sha256:<index digest>` builder→runtime. GDAL 바인딩은 builder에서만 컴파일
    (`gdal==$(gdal-config --version)` + 일치 검사 유지), runtime은 `libgdal36`(`apt-cache policy`로 이름 확인) 또는 `gdal-bin`·
    `7zip`·`curl`·PGDG `postgresql-client-18`·`zstd`만. non-root 전환은 `/app/data` 권한 계획(dagster `appuser` + `chown` 패턴,
    Manager compose 마운트 소유권은 짝 PR)과 함께. trixie 유지(GDAL ≥ 3.8 — trixie 3.10.3, bookworm 3.6).
  - **`[loaders]` 정리 후보**: `geopandas`·`shapely`·`fiona`·`pyogrio`는 import 0건(`osgeo`만 `loaders/shp/polygons_loader.py`·
    `loaders/sppn_makarea_loader.py`) — 확인 후 제거. fiona·pyogrio wheel은 자체 libgdal을 묶어 GDAL이 두 벌 들어가고 QEMU에서
    설치가 느리다(geo API arm64 빌드 약 40분).
  - **QEMU**: 2026-10-15 OOM 이력(CPU2·2GiB, GDAL 컴파일 659초에 OOM) → `parallel=1` 유지, 사전 빌드 GDAL wheel 베이스는 선택.
    cache mount `id`에 `${TARGETARCH}` 포함, wheel 우선(`--only-binary`), 공용 buildx builder 하나(`kt-multiarch`).
  - **dagster**(`kor-travel-geo-dagster/docker/dagster.Dockerfile`): `python:3.12-slim@f77ac9e4…` → 권장 digest(API와 같은 값 —
    G-4 GDAL wheel cache ABI 경로), `tests/test_image_constraints.py`의 `python:3\.12-slim@sha256` 정규식 함께 갱신.
  - **UI**(`kor-travel-geo-ui/Dockerfile`): `node:26.13.1-alpine@6bd9ab43…` → `node:26.13.1-trixie-slim@sha256:…`, `next build`는
    `$BUILDPLATFORM`에서 하고 대상 arch에는 런타임 `node_modules`만(transport frontend 선례), `experimental.cpus` 유지.
  - 완료 조건: common T-510 V-1~V-6 통과 + 전후 이미지 크기·amd64/arm64 빌드 시간 evidence(G-5). Dockerfile 변경은 착수 PR에서 한다.

- [ ] **T-338** — 운영 백업 복원 시험 (규모 S, 소유자가 실행을 정할 때까지 대기). 운영 백업 하나를 개발 장비의 임시 DB에 복원해 백업만으로
  되살릴 수 있는지 확인한다. 방법, 필요한 디스크와 시간, 멈추는 조건, 정리는 [복원 시험 계획](runbooks/restore-rehearsal-plan.md)에 있다.

T-178a~T-178f Claude Code 리뷰 후속과 T-177 파일 기반 full-load e2e 재검증은 모두 닫혔다.
T-177은 T-073 shell script에 맞추지 않고, opt-in pytest 통합/e2e가 실제 파일을 읽어 scratch
PostgreSQL DB를 구축하는 방향으로 완료했다. 상세 계획과 Task 분해는
[`docs/t177-file-driven-full-load-e2e-plan.md`](t177-file-driven-full-load-e2e-plan.md), 최종
성능 수용은 [`docs/t177h-benchmark-acceptance.md`](t177h-benchmark-acceptance.md)가
정본이다.

### T-325 잔여 — reverse 성능 판정

- [ ] **T-325 잔여 검증** — 남은 것은 reverse p50 회귀 5% 미만이라는 기준 하나다. 구현 뒤 조회 경로가 여러 번 바뀌어 당시 base와
  비교하는 측정은 뜻이 없어졌다. 소유자가 "추가된 경로의 비용 측정(요청당 약 2.5µs)으로 갈음"을 정하면 닫는다. 관리 UI 확인과
  활성화 직후 캐시 비움은 끝났다([완료 기록](tasks-done.md)).
- (보류) phase 2 — 코드 단위 인벤토리 + `POST /v2/dataset/changes`(ADR-069 후속). 소유자 결정 뒤 번호 부여.

### T-326 — odroid 이전 뒤 남은 확인 (ADR-070)

이전, 풀로드, `mv_refresh` 상한 결정은 끝났다([완료 기록](tasks-done.md)). 아래만 남았다.

- [~] **T-326a** — T-055 절차의 남은 odroid 실측. `mv_refresh` 중 코드 서버 메모리는 쟀고 OOM은 없었다.
  - 남은 것: `db_backup` 중 코드 서버 메모리 최대값(다음 정기 백업 뒤 읽기만 하면 된다), fio·sysbench 부하 측정(운영에 부하를 주므로
    할지와 시각을 소유자가 정한다. 하지 않기로 하면 닫는다).
- [ ] **T-326c** — 이전 뒤 정리.
  - G-01 후속 d: concierge가 새 정의의 첫 `data_token`을 기준선으로만 저장했는지 확인한다. Map은 확인했다.
  - `docs/deploy/docker-compose.geo-source-vol.yml` 삭제: Manager compose에 원천 폴더와 `geo-materialize` 볼륨이 상시로 들어가거나
    `source_rebuild_db` 경로를 쓰지 않기로 정한 뒤 지운다.

## 보류 (외부 조건)

- [ ] **T-063** — N150/Odroid 비교 측정. N150의 geo는 은퇴해 두 장비를 비교할 대상이 없다. 지금 장비의 측정은
  `docs/reviews/current-hardware-*`에 있다. 소유자가 확인하면 필요 없어진 항목으로 닫는다.
