# tasks-done.md — 완료/아카이브 task 이력

## 2026-10-24 — npm 보안·버전 정합 소스 완료

- [x] **T-349 — 원천 검사가 되돌린 그룹 알리기** (2026-12-26, #744, by claude). 검증 기준이 바뀌어 되돌린 그룹의 ID와 카테고리를 검사 응답의
  `revalidation_groups`에 담고, 화면이 그 그룹을 짚는다. 고른 검사 항목이 쓰지 않는 그룹도 알린다.

- [x] **T-350 — 원천 검사가 확인하지 못한 저장소 알리기** (2026-12-26, #744, by claude). 저장소가 꺼져 있거나 설정이 잘못되었거나 답하지 않으면
  검사 응답의 `unverified_storages`에 까닭을 담는다. 화면은 이때 검사를 마쳤다고 알리지 않는다.

- [x] **T-352 — `/version`에 소스 커밋** (2026-12-26, #743, by claude). `/version`이 공통 규약과 같은 `commit` 필드로 이미지를 만든 커밋을
  준다. 이미지 안의 파일에 적으므로 컨테이너를 바꿔도 옛 커밋이 남지 않는다. 백업과 릴리스 기록도 같은 값을 쓴다.

- [x] **T-351 — 업로드 창을 닫은 뒤의 실패 알리기** (2026-12-26, #742, by claude). 원천 파일의 업로드, 사전 점검, 등록, 세션 열기가 창을 닫은 뒤 실패하면
  알림을 띄운다. 창이 열려 있으면 전처럼 창 안에만 보인다.

- [x] **T-345 — 이름이 "로"로 끝나는 법정동의 지번** (2026-12-25, #738, by claude). 남성로·시장북로(대구 중구)와 세종로(서울 종로구)는
  시도나 시군구를 함께 적으면 지번으로도 찾는다. 도로명 주소와 지번이 서로 다른 건물이면 `ambiguous`로 알리고 둘 다 준다. `road_address`로 물은 도로명 주소는 전과 같이 하나로 답한다.

- [x] **T-346 — 비슷한 도로명으로 찾은 답이 여러 시군구에 있을 때** (2026-12-25, #738, by claude). 가장 비슷한 후보를 시군구마다 한 건씩
  찾고, 둘 이상이면 `ambiguous`로 알리고 모두 준다.

- [x] **T-348 — 로그인 제한을 공용 구현으로 통일** (2026-12-24, #734, by claude). 여러 관리자 계정과 함께 했다. 로그인 실패를 계정별로
  세고 작업 기록은 세지 않는다. 결정은 [ADR-076](adr/076-admin-accounts.md).

- [x] **T-327 — Next.js 16.4.3**. npm 직접/전이 보안 패치와 공통 버전 정합, 이 저장소 기존 테스트 269개·타입·린트·빌드 검증을 반영했다. 최종 게이트와 머지 상태는 [PR](https://github.com/digitie/kor-travel-geo/pull/596), 잔여 상류 권고와 범위는 [정합 기록](npm-security-alignment-2026-10-24.md)을 따른다.

> 완료(`[x]`)·종료(no-go/no-action)·아카이브 history. 진행 중/대기 task는
> [`docs/tasks.md`](tasks.md), 작성·유지 규약은 [`docs/tasks-rule.md`](tasks-rule.md).
> 최신 완료가 위로 누적된다(newest-first).

## 완료

- [x] **T-341 — CI에서 관리 웹 이미지 시험** (2026-12-24, #735, by claude). CI가 배포하는 Dockerfile로 이미지를 만들어 띄우고, 로그인
  화면과 지도 worker 파일, 배포 도구가 부르는 비밀번호 모듈이 열리는지 본다.

- [x] **T-339 — 시군구를 적지 않은 도로명 주소의 첫 답** (2026-12-23, by claude). 시도나 시군구를 빼면 시군구마다 한 건씩 찾는다.
  한 곳이면 그 답이고 둘 이상이면 `ambiguous`다. 후보는 10개까지이고 순서는 늘 같다. 시도만 뺀 `남구 중앙로 2`도 같다.

- [x] **T-343 — 시나 구 한쪽만 적은 지번** (2026-12-23, by claude). 시도나 시군구가 빠졌거나 시·구 한쪽만 적은 지번은 법정동 코드를
  먼저 찾고 그 코드로 번지를 찾는다. 시도를 뺀 지번(`충주시 중앙탑면 탑평리 54-1`)도 이제 찾는다. 맞는 법정동이 둘 이상이면
  `ambiguous`다. 규칙은 [geocode v2](api-reference/v2/geocode.md).

- [x] **T-330 — 컨테이너 베이스 이미지를 common 권장안으로 통일** (2026-12-24 확인, #709). 이미지 세 개의 베이스를 digest로 고정하고
  빌드와 실행 단계를 나눴으며 root로 돌지 않는다. 쓰지 않던 공간 라이브러리 넷도 뺐다. Python 3.14 베이스는 #734에서 올렸다.

- [x] **T-325 — 데이터셋 `data_token` 잔여 성능 판정** (2026-12-24, by claude). 구현 뒤 조회 경로가 여러 번 바뀌어 당시 base와
  비교하는 뜻이 없어졌다. 소유자 결정으로 #728 배포 전후의 geocode·reverse 응답 시간 비교로 갈음한다. 24시간을 다 기다리지
  않고 배포 뒤 16시간 남짓의 기록으로 봤다. reverse는 느려지지 않았고 오류도 없었다. geocode는 그동안 요청이 거의 없어 배포할 때 직접
  불러 잰 값으로 봤다. phase 2는 [백로그](tasks.md)에 보류로 남겼다.

- [x] **T-326a — T-055 절차의 odroid 잔여 실측** (2026-12-24, by claude). `mv_refresh` 중 코드 서버 메모리는 쟀고 OOM은 없었다. 소유자 결정으로
  fio·sysbench 부하 측정과 `db_backup` 중 메모리 측정은 하지 않고, T-325와 같은 비교로 갈음한다.

- [x] **T-063 — N150/Odroid 비교 측정, 하지 않고 닫음** (2026-12-23, 소유자 결정). N150의 geo가 은퇴해 두 장비를 비교할 대상이 없다. 지금 장비의 측정은
  `docs/reviews/current-hardware-*`에 있다.

- [x] **T-342 — 외부 API 키를 관리 화면에서 암호화해 저장** (2026-12-23, #728, by claude). VWorld·juso·우체국 키를 화면에서 저장·교체·
  삭제한다. DB에는 암호문만 있고 저장한 값이 환경 변수보다 먼저다. RustFS 비밀 키도 같은 방식이다.
  절차는 [런북](runbooks/stored-credentials.md).

- [x] **T-337 — 오래된 백업 경보와 배포 전후 일정 확인** (2026-12-23, #728, by claude). 백업 일정이 꺼지면 실패한 실행도 남지 않아 알 수
  없었다. 마지막으로 쓸 수 있는 백업의 시각을 지표로 내고 간격에 여유(최대 3일)를 더한 것보다 오래되면 `GeoBackupStale`이
  울린다. 배포 전후에 Dagster 일정이 같은지 보는 스크립트도 더했다. 절차는 [백업 일정 런북](runbooks/backup-schedule.md).
  - 배포 뒤 Manager 쪽(외부 추적): 경보 규칙 사본 갱신.

- [x] **T-328 — 운영 `db_backup` 실패율 조사와 수정** (2026-12-23 확인, #664, by claude). 원인은 디스크 사전 점검이 필요한 크기를 실제
  백업의 10배 넘게 잡은 것이다. #664를 배포한 뒤 정기 백업이 실패 없이 끝났다. 점검 값이 작업 로그에서 밀려나 나중에 볼 수 없던 것은
  T-337에서 백업 manifest에 남기게 했다.

- [x] **T-326b — 빈 호스트 풀로드와 `mv_refresh` 상한 결정** (2026-11-02, by claude/codex). 이전은 백업 복원으로 했고, 풀로드는 다음
  재적재 때 끝까지 실행해 정합성 게이트를 정상 통과했다([일지](journal.md) 2026-11-02). `mv_refresh` 상한은 21600초를 유지한다(ADR-070 D4).
  - G-01 후속: a 잠금 대기 #590, a2 반경 표 교체 #595(풀로드에서 새 표로 바뀐 것을 확인), b 끊긴 접속의 조회 정리 #591, c 지문 상한 30분,
    d 지문에서 파생 표 제외 #589. a와 b가 끝나 Dagster daemon을 켜는 전제도 충족했다. d의 concierge 확인만 T-326c에 남겼다.

- [x] **T-325 잔여 검증 중 두 항목** (2026-12-23 확인, by claude). 관리 UI의 릴리스 화면은 Chromium·Firefox와 데스크톱·모바일에서
  통과했다([수용 증거](audits/2026-10-19-geo-track-acceptance.md)). 다음 활성화 직후 `geo_cache`가 비는 것은 풀로드 활성화 뒤의 행 생성
  시각으로 확인했다. reverse p50만 `tasks.md`에 남아 있다.

- [x] **T-326c 중 이전 뒤 조회 확인** (2026-10-19, by codex). n150의 geo를 멈춘 상태에서 concierge 경로의 reverse 200건이 모두 성공했다
  ([수용 증거](audits/2026-10-19-geo-track-acceptance.md)).

- [x] **T-290 — geo 독립 Dagster 실행 체계로 이관** (2026-07-12, #485, by claude). T-290a~l을 모두 마쳤다. 결정은
  [ADR-066](adr/066-geo-independent-dagster-orchestration.md), 구현은 [Dagster 경계](architecture/dagster-boundary.md)가 정본이다.

- [x] **빈 묶음 정리** (2026-12-23, by claude). `tasks.md`에 제목만 남아 있던 "T-308 후속", "선행 리뷰 후속"(#491·#493·#495·#497·#499·#502),
  "선택 후속"은 모든 항목이 끝나 지웠다.

- [x] **T-332 — 폐지된 법정동 목록으로 옛 이름 확인** (2026-12-23, #728, by claude). [공식 폐지 목록](former-legal-dongs.md)으로 옛 이름을 지금
  법정동에 잇는 표를 패키지에 넣고 지번·도로명 조회와 외부 답 비교가 함께 쓴다. 인천 옛 구 이름의 임시 규칙은 지웠다.

- [x] **T-333 — 외부에 보내기 전에 행정구역 이름 확인** (2026-12-23, #728, by claude). 경계 표와 폐지 목록에 모두 없는 이름이 든 주소는
  VWorld와 Juso에 보내지 않는다.

- [x] **T-335 — 외부 첫 답의 모호 표시** (2026-12-23, #728, by claude). 입력이 가리키는 구역이 여러 곳이면 외부 답을 `ambiguous`,
  신뢰도 0.5 이하로 준다.

- [x] **T-336 — 읍이 동으로 바뀐 도로명 주소의 외부 답 받기** (2026-12-23, #728, by claude). 폐지 목록으로 확인한 읍·면이면 답에 읍·면이 없어도
  받는다. 운영 자료 대신 2026-05 도로명주소 전체분으로 셌다. 한 시군구에 같은 도로명과 번호가 둘 이상인 곳은 세종시의 4개뿐이고
  모두 읍·면이 다르다.

- [x] **T-334 — 지번을 찾지 못한 뒤의 행정구역 후보 검색 개선** (2026-12-23, #727, by claude). 맞을 수 없는 읍면동·리를 이름 색인만 읽어
  먼저 거른다. 이름이 통째로 맞는 구역을 먼저 주고 모호하면 알린다. 운영 배포 뒤 시간은 아직 재지 않았다.

- [x] **T-331 — 전국 범위의 읍·면·리 조회에 색인 추가** (2026-12-23, #727, by claude). `tl_scco_emd`·`tl_scco_li`에 코드를 함께 담은 이름
  색인을 넣고(Alembic `0040`), 지번의 법정동 조회가 색인에서 시작하게 했다. 응답은 그대로다.

- [x] **T-325a+b+c — 데이터셋 `data_token`(서빙 내용 지문) + v2 응답 `dataset` + 관리 UI** (2026-10-15 원장 정리; 머지
  2026-10-14, by claude/codex). 결정 [ADR-069](adr/069-dataset-data-token.md)(accepted 2026-10-13, 구현 기록 절이 정본).
  - **T-325a+b** — #573(`1c9187d`): `ops.dataset_snapshots.data_fingerprint`(Alembic `0029_t325a_data_fingerprint`), 9표 지문
    SQL(열 명시 목록 + lint 두 겹), 활성화마다 `geo_cache` 삭제, `derive_data_token`(`dd1-`), `DatasetVersionEntry.data_token`·
    `ServingRelease.data_token`, `ktgctl serving fingerprint-active [--dry-run]`, 네 v2 응답 `dataset{version_token, data_token}`
    (TTL 10 s), CI `integration-postgis`. 적대 리뷰 2차까지 반영(journal 2026-10-13 두 항목). prod dry-run: 조용할 때 57.4/103.4 s,
    IO 경합 중 485.8 s — 소유자 결정 "경합 시 fail-open 수용".
  - **T-325c** — #574(`7d3217c`): OpsPanel `data_token` 열·"데이터 동일"/"지문 없음" 배지·실패 사유 툴팁·두 활성화 누락 경고,
    `DatasetVersionDetailDialog` live preview(`previous_serving_release_id`로 실제 이전 활성화 비교), api-reference v2 네 문서 +
    `dataset-version.md` 규약 승격 + `llm-summary.md`, CHANGELOG UI 항목. 수정 파일 목록의 전 항목이 #574에 있다(2026-10-15 대조).
  - **배포·backfill(수용 기준 a(4))**: odroid(2026-10-14~15) DB Alembic `0029`, `fingerprint-active` backfill로 활성 릴리스 지문
    비NULL(2026-10-15 08:2xZ 확인). 운영 E2E는 Odroid 장애로 미실행인 채 사용자 지시로 머지([기록](reviews/2026-10-14-odroid-e2e-deferred.md)).
  - **남긴 것**: 실행되지 않은 수용 기준(관리 UI live 확인, T-325b (3) reverse p50, backfill 직후 `geo_cache` 0행 기록)은
    `tasks.md` "T-325 잔여 검증"으로 열어 뒀다.

- [x] **T-324 — 공유 Dagster plane geo 선행 작업** (2026-10-15 원장 정리; 코드 머지 #569 `3f4ddc2`, by claude). 이미지 exact
  constraints(`constraints-dagster.txt`, dagster 1.13.24·dagster-postgres 0.29.24·sqlalchemy 2.1.1) + 두 `FROM` digest 핀,
  `/v1/ops/dagster/*`를 geo code location으로 한정, instigator 기본 상태를 코드로(D4), run-failure sensor
  `monitor_all_code_locations` 제거, 6 h를 넘을 수 있는 4개 job만 `dagster/max_runtime=86400`(`run_tags.py`, 소유자 결정
  2026-09-30). 마지막 열린 항목("머지 후 `ktdctl ensure geo` 재빌드 → site-packages 1.13.24 확인")은 **효과로** 닫았다: 2026-10-15
  odroid geo code-server(arm64, odroid 빌드)가 `dagster 1.13.24`·`dagster-postgres 0.29.24`·`sqlalchemy 2.1.1`이고, geo가 붙은 공용
  plane의 daemon·webserver도 `dagster 1.13.24`. 재빌드 수단은 `ktdctl ensure geo`가 아니라 odroid 호스트 쪽 빌드였다(T-326 실행 상태).

- [x] **T-322 마무리 — kor-travel-geo-dagster `sqlalchemy<2.1` pin 해제** (2026-09-29, by claude, 사용자 지시
  "1번만 진행. n150에 디플로이까지 해"). 조건 셋을 갖춘 뒤 해제: (1) 운영 storage URL `postgresql+psycopg2://`
  (07:51Z 적용), (2) 이미지 ENTRYPOINT `docker/entrypoint.sh`가 세 서비스 모두 시작 전에 드라이버를 확인해
  아니면 exit 64(bare URL + 2.1은 healthcheck를 통과한 채 run만 못 돈다 — 조용한 고장 대신 재시작 루프), (3) CI
  `dagster` job이 2.1을 assert하고 Postgres service에 image와 같은 URL로 `dagster instance migrate` + 실제 run
  (run storage·event log) smoke. 이제 Dagster 이미지도 SQLAlchemy 2.1(본체 `<2.2,!=2.1.0`).

- [x] **T-322 운영 적용 + T-323** (2026-09-29, by claude, 사용자 지시 "한도 다 쓸 때까지 기록하면서 진행").
  - **T-322** — throwaway 검증(#566, `docs/t322-dagster-storage-driver.md`)에 따라 geo Dagster storage URL을
    `postgresql+psycopg2://`로 명시(n150 `.env` scheme만, lock G 아래, 세 서비스 재생성). 현재 이미지는 같은
    드라이버라 동작 변화 없음 — 목적은 `sqlalchemy<2.1` pin이 풀려도 psycopg 3로 조용히 바뀌지 않게 하는 것.
    manager `.env.example`·문서는 manager #437. pin 해제는 선택 과제로 `tasks.md`에 남김.
  - **T-323** (#565, `675ac12`) — SHP·구역 전체 재적재의 TRUNCATE가 manifest 행을 지우는 대신 기준월만
    NULL("모름")로 둔다. 지우면 T-319 조회가 active release의 옛 기준월로 메워, 재적재가 도중 실패했을 때
    새 달 행이 섞인 테이블에 옛 달이 붙었다. 같은 배포(07:51Z)로 반영.

- [x] **T-319·T-320·T-321 — T-309~T-318 리뷰 후속** (2026-09-29, by claude, 사용자 지시 "한도 다 쓸 때까지
  기록하면서 진행"). workflow로 구현 → 독립 적대적 리뷰(전부 1차 approve, minor만) → minor 반영 → 독립 검증.
  - **T-319** (#564, `7a7bb22`) — 원천 기준월을 `max(source_yyyymm)` 전수 scan 대신 `load_manifest`에서
    읽는다(테이블당 1행). 운영엔 juso/locsum/navi/shp manifest가 없었다(그 loader들이 안 썼다) → loader가
    적재 트랜잭션 안에서 manifest를 쓰게 하고, Alembic `0028_t319_source_month_manifest`가 manifest 없는
    테이블만 1회 backfill(운영 4개 테이블 ≈ 9.9GB 1회 읽기). 인덱스(42M행 btree 유지비) 대신 메타데이터.
    리뷰 minor 반영: daily delta가 남긴 낡은 juso manifest도 backfill, pre-T-319 백업을 복원한 DB는 active
    release snapshot으로 보강 + 복원 뒤 `alembic upgrade head` 문서화, sppn TRUNCATE 시 manifest 삭제.
    잔여는 T-323.
  - **T-320** (#563) — `parse_address`가 지번을 "행정구역 바로 뒤 첫 번지"로 잡는다(v1 parcel·
    `jibun_address`·zipcode·normalize·C15 loader 공통): `상계동 1234 … 1203호` → 1234. 세종특별자치시
    v2 `query` parcel(`sgg_nm IS NULL` + 읍면동 조건, 인덱스 확인) — `전의면 신흥리 123`이 같은 리 이름의
    조치원읍 행을 돌려주던 것도 막는다. 리뷰 minor 반영: `737.`·`737번지일원`처럼 번지에 붙은 문장부호·
    글자는 main처럼 번지로(1차 수정본은 InvalidAddressError로 회귀했었다), 층(`2F`)·단지·관·게이트
    번호는 번지 아님.
  - **T-321** (#562, `38953ed`) — T-312 low 후속: hot-swap은 요청한 maintenance DB로 capability 탐지
    (식별자 검증을 탐지보다 먼저, 탐지 캐시 상한), db_restore E0410 hint·문서에 공용 instance 복원 절차
    (admin이 빈 DB 생성 → `target_dsn` 복원), 다른 cluster 복원 시 NOLOGIN owner role 선생성 문서,
    restore-drill schedule이 공용 instance에서 `SkipReason`, 거절된 hot-swap plan도 `denied` audit row.

- [x] **T-309~T-318 — T-308 공용 instance 이전 후속 일괄 완주** (2026-09-29, by claude, 사용자 지시
  "이어서 완주까지 진행", 도중 "백업주기는 2주에 한번으로"). 각 task를 독립 worktree·PR로 구현하고
  독립 적대적 리뷰 → 수정 → (blocker/major가 있던 것은) 2차 리뷰를 거쳐 병합했다. 상세는
  `journal.md` 2026-09-29.
  - **T-309** (#554, `0296c84`) — DB 오류를 SQLSTATE로 분류: statement/lock timeout·취소는 새
    `E0504`/HTTP 504(힌트가 DSN이 아니라 서빙 MV·`/v1/readyz`), 연결·인증·연결 수 초과·MV 미populate는
    `E0500`/503을 문구·힌트로 세분(DSN 힌트는 연결·인증 실패에만). `ktg_api_db_errors_total{error_type}`
    라벨도 같은 분류. `/v1/readyz`에 `components.serving`(catalog → `EXISTS`, count 없음) — 서빙 MV가
    비면 200 + `degraded`. UI는 v2/v1/vworld envelope를 한국어 code·hint로 표시, 관리 홈 카드에 degraded.
  - **T-310** (#556, `bfe8b43`) — `/metrics`가 DB를 조회하지 않는다: DB 기반 gauge는 lifespan
    refresher(`KTG_METRICS_DB_REFRESH_INTERVAL_SECONDS` 기본 60초, source별 5초 상한, last-good 유지,
    실패는 `ktg_metrics_db_refresh_errors_total`)가 갱신, cache gauge는 통계 추정치. Cache 패널 정확
    count는 명시 요청 시만. `pg_stat_statements` capture를 현재 DB·현재 role로 한정, 기본 15분.
  - **T-311** (#560, `5bb9b46`) — 도로 fallback·보조 후보가 `tl_sprd_manage` 전수 scan 대신 trigram
    GIN(`idx_sprd_manage_rn_nrm_trgm`, Alembic `0027_t311_road_rn_trgm`)을 탄다(운영 사본 중앙값
    2.5초 → 22ms, 결과 동일).
  - **T-312** (#558, `9afd50e`) — `KTG_DB_LIFECYCLE_MODE`(auto|enabled|disabled) capability 탐지로
    공용 instance에서 hot-swap·restore drill·scratch full-load·DB 복원을 job 생성 전 `E0410`/409로
    거절, `GET /v1/admin/db-capabilities`, UI 숨김, Dagster op 2차 방어. 1차 리뷰 major(`pg_dump
    --no-privileges`가 x_extension USAGE grant를 버림)는 dump 형식 원복 + 복원 시에만 역할 중립화 +
    복원 smoke가 owner의 확장 schema USAGE를 검사(geo가 쓰는 postgis/pg_trgm/unaccent만)로 해결.
  - **T-313** (#553, `661af7f`) — 기본 DSN·`alembic.ini`·스크립트·예시 env를 공용 instance
    `127.0.0.1:11000`/`kor_travel_geo_app`(placeholder 비밀번호)로.
  - **T-316** (#555, `4b65753`) — 본체 SQLAlchemy `>=2.0.35,<2.2,!=2.1.0`(2.1 타입 추론 대응).
    kor-travel-geo-dagster는 `<2.1` 유지가 **필수**(리뷰 실측: 2.1이면 dagster_postgres가 psycopg 3로
    바뀌어 `NOTIFY`에서 run 시작 불가) — 새 CI job `dagster`가 이미지와 같은 2.0 resolve로 본체
    pytest + Dagster 패키지 테스트를 돈다(그전 Dagster 패키지 테스트는 CI 밖).
  - **T-317** (#557, `b3d666f`) — `parse_address`가 `…로N가` 법정동을 도로+번호로 읽던 문제, v2
    `query` 지번 dispatch. 1차 리뷰 blocker(지번이 아닌 모든 query가 parcel로), 2차 리뷰 major(호수·
    층·출구 번호가 번지로 — 운영에서 `상계동 1234 … 1203호` → 엉뚱한 건물 OK)를 "읍면동(리) 바로 다음
    토큰이 파서의 번지와 같을 때만 parcel" gate로 해결. 남은 것은 T-320.
  - **T-318** (#559, `22ed1d0`) — `launchRun` 전용 timeout(기본 30초, 조회 3초와 분리). T-315 재배포
    직후 첫 백업 launch가 3초에 끊겨 502 + 이유 없는 failed row + 따로 도는 run이 됐던 것. 리뷰 반영:
    launch 오류는 row가 아직 `queued`일 때만 failed(`mark_launch_failed`) — run이 먼저 adopt했으면
    502 대신 job id, Dagster→API run-due 클라이언트 timeout = launch + 15초.
  - **T-315** — geo-api/ui를 홈 트리에서 `/opt` 설치본으로 옮겼다(09-28 22:20Z). 이 이동이 Dagster
    백업 op의 403을 고쳤다 — 두 트리의 `KTG_ADMIN_PROXY_SECRET`이 달라 09-28 `/opt`에서 재생성된
    Dagster가 API run-due를 호출하면 403이었다. 최종 코드 배포는 `journal.md` 2026-09-29 참조.
  - **T-314** — 이관본 parity(옛 PGDATA vs 공용 instance, 데이터 테이블 44개 exact 일치) → 새 백업
    (4.40GB, `retention_class=scheduled`) → 메모리 3GB·CPU 1.5 제한·network 없는 임시 PostGIS로 복원
    리허설(`pg_restore` rc=0, error 0, 12,250초; 49개 테이블 중 데이터 테이블 21개가 live·09-28 parity와
    전부 일치, 차이는 백업 뒤에도 쌓인 `pg_stat_statements` snapshot뿐; Alembic `0026`, 인덱스 132 =
    live 133 − 0027 신규 1) → 통과 후에만 09-19 아카이브(janitor API, `keep_min_count=1` dry-run 확인 뒤)와
    옛 PGDATA `pgdata-final-20260529`(32GB) 삭제. n150 디스크 79% → 71%.
  - **백업 주기 2주** — 사용자 결정. n150 live `.env` `KOR_TRAVEL_GEO_BACKUP_SCHEDULE_INTERVAL_HOURS=336`
    (lock G 아래), manager 문서 #436(`c66ec1c`). keep_min 3이 하한이라 최신 3본(약 6주)이 남는다.
    Dagster `scheduled_backup`·`backup_retention_janitor_daily`·`run_failure_sensor`는 09-20 Dagster
    메타 DB 재생성으로 STOPPED가 됐던 것을 다시 RUNNING으로(restore drill은 공용 instance에서 불가라
    STOPPED 유지).

- [x] **T-308 — geo DB를 공용 제어 평면 instance(`kor-travel-shared-postgres`, :11000)로 이전 +
  관리 UI geocoding 장애 복구** (2026-09-20~28, by claude, 사용자 지시 "kor-travel-shared-postgres로
  db를 옮겨놔" → "둘 다", "지금은 데이터 없이 일단 빈 db로 옮겨", 이후 "geocoding admin ui
  화면에서 db 연결문제 발생").

  **이전**: docker-manager PR #365(ADR-45) — `kor-travel-shared-db-init-geo` one-shot이 role
  `kor_travel_geo_app`(NOSUPERUSER/NOCREATEDB/NOCREATEROLE)과 `kor_travel_geo`·
  `kor_travel_geo_dagster`를 만들고 PUBLIC CONNECT 회수(양방향 격리 live 확인). extension은
  cluster admin이 `x_extension`에 만들고 앱 role에 USAGE만. n150의 두 manager 트리 중 공용
  instance를 소유한 `/opt` 트리에만 surgical 반영. 09-20 빈 DB에 Alembic 26개 전체 재생 →
  head `0026_t290k_retire_inproc`, 테이블 수·extension 버전 옛 instance와 일치. 그 과정에서 0016이
  0006 `SCHEMA_SQL`의 FK를 중복 추가하던 버그를 idempotent 가드로 수정(geo PR #550).

  **09-28 장애 원인·복구** (상세 `journal.md`): 09-24/25 무기록 data-only 이관이 serving MV 2개를
  0행으로 남기고 `spatial_ref_sys`를 비웠다 → forward geocode가 road fallback statement
  timeout(57014, `OperationalError` 하위)으로 "check KTG_PG_DSN" 503. reverse는 `geo_cache` 덕에
  살아 있었을 뿐. 조치: `spatial_ref_sys` 8,500행 복원; T-307이 만든 `workspace.yaml`
  `location_name` 불일치(09-19 이후 모든 Dagster launch `PipelineNotFoundError`) 원복 + 회귀 테스트,
  SQLAlchemy `<2.1` 고정(geo PR #551, n150 배포); 공용 instance crash loop(09-25 이후 5회, 전
  tenant 3~11분) 원인 — postmaster가 PID 1이라 healthcheck timeout으로 고아가 된 `pg_isready`의
  exit 2를 backend crash로 처리 — 을 `init: true` + exec-form healthcheck로 수정(manager PR #433 /
  ADR-52, 재생성 다운타임 약 10초); `refresh-mv?strategy=swap`으로 MV 재구축(73분, 두 MV 각
  6,416,637행, serving release `e0db4ff8` active). live `POST /v2/geocode` 도로명 200(25~60ms),
  reverse 200, `/v1/readyz` 200. n150 약 74GB 정리(디스크 88%→71%). 후속 T-309~T-317은 `tasks.md`.

- [x] **T-307 — geo Dagster를 weather와 같은 3-프로세스(webserver/daemon/code-server)
  구조로 분리** (2026-09-19, by claude, 사용자 지시 "geo의 dagster 구조를 weather과 같이
  변경. 공용 db 및 기타구조와 원칙은 manager 레포 참조"). geo는 기존에 webserver/daemon
  둘 다 `-m kortravelgeo_dagster.definitions`로 코드를 in-process 로드했다(`dagster dev`
  번들 실행은 애초에 쓴 적 없음). weather는 실제 8시간 무감지 장애(코드 로드 hang이
  in-process webserver/daemon 전체를 조용히 얼림) 후 코드를 별도 `dagster api grpc`
  code-server로 분리하고 webserver/daemon은 `workspace.yaml`로 원격 접속하도록 고쳤다(PR
  #61) — 그 구조를 geo에 적용했다. `--heartbeat`는 의도적으로 안 씀(`dagster dev`용
  self-destruct 타이머라 standalone 컨테이너에는 안 맞고, Docker 재시작 정책으로 충분).

  **범위 판단이 핵심이었다**: docker-manager가 같은 시기에 추가한
  `docs/platform-topology.md`가 "모든 프로젝트가 공용 `dagster_shared` Postgres +
  공용 webserver/daemon(포트 11000-11002)을 쓴다"는 5단계 미래 마이그레이션을 "결정된
  목표이고 아직 만들어지지 않았다"고 명시하는데, 그 1단계가 정확히 "각 프로젝트마다
  dagster api grpc code-server를 별도 서비스로 분리한다 — 이 단계까지는 기존
  webserver/daemon을 그대로 둔다"였다. weather의 `run_monitoring`/`run_coordinator`/
  `retention` Dagster config 튜닝은 "구조"가 아니라 별개 설정으로 판단해 geo에는 옮기지
  않았다. 즉 이번 작업은 code-server 분리까지만이고, 공유 DB/webserver 통합은 명시적으로
  범위 밖.

  **크로스 레포**: geo `agent/claude-t307-dagster-code-server-split`(PR #548, 머지
  `c5b753e`) — `kor-travel-geo-dagster/docker/workspace.yaml` 신규(127.0.0.1:12503
  gRPC 접속, `network_mode: host`라 loopback으로 충분), `dagster.Dockerfile`
  CMD를 `dagster-webserver -w workspace.yaml`로 교체 + 포트 12503 EXPOSE 추가,
  `docs/architecture/dagster-boundary.md` §9 재작성(3-프로세스 정확한 커맨드·포트
  12502=webserver/12503=code-server·"세 프로세스 모두 같은 env var" 원칙),
  `docs/ports.md`에 12503 행 추가(외부 노출 없음 명시). docker-manager
  `agent/claude-t307-geo-dagster-code-server-split`(PR #357, 머지 `e28fdf7`) —
  `docker-compose.yml`에 `kor-travel-geo-dagster-code-server` 서비스 신규(webserver/
  daemon과 동일 env 블록, `depends_on: service_healthy`), webserver/daemon
  `command:`를 `-w workspace.yaml`로 명시.

  **발견하고 고친 두 가지 진짜 gap**: (1) `config/docker-targets.yml`의 `containers:`
  레지스트리에 geo dagster 3개 서비스가 애초에 전혀 등록돼 있지 않았다(원래 geo 소유자
  몫으로 남아 있던 gap, T-307 계기로 정식 등록 — `geo` target의 `services`/
  `runtime_services`/`containers` 리스트와 문자열 리터럴을 하드코딩한 테스트 4개
  (`test_get_targets` 등)를 함께 동기화). (2) code-server가 코드 로딩을 전담하게 되면서
  `@schedule`의 `default_status`가 이제 code-server가 로드하는 시점에만 결정되는데,
  n150의 host-local `docker-compose.override.yml`(git 비추적)의 scheduled-backup env
  override(`KTG_BACKUP_SCHEDULE_ENABLED` 등)가 webserver/daemon에만 있고 code-server엔
  없었다 — 배포 전에 발견해 code-server 항목을 추가. 배포 후 확인 결과 이 env var는
  실제로는 `@schedule` 자체의 `default_status`(코드에 `DefaultScheduleStatus.STOPPED`로
  하드코딩, 운영자가 Dagster UI에서 수동 활성화하기 전까지 항상 STOPPED — env var와
  무관)가 아니라 스케줄이 트리거하는 job의 op가 API run-due 엔드포인트를 호출할 때
  런타임에 읽는 값이었다 — 즉 이 fix가 "당장 조용히 스케줄을 꺼뜨렸을" 상황은 아니었지만,
  op가 실행되는 프로세스가 이제 code-server이므로 그 값이 code-server 환경에 있어야
  하는 것은 여전히 맞다.

  **검증**: GDAL/Docker 없이 로컬 venv(`kortravelgeo` 메인 라이브러리는 `[loaders]`
  extra 불필요)에서 `dagster api grpc`/`dagster-webserver -w`/`dagster-daemon run -w`를
  직접 기동해 grpc/workspace 배선 전체를 프로덕션과 동일한 커맨드로 사전 검증(67개 테스트
  스위트 전체 통과 포함). n150은 git 비추적(`ktdctl` 미설치, 직접 `docker compose`
  invocation이 실제 배포 방식)이고 origin/main보다 상당히 뒤처져 있어(pinvi/map의
  머지된 변경들 누락) 전체 파일 덮어쓰기 대신 geo-dagster 서비스 블록만 정확히 바이트
  범위로 교체하는 surgical splice로 배포(원본은 `docker-compose.yml.bak-t307-*`로 백업).
  SSH 연결 끊김을 겪은 T-306의 교훈으로 배포 스크립트를 처음부터 detached(`setsid
  nohup ... & disown`)로 실행. 결과: 3개 컨테이너 전부 healthy, webserver GraphQL이
  code-server로 정상 프록시(로컬 검증과 동일한 12-job 리스트), daemon
  `liveness-check` 통과, admin UI `/admin/dagster` iframe(HTTP 200) 정상, 다른
  프로젝트(map/pinvi/concierge) 컨테이너 34개 전부 무변동.

- [x] **T-306 — `maplibre-vworld-react`를 최신 커밋으로 업데이트(maplibre-gl v6 major bump)**
  (2026-09-11, by claude, 사용자 지시). 사용자 지시 "최신 레포로 업데이트" — 핀 커밋을
  `95b49d3`(T-292 이전 기존 핀)에서 최신 `ffa5523`(PR #26 "upgrade maplibre-gl to v6")로
  올렸다. 이 한 커밋이 `maplibre-gl` 5→6 major bump를 포함해 파급이 컸다: v6은 ESM-only
  배포(CJS/UMD 제거)에 default export도 없어졌고, `vworld-map-web` 패키지는
  `module`/`moduleResolution`을 NodeNext로 전환하면서 상대 import/export에 `.js`
  확장자를 강제(TS NodeNext 표준 관례 — 게시된 `dist/`에선 정상 동작). `maplibre-gl` v5의
  실제 disclosed critical XSS(GHSA-jrc7-96c5-q579)도 이 bump로 해소된다(6.4.1+부터 미해당,
  최신 6.9.0로 핀).

  **아키텍처 충돌과 해결**: kor-travel-geo-ui는 `maplibre-vworld-react`의 `dist/`(upstream
  gitignore 대상, tarball에 없음)를 전혀 쓰지 않고 `next.config.mjs`의
  `transpilePackages`+`resolveAlias`로 `vworld-map-web/src/*.ts(x)` 원본을 Turbopack이
  직접 트랜스파일하도록 구성돼 있다(barrel 재수출 회피 목적, `lib/vworld.ts` 헤더 주석
  참조) — NodeNext가 요구하는 `.js` 확장자는 `tsc`만 실제 sibling `.ts`로 재해석하고
  Turbopack은 하지 않는다(Next 자체 소스의 `experimental.extensionAlias`가 Turbopack
  미지원 옵션 목록에 있음을 확인). 그 결과 bump 직후 `npm run build`가 vworld-map-web
  내부 상대 import 전부에서 `Module not found`로 실패했다 — 새 postinstall 스크립트
  (`scripts/patch-vworld-map-web-esm-imports.mjs`)로 해결: `npm install` 직후
  `node_modules/maplibre-vworld-react/packages/vworld-map-web/src/**/*.{ts,tsx}`의
  상대 import/export에서만 `.js` 접미사를 다시 벗겨 Turbopack의 기본 확장자 없는 해석이
  통하게 만든다(bare package specifier는 건드리지 않음, idempotent).

  적대적 리뷰(workflow, 3인 병렬 + 개별 verify) 9건 중 5건 생존 — blocker 2건 모두
  세션이 직접 놓친 실제 결함이었다: (1) `Dockerfile`의 `deps` stage가 `scripts/`를
  COPY하기 *전에* `npm ci`를 실행해 postinstall이 MODULE_NOT_FOUND로 죽어 Docker 빌드
  자체가 실패(로컬 checkout에서만 검증하고 Dockerfile의 단계별 COPY 순서를 재현하지
  않았던 검증 공백) — `deps` stage에 `COPY scripts ./scripts`를 `npm ci` 전에 추가해
  해결, 수정 후 Docker `deps` stage를 정확히 재현한 격리 디렉터리에서 재검증 완료.
  (2) 스크립트가 쓴 `node:fs/promises`의 `glob`은 Node 22+ 전용인데 이 프로젝트 CI는
  ADR-019로 Node 20을 명시 고정 — 로컬 Node 25/Docker 이미지 Node 22에서는 안 보이고
  CI에서만 터지는 결함이었다 — `readdirSync` 기반 수동 재귀 walk로 교체해 Node 버전
  무관하게 동작하도록 수정(idempotency·에러 경로 모두 재검증). medium 3건도 함께 반영:
  postinstall이 예상 경로가 없을 때 조용히 no-op하던 것을 "패키지는 있는데 하위 경로가
  없음"인 경우에 한해 loud fail(`process.exitCode = 1`)하도록 변경(패키지 자체가 없는
  정상 케이스는 그대로 no-op); maplibre-gl v6의 WebGL2 필수화로 발생하는
  `GPUInitializationError`가 vendored 패키지 안에서 로깅 없이 삼켜지던 것을
  `CoordinateMap.tsx`의 fallback에서 `console.error`로 노출하고 `instanceof
  GPUInitializationError`일 때 "이 브라우저는 지도에 필요한 WebGL2를 지원하지 않습니다"로
  구체화(기존 "지도 로딩 실패" 범용 메시지 대신); `tests/unit/coordinate-map.test.tsx`의
  `vi.mock("maplibre-gl", ...)`가 v5식 `{ default: {...} }` 형태로 남아 있던 것을 v6의
  named-exports 형태로 교정(`GPUInitializationError` 클래스 포함, 실제 map mount
  경로는 이 3개 테스트 모두 도달하지 않는다는 것도 리뷰로 확인 — jsdom엔 WebGL2가 없어
  진짜 mount 검증은 구조적으로 불가능, n150 live 확인이 유일한 실경로 검증).

  체크: lint/type-check clean, vitest 210/210 passed, `npm run build` 성공. Docker
  `deps` stage 정확 재현 검증 별도 완료. 로컬에 진짜 `NEXT_PUBLIC_VWORLD_API_KEY`(에이전트
  worktree `.env`에서 발견, 사용자 지시로 위치 확인)를 넣어 `next start` 프로덕션 서버로
  실제 VWorld 타일이 렌더링되는 canvas(WebGL2 컨텍스트 획득 확인)까지 로컬에서 직접
  스크린샷으로 확인 — 콘솔/페이지 에러 zero.

- [x] **T-305 — Prometheus metric name prefix `kor_travel_geo_` → `ktg_` 변경** (2026-09-04,
  by claude, 사용자 지시). T-304가 명시적으로 보존했던 metric prefix를 사용자가 새로
  `ktg_`로 바꾸도록 지시 — API 계측(`src/kortravelgeo/infra/metrics.py`, 44개 metric name
  literal: `Counter`/`Gauge`/`Histogram` 첫 인자만, 파이썬 상수명은 그대로)과 admin UI
  자체 Prometheus 계측(`kor-travel-geo-ui/lib/metrics.ts`, `kor_travel_geo_ui_*` 5개 →
  `ktg_ui_*`)를 모두 변경했다. 정밀도가 핵심인 작업이었다 — `kor_travel_geo_` 문자열은
  실제 metric 이름 외에도 DB 이름(`kor_travel_geo_t042_sppn` 등 스크래치/테스트 DB
  ~440건), 백업 파일명 prefix(`DEFAULT_BACKUP_DISPLAY_PREFIX`), 벤치마크 job 이름
  (`--name=kor_travel_geo_randread_8k`)으로도 저장소 전역에 광범위하게 쓰이고 있어, 전체
  치환이 아니라 매 hit을 실제 metric 이름인지 개별 판정한 뒤에만 바꿨다. 함께 변경: 관련
  assertion을 가진 백엔드 테스트 3개(`test_metrics.py`/`test_t211_source_registry_metrics.py`/
  `test_api_app_contract.py`, 총 41개 문자열)와 프런트엔드 테스트 2개(`metrics.test.ts`/
  `metrics-route.test.ts`, 6개 문자열), 실제 metric 이름을 문서화하는 living 참조 문서
  8개(`docs/architecture/backend-package.md` 외 admission-control/cache/pg_stat_statements/
  cancellation 관련 runbook들). CHANGELOG.md·journal.md·resume.md·tasks-done.md·
  `docs/adr/047`·`docs/t077-kor-travel-geo-rename.md`처럼 과거 결정을 기록한 append-only
  이력 문서는 원 취지(수정하지 않고 새 항목만 추가)에 따라 옛 metric 이름 언급을 그대로 뒀다.

  체크: 백엔드 unit 전체(1395 passed)·해당 테스트 2건 별도 재확인(21+12 passed)·ruff·mypy
  전부 clean. 프런트엔드 lint/type-check/test(210 passed, 43 files)/build 전부 clean.
  kor-travel-docker-manager repo도 확인해 metric 이름을 하드코딩한 Grafana 대시보드·
  알림 규칙 파일이 없음을 확인(있었다면 별도 후속 필요했을 것). 기존 `kor_travel_geo_*`
  시계열은 배포 후 더 이상 갱신되지 않고 `ktg_*`로 새로 시작된다(Prometheus 관점에서
  정상적인 rename 동작 — dual-emission 이행 기간은 두지 않았다, 사용자가 명시적으로
  요청한 단순 rename이므로).

- [x] **T-304 — Prometheus 계측 경계 강화와 Geocoder Admin UI 브랜딩** (2026-09-01,
  PR #544, by codex, 사용자 지시). UI exact `/api/metrics` aggregate scrape를 `no-store`로
  공개하고 nested metrics/runtime-config 세션 게이트를 유지했다. API unmatched 404 route를
  `/<unmatched>`로 고정했으며 API/UI method label은 표준 allowlist 밖의 값을 `other`로 접었다.
  Web Vitals name/rating/route를 known 값으로 정규화하고 finite non-negative value만 수집했다.
  브라우저 제목·로그인·mobile topbar·sidebar를 `Geocoder Admin UI`로 통일하고 package/auth/
  metric prefix 및 blue tone은 보존했다.

  ext4 전체 게이트(UI lint/type-check/Vitest 43 files·210 tests/build/React Doctor, backend
  pytest 1,407 passed·80 skipped/ruff/mypy strict/import-linter)와 두 독립 적대적 리뷰를
  완료했다. n150에서 최종 API/UI 이미지를 빌드해 두 컨테이너만 `--no-deps --force-recreate`
  했고, API/UI healthy·직접 metrics·Prometheus target/query(`up=1`)를 확인했다. 관리자
  Chromium read-only live E2E는 31/31 passed이며 title/topbar/sidebar 브랜딩도 운영 응답에서
  확인했다. n150은 host-network UI와 loopback Prometheus target의 기존 내부망 전제를 사용하므로
  외부망에 노출하는 구성에서는 host/network ACL이 필요하다.

- [x] **T-303 — 최신 kor-travel-map 기준 메인 콘텐츠 전체 look and feel 동기화** (2026-08-31,
  PR #543, by codex, 사용자 지시). 글꼴 크기만이 아니라 본문·패널·카드·폼 컨트롤·테이블·상태
  요약·메뉴·반응형 여백·focus 상태를 최신 Workbench 스케일에 맞췄다. 기존 geo 라우트·API·인증
  흐름과 blue 색상톤은 유지했다. 공용 primitive의 상태·접근성 계약과 모바일 drawer도 함께
  검토했다.

  운영에서는 UI 이미지만 재빌드·재생성했으며 API·PostgreSQL·RustFS 컨테이너는 재기동하지
  않았다. UI/API health와 `/login` 200, 미인증 `/admin` 307, API health/ready 200을 확인했고,
  인증 포함 Chromium read-only live UI suite 31/31을 통과했다. PR 체크(frontend/backend/OpenAPI)
  도 모두 통과했다.

- [x] **T-300 — 공용 focus-visible 대비·키보드 경로 보완** (2026-08-31, PR #543, by codex).
  메뉴·버튼·입력·탭·표·dialog의 포커스 표시를 불투명 brand outline으로 통일하고, 정합성 판정
  dialog를 닫을 때 원래 trigger로 포커스를 복귀시켰다. 반응형 drawer의 stacking과 비활성
  컨트롤 의미 색상도 함께 검증했으며 운영 Chromium live UI suite 31/31을 통과했다.

- [x] **T-299 — blue 색상톤의 상태 의미 전달 보완** (2026-08-31, PR #543, by codex).
  기존 blue 팔레트를 변경하지 않고 공통 상태 배지에 map과 같은 status dot과 텍스트를 함께
  표시했다. T-301에서 재검증한 색각 구분성 trade-off는 유지했으며, 운영 Chromium live UI
  suite 31/31과 공용 접근성 검증을 통과했다.

- [x] **T-297 — 디스크 위험 사후 조치 완료 처리** (2026-08-31, 상태 정리). 즉시 용량 위험은
  해소됐고 데이터 무결성도 확인된 기존 조치를 완료 이력으로 올렸다. 백업 free-space 가드와
  공유 호스트 보존 정책 검토는 낮은 우선순위 후속으로 백로그에 남겼다.

- [x] **T-302 — 최신 kor-travel-map admin workbench UI 동기화** (2026-08-31, PR #542,
  by codex, 사용자 지시). 최신 map `origin/main`(`2c1cf954`)의 Rail-Workbench 구조를
  geo admin에 적용했다. 접힘 가능한 좌측 레일과 아이콘 전용 collapsed 상태, 모바일
  drawer, section·title/actions·meta·description header band, active mark와 조밀한 상태
  strip을 도입하고, `Panel`/`Card`/`PageHeader`/`DocumentNavLink`/Badge 공통 표면을
  경계 중심으로 맞췄다. 메뉴는 `개요`·`데이터 관리`·`수집 파이프라인`·`모니터링`·`시스템`으로
  정리했다. 기존 geo 라우트·API·인증·폼 흐름과 blue 색상 토큰은 유지했으며 map의
  녹색 팔레트는 복사하지 않았다.

  체크: WSL ext4 미러 `npm run lint`, `npm run type-check`, `npm run test`(41 files /
  204 tests), `npm run build`, offline React Doctor(오류 0, 기존 `test-noise` 경고 2건),
  로컬 Chromium navigation e2e 통과. Firefox는 Playwright 바이너리 미설치로 실행 불가.
  운영 환경에서는 설정된 build context에 후보 archive를 반영하고 UI 이미지를 새로 빌드한 뒤
  UI만 `--no-deps --force-recreate`했다. API/UI healthy, `/v1/healthz`·`/v1/readyz`·
  `/login` 200, 미인증 `/admin` 307, 잘못된 로그인 401, collapsed rail bundle과 운영
  Chromium 로그인 화면을 확인했다. 관리자 비밀번호 원문이 세션에 없어 성공 로그인
  POST는 추측하지 않았다.

- [x] **T-301 — admin UI brand blue를 사용자 지정 레퍼런스 팔레트로 재적용** (2026-08-27,
  by claude, 사용자 지시). T-298이 hue-only rotation으로 골랐던 muted steel-blue
  (`#0a618f`, oklch L=0.47 C=0.104 H=240)는 사용자 판단으로 채택됐으나, 이후 사용자가
  구체적인 레퍼런스 팔레트("Web Service Color Palette UI Testset" HTML, 업로드 파일)를
  제시하며 그 "Blue" 서비스 색으로 다시 적용해달라고 요청 — Tailwind blue-600/700/100
  (`main: #2563EB`, `dark: #1D4ED8`, `soft: #DBEAFE`). 세 hex를 OKLCH로 역변환(정확한
  round-trip 검증 완료)해 `--color-accent`→`oklch(0.546 0.215 262.9)`,
  `--color-brand-ink`→`oklch(0.488 0.217 264.4)`, `--color-brand-tint`→
  `oklch(0.932 0.032 255.6)`으로 교체. `--color-paper` 계열(페이지/카드/행 배경)은
  T-298과 동일한 아키텍처를 유지해 hue만 240→262.9로 갱신(L/C 그대로). 하드코딩 pastel
  배경 4곳(`.drop-zone.active`/`.map-box`·`.vworld-map-skeleton` grid-line/
  `.table-pane .active-row`)은 새 accent의 sRGB white-mix로 재산출, `var(--brand,
  #0a618f)` fallback 7곳·`tailwind.config.ts`의 `brand`·`CoordinateMap.tsx`의 마커·
  polygon fill/line 색상도 동일 교체.

  적대적 리뷰 2건 모두 실이슈 없음. 리뷰어 A(correctness)는 전체 코드베이스에 남은
  old-hex(`#0a618f`/`0b344c`/`4da9e4`) 없음을 grep으로 확인하고 3개 OKLCH 변환
  (`#2563eb`/`#1d4ed8`/`#dbeafe`)을 자체 구현한 변환 매트릭스로 독립 재계산해 전부
  정확함을 검증. 대비율도 재확인: white-on-brand 5.17:1(T-298의 6.59:1보다 마진은
  줄었으나 AA 4.5:1 여유 통과), brand-ink-on-paper 6.24:1 — 정확히 일치. 리뷰어
  B(accessibility)는 T-299(brand hue가 기존 semantic `info`와 가까워 tritanopia 구분성
  저하)가 새 hue(262.9, info와 7.9도 차이로 더 가까워짐)에서 더 악화됐을 것이라는
  직관을 Brettel 1997 tritanopia 시뮬레이션 + OKLab distance로 직접 재계산해 검증 —
  결과는 반대: chroma가 거의 2배(0.104→0.215)로 늘어난 게 hue-angle 근접보다 지배적이라
  OKLab distance는 오히려 61% 증가, tritanopia ΔE도 2.5배 증가(더 잘 구분됨). T-299는
  이 발견을 반영해 갱신하고 accepted-tradeoff 상태 그대로 유지, 추가 조치 불필요로
  판단. 별도로 새 accent chroma(0.215)가 이제 danger semantic(0.175)보다 높아져
  시스템에서 가장 채도 높은 토큰이 된 것이 "technical/austere" 톤(design 주석)과
  디자인 긴장을 이룬다는 판단성 지적이 있었음 — 버그는 아니고, 사용자가 이 정확한 레퍼런스
  색을 명시적으로 요청했으므로 기록만 하고 그대로 진행.

  체크: `npm run lint`/`type-check` clean, `npm run test` 203/203 통과, `npm run build`
  성공, Playwright(claude-in-chrome 미연결이라 번들 Chromium 직접 구동)로 로그인 화면
  스크린샷 육안 확인. T-298의 배포 인프라(n150 UI 컨테이너만 재배포)를 그대로 재사용.

- [x] **T-298 — admin UI 컬러톤을 teal에서 blue 계열로 전환** (2026-08-27, PR #540, by
  claude, 사용자 지시). `app/globals.css`의 OKLCH 디자인 토큰 시스템에서 brand/accent
  관련 hue만 회전(184-188 → 240) — lightness·chroma는 그대로 유지해 기존 대비율을
  보존하는 최소 침습 전략. 대비율 재계산(적대적 리뷰가 실제 렌더링 색으로 재확인,
  아래 참조): white-on-brand 6.11→6.59:1, brand-ink-on-paper 12.77:1 — 둘 다 WCAG
  AA(4.5:1/3:1)를 여유 있게 통과. neutral 토큰(ink/rule/muted, hue 210-244)은 이미
  blue 계열이라 그대로, semantic 색(success/warning/danger/info)도 의미 보존을 위해
  그대로 두었다. 하드코딩 teal hex(`#0f766e`/`#14b8a6`, CSS var fallback 포함)와
  `rgb()` literal도 동일 hue-rotation 값으로 함께 치환 — `tailwind.config.ts`의 `brand`
  하드코딩, `CoordinateMap.tsx`의 지도 마커·polygon fill·line 색상. 새 hex 값은
  OKLCH→sRGB 변환을 정확히 재현하는 스크립트로 산출(Claude in Chrome 미연결 환경이라
  로컬 Playwright로 직접 스크린샷 검증).

  적대적 리뷰 2건이 실제 결함을 찾았다 — completeness 리뷰어: map polygon
  fill-color(`#14b8a6→#3198d6`)만 다른 5개 파생값과 달리 정확한 OKLCH round-trip이
  아니라 눈대중 값이었음을 발견(원본보다 확연히 어둡고 채도도 높음) → 정확한
  round-trip 값(`#4da9e4`)으로 교정. 두 리뷰어 모두 독립적으로(OKLab 거리·tritanopia
  시뮬레이션, 서로 다른 방법론) brand의 새 hue(240)가 기존 semantic `info` 색(255)과
  15도밖에 차이 나지 않아 청색맹(tritanopia) 사용자에게 구분이 어려워지는 실제 화면
  충돌 지점 2곳(`DagsterPanel.tsx`, `SettingsPanel.tsx`)을 발견 — 사용자에게 직접
  트레이드오프를 제시하고 확인받아 hue=240 그대로 유지하기로 결정(텍스트 라벨이 의미를
  별도 전달하므로 WCAG 위반은 아님, 드문 CVD 유형). T-299로 후속 기록. 별개로 발견한
  pre-existing 이슈(T-298이 만든 회귀 아님, teal일 때도 동일)인 focus-ring WCAG 1.4.11
  non-text contrast 미달은 T-300으로 분리.

- [x] **T-296 — T-292 `replace_current` 잔여 항목: audit 추적성 + PostGIS 템플릿 검증**
  (2026-08-26, PR #539 — 구 #538은 base였던 T-292 브랜치가 머지 후 삭제되며 자동 close,
  동일 내용으로 재생성, by claude). T-292 적대적 리뷰가 낮은 우선순위로 남겨둔 3건. (a)
  `maintenance_window.authorize` 감사 이벤트만 재기록하던 첫 구현을, test-rigor 리뷰어가
  같은 wipe 대상 DB에 실 운영 호출자가 쓰는 감사 이벤트가 둘 더 있음을 찾아내
  (`db_restore.submit` — API 라우터, `maintenance_window.create` — client 계층, 둘 다
  지금까지 재기록 대상에서 빠져 있었음) 일반화 — action 이름 하드코딩 대신 job_id/
  resource_id 매칭으로 이 복원 설정 과정에서 기록된 audit_events row를 전부 찾는
  `_snapshot_restore_audit_events`로 재구현. (b) 소스 백업 자신의 `ops.artifacts` row는
  그 백업의 `pg_dump`가 실행되기 *전에* insert된(`state='creating'`) row라서 dump 안에
  이미 그 시점의 stale 버전이 들어있다 — 단순 재INSERT가 아니라 `INSERT ... ON CONFLICT
  DO UPDATE`(`_reinsert_row`에 `upsert_pk` 옵션 추가)가 필요. (c) 전역 `--clean --if-exists`가
  PostGIS를 template으로 미리 설치해 둔 `new_database` 대상에서 안전한지 신규 통합
  테스트(`test_new_database_restore_postgis_preinstalled.py`, 이 프로젝트의 `x_extension`
  스키마 컨벤션 재현)로 확정. correctness 리뷰어는 별개로, 새로 추가된 audit/artifact
  재기록 단계 2개가 load_jobs와 `ops.maintenance_windows` 재기록 사이에 끼어들며 운영자
  영향이 가장 큰 window 재기록의 실패 노출 구간이 넓어졌다는 순서 문제를 찾아 재정렬로
  대응. 4건 모두 mutation-검증. n150 API+Dagster+Dagster-daemon 재배포, 회귀 없음(live
  admin e2e 38 passed/2 skipped).

- [x] **T-295 — `fake_source` 스텁이 T-291a의 `load_batch_id` 추가를 놓침** (2026-08-26,
  PR #537, by claude). `batch_dag.py`의 `run_source_loader`가 T-291a에서 얻은
  `load_batch_id` 키워드 인자를 `tests/integration/test_full_load_batch_dagster_
  roundtrip.py`의 monkeypatch 스텁이 반영 못해 `TypeError`로 즉시 실패하던 것을 수정(T-292
  게이트 실행 중 우연히 발견, T-292와 무관한 파일). 단순히 크래시만 피하지 않고 각 source
  leaf가 실제로 batch의 job_id를 받는지 검증하는 단언도 추가. 적대적 리뷰 2건 모두 버그
  없음 확인 — correctness 리뷰어는 새 단언이 실제 코드 경로(모든 자식이 동일한 batch_id를
  받음, 우연한 통과가 아님)로 검증됨을 확인, test-rigor 리뷰어는 이 스텁이 유일한 stale
  케이스임을(다른 `fake_consistency`/`fake_mv` 스텁은 정상) 전수 확인. Mutation-verified.
  테스트 전용 변경이라 n150 배포 불필요.

- [x] **T-294 — 신뢰 admin BFF 프록시가 content-type 외 응답 헤더를 전부 drop**
  (2026-08-26, PR #536, by claude). `app/api/proxy/[...path]/route.ts`가 upstream 응답을
  재포장하며 `content-type`만 복사하던 것을 수정 — `/v2/dataset/version`이 명시적으로
  설정하는 `Cache-Control: no-store`(변경 감지 surface, 캐시되면 목적이 깨짐)와
  admission-control 429의 `Retry-After`가 프록시를 거치면 사라지던 문제.
  `lib/proxy.ts`에 `ALLOWED_RESPONSE_HEADERS` 허용목록(content-type/cache-control/
  retry-after/content-disposition) + `filteredResponseHeaders` 헬퍼 추가.
  content-encoding/content-length는 의도적 제외(Next.js 런타임 fetch가 이미 압축
  해제한 본문을 재사용하므로 그대로 복사하면 `ERR_CONTENT_DECODING_FAILED`). 적대적 리뷰 2건
  — correctness 리뷰어는 버그 0건(디스크 스캐치 worktree로 격리 검증까지 수행, 부수적으로
  backup 다운로드 `FileResponse`의 Content-Disposition도 같이 고쳐진다는 점 확인),
  test-rigor 리뷰어는 `dataset-version-live.spec.ts`에 남아있던 "프록시로는 검증이
  구조적으로 불가능"이라는 이제는 틀린 주석을 발견해 실제 단언 추가로 대체(반영). Mutation-
  verified. n150 UI 재배포 후 live e2e로 실제 Cache-Control 통과 확인.

- [x] **T-293 — `_insert_dataset_snapshot_and_release` 동시 호출 시 lineage 유실**
  (2026-08-26, PR #535, by claude). 원래 신고(docs/tasks.md 원문, T-291a 리뷰)는 활성
  release가 이미 있을 때 지는 쪽의 `SELECT ... FOR UPDATE`가 PostgreSQL의 FOR UPDATE +
  LIMIT 상호작용으로 새로 매칭되는 row를 재탐색하지 않아 lineage가 조용히 끊기는
  시나리오였는데, 첫 구현/테스트는 이와 다른 시나리오(활성 row 0개일 때의 크래시)만
  검증했다는 것을 test-rigor 리뷰어가 발견 — 원래 신고 시나리오를 재현하는 두 번째 테스트
  (`test_concurrent_activation_with_pre_existing_active_row_preserves_lineage`)를 추가해
  실제로 `previous_serving_release_id`가 `None`으로 새는 것을 mutation으로 확인 후 수정.
  트랜잭션 범위 advisory lock(`pg_advisory_xact_lock`,
  `AdvisoryLockNamespace.SERVING_RELEASE_ACTIVATION`)을 read-decide-write 구간 맨 앞에
  추가해 두 race window(활성 row 0개/이미 존재) 모두 닫음. correctness 리뷰어는 별개로,
  `record_restore_candidate`/`record_hot_swap_release`/`record_hot_swap_rollback_release`
  3곳이 advisory lock의 blocking wait 동안 기본 statement_timeout(5s)에 노출돼 있어
  특히 활성 release가 없는 hot-swap 직후 상황에서 대기자가 QueryCanceledError로 크래시할
  수 있음을 발견 — `record_mv_refresh_release`가 이미 하듯 `SET LOCAL statement_timeout = 0`을
  3곳에 추가. 양쪽 리뷰어 공통으로 테스트의 conn_a/conn_b가 실패 경로에서 leak하던 문제도
  AsyncExitStack으로 수정. 전부 mutation-검증. n150 API 재배포, 회귀 없음.

- [x] **T-292 — `db_restore mode=replace_current` 정합성 검증 + 기록 데이터 정확도**
  (2026-08-26, PR #534, by claude). T-291a 적대적 리뷰에서 발견(PR #529). `replace_current`
  종단간 실행이 이전엔 한 번도 실제로 검증된 적이 없었다 — 실제로 돌려보니 이전엔 몰랐던
  버그 3개가 드러났다: (1) `build_pg_restore_command`에 `--clean --if-exists`가 없어
  이미 서빙 중인(=비어있지 않은) 대상에 대한 모든 실 restore가 "already exists" 오류로
  실패했다. (2) `replace_current`의 대상은 `repo`/`engine`이 이미 접속 중인 바로 그 DB이므로,
  (1)을 고친 뒤에도 `--clean --if-exists`는 address-serving 데이터만이 아니라 `load_jobs`·
  `ops.*` 전체를 백업 시점 내용으로 되돌린다 — 이 함수(또는 호출자)가 `pg_restore` 실행
  *전에* 써넣은 row(재시작한 job 자신의 `load_jobs` 행, restore 자신의 `ops.artifacts`
  북키핑 행, 진입에 필요했던 `ops.maintenance_windows` 행)가 전부 같은 방식으로 사라진다.
  `job_id=None`으로만 테스트한 첫 수정 시도는 자기 테스트는 통과했지만 실제 호출(항상 real
  job_id)에서는 `ops.artifacts.job_id`가 wiped된 `load_jobs`를 참조하는
  `ForeignKeyViolation`을 냈을 것 — `load_jobs`를 최우선으로 재기록하는 snapshot-before/
  reinsert-after 패턴(`_snapshot_row`/`_reinsert_row`)으로 수정, `end_maintenance_window`가
  복원 후 404하던 문제(운영 런북 단계, `docs/t050-ops-hardening.md`)도 함께 해결. (3)
  `record_restore_candidate`가 백업 시점 manifest의 `row_counts`를 쓰고 있어서, 실측
  post-restore reconcile 결과(`run_row_count_check=True`일 때 이미 계산됨)가 있어도
  무시했다 — `row_counts_override` 파라미터로 실측값이 우선하도록 스레딩.

  적대적 리뷰 2건(고위험 disaster-recovery 경로로 명시적으로 표시, 최대한 회의적으로
  검토 요청) 모두 실제 버그를 찾았다 — correctness 리뷰어가 위 (2)의 job_id FK 위반을
  발견("finding #1이자 block할 사항"), test-rigor 리뷰어가 저자 자신의 테스트가 원래는
  `end_maintenance_window`를 호출하되 결과를 단언하지 않아 정작 이 회귀를 못 잡는
  구조였음을 발견("이 리뷰에서 가장 날카로운 발견"). 둘 다 mutation-검증까지 마쳐 반영.
  T-292 자체 리뷰에서 우선순위 낮은 잔여 3건을 T-296으로 분리(감사 이벤트 재기록,
  `backup_artifact_id` 추적성, PostGIS extension 마찰) — 각각 mutation-검증까지 마쳐
  T-296(PR #538)으로 반영.

  **n150 live 검증**: `new_database` 모드 daily restore-drill(전국 규모 실 backup
  artifact, 4.7GB)을 수동 트리거해 새 전역 `--clean --if-exists` 플래그가 안전한(운영자가
  매일 쓰는) 경로를 깨지 않는지 확인 — `replace_current`는 두 적대적 리뷰어 모두 프로덕션에
  대해 절대 트리거하지 말 것을 명시적으로 권고했으므로 시도하지 않았다. drill은 4시간+ 동안
  수십 개 테이블(`tl_spbd_buld_polygon`·`tl_navi_buld_centroid`·`tl_locsum_entrc`·
  `tl_roadaddr_entrc` 등)에 걸친 GIST/btree 인덱스 빌드·COPY를 `pg_stat_activity`로 직접
  관측하며 정상 진행을 확인했으나, 완주 전 **n150 디스크가 100%까지 차서 PostgreSQL이
  crash**했다(원인·사후 검증·조치는 T-297 참조 — drill 자체 스크래치 DB가 디스크를
  가득 채운 순수 용량 문제였고, `--clean --if-exists` 자체의 결함이 아님을 확인). PostgreSQL은
  WAL redo로 자체 복구했고 프로덕션 데이터 무결성(active release 1건, mv 6,416,637 row)을
  직접 확인했다. drill을 clean PASS까지 재실행하는 대신, 크래시 전 관측한 광범위한 정상
  동작 + 로컬 `test_replace_current_restore.py`/신규 `test_new_database_restore_postgis_
  preinstalled.py`(T-296, 이 브랜치 자체를 포함해 실 Postgres로 전부 통과) 전체를 근거로
  merge하기로 사용자 승인을 받았다(디스크가 96%로 여전히 빠듯해 재시도가 같은 크래시를
  재현할 위험이 있었음).

- [x] **T-291f — `AdminRepository` dataset-version 메서드 실 Postgres 통합 테스트**
  (2026-08-26, PR #533, by claude). T-291b+c 적대적 리뷰에서 발견(PR #530) — `current_
  dataset_version`/`find_dataset_version`/`dataset_version_history`는 순수 함수 또는
  fake repo만 검증하고 실제 SQL은 한 번도 실행된 적이 없었다. 프로덕션 코드 변경 없이
  신규 테스트 파일만 추가(`tests/integration/test_dataset_version_projection.py`,
  `KTG_TEST_PG_DSN` opt-in) — `_pg_guard.require_disposable_database` 패턴 재사용. 로컬
  검증은 WSL Docker의 임시 postgis 컨테이너를 `ktgctl init-db` + `alembic stamp head`로
  부트스트랩(`alembic upgrade head`를 빈 DB에 바로 돌리면 중복 constraint 에러 —
  `docs/geocoding-readiness.md` 절차가 정본)해 사용하고 테스트 후 제거했다. 적대적 리뷰
  2건이 각 1건씩 실제 공백을 찾았다 — correctness 리뷰어: `pending`/`failed` 배제만
  검증했지 `superseded`/`rolled_back`가 실제로 IN-list에 포함되는지는 검증한 적이
  없어서 그 필터를 좁히는 방향의 회귀(예: `superseded` 오타 누락)는 기존 테스트를 전부
  통과했을 것(mutation으로 재현·수정 확인). test-rigor 리뷰어: `COALESCE(activated_at,
  created_at)`의 fallback 분기가 어떤 테스트에서도 관측된 적이 없었고(반환되는 모든 행이
  `activated_at NOT NULL`), `dataset_version_history`의 `before`/`since` keyset 커서
  경계 비교가 이 저장소 어디에도 실 DB로 검증된 적이 없었다(신규
  `test_dataset_version_history_keyset_pagination_bounds`로 추가, mutation으로 재현·
  수정 확인). 프로덕션 코드 변경이 없어 n150 live e2e는 생략(리뷰어가 diff 확인 후
  안전하다고 판단).

- [x] **T-291 — 데이터셋 버전 외부 공개 API + admin 버전 관측 (ADR-067)** (2026-08-26, by
  claude). `POST /v2/dataset/version`(known_version 조건부 폴링)·`POST /v2/dataset/history`로
  active serving release에서 파생한 opaque 토큰(`dv1-` + sha256 prefix)·기준월·변경 이력을
  외부 공개. 4개 하위 PR로 순차 진행, 매 PR마다 2인 적대적 리뷰(correctness + test-rigor) +
  n150 live e2e 완료:
  - **T-291a**(PR #529) — 서빙 전환 기록 완결(외부 공개의 선행 조건). 위반 5류(CLI
    `all-sidos --refresh`·postload `execute_safe`·restore `replace_current`·직접 서빙 base
    table 단독 적재·benchmark shadow-swap) 전부가 `ops.serving_releases`에 release를
    기록하게 했다.
  - **T-291b+c**(PR #530) — `core/dataset_version.py`(토큰 파생·기준월 정규화기 4형태·opaque
    keyset 커서, 순수 함수) + admin_repo 공용 사영 3메서드 + 외부 v2 엔드포인트 + 전용
    admission scope + api-reference 4건.
  - **T-291d**(PR #531) — admin `ServingRelease` DTO에 5개 additive 필드 + OpsPanel releases
    표 컬럼·상세 다이얼로그·"외부 응답 미리보기"(신규 프록시 배선 0건, 기존 admin 프록시
    재사용) + CurrentConfigTab·AdminHome 표시.
  - **T-291e**(PR #532) — 독립 기록 경로 위생: 백업 artifact FK 기입, `BackupArtifact.
    version_token` + BackupsPanel/ManifestViewer 표시, hot-swap/rollback release 자기
    `source_set` 완결화(계보 폴백을 기록 시점에 풀어 저장), `batch_dag._source_set` repr
    열화 수정, 일일 restore drill의 pending 원장 행 정리.

  적대적 리뷰에서 발견해 별도 task로 분리한 후속: **T-291f**(dataset-version 메서드 실
  Postgres 통합 테스트), **T-292**(`db_restore replace_current` 종단간 검증), **T-293**
  (동시 release 기록 시 lineage 유실 가능성), **T-294**(admin 신뢰 프록시가 upstream
  응답 헤더를 `content-type` 외엔 forwarding하지 않는 기존 동작). 상세는
  [ADR-067](adr/067-external-dataset-version-api.md), 정본
  [t291-dataset-version-external-api.md](t291-dataset-version-external-api.md),
  각 PR 설명과 `journal.md` 2026-08-26 항목들.

- [x] **manager #177 결선 — geo prod 스케줄 백업 ON + 보존 janitor 스케줄** (2026-08-18, by claude, "백업 켜"). 08-17 실측
  geo prod 백업 0건(T-239 env 미설정) → 수동 안전 백업 1건(4.71 GB verify OK) → PR #516 `backup_retention_janitor_daily`
  (06:00, 디스크 상한 ≈ ceil(TTL×24/interval)본) → prod override에 `KTG_BACKUP_SCHEDULE_ENABLED/INTERVAL_HOURS=24/
  ARTIFACT_TTL_DAYS=7/RETENTION_KEEP_MIN=3` → `scheduled_backup`·janitor 스케줄 RUNNING → 첫 tick에서 자동 백업
  `kor_travel_geo_backup_20260818T001517Z_zstd3.tar.zst` 4.71 GB scheduled/verify OK, `next_due 08-19T00:15Z`. journal 08-18.

- [x] **manager ADR-37 반영 — geo PostgreSQL `5432` → 전용 인스턴스 `127.0.0.1:12500`** (2026-08-17, by claude).
  `kor-travel-docker-manager` PR #176이 prod PostgreSQL을 프로젝트별 전용 인스턴스 4개(geo `12500`·concierge
  `12600`·map `12700`·pinvi `12800`)로 나눴고 `5432`를 듣는 것은 이제 없다. 이 저장소의 현재 상태 표면
  (`CLAUDE.md`·`docs/ports.md`·`dev-environment*.md`·`architecture*.md`·`.env*.example`·`alembic.ini`·
  `scripts/docker_app.sh`·`scripts/fullload_test.sh`·`docs/deploy/staging-full-load.md`·`Settings.pg_dsn` 기본값)을
  `12500`으로 맞추고 ADR-047/048은 본문을 두고 `## 후속` + status `amended`로 기록했다. 과거 기록·테스트 fixture DSN은 그대로. 운영 함정(`docker exec … psql -p 12500` 필수)은
  `docs/ports.md`·`resume.md`에 기록. 함께 `resume.md`의 stale `[/ ]` 2건(#509·#510)을 완료로 정리하고
  07-28~08-17 n150 운영 기록(배포 2회·restore DB 31 GB 삭제·public API key 발급/컷오버)을 남겼다.

- [x] **PR #510 — Hallmark Workbench 관리 콘솔 전면 개편** (2026-08-13 머지, by codex) — `main` `64e58d3`.
  청록 OKLCH 토큰·좌측 작업 레일·작은 화면 drawer·공통 panel/header/nav·관리 홈. 공개 API key/VWorld 키
  현재 탭 메모리 제한, Dagster iframe 공개 URL만 + sandbox 축소. gate·React Doctor 0·mock nav e2e·
  320~1280px 시각 검증. n150 UI 이미지 2026-08-12 빌드로 서빙 중(관리 홈·메뉴·admin proxy·401 확인).

- [x] **PR #509 — Map 공개 API 키를 전용 헤더 `X-KTG-API-Key`로 전달** (2026-07-29 머지·n150 배포, by claude/codex).
  Map이 Admin proxy secret 없이 공개 키를 header로 보낸다(public 인증만, Admin 역할 없음). 리뷰 2명 P1 1/P2 7
  반영. n150 라이브 검증: spec header 27건, header/query/충돌/중복 각 401 envelope, 기존 `key` query 경로 유지.

- [x] **이슈 #505 — 업로드 register 호출이 항상 400으로 실패하던 회귀** (2026-07-27) — PR #506.
  #201 wizard의 "오늘 작업한거 live ui e2e 진행" 재검증(RustFS bucket 수정 후) 도중 발견: 실
  백엔드에 대해 업로드 등록(register)이 항상 400으로 실패하고 있었다. `RegisterRequest.confirm_user_yyyymm`
  (`dto/source.py:431-441`, 필수·기본값 없음, 세션 `user_yyyymm`과 일치해야 함, `admin.py:913`)를
  프론트엔드 어디서도 채워 보내지 않고 있었던 것 — `UploadWizardDialog.tsx`(마법사, #201에서 신규)와
  `UploadTab.tsx`(기존 카드형, #201보다 훨씬 이전부터 있던 pre-existing 버그) 둘 다 동일하게
  `postJson(registerSession(id), {})`로 빈 body를 보내고 있었다. 기존 유닛 테스트와 mock 기반
  "e2e" Playwright 스펙(`installSourceFilesMock`) 전부 `postJson`/네트워크를 mock해 실제 요청
  body를 검증한 적이 없어 지금까지 잡히지 않았다 — 실 백엔드 대상 라이브 브라우저 세션으로만
  재현 가능했던 회귀. 두 호출부 모두 `confirm_user_yyyymm: session.user_yyyymm`을 채우도록 수정,
  두 테스트 파일에 실제 request body를 검증하는 회귀 assertion 추가(신규 assertion이 원래 버그
  코드에 대해 fail함을 `git stash`로 직접 확인 후 고정). 라이브 재검증으로 카테고리 선택 →
  기준월 → 실 파일 업로드 → 사전 점검 → 등록까지 전체 happy path 완주, DB에서
  `registration_state: "registered"`로 실제 영속된 세션을 직접 확인. 프론트 전체
  170 passed·lint·type-check·build 통과.

- [x] **이슈 #501 — RustFS multipart upload_part가 create_multipart_upload 직후 항상 실패** (2026-07-27,
  코드 변경 없음) — #201 live e2e 도중 발견한 것을 별도 이슈로 등록했다가 근본 원인을 재조사해 정정·종료.
  처음엔 `kortravelgeo/infra/rustfs.py`의 자체 SigV4 서명 구현 버그로 의심했으나, boto3(검증된 AWS SDK)로
  동일 RustFS endpoint(`127.0.0.1:12101`)에 대해 같은 multipart 플로우를 직접 재현해도 똑같이
  `NoSuchUpload`가 나 이 저장소 코드 문제가 아님을 확정. 더 파보니 그 endpoint의 RustFS 인스턴스
  (컨테이너명이 `pinvi-app-app-rustfs-1`로 다른 프로젝트 소유)에 **`kor-travel-geo` bucket 자체가
  없었다**(`pinvi-media` bucket만 존재) — `docs/ports.md`가 전제하는 "이미 동작 중인 bucket"이 어느 시점엔가
  유실됐거나 애초에 생성되지 않았던 것. RustFS 1.0.0-beta.8이 `CreateMultipartUpload`에서는 bucket 존재를
  검증하지 않아 겉보기엔 성공(200 + 진짜 같은 UploadId)하지만 이후 모든 호출(`UploadPart`/`ListParts`/
  `ListObjectsV2`/`HeadBucket`)은 정상적으로 실패를 반환하던 것이 크래시의 실체였다. boto3로 `kor-travel-geo`
  bucket을 생성(기존 `pinvi-media` bucket 무관·비파괴적)한 뒤 KTG 자체 코드로 세션 생성→multipart 업로드
  (6MB 실 파일)→complete→`preview-validate`까지 전체 happy path를 재현해 전부 200·`outcome: "passed"`로
  정상 동작 확인. 이 저장소 코드에는 수정할 것이 없어(별도 PR 없음) 로컬 dev 공유 RustFS 인스턴스의 bucket
  provisioning만 보완하고 이슈를 닫았다. RustFS 1.0.0-beta.8이 존재하지 않는 bucket에 대한
  `CreateMultipartUpload`를 조용히 성공시키는 완화된 검증은 RustFS 쪽 특성으로 남아있어, 같은 환경 드리프트가
  재발하면 동일한 증상(초기 단계는 성공, 후속 단계에서만 실패)으로 다시 나타날 수 있다.

- [x] **이슈 #201 — T-224 후속: source category wizard + drag-and-drop 검증 프리뷰** (2026-07-27) —
  PR #502(적대적 리뷰 워크플로우 병렬 2명, `9613184`). 원천 파일 업로드 탭에 카테고리 선택 →
  기준년월 → 파일 업로드(드래그앤드롭/클릭) · 사전 점검 → 확인·등록 4단계 마법사(`UploadWizardDialog`)를
  추가. 착수 전 AskUserQuestion으로 "드래그앤드롭 검증 프리뷰"의 구현 깊이를 확정 — 클라이언트 shallow
  검증이나 프리뷰 기능 보류가 아니라 **실제 백엔드 검증 연동**을 선택. 사전 점검 단계는 새
  `POST /source-files/upload-sessions/{id}/preview-validate` 엔드포인트로 등록 전 upload session의
  슬롯에 대해 기존 `/source-file-groups/{id}/validate`(등록된 그룹 재검증)와 동일한 실제 구조 검증
  (`scan_group_manifest` + `validate_group_manifest`)을 수행 — 아무것도 영속화하지 않는 순수 preview.
  기존 카테고리별 카드 업로드 플로우는 대안 진입점으로 그대로 유지.

  머지 전 실제 브라우저(Playwright)로 WSL 백엔드(마이그레이션된 dev DB + 실 RustFS)에 대해 live e2e
  진행 — 로그인 → 마법사 열기 → 카테고리 선택 → 기준년월 입력 → 파일 선택까지 실 백엔드로 확인했고,
  특히 **중복 세션 409 충돌**이 실제로 정확한 한국어 안내 문구를 렌더링하는 것을 확인. 업로드→사전
  점검→등록 전체 happy path는 이 PR과 무관한 기존 RustFS multipart 인프라 버그(**이슈 #501**로 별도
  등록 — `create_multipart_upload` 직후 `upload_part`가 즉시 실패, RustFS 컨테이너 재시작 후에도
  재현, 기존 테스트가 전부 fake sender를 주입해 실 RustFS 경로를 검증한 적이 없었음이 원인)로 라이브
  완주는 못 했으나 mock 기반 유닛 테스트로 커버.

  적대적 리뷰(워크플로우 병렬 2명)가 독립적으로 같은 HIGH 버그 2건을 발견: (1)
  `preview_validate_upload_session`이 `storage_kind="local"` 세션에서 RustFS 다운로드 없이 존재하지
  않는 파일을 스캔해 `FileNotFoundError`로 크래시 — `InvalidInputError`(400)로 명확히 거부하도록 수정.
  (2) `UploadWizardDialog`의 `oversize` 가드가 계산만 되고 어디에도 연결되지 않아 크기 한도 초과
  파일도 그대로 업로드가 시작됨(기존 카드형 플로우는 이 가드가 실제로 동작) — 파일 선택 시점에 실제로
  차단하도록 수정. 리뷰어 B가 추가로 HIGH 1건을 더 발견: 등록 성공 시 부모의 `onCompleted`가 동기적으로
  다이얼로그를 닫아버려 "등록됐습니다" 완료 화면이 전혀 보이지 않고 다음에 마법사를 열면 이전 세션의
  완료 화면이 그대로 남아있던 버그 — `onCompleted`는 이제 사용자가 완료 화면을 실제로 닫을 때만
  호출되고 그 시점에 항상 전체 상태를 리셋하도록 수정. 그 외 MEDIUM: preview-validate 감사 이벤트의
  `resource_type`이 다른 모든 upload-session 감사 이벤트와 다르게 어긋나 있던 것 통일, preview-validate
  호출 자체가 일시적으로 실패하면 세션 재사용 없이 "이미 진행 중" 409로 오인되던 막다른 경로에 재시도
  버튼 추가. object-key 계산 중복(`client.py`/`admin.py` 두 곳)과 preview 결과가 register 시 그대로
  반영되지 않는 구조적 간극(기존 설계상 분리)은 이 PR 범위 밖 후속 과제로 남김. 회귀테스트 backend
  1건·frontend 3건 추가, 백엔드 전체 1266 passed·프론트 170 passed.

- [x] **이슈 #307 — T-127 후속: optional source validator 매칭 강도 M1/M2/M3** (2026-07-27) —
  PR #499(적대적 리뷰 워크플로우 병렬 2명, `93eaa30`). **M1**: `TL_SPPN_GRID_*`
  (`national_point_grid_shape`)가 `infra/source_member_scan.py`의 `_KNOWN_LAYER_NAMES` 미등록이라
  supplier가 파일명을 감싸면(`nationwide_TL_SPPN_GRID_1KM`) canonical 불일치로 failed 오분류되던
  문제 — `T127_GRID_SHAPE_LAYERS`를 `_KNOWN_LAYER_NAMES`에 포함. **M2**: `required_prefixes` 개수
  부족(shortfall)이 warning에 그쳐 부분/잘린 archive도 통과하던 문제 — 부족은 failed로 승격(초과는
  누락이 아니므로 warning 유지). **M3**: `_count_with_prefix`가 확장자 제약 없이 `SPPN_` 등
  prefix만 확인해 `SPPN_checksums.txt.md5` 같은 체크섬 보조 파일까지 카운트하던 문제 — `.txt`
  확장자 제약 추가(이 모듈의 모든 프로필이 텍스트 원천임을 실 loader 코드로 확인 후 전역 적용).
  적대적 리뷰가 두 가지를 추가로 찾음: (1) `VALIDATOR_VERSION`을 안 올려서 이미 등록된 원천이
  자동 재검증되지 않던 것 — t127.1→t127.2로 승격. (2) M3가 이슈 본문이 직접 예로 든
  `SPPN_README.txt`(진짜 .txt라 확장자 제약을 통과)는 여전히 못 막는 잔존 gap — 정교한 정규식
  fix는 실 파일명 패턴 확신 없이 추측하는 셈이라 보류, 프로필 옆에 알려진 한계로 문서화 + 그
  경계를 고정하는 테스트로 대응. 회귀테스트 4건 추가(M1/M3 각 revert 시 실패 확인, M2 excess
  케이스, M3 잔존 gap 경계 고정), 기존 테스트 1건을 새 동작(shortfall=failed)에 맞게 갱신.
  백엔드 전체 1263 passed.

- [x] **이슈 #252 — T-170 후속: v2 geocode 보조 조회 gate predicate 테스트 커버** (2026-07-27) —
  PR #497(적대적 리뷰 워크플로우 병렬 2명, `18b856a`). H1(보조 조회 실패 시 primary 응답 유지)은 이미
  해결·회귀테스트 존재 확인, 코드 변경 없음. M2: `_should_collect_geocode_supplements()`의 5개 false
  분기(limit<=1, jibun-only, SPPN 결과, non-local source, 입력이 이미 refined.text와 동일) 전부 테스트
  추가 — `GeometryRepository.road_geometries`를 spy로 감싸 호출 횟수로 게이트 상태를 직접 검증. 게이트의
  마지막 조건을 임시로 깨서 해당 테스트만 실패함을 확인했고, 리뷰어 2명이 나머지 4개 조건도 각각
  개별적으로 지웠을 때 대응하는 테스트만 실패함을 독립적으로 재검증 — 5개 분기 전부 상호 독립적으로
  격리된 커버리지임을 확인. 이슈 원문의 M1/L1은 "참고"(perf 계측/dedup 잠재 이슈)로 명시돼 스코프 제외.
  테스트 전용 변경, 백엔드 전체 1260 passed(+5).

- [x] **이슈 #299 — T-245 후속: fault-injection 실 실행 보증 + 잔류물 정리 + 변조 보장** (2026-07-27) —
  PR #495(적대적 리뷰 워크플로우 병렬 2명, `2c44a14`). **M1**: `tests/integration/test_backup_restore_fault_injection.py`가
  T-245 머지 이후 실제로 실행된 적이 없던 것을 WSL ext4 미러의 throwaway DB(실서비스 데이터 무관)에서
  처음으로 실행 — 4개 fault-injection 케이스 + 나머지 2개 테스트 전부 green 확인. 이 과정에서 진짜
  프로덕션 버그를 발견: `cleanup_orphan_restore_target()`이 maintenance 연결 DSN을 `str(url)`로 만드는데
  SQLAlchemy `URL.__str__` 기본값은 비밀번호를 `"***"`로 마스킹 — 실제 비밀번호가 있는 DSN에서는
  restore 실패/취소 시 job-owned target을 drop/quarantine하는 cleanup이 100% 조용히 실패하고 있었다
  (best-effort 정책으로 exception이 swallow돼 안 보임). `render_as_string(hide_password=False)`로 수정.
  적대적 리뷰(워크플로우 병렬 2명)가 독립적으로 동일한 형제 버그 2건을 추가 발견 — `infra/restore_drill.py`의
  `_create_drill_database`(T-242 restore drill, 테스트 커버리지 전무), `scripts/benchmark_backup_restore.py`의
  `_admin_exec`(#298 자체 수정에서 놓침) — 둘 다 같은 패턴으로 수정. **M2**: 각 테스트가 `ops.artifacts`에
  남기던 db_backup/db_restore_log row를 finally에서 정리 — 3회 연속 실행으로 count 미증가 확인(append-only인
  `ops.audit_events`와 달리 `ops.artifacts`는 실제 DELETE 허용). **M3**: `_forge_manifest_checksum`이 원본과
  우연히 같은 값으로 위조하면 조용히 통과하던 것을 실제로 다름을 보장하는 assert로 수정. 회귀테스트 3건
  추가(각 str(url) 수정 지점), 백엔드 전체 1255 passed. 가능하면 추가하라던 nightly/manual CI workflow는
  CI/infra 변경의 표준적 유지보수 비용을 이유로 보류.

- [x] **이슈 #302 — T-158 후속: slow observability flush 루프 안정성·보존·route 정규화** (2026-07-27) —
  PR #493(적대적 리뷰어 2명, `27b5cca`). **H1**: `run_slow_observability_flush_loop`의 `while True`가
  flush 본문을 try/except로 감싸지 않아 첫 DB 오류에 background task가 영구 종료되던 문제 수정 — 형제
  스케줄러(pg_stat capture/table_stats/dagster reconciler)와 동일하게 매 pass를 try/except +
  `_LOGGER.exception`으로 감쌈. **M1**: `ops.slow_observability_samples`에 프루닝이 없어 무한 증가하던
  문제 수정 — `prune_slow_observability_samples()` + 전용 저빈도 스케줄러
  (`ops_slow_sample_prune_interval_minutes` 기본 60분, `ops_slow_sample_retention_days` 기본 7일) 추가,
  매초 도는 flush 루프와 분리해 hot path 부하 방지. **M2**: `set_request_observability_context`가
  Starlette 라우팅 전 raw `request.url.path`로 호출돼 db_query 표본의 route/throttle key가
  path-param(job_id 등) 카디널리티만큼 무한 증가하던 문제 수정 —
  `_resolve_route_template_before_dispatch()`로 라우팅 전에도 템플릿 경로를 구함. 리뷰 후속으로 (1)
  이 route-matching 스캔이 기능 비활성(기본값) 상태에서도 매 요청 실행되던 성능 이슈를
  `slow_observability_enabled()` 게이팅으로 해결, (2) admission control의 overload 표본도 동일한
  타이밍 결함이 있어 동일 헬퍼로 통일. 회귀테스트 7건 추가, 백엔드 전체 1252 passed.

- [x] **이슈 #298 — T-247 후속: 벤치마크 backup/restore 안전 가드 보강** (2026-07-27) — GitHub 열린 이슈
  감사에서 유지됐던 6건 중 최우선 안전 이슈를 구현·머지. PR #491(적대적 리뷰어 2명, `c1ba64f`). **M-1**:
  `drop_database()`에 `current_database == target_database`면 `InvalidInputError`로 거부하는 가드 추가
  (`infra/backup.py` restore job의 기존 가드와 동일 패턴) — 리뷰에서 "가드가 `build_matrix` plan 단계
  전에 걸리지 않아 fail-fast가 아니고 plan-only 모드는 검사 자체를 안 거친다"는 should-fix가 나와
  `build_matrix()`가 `current_database`를 받아 각 target 생성 즉시 검사하도록 승격(팔로업 커밋
  `0ccbd05`) — plan/execute 두 모드 모두 어떤 백업 작업도 시작하기 전에 걸림. **M-2**:
  `--connect-timeout-s`를 `_admin_exec`의 별도 admin 엔진까지 전달. **M-3**: `--jobs`/`--compression-level`
  범위 검증을 인자 파싱 직후로 옮겨 `parser.error()`로 처리 — plan-only 모드에서도 raw traceback 대신
  깔끔한 CLI 에러(exit 2). 회귀테스트 6건 추가, 백엔드 전체 1246 passed.

- [x] **GitHub 열린 이슈 감사 — 9건 해결 확인 후 종료** (2026-07-27) — 열린 이슈 15건(#379·#361·#360·#359·
  #355·#308·#307·#302·#299·#298·#292·#280·#256·#252·#201)을 현재 코드 상태 대비 재검증. 9건은 근거(파일·
  함수·커밋)를 단 코멘트와 함께 종료: **#379** T-194 live rebuild e2e — 24h 기본 타임아웃 +
  `KTG_LIVE_E2E_REBUILD_EXISTING_JOB_ID` 기존 job 채택 opt-in 구현됨. **#361** T-187 GDAL staging 진단 —
  에러 메시지에 source_file·GDAL 에러 포함, 전용 단위테스트 존재. **#360** T-186 ops ledger gap —
  `record_mv_refresh_release()` 연결, live e2e 20/20 통과 확인. **#359** T-185 link evidence timeout —
  T-177G 전용 `statement_timeout_ms=0` 오버라이드 추가(fast-sample 경로 영향 없음). **#355** T-182 disk
  preflight — `T177PreflightError` + 여유공간 env(`KTG_TEST_FULL_LOAD_E2E_LONGRUN_MIN_FREE_GB`) 구현.
  **#308** T-105 v2 ADR-060 backlog — 4항목(include_geometry·enum honesty·envelope/에러 통일·lon/lat) 전부
  T-266~268로 배포. **#292** 후속(Low) — 캐시 write 실패 resilience(T-156)·reconcile HEAD 오류 분류(T-238)
  둘 다 수정 확인. **#280** T-165 가지도로(X로N길) 정규식 회귀 — `_ROAD_RE` 수정 + 회귀테스트 확인.
  **#256** T-157 pg_stat retention(PR #341) + JobProgress SSR-safety 패턴 복원(PR #297/T-227) 확인. 6건은
  결함이 현재 코드에 그대로 남아있어 유지 — `docs/tasks.md` 대기 §선행 리뷰 후속(#307·#302·#299·#298·#252·
  #201) 참조.

- [x] **T-290 에픽 완료 — 실행이 프로덕션에서 Dagster-only** (2026-07-12) — geo backup/restore·적재
  오케스트레이션을 서비스 전용 독립 Dagster로 이관 완료. 통합 브랜치 `agent/claude-dagster-migration`
  (HEAD `9bcb949`)에 T-290a~l 병합, n150 cutover 배포·검증. **전국 full-load 스테이징 라이브 e2e (blue-green,
  프로드 serving 무손상)**: 격리 scratch DB `kor_travel_geo_fullload_e2e`로 Dagster가 7 로더 직렬 실행 →
  `tl_juso_text`=**6,416,637**(serving 정확 일치) → consistency severity=ERROR(C2 "SHP-only BD_MGT_SN"
  34,699 = 혼합 기준월 juso 202603<SHP 202604의 정당한 산물) → **ADR-017 게이트가 mv swap을 정확히 차단**
  (root failed, mv_refresh child 미생성 — "ERROR-차단" 순서 규칙 변형을 라이브 증명) → forced 직접 mv 빌드로
  `mv_geocode_target`·`mv_geocode_text_search` 둘 다 **6,416,637**(serving 정확 일치 — swap 경로 증명).
  기준월 juso=202603, locsum/navi/shp/sppn=202604, roadaddr=202605. 검증 후 scratch DB drop. cutover 후
  serving mv 무손상 6,416,637, app이 in-process 큐 없이 기동, reconciler 라이브(`fetch_run_state` 실제 상태 반환).
  live UI e2e 게이트 #1~#4 전부 통과.

- [x] **T-290l** — live e2e harness를 Dagster 관측까지 확장 + 최종 회귀 (2026-07-12). T-290k cutover 배포본을
  종합 검증: backend 회귀 unit **1224 passed** + ruff/mypy(161)/lint-imports/openapi drift 전부 green,
  frontend는 T-290k에서 미변경(#3 live e2e last-green), reconciler 라이브(주기 tick + `fetch_run_state`가
  Dagster GraphQL로 실제 run 상태 반환 확인), Dagster observability 데이터 경로 검증(run store가 db_backup/
  db_restore/full_load_batch/mv_refresh/scheduled_backup run으로 채워지고 API 질의 정상). 경미: co-deploy
  직후 reconciler startup이 dagster GraphQL 준비를 앞질러 probe가 lease-grace로 degrade(안전, 다음 60s tick 자가복구).

- [x] **T-290k** — in-process 실행엔진 은퇴, 실행이 Dagster-only (2026-07-12). 게이트된 4-PR 에픽 + blue-green
  수정: **#479** blue-green `full_load_batch` submit E0404 수정(scratch DB에서 상태 readback). **#480 PR1**
  additive Dagster jobs — `source_rebuild_db`(단일 op이 SOURCE_REBUILD_DB 글로벌 락을 materialize+launch 전체에
  걸쳐 잡음; execute_load_job의 1회 adopt+terminal 때문에 2-op이면 행을 중간 terminal-mark), `consistency_check`,
  release-gated `mv_refresh`(와이어링-프루프 재작성 — `resolve_text_geometry_links`·`ensure_load_batch_release_gate`·
  `record_mv_refresh_release` 복원). **#481 PR2** `DagsterJobReconciler`(stateless, 실제 `RunLivenessProbe` =
  Dagster GraphQL run-status; 장애 시 lease-grace degrade) + queue-free `cancel_load_job_converged`(dagster→실제
  `terminateRun`, api_in_process→transition용 `signal_in_process_cancel`) + 주기 reconcile tick; recover_startup의
  dagster 절반 제거로 double-reconcile 회피. **#482 PR3** 라우팅 무조건 Dagster(`dagster_executed_job_kinds` 삭제,
  전 엔드포인트 launch_*_dagster_run, `insert_load_job` 기본 executor `dagster`). **#483 PR4** `api/_jobs.py`
  JobQueue drain + app.py 핸들러/`_run_loader_off_event_loop`/lifespan 큐/`get_job_queue` 삭제(−605줄); DDL
  마이그레이션 `0026_t290k_retire_inproc`(api_in_process 잔여행→failed 수렴 + executor 기본 dagster; CHECK는
  이력행 위해 IN 유지). ADR-006 `superseded by ADR-066`, ADR-011 `partially superseded`(load_jobs 테이블 유지·
  실행만 은퇴). n150 cutover 배포·검증.

- [x] **T-290j** — loader + `full_load_batch` Dagster 실행 (2026-07-12) — #476/#477/#478. ADR-017 DAG를
  Dagster-free 메인 leaf `loaders/batch_dag.py::run_full_load_batch`(직렬 소스로드 → consistency ERROR 게이트 →
  mv swap, forced_promotion 우회, 형제취소, 자식별 lease heartbeat)로 1:1 이식하고 Dagster op
  `full_load_execute.py`(`full_load_batch`/`load_source` job)로 브릿지. `insert_load_batch(executor=)`
  (dagster root='queued'로 op이 adopt, children='dagster'로 드레인 스킵), 게이트를 `submit_load`·
  `source_rebuild_db`에 배선. #477 dagster 이미지 GDAL 설치 수정(pin + `[loaders]` 단일 pip resolve). #478
  blue-green target-DB(op이 `payload.target_database`로 스크래치 엔진 해석, `ensure_scratch_database`)로 격리
  스테이징 검증 지원.

- [x] **T-290i** — `db_restore`(새 빈 DB) Dagster 실행 (2026-07-12) — #472. `run_db_restore` op(op명≠job명,
  RetryPolicy off)이 `run_restore_job`을 `execute_load_job` 브릿지로 호출; hot-swap은 수동 유지. `submit_restore`
  게이트 + `_launch_db_restore_dagster_run`(executor='dagster' 행 삽입·launch·실패 시 mark_failed+502).

- [x] **T-290h** — run detail op 로그·artifact + 실패/overdue 알림 UI (2026-07-12) — #471. `ops.run_failure_alerts`
  영속(마이그레이션 0025), failure sensor가 client 리소스 경유 cross-run 영속, `/v1/dagster/run-failures`·`.../ack` +
  overdue(futureTicks) DTO, `DagsterPanel`에 실패 배너·overdue 배너·recent-failures 목록·op-log step_id 그룹핑.

- [x] **T-290e** — admin `/admin/dagster` 페이지 + iframe 임베드(Agent B/Codex,
  통합 브랜치 `agent/claude-dagster-migration`). T-290d의 OpenAPI 생성 타입을 단일 소스로 삼는
  `lib/dagster.ts` 타입 alias·React Query hook을 추가하고, 관리 UI에 Dagster summary/run detail
  관측 화면을 연결했다. `/admin/dagster`는 repository·asset·job·failed run 지표, 최근 run 표,
  선택 run event log, repository 표, schedule/sensor tick 표, Dagster webserver sandbox iframe을
  렌더한다. 사이드바와 관리 홈의 `백업·운영` 그룹에도 Dagster 링크를 추가했다. Dagster outage
  응답(`status="unavailable"`)은 오류 배너와 빈 run 상태로 표시한다. 단위 테스트
  `dagster-panel.test.tsx`로 정상 summary/run 선택과 outage 표시를 검증했다.
  UI `lint`, `type-check`, unit test 153건, `build`, React Doctor(`ok=true`, 기존 warning 9건),
  backend `ruff`/`mypy`/`lint-imports`/`pytest`/OpenAPI drift check가 통과했다. (2026-07-08)

- [x] **T-290d** — API GraphQL observe 라우터 `/v1/ops/dagster/*`(Agent B/Codex,
  통합 브랜치 `agent/claude-dagster-migration`). Dagster webserver GraphQL을 조회하는
  `/v1/ops/dagster/summary`와 `/v1/ops/dagster/runs/{run_id}`를 추가했다. main lib은
  Dagster를 import하지 않고, API는 SSRF 방어(scheme http/https, userinfo 금지, host allowlist,
  `/graphql` path)와 trusted admin role gate를 적용한다. Dagster webserver down/HTTP 오류는
  200 `status="unavailable"`로 반환하고, GraphQL top-level error는 message만 노출한다. 설정 키
  `KTG_DAGSTER_URL`, `KTG_DAGSTER_GRAPHQL_URL`, `KTG_DAGSTER_ALLOWED_HOSTS`,
  `KTG_DAGSTER_REQUEST_TIMEOUT_SECONDS`, `KTG_DAGSTER_REPOSITORY_NAME`,
  `KTG_DAGSTER_REPOSITORY_LOCATION_NAME`을 추가하고 `docs/ports.md`에 Dagster webserver
  `12703`을 예약했으며 OpenAPI와 UI 생성 타입을 갱신했다.
  `pytest -q -s` 1124 passed/75 skipped, `ruff check .`, `mypy --strict src/kortravelgeo`,
  `lint-imports`, UI lint/type-check/unit/build가 통과했다. React Doctor는 `ok=true`이나 기존 UI
  파일 8개에 warning 9건을 보고했다(이번 변경 파일 아님). (2026-07-08)

- [x] **T-278** — Admin UI Next 기본 오류 화면 복구 보강(Agent A/Codex, #390).
  Firefox를 포함한 브라우저에서 Next.js 기본 전역 오류 화면(`This page couldn’t load`,
  `Reload to try again, or go back.`)이 노출될 수 있던 경로를 보강했다. `app/error.tsx`와
  `app/global-error.tsx`를 추가해 앱 자체 한국어 복구 패널을 보여 주고, chunk/RSC/network
  계열 런타임 오류는 같은 경로에서 1회만 hard reload로 복구를 시도한다. `/admin/ops`
  성능·검증 요약의 남은 `next/link` 상세 이동은 `DocumentNavLink`로 바꿔 `_rsc`
  client-routing 요청을 피한다. WSL ext4 미러에서 UI type-check/lint/unit/build와
  `scripts/frontend_check.sh`, React Doctor(`ok=true`, 기존 warning 31건)를 통과했고, Docker
  UI 재빌드 뒤 Windows Playwright Firefox 5건, Chromium 3건, `/debug/geocode` 및 proxy
  health HTTP 200을 확인했다. (2026-06-20)

- [x] **T-219 잔여 L** — v1 VWorld 호환 minor 후속 정리(Agent A/Codex).
  Starlette 404/405가 `/v1/address/geocode`·`/v1/address/reverse`에서 기본
  `{detail}`로 새지 않도록, operation이 명확한 경로만 VWorld error envelope로 감쌌다.
  좌표 bounds 검증 문구는 한글 범위 메시지로 통일하고 v1은 `INVALID_RANGE`, v2는
  `E0102`를 유지한다. ADR-053에는 `response.service.version="2.0"`과 error
  `response.service`/`response.status="ERROR"` 계약을 명시했고, ADR-061은 ADR-062 이후
  v2 error envelope 상태와 legacy non-vworld OpenAPI `422`→`400` 정합으로 갱신했다.
  `/v1/address/search`·`zipcode`·`pobox`와 admin validation 경로는 OpenAPI에서
  `LegacyErrorEnvelope` 400을 명세하고 자동 422를 제거했다. `openapi.json`과 UI 생성 타입을
  갱신했다. WSL ext4 미러에서 backend 전체 `pytest` 1086건, `ruff`, `mypy`,
  `lint-imports`, OpenAPI `--check`, UI lint/type-check/unit/build가 통과했다. React Doctor는
  `ok=true`였고 기존 UI 경고 31건을 보고했다. (2026-06-20)

- [x] **T-177H** — T-047 벤치마크와 최종 수용 보고서(Agent A/Codex).
  PR #387(T-197)을 먼저 머지하고 `codex/t177h-benchmark-acceptance`를 `origin/main` 위로
  리베이스한 뒤 prod/dev 정의 문서를 다시 읽었다. 이번 판정은 prod 도메인이 아닌 dev
  프로파일(API `127.0.0.1:12501`, PostgreSQL `127.0.0.1:5432`) 기준이다. T-177G 전국 DB
  `kor_travel_geo_t177g_codex_20260618133300`에서 SQL 벤치마크 18,000 measurement/error 0,
  REST 벤치마크 21,600 measurement/error 0을 확인했다. 최악 p95는 SQL c64
  `Q4_SEARCH/search_fuzzy` 146.225ms, REST c64
  `Q8_NO_RESULT/geocode_no_result_road` 406.511ms다. 최종 보고서와 산출물 경로는
  `docs/t177h-benchmark-acceptance.md`에 남겼다. (2026-06-20)

- [x] **T-197** — REST benchmark client disconnect cancellation 오탐 수정(Agent A/Codex,
  #386). T-177H REST benchmark에서 c1/c4/c16 구간이 `Server disconnected without sending a
  response`와 API `CancelledError`를 대량 기록하던 문제를 분리했다. public address API의
  disconnect 감시 middleware는 응답 완료 여부를 추적하고, receive task와 app task가 동시에
  완료되는 race에서는 disconnect task를 우선 처리해 `CancelledError`가 ASGI error로 새지
  않게 했다. body streaming 중 disconnect와 빈 body GET 실행 중 disconnect는 계속 499
  취소로 처리하고, 응답 완료 뒤 들어온 disconnect만 정상 응답을 취소하지 않는다. 패치 후
  같은 T-177G DB/REST corpus full benchmark는 21,600 measurement, error 0으로 통과했다.
  (2026-06-19)

- [x] **T-183** — UI 기반 full-load 적재 프로세스 e2e(Agent A/Codex, #357).
  `origin/main`의 dev/prod 환경 분리 정의(#384) 위로 리베이스하고 문서를 다시 읽은 뒤,
  prod 도메인이 아닌 dev 공식 포트(API `12501`, UI `12505`) 기준으로 live UI e2e를 수행했다.
  T-196 보강 뒤 Admin UI `rebuild-db`는 `source_rebuild_db`
  `job_5e7106d5ca58414f86f1bc7d26953f35`를 만들고 RustFS materialize, downstream
  `full_load_batch` `batch_66a52eb91d9c4833b1e8763cf1ec72e0`, consistency gate, MV swap까지
  완료했다. 최종 active release는 `b232a167-682d-4e5c-b197-577f617e5107`, snapshot은
  `6fb47bac-dccd-4791-a39f-f2f1e712689e`이며 `mv_geocode_target`/
  `mv_geocode_text_search`/`tl_juso_text`가 각각 6,419,795행이다. live spec은 forced
  promotion 근거를 실제 API 계약인 `dataset_snapshot.source_set.rebuild_metadata`와
  `serving_release.consistency_gate`에서 확인하도록 고쳤고, Chromium/Firefox 각 1건 통과를
  확인했다. 산출물은
  `artifacts/t183/t183-ui-rebuild-20260618T120705Z/t183-ui-rebuild-live.json`이다.
  (2026-06-19)

- [x] **T-196** — `rebuild-db` materialize OOM 완화(Agent A/Codex, #382, PR #383).
  T-195 force-promotion live UI e2e에서 RustFS materialize가 `[Errno 12] Cannot allocate
  memory`로 실패한 문제를 분리했다. 대형 category(`navi_full`, `electronic_map_full`)가
  포함된 rebuild는 압축 해제를 하나씩만 수행하고, 내비게이션 `.7z` 해제는 `stdout=PIPE`
  누적 대신 임시 파일 tail과 `-mmt=1`을 사용해 메모리 사용을 줄였다. materialize 실패
  메시지에는 `category/source_file_group_id`를 포함한다. WSL backend 전체 gate는
  `pytest` 1075건, `ruff`, `mypy`, `lint-imports`를 통과했고 PR #383으로 머지했다.
  (2026-06-19)

- [x] **T-190** — `rebuild-db` HTTP 요청 timeout 해소(Agent A/Codex, #370).
  T-183 live UI e2e에서 Admin UI `rebuild-db` POST가 RustFS materialize 동안 Next.js proxy
  5분 timeout(`UND_ERR_HEADERS_TIMEOUT`)에 걸리고, backend가 session advisory lock을
  idle-in-transaction 상태로 오래 들고 있던 문제를 선행 결함으로 분리했다. REST route는
  즉시 `source_rebuild_db` control job을 큐잉하고 반환하며, control job이 기존 integrity
  gate/RustFS materialize를 수행한 뒤 `full_load_batch`를 큐잉한다. control job은 생성된
  batch를 `load_batch_id`로 연결해 UI가 진행 상태를 이어 볼 수 있고, `source_rebuild_db`는
  batch successor control kind에 포함되어 consistency/MV refresh가 조기 실행되지 않는다.
  session advisory lock helper는 lock/unlock 직후 commit해 장시간 작업 중
  idle-in-transaction을 남기지 않는다. WSL `python -m pytest -q` 1068건,
  `ruff check .`, `python -m mypy src/kortravelgeo`, `lint-imports`를 통과했다.
  (2026-06-18)

- [x] **T-189** — `rebuild-db` RustFS staging materialize 누락 수정(Agent A/Codex, #367).
  T-183 live UI e2e가 Admin UI에서 실제 `rebuild-db`를 enqueue하자 backend가
  RustFS registry 객체를 로컬 staging으로 내려받지 않은 채 `rebuild_staging/...` 상대 경로만
  batch payload에 넣어 loader가 `text source path does not exist`로 실패했다. rebuild 준비
  경로가 integrity gate 뒤 RustFS 객체를 다운로드·크기/sha256 검증하고 attempt-scoped staging
  아래 category별 loader 입력 형태로 materialize한 뒤 batch를 enqueue하도록 고쳤다.
  `roadname_hangul_full`은 `juso_text_load`와 `juso_parcel_link_load`로 fan-out하고, child
  `created_at` offset으로 parent 텍스트 적재가 먼저 실행되게 했다. 기존 T-213 script는
  `materialize=False`로 자체 artifact staging을 유지한다. WSL 전체 backend gate는 pytest
  1072건, ruff, mypy, lint-imports를 통과했다. (2026-06-18)

- [x] **T-184** — opt-in live e2e admin role proxy(Agent A/Codex, #358).
  Next.js `/api/proxy`가 기본 실행에서는 브라우저의 `X-KTG-*` 헤더를 계속 버리고,
  `KTG_LIVE_E2E_ADMIN_PROXY=1` + `KTG_LIVE_E2E_ADMIN_ACTOR` + 유효
  `KTG_LIVE_E2E_ADMIN_ROLES`가 모두 있을 때만 `X-KTG-Actor`/`X-KTG-Roles`를 backend로
  주입하게 했다. role 문자열은 backend `KNOWN_ADMIN_ROLES`와 맞춘다. T-177G fresh DB
  `kor_travel_geo_t177g_codex_20260618133300`에 API/UI를 붙이고
  `KTG_ADMIN_TRUSTED_PROXY_CIDRS=127.0.0.1/32,::1/128`로 source-files role gate를
  신뢰시켜, source category/match-set read 200과 Windows Playwright live admin spec 7/7
  통과를 확인했다. 기본 CI는 opt-in 없으면 해당 smoke를 skip한다. (2026-06-18)

- [x] **T-188** — T-177G smoke sample query timeout 해소(Agent A/Codex, #364).
  T-177G fresh run `t177g-codex-20260618T022500Z-fresh-t187`가 전국 적재와 serving MV swap을
  완료한 뒤 `postload_serving_smoke_consistency`에서 smoke sample SQL의
  `ORDER BY CASE WHEN EXISTS (...)` 전국 정렬이 `statement_timeout`에 걸려 실패했다.
  smoke sample은 acceptance용 대표 row 1건이면 충분하므로 locsum-linked entrance row를
  `LIMIT 1`로 고르는 쿼리로 바꾸고, 선택된 단일 `bd_mgt_sn`에 대해서만 roadaddr link 여부를
  확인하도록 줄였다. 실패 DB에서 새 sample/report는 0.1초 안에 통과했고 post-load phase
  재실행은 release `585e4e86-6ed7-4287-9d58-7d7b70615a99`를 기록하며 성공했다.
  fresh run `t177g-codex-20260618T043300Z-fresh-t188`도 2:05:08에 통과했다. (2026-06-18)

- [x] **T-177G** — 전국 long-run full-load e2e(Agent A/Codex).
  `KTG_TEST_FULL_LOAD_E2E_LONGRUN=1` opt-in으로 전국 실제 Juso 원천 전체를 읽어 fresh scratch
  PostgreSQL/PostGIS DB `kor_travel_geo_t177g_codex_20260618133300`을 구축했다. 성공 artifact는
  `artifacts/t177/t177g-codex-20260618T043300Z-fresh-t188/t177g-nationwide-longrun-full-load.json`이며
  DB 크기는 35GB, `mv_geocode_target`/`mv_geocode_text_search`는 각각 6,419,795행이다.
  loader 결과는 `tl_juso_text=6,419,795`, `tl_juso_parcel_link=1,771,043`,
  `tl_locsum_entrc=6,405,094`, `tl_navi_buld_centroid=10,687,317`,
  `tl_roadaddr_entrc=6,404,697`, `tl_spbd_buld_polygon=10,687,732`,
  `tl_sppn_makarea=24,204`를 기록했다. post-load는 geocode/reverse/search/zipcode smoke,
  C1~C10 consistency report, ops snapshot/release를 모두 통과했고, 같은 새 DB로 Windows
  Playwright live UI e2e `tests/e2e/live` 20/20 통과를 확인했다. (2026-06-18)

- [x] **T-277** — 디버그 UI 지도 `maplibre-vworld-react` 전환(Agent A/Codex).
  사용자 지시에 따라 `maplibre-vworld-js`/`maplibre-vworld` 의존성을 제거하고 GitHub
  `digitie/maplibre-vworld-react` tarball SHA
  `a7cb0f8f41ec00b44b1d106664506730b87033bd`를 소비하도록 바꿨다. `CoordinateMap`은
  upstream `VWorldMapView`/`Marker`/hook을 감싸는 domain wrapper로 유지하고, Next.js 16
  Turbopack/webpack, Vitest, TypeScript alias를 추가해 monorepo source package의
  `vworld-map-core`/`vworld-map-web` import를 해석한다. WSL ext4 미러에서 frontend
  lint/type-check/unit/build/React Doctor를 실행하고, Windows Playwright chromium/firefox로
  `vworld-map.spec.ts` 2건씩 통과를 확인했다. (2026-06-18)

- [x] **T-186** — T-177G DB live UI e2e ops ledger gap 해소(Agent A/Codex, #360).
  T-183/T-184 착수 전 T-177G 적재 DB `kor_travel_geo_t177g_codex_20260618073652`에 API/UI를
  붙여 live UI e2e를 먼저 실행했더니 20건 중 19건은 통과했지만, `/admin/ops` live API
  테스트가 `ops.serving_releases=0`, `ops.dataset_snapshots=0` 때문에 실패했다. T-177G
  post-load 경로가 `refresh_mv(strategy="swap")` 뒤 기존
  `AdminRepository.record_mv_refresh_release()` hook을 호출하도록 연결해 serving snapshot과
  active release를 기록한다. 같은 DB에 release를 기록한 뒤 Windows Playwright live e2e
  `tests/e2e/live` 20/20 통과를 확인했다. (2026-06-18)

- [x] **T-185** — T-177G post-load link evidence timeout 재발 해소(Agent A/Codex, #359).
  T-181의 SQL 최적화 뒤에도 T-177G 전국 DB에서는 기본 `statement_timeout=5s` 때문에
  link evidence 집계가 취소될 수 있었다. timeout을 전역으로 늘리지 않고, harness의
  `collect_t177f_link_evidence()`에 호출 단위 `statement_timeout_ms` 옵션을 추가한 뒤
  T-177G post-load에서만 `0`으로 해제한다. 기존 T-177F fast-sample 기본 동작은 유지한다.
  실제 T-177G DB에서 같은 집계가 9.8초에 완료됨을 확인했다. (2026-06-18)

- [x] **T-182** — T-177G long-run 디스크 여유 preflight 추가(Agent A/Codex, #355).
  T-177G 재실행 중 artifact materialize가 약 19GB까지 진행되고 DB 적재가 시작된 뒤,
  Windows `C:` 여유 2.5GB 상태에서 WSL 기본 명령까지 `Bus error`/`Input/output error`를 내고
  PostgreSQL 5432 연결이 거부되는 런타임 장애를 분리했다. long-run 시작 직후 artifact
  filesystem free space를 검사해 기본 120GiB 미만이면 materialize/DB 적재 전에
  `T177PreflightError`로 중단한다. 요구량은
  `KTG_TEST_FULL_LOAD_E2E_LONGRUN_MIN_FREE_GB`로 조정할 수 있다. (2026-06-17)

- [x] **T-181** — 전국 long-run 후처리 링크 증거 집계 timeout 해소(Agent A/Codex, #353).
  T-177G 전국 long-run full-load e2e에서 실제 원천 적재와 `refresh_mv(strategy="swap")`까지
  완료된 뒤, `collect_t177f_link_evidence()`의 `EXISTS` 기반 전체 count가 전국 규모
  `mv_geocode_target`/`tl_locsum_entrc` 조합에서 `statement_timeout`에 걸린 문제를 분리했다.
  위치정보요약DB의 resolved `bd_mgt_sn` distinct key를 materialized CTE로 만든 뒤
  `mv_geocode_target`과 조인해 `locsum_serving_rows`와 `locsum_smokeable_serving_rows`를
  계산하도록 바꿨다. 기존 T-177F fast-sample 의미는 유지하면서, 전국 DB에서는 실패 쿼리가
  약 10초 내 완료되는 것을 확인했다. (2026-06-17)

- [x] **T-177F** — post-load serving, smoke, consistency e2e(Agent A/Codex).
  실제 정본 텍스트 snapshot, 위치정보요약DB, 전자지도 SHP, roadaddr entrance, SPPN makarea
  fast-sample을 한 scratch DB에 적재한 뒤 `resolve_text_geometry_links()`와 `rebuild_mv()`로
  `mv_geocode_target`/`mv_geocode_text_search`를 구축하는 opt-in 테스트를 추가했다.
  `region_radius_parts`는 T-177D SHP helper가 갱신한 serving object로 함께 검증한다. 테스트는
  cache-off geocode/reverse/search/zipcode smoke, 위치정보요약DB 링크 기반 smoke sample,
  serving object/index row count, C1~C10 consistency report 생성과
  `t177f-postload-serving-smoke.json` artifact를 검증한다.
  fast-sample C1~C10 severity는 acceptance gate가 아니라 SQL 실행과 sample 산출 smoke로
  기록한다. 기본 CI에서는 skip된다. (2026-06-17)

- [x] **T-177E** — 선택 보강 원천 e2e(Agent A/Codex).
  실제 도로명주소 출입구 정보와 `TL_SPPN_MAKAREA` 원천에서 세종 ZIP을 선택해 scratch
  PostGIS DB에 적재하는 opt-in fast-sample 테스트를 추가했다. `roadaddr_entrance`는 ZIP
  내부 `RNENTDATA_*.txt` 파일명 기준월을 loader 추론값으로 기록하고, SPPN은 `구역의도형`
  또는 `구역의 도형` 최신 월 폴더에서 ZIP을 고른다. 테스트는 table row count,
  `load_manifest`, SRID 5179, geometry validity, `source_file`/`source_yyyymm`, SPPN
  geocode/reverse repository smoke, C10 기준월 혼합 warning을
  `t177e-supplemental-fast-sample-load.json` artifact로 검증한다. 기본 CI에서는 skip된다.
  (2026-06-17)

- [x] **T-177D** — 전자지도 SHP/PostGIS geometry e2e(Agent A/Codex).
  실제 도로명주소 전자지도 월 폴더에서 selected 시도 ZIP 또는 dataset을 고르고, ZIP 원천은
  artifact 작업 디렉터리에 materialize한 뒤 공개 `load_shp_polygons(mode="full")` API로
  serving 9개 SHP 레이어를 scratch PostGIS DB에 적재하는 opt-in 테스트를 추가했다. GDAL
  Python binding이 없으면 skip하고, 적재 layer 수, table row count, SRID 5179, geometry
  validity, `source_file`/`source_yyyymm`, `refresh_region_radius_parts()` 결과와
  `t177d-shp-geometry-fast-sample-load.json` artifact를 검증한다. 기본 CI에서는 skip된다.
  (2026-06-17)

- [x] **T-180** — SHP loader invalid geometry repair(Agent A/Codex, #348).
  T-177D 실제 opt-in 실행에서 세종 202604 전자지도 SHP 적재 후 `tl_scco_emd`,
  `tl_scco_li`, `tl_spbd_buld_polygon`, `tl_sprd_rw`에 invalid geometry가 남는 문제를 분리했다.
  SHP geometry target table 적재 직후 `ST_MakeValid`/`ST_CollectionExtract` repair를 적용하고,
  target DDL의 geometry type과 SRID 5179로 되돌린다. `tl_sprd_intrvl`처럼 geometry가 없는
  테이블은 건너뛴다. (2026-06-17)

- [x] **T-177C** — 텍스트 정본과 daily delta DB 구축 e2e(Agent A/Codex).
  실제 도로명주소 한글, 지번 연결, daily MST/LNBR, 위치정보요약DB, 내비게이션용DB를
  loader Python API로 직접 읽는 opt-in fast-sample 테스트를 추가했다.
  `KTG_TEST_FULL_LOAD_E2E_SAMPLE_LIMIT`로 sample 크기를 조정하고,
  지번 링크 FK parent seed, table row count, `load_manifest`, `resolve_text_geometry_links()`
  전후 링크 수치, `t177c-text-delta-fast-sample-load.json` artifact를 검증한다.
  기본 CI에서는 skip된다. (2026-06-17)

- [x] **T-177B** — opt-in e2e 하니스와 destructive preflight(Agent A/Codex).
  `tests/integration/_t177_full_load_harness.py`와
  `tests/integration/test_t177_file_driven_full_load_e2e.py`를 추가했다.
  테스트는 `KTG_TEST_FULL_LOAD_E2E=1`, `KTG_TEST_PG_DSN`,
  `KTG_TEST_FULL_LOAD_E2E_CONFIRM="RUN-T177-E2E <database>"`를 요구하고,
  scratch DB 이름 allowlist와 `KTG_TEST_FULL_LOAD_E2E_ALLOW_NONEMPTY=1` 없는
  non-empty DB guard, 실제 Juso data-root discovery artifact, `SCHEMA_SQL`/`INDEX_SQL`
  smoke를 수행한다. 기본 CI에서는 skip되고, 순수 unit test가 gate/artifact shape를 검증한다.
  (2026-06-17)

- [x] **T-179** — CI backend GDAL 설치 timeout/retry hardening(Agent A/Codex, #345).
  PR #344의 backend CI가 `Install GDAL system libraries` 단계에서 장시간 진행 중으로
  멈춘 문제를 분리했다. `.github/workflows/ci.yml` backend job에 전체 timeout을 추가하고,
  GDAL apt 설치 step에 step timeout, `Acquire::Retries=3`, `Dpkg::Lock::Timeout=120`,
  `--no-install-recommends`, `DEBIAN_FRONTEND=noninteractive`를 적용해 apt mirror/network/lock
  문제가 PR을 무기한 붙잡지 않도록 했다. (2026-06-17)

- [x] **T-177A** — 파일 기반 full-load e2e 테스트 계획/Task 등록(Agent A/Codex).
  T-073 shell script 재실행에 맞추지 않고, pytest opt-in 통합/e2e가 실제 Juso 원천 파일을
  읽어 scratch PostgreSQL/PostGIS DB를 구축하는 방향으로 계획을 확정했다.
  `docs/t177-file-driven-full-load-e2e-plan.md`에 실행 원칙, DB 안전장치, 데이터 루트,
  파일 discovery, 산출물, T-177B~T-177H PR 단위 Task 분해를 기록했다. (2026-06-17)

- [x] **T-178f** — RustFS HEAD 오류/size 판정 정직화(Agent A/Codex).
  PR #290 Claude Code 코멘트를 #336 선행 후속으로 반영했다.
  `RustfsClient.head_object()`는 404만 `NotFoundError`로 매핑하고, `content-length`
  부재/비정수/음수는 size `0`이 아니라 입력 오류로 드러낸다. `ListObjectsV2`의
  `<Size>` 누락도 0으로 보정하지 않는다. Restore/relink/source-reconcile 상태 변경 경로는
  404만 missing으로 처리하고, 비-404 HEAD 오류는 실패로 드러낸다. Backup inventory와
  manifest reconcile report는 비-404 HEAD 오류를 `head_error`로 분리해 missing과 섞지 않는다.
  (2026-06-17)

- [x] **T-178e** — `ops.pg_stat_statements_snapshots` retention/prune 정책(Agent A/Codex).
  PR #253 Claude Code 코멘트를 #336 선행 후속으로 반영했다.
  `KTG_OPS_PG_STAT_STATEMENTS_RETENTION_DAYS` 기본 7일 설정을 추가하고,
  scheduler와 수동 capture 경로가 `AdminRepository.capture_pg_stat_statement_snapshots()`에
  retention 값을 전달하게 했다. 저장소 메서드는 advisory transaction lock을 잡은 같은
  transaction 안에서 오래된 `ops.pg_stat_statements_snapshots` row를 삭제하며,
  `retention_days < 1` 직접 호출은 400 입력 오류로 거절한다. (2026-06-17)

- [x] **T-178d** — `DBAPIError` handler 오류 분류 보정(Agent A/Codex).
  PR #266 Claude Code 코멘트를 #336 선행 후속으로 반영했다. SQLAlchemy `OperationalError`와
  `connection_invalidated` DBAPI 오류는 기존처럼 503 `database operation failed`로 유지하고,
  `ProgrammingError`/`IntegrityError` 같은 비운영 DBAPI 오류는 500 `database statement failed`로
  분류한다. 두 경로 모두 SQL과 parameter는 응답에 노출하지 않는다. v1 VWorld 경로는 기존 error
  shape를 유지하면서 error text만 새 분류를 따른다. (2026-06-17)

- [x] **T-178c** — 번호형 가지도로 파싱 회귀 방지(Agent A/Codex).
  PR #277 Claude Code 코멘트를 #336 선행 후속으로 반영했다. 도로명 parser가
  `테헤란로1길 10`, `올림픽로35길 123-4` 같은 `로/대로 + 숫자 + 길` 도로명을 먼저
  도로명으로 보존한 뒤 뒤따르는 건물번호를 읽도록 했다. `올림픽로35길`처럼 건물번호 없는
  road-name-only 입력은 `35`를 건물번호나 지번으로 소비하지 않고 `InvalidAddressError`로
  남겨 v2 geocode의 road geometry fallback이 처리할 수 있게 했다. (2026-06-17)

- [x] **T-178b** — geocode/reverse cache write best-effort 처리(Agent A/Codex).
  PR #285 Claude Code 코멘트를 #336 선행 후속으로 반영했다.
  `_store_geocode_cache()`/`_store_reverse_cache()`에서 `geo_cache` write가 실패해도 이미 계산한
  OK 응답을 그대로 반환하고 warning log만 남긴다. 회귀 테스트는 geocode/reverse 각각 cache
  write 실패 시 `source="local"` 응답이 유지되고 cache set 기록이 남지 않는지 고정한다.
  (2026-06-17)

- [x] **T-178a** — v2 geocode 보조 road 후보 조회 best-effort 처리(Agent A/Codex).
  2026-06-16 이후 PR 리뷰 스캔에서 발견한 PR #248 Claude Code 코멘트를 #336 선행 후속으로
  반영했다. `AsyncAddressClient.geocode()`가 primary v1 geocode OK 응답을 얻은 뒤 보조
  road 후보를 조회하다 실패해도, 이미 계산된 primary v2 응답을 그대로 반환하고 warning log만
  남긴다. fallback 후보 조회 경로는 그대로 실패를 드러낸다. 회귀 테스트는 보조
  `GeometryRepository.road_geometries()` 실패 시 primary 후보 1건이 유지되는지 고정한다.
  (2026-06-17)

- [x] **T-270~T-276** — Admin UI 테이블 TanStack 전환(Agent B/Claude). admin UI **27개 테이블 전부**를 공유 `VirtualTable`(TanStack React Table 8 + Virtual 3) 기반으로 교체. 사용자 선택 아키텍처대로 `VirtualTable`을 **semantic `<table>` 모드 + 가상화 grid 모드** 2모드로 업그레이드(둘 다 TanStack Table 구동, a11y 보존·개선). 웨이브: **T-270** 공유 컴포넌트 foundation+단위(#321), **T-271** OpsPanel 7표(#322), **T-272** backups jobs/table-stats/restore-reconcile(#323), **T-273** source-files groups+3×match-set-items(공유 `MatchSetItemsTable`, #324), **T-274** ReconcileTab(3)+MatchSetComparePanel(2, `hideHeader`+`rowHeader` 전치 key/value)+UploadTab SSE 세션(sibling `SessionLiveSubscriber`로 per-row 훅 분리)(#325), **T-275** ConsistencyPanel samples(서버 Pager 유지·freeze 가드)+PerfValidationSummary benchmark(#326), **T-276** 테스트 플랜 재점검+신규 `ops.spec.ts`+Playwright 실행(#327). 단위 vitest 118, e2e 85 passed(환경 의존 2건 navigation/vworld-map 제외)·type-check/lint/build green. v1/백엔드 무영향(순수 프론트). 상세: `docs/t270-admin-tables-tanstack-migration.md`. (2026-06-17)
- [x] **T-269** — (#318/#319 사후 리뷰 반영) v2 문서 drift + 계약 정합(Agent B/Claude). T-268 breaking 적용 후 per-endpoint 문서·생성 surface가 옛 계약을 설명하던 drift를 닫았다. **doc**: `geocode.md`(예시 point `{x,y}`→`{lon,lat}`, `match_kind`/`point_precision` published enum 정정, 선택 필드 `null`→REST 생략), `reverse.md`/`search.md`(공통 header·선택 필드 생략 명시), `regions-within-radius.md`(응답에 `{status,query_id,input}` header 추가), `conventions.md`(§1 표면요약·§3 reverse no-limit·§4 `V2ErrorEnvelope` 현재화·§5 null→생략), `llm-summary.md`(좌표 `PointV2`·enum·생략), `t173-input-safety-harness.md`(v2 error는 `error.code`), e2e `debug-v2.spec.ts` regions fixture에 v2 header. **code**: (5) `V2ErrorEnvelope.query_id`를 required로(항상 emit; 생성 클라이언트가 trace key를 안정 사용), (6) `PointV2`를 `kortravelgeo.dto`/패키지 `__all__`에 re-export(소비자가 `CandidateV2.point` 실제 타입을 public surface에서 import). openapi.json+typegen 재생성. 검증: ruff/mypy/lint-imports/openapi --check/unit + 프론트 type-check·lint. (2026-06-17)
- [x] **T-268** — (T-105 ②③④ / #308 breaking 묶음, ADR-062) v2 breaking 일괄 적용(Agent B/Claude). v2 미배포 중 사용자 지시로 배포 전 정리. **②enum 정직화**: published enum에서 미emit 값 제거(`match_kind="detail"`, `point_precision` exact/interpolated/approximate) → conventions §2 예약 목록; `source` vworld/juso는 fallback 전용 description. **③envelope/error**: `RegionsWithinRadiusResponse`에 공통 header `{status,query_id,input}` 추가; v2 전용 `V2ErrorEnvelope`(`{status,query_id,error:{code,message,hint?,field?}}`) 도입(범위=v2 API 검증/도메인 에러; GeoIP 403 등 인프라 게이트는 공유 legacy 유지); `error_payload`를 path-aware(vworld/v2/legacy)로 중앙화; 레거시 `StructuredErrorEnvelope` 폐기. **④좌표**: `CandidateV2.point` `{x,y}`→`PointV2{lon,lat}`(v1 `Point{x,y}` 별도 유지, `_to_point_v2` 매핑). T-173 input-safety(구조화 4xx) 유지·shape만 변경. openapi.json+api.gen.ts+schemas.gen.ts 재생성, 프론트 `GeocodeDebugger` candidate point lon/lat 대응. docs(README/conventions/ADR-062) 갱신. 검증: ruff/mypy/lint-imports/openapi --check/unit 1014 + 프론트 type-check·lint. v1 vworld(ADR-038) 무변경. (2026-06-17)
- [x] **T-267** — (T-105 ① / #308 step 1 doc) v2 공통 규약 문서화(Agent B/Claude). ADR-060의 비-breaking 규약을 사용자-facing `docs/api-reference/v2/README.md`로 명문화했다 — §7 method(POST 고정)·`query_id` trace, §1 응답 envelope 목표(`regions/within-radius` 공통 header化는 breaking 연기), §3 페이지네이션 3종(ranked `limit`/collection `page`·`size`+`total`/공간 그룹 배열), §6 좌표·반경 단위 suffix(`radius_m`/`radius_km`; 후보 `{x,y}`→`{lon,lat}`는 breaking 연기), §5 geometry opt-in 대칭. `conventions.md` 우선순위 ①을 완료 표시하고 README 포인터를 추가했다. **코드·openapi·typegen 무변경(doc-only)**. breaking ②③④(enum 정직화·envelope/error 통일·좌표 lon/lat)는 ADR-060대로 v2 배포 직전 묶음으로 계속 연기. (2026-06-17)
- [x] **T-266** — (T-105 ① / #308 step 1 §5) v2 `include_geometry` 대칭(Agent B/Claude). ADR-060 §5 additive 반영: `ReverseV2Input`/`SearchV2Input`에 `include_geometry`(기본 false, ADR-059)를 추가하고 client.reverse/search + v2 router에 연결했다. geocode의 후보 도형 enrich 로직을 공용 `_enrich_candidates_with_geometry`로 추출해 세 endpoint가 동일 규칙(`region`→region polygon, `road`/`parcel`+건물 key→building polygon, else `null`)을 쓰게 했다 — **geocode 동작 무변경**(로직 동일, 추출만). search `type="district"`(region) 후보가 region 도형을 받고, reverse local 후보는 건물 key가 없어 현재 도형 미채움(REST 응답에서 필드 생략; 점 기반 건물 조회는 후속). 기본 false에서는 도형 조회를 하지 않음(회귀 가드 테스트). **#317 리뷰 반영**: (1) search 도로명/지번 후보는 건물 key가 v1→v2 변환에서 떨어져 `null`임을 문서·테스트로 명시, (2) 시도(2자리 ctprvn) district 후보도 `_region_from_structure`가 2자리 코드를 `sig_cd`로 보존해 `region_geometry` ctprvn 조회로 enrich(시군구·시도 회귀 테스트가 호출 인자까지 검증). **#316 리뷰 반영(fold)**: `StructuredErrorBody.status`를 required const로 바꿔 published schema가 wire(항상 `status="ERROR"`)와 일치(테스트도 required에 status 포함). openapi.json + typegen 재생성, conventions.md §5/reverse.md/search.md 문서화. 검증: ruff/mypy/lint-imports/openapi --check/unit + 프론트 type-check·lint. 잔여 doc=T-267, breaking ②③④ 연기. (2026-06-17)
- [x] **T-219 M4** — (#305, ADR-061) 전역 RequestValidationError 핸들러 범위 결정(Agent B/Claude). 사용자 결정으로 **옵션 (a)**: 전 경로 검증 에러를 구조화 400 `{response:{...}}`로 **통일 유지**(비-address 포함)하고, v2 public address 경로의 구조화 400은 **의도된 input-safety(T-173)**로 ADR-061에 명문화했다. (1) `responses.py`의 `hint=str(exc.errors())`(사용자 입력값·내부 url/ctx 누출)를 `loc: msg` 기반 `_summarize_validation_errors`로 교체 — 입력값·`extra_forbidden` 키 이름 미reflect(적대적 리뷰 confirmed MEDIUM 반영) + dedup·개수/길이 상한으로 응답 증폭 차단. (2) `dto/common.py`에 `StructuredErrorEnvelope`/`StructuredErrorBody`(`errorCode`/`errorMessage` alias) 추가, v2 geocode/reverse/search에 `responses={400: StructuredErrorEnvelope}` 연결 + `_install_openapi_customization` 확장으로 세 경로 자동 422 억제. openapi.json + `api.gen.ts`/`schemas.gen.ts` 재생성(drift 0). (3) ADR-060 §4 v2 error envelope **재구조화**(`{error:{code,...}}`)는 breaking이라 v2 배포 직전으로 계속 연기; 비-address 경로 OpenAPI 422→400 정합은 낮은 우선순위 후속(잔여 L). T-173 무회귀. 검증: ruff/mypy(api+dto+tests)/lint-imports/openapi --check/unit 통과 + 프론트 type-check·lint. → **T-219 M1~M5 전부 완료**, 잔여는 선택 L만. (2026-06-17)
- [x] **T-219 M2/M3** — (#304) v1 VWorld published 계약 정합(Agent B/Claude). 런타임 wire 동작은 VWorld-correct이라 **변경 0**, openapi/생성타입/테스트만 정합화했다. **M2**: `vworld.py`에 success-variant 서브클래스 `VWorldGeocodeBody`/`VWorldReverseBody`/`VWorldReverseResultItem`을 두고 simple 모드에서 생략되는 `input`(both)·`result[].type`(reverse)를 published 스키마 `required`에서 뺐다(ROAD/PARCEL casing·`additionalProperties:false`·`service`/`status` required 유지, 서브클래스 widening은 mypy strict `# type: ignore[assignment]`). **M3**: `responses={400: VWorldErrorEnvelope}`를 v1 geocode/reverse에 연결해 미연결 상태였던 `VWorldErrorEnvelope/Body/Detail`을 스펙에 노출하고, 실 wire가 검증 실패를 400으로 반환하므로 자동 422를 `app.openapi` override(`_install_openapi_customization`)로 두 경로에서만 억제했다. openapi.json + `api.gen.ts`/`schemas.gen.ts` 재생성(orphan `GeocodeResponse`/`ReverseResponse`/`ReverseResultItem` 제거, drift 0). **M1-강화**: `test_v1_vworld_compat.py`에 의존성 없는 closed-world 계약 검증기 `_assert_conforms`(키 존재 양방향 + scalar 타입 + `$ref`/`anyOf`/array/enum/const)와 대표 런타임 body 5종(default/simple/refine=false/reverse default/reverse simple) 교차검증 + 검증기 self-test(top-level·nested·type drift)를 추가해 앞으로 published 계약 drift가 CI에서 깨지게 했다. 적대적 리뷰 3차원(wire-invariance·openapi·계약검증) confirmed defect 0. 검증: ruff/mypy(api+tests)/lint-imports/openapi --check/unit 1001 통과 + 프론트 type-check·lint. 남은 M4(전역 검증 핸들러 범위)=#305. (2026-06-17)
- [x] **T-119 종료(no-go)** — serving 좌표 편입 — 출입구 후보 scoring. T-137 최종 gate와 T-153 acceptance 근거에 따라 C11 active serving promotion은 닫는다. C11은 validation-only로 고정하고, 향후 새 같은 기준월 C11 원천 또는 동등한 새 증거가 나오면 기존 T-119를 되살리지 않고 신규 task/ADR에서 correctness 무회귀, SQL/REST p95 회귀 5% 이하, rollback, ADR-055 구현 계획, ADR-051 accepted PR, 사용자 명시 승인을 다시 요구한다. (2026-06-17)
- [x] **T-139 종료(no-action)** — DB 구조 변경 실험 DB 비교 및 최적안 정리. T-138/T-146/T-153 결과 현재 구조의 SQL/REST budget과 최종 acceptance가 통과했고, 별도 변경 DB를 만들 구조적 성능 blocker가 남지 않았다. 현 시점에서는 read 전용 projection table, MV 재분해, pre-tokenized table, geometry/point 분리, partitioning/clustered layout, pre-shaped serving table 등 과격한 구조 변경 실험을 진행하지 않는다. 향후 새 성능 blocker가 실측되면 신규 task로 다시 쪼갠다. (2026-06-17)
- [x] **T-153** — geocoder/Admin UI/백업 최종 안정화 acceptance(Agent A+B). Agent A 성능·정확도 트랙(T-138, T-140~T-146, T-154~T-176)과 Agent B Admin UI·백업/복원 트랙(T-220~T-263), 백업/복원 A/B 교차 항목(T-238/T-245/T-247/T-246)을 `docs/t153-final-stabilization-acceptance.md`로 묶어 수락했다. Golden corpus fixture 25/25, C1~C17 상태, SQL/REST c64 budget, Admin UI Playwright 결과, 백업/복원 round-trip·fault injection·hot-swap 결과, React Doctor, OpenAPI/typegen drift를 함께 정리했다. 새 release blocker는 없다. T-119/C11 active promotion은 no-go 종료했고 T-139 DB 구조 변경 실험은 no-action 종료했다. 별도 잔여는 실제 60분 live soak, T-063 N150/Odroid 실측, T-219 M4 전역 검증 핸들러 후속, T-105 audit 이후 ADR-060 반영 backlog다. (2026-06-16, 2026-06-17 보정)
- [x] **T-105 audit** — v2 API 재audit(Agent B/Claude). `docs/api-reference/v2/conventions.md`(신규)와 **ADR-060**으로 v2 표면을 8개 차원으로 재감사했다 — (1) envelope 일관(`regions/within-radius`만 `status`/`query_id`/`input` 없음), (2) 후보 enum producer 추적(`match_kind=detail`·`point_precision` exact/interpolated/approximate 미emit=T-169 예약값; `source` vworld/juso는 fallback 전용 조건부 live; `keyword`는 near-dead), (3) 페이지네이션 3종 혼재(limit / page+total / 그룹배열), (4) v2 전용 error 모델 부재(성공/에러 envelope 분기·trace 단절), (5) `include_geometry`/`bbox` endpoint 간 비대칭, (6) 출력 `{x,y}` vs 입력 `lon/lat`·반경 `_m`/`_km` 단위, (7) POST 고정·버전/service 메타, (8) typegen 정합. 각 차원에 **현재→문제→목표 컨벤션→변경 성격(breaking/additive/doc)**을 기록하고 ADR-060이 적용 순서(additive·doc → enum 정직화 → envelope+error → 좌표 lon/lat)를 고정했다. **문서·ADR만 추가(코드/openapi/typegen 변경 0).** 반영 backlog=#308(#305 합류). enum producer 추적은 service 레이어(`core/v2.py`·`infra/geometry_repo.py`·`client.py`) 실증. (2026-06-16)
- [x] **T-127** — optional source 구조 validator 강화(Agent A/Codex). `detail_address_db_full`, `national_point_grid_shape`, `national_point_grid_center`, `civil_service_institution_map`, `address_db_full`, `building_db_full`의 single-file archive member naming, 필수 TXT/SHP layer, `.shp/.shx/.dbf` sidecar, 기준월 혼재 warning profile을 추가했다. Legacy ZIP의 CP949 member name을 복원해 한글 파일명 원천도 검증하며, 실제 보존 원천 smoke는 `national_point_grid_shape`만 `.prj` 없음 `warning`, 나머지 5개는 `passed`로 고정했다. 상세: `docs/t127-optional-source-validator.md`. (2026-06-16)
- [x] **T-219 부분 완료** — (M5 + M1 wire-shape 회귀) v1 VWorld 검증 커버리지(Agent B/Claude). T-106 #189 적대적 리뷰의 M5(미테스트 라이브 분기)를 `tests/unit/test_v1_vworld_compat.py`에 DB-free로 닫았다(4→19 테스트) — reverse `simple`(input+각 `result[].type` 제거), geocode `refine=false`(refined만 제거·input 유지), 도메인 에러 4종(`INVALID_RANGE`/`INVALID_TYPE`/`OVER_REQUEST_LIMIT`/`SYSTEM_ERROR` 코드·레벨·text=message), 검증 에러 템플릿 `<param>` 보간(range/type), `NOT_FOUND` 200 success envelope(error 없음), geocode `PARCEL` input casing + reverse `PARCEL` result casing, M1 대표 success body **contract-shape 회귀**(default/simple/reverse present·absent 키셋) + openapi v1 path 게시 확인. **wire 변경 0**(테스트만, `responses.py`·라우터 무변경) → openapi drift 0·ruff 통과·v1 19 passed. **잔여 분리**: M2/M3(openapi/typegen 정합, Codex 조율)=#304, M4(전역 RequestValidationError 핸들러 범위)=#305 — M4는 단순 "v2 422 복원"이 T-173(input safety; v2 구조화 4xx를 의도적으로 단언)을 회귀시킴을 구현 중 확인해 ADR 선행으로 분리. (2026-06-16)
- [x] **T-158** — slow-query·overload 구조화 로깅·sampling persist(Agent A/Codex). `ops_slow_samples_enabled` 기본 비활성 설정과 `ops.slow_observability_samples`를 추가해 느린 API 요청, admission overload, 느린 DB query 표본을 sampled queue → API lifespan flush task로 저장한다. DB query 표본은 endpoint context, operation, `query_fingerprint`, literal 마스킹 `query_preview`, 선택적 `EXPLAIN (FORMAT JSON)` plan을 남긴다. Raw SQL·파라미터·주소 문자열은 저장하지 않으며, sample rate/최소 간격/queue 크기로 과다 persist를 제한한다. 상세: `docs/t158-slow-observability.md`. (2026-06-16)
- [x] **T-246** — hot-swap·rollback round-trip live 통합 테스트(Claude). T-241(hot-swap 실행)/T-264(수동 rollback)이 통합으로 미룬 라이브 경로를 `tests/integration/test_backup_restore_hot_swap_roundtrip.py` 3케이스로 닫았다 — (1) **round-trip**: backup→restore→**ADR-036 rename hot-swap**→post-swap smoke→**수동 rollback**. 복원 DB에 marker 행을 심어 rename이 실제로 어느 물리 DB가 서빙되는지 바꿨음을 증명하고(swap 후 current=복원본·previous_alias=원본·restore 이름 사라짐, rollback 후 원본 복귀·previous_alias 소비·restore 이름 복귀), `ops.serving_releases` lineage(restore→rollback active release)와 `serving_release.hot_swap[_rollback]` succeeded audit를 단언. (2) **retention 종료 후 rollback 거절**: previous_alias를 drop한 뒤 rollback이 `InvalidInputError`(retention 가드)로 거절되고 복원본이 계속 서빙됨. (3) **동시 hot-swap fail-fast**: 외부 세션이 `HOT_SWAP` advisory lock을 잡고 있으면 execute가 `ConcurrentExecutionError`로 즉시 실패하고 rename은 일어나지 않음. opt-in(`KTG_TEST_PG_DSN`+pg_dump/pg_restore/tar/zstd 부재 시 skip)이라 기본 CI green. helper `tests/integration/_hotswap_roundtrip.py`(T-244 `_backup_roundtrip` 위에 격리 current+restore DB 구성·marker·teardown에서 모든 후보 DB drop). **src 변경 0**(기존 T-241/T-264 실행 경로만 행사) → openapi drift 0·lint-imports KEPT·ruff 통과. **라이브 검증**: 로컬 Docker PostGIS(`ktg-t210-db`, 15434, PG 16.9 + pg_dump 16.14)에서 `3 passed in 18.56s`, throwaway DB 잔류 0. (2026-06-16)
- [x] **T-227** — Admin UI 접근성·회복성 e2e(Agent B/Claude). 기존 3개 표면(`/admin/source-files`·`/admin/consistency`·`/admin/ops`)의 키보드·다이얼로그 a11y와 회복성을 production build Playwright로 고정했다 — `source-files-a11y`/`consistency-a11y`/`ops-a11y` 3개 spec, 14개 테스트(chromium 46 / firefox 20 전부 통과, 회귀 포함). 공용 모달 a11y 훅 `lib/use-modal-a11y.ts`(Esc 닫힘·Tab focus trap·열 때 focus 진입·닫을 때 트리거로 focus 복귀)를 T-258 ManifestViewer 인라인 패턴에서 추출해 **3개 다이얼로그**(RustFS hard-delete `원천 객체 영구 삭제`·정합성 `정합성 판정`·backup `manifest 재현성 뷰어`)에 일관 적용(ManifestViewer는 동작 무변경 리팩터). 정합성 판정 모달엔 `role="dialog"`/`aria-modal`/`aria-label`을 신규 부여. 커버 항목: 탭 키보드 활성, 다이얼로그 focus 진입/trap/Esc/복귀, 다중 엔드포인트 500 graceful(앱 생존), SSE(/events) 끊김→폴링 fallback, 느린 API 로딩 안내(gated route), 표본 페이지네이션(대용량), refresh 재적재, ops benchmark 500→`role=alert`. **#256 M2(JobProgress SSR-safety) 폴딩**: `useState(()=>Date.now())`(render-path lazy init→hydration mismatch 위험)를 `useState(0)`+effect-초기화로 복원하고 주석 정정, `estimateEtaSeconds(nowMs=0)→null` 불변식을 unit으로 고정. 프론트 type-check/lint/test(110)/build 통과. (2026-06-16)
- [x] **T-247** — 백업/복원 소요시간·아카이브 크기 벤치마크 스크립트(Agent A/Codex). `scripts/benchmark_backup_restore.py`가 `profile(serving-ready/lean-serving/forensic) × jobs(1/2/4) × zstd compression(3/9/19)` 기본 27행 조합을 만들고, 계획 전용 기본 실행으로 `matrix-plan.json`, `benchmark-report.json`, `summary.md`를 쓴다. 실제 실행은 `--execute --confirmation "RUN-T247-BENCHMARK <current_database>"` typed confirmation과 `pg_dump`/`pg_restore`/`tar`/`zstd`를 요구하며, 행별 일회용 target DB를 복원 후 drop한다. 결과는 backup/restore seconds, dump/archive bytes, `compression_ratio`, profile별 최단/최소 후보와 N150/Odroid jobs/compression 절충 메모를 남긴다. T-055 runbook도 T-247 실행기 기준으로 갱신했다. 상세: `docs/t247-backup-restore-benchmark.md`. (2026-06-16)
- [x] **T-226** — (4/4) role/permission 안내 + 빈 상태(Agent B/Claude). 위험/관리 작업에 **proactive 필요 역할 안내**(`RoleRequirementNote` + `lib/roles.ts`, 백엔드 `api/security.py` ROLE_* 미러·require_role이 authoritative)를 붙였다 — rebuild-db(rebuild_operator; force_promotion 시 destructive_admin 추가), bulk-hard-delete 다이얼로그(destructive_admin). BackupJobsPanel에 **작업 없음 빈 상태 안내**를 추가. vitest 3(roleLabel/roleLabels) + e2e(rebuild·source-files·backups 3개 spec에 역할/빈상태 단언 추가, 40 passed). 프론트 type-check/lint/test(110)/build 통과. **이로써 T-226의 사용자 우선순위 분할 4건((1)match set 비교/구성 diff (2)검증 case drilldown (3)rebuild preflight+confirmation preview (4)role 안내+빈상태) 완료.** 잔여 minor(BackupJobs 전용 재개 섹션·partial-failure 상세)는 가치 낮아 보류. (2026-06-16)
- [x] **T-226** — (3/N) rebuild-db preflight checklist + 위험작업 confirmation preview(Agent B/Claude). 매칭 세트 탭 `RebuildDbForm`에 **DB 재구성 사전 점검**을 추가했다 — 순수 helper `lib/rebuild-preflight.ts`(`summarizeRebuildPreflight`)가 선택 세트의 매칭 세트 상태·무결성 경보·원천 그룹 연결(필수 미연결=차단/선택 미연결=주의)·영향 카테고리를 ok/주의/차단으로 요약하고, force_promotion 체크 시 **위험작업 미리보기**(영향 카테고리 수·force는 consistency ERROR 게이트만 우회·무결성/필수 그룹 게이트는 우회 불가·완료 시 swap·rollback 별도 안내) + 정확한 confirmation 문구를 보여 준다. 기존 SourceMatchSetDetail만 소비(백엔드 변경 없음, 백엔드 promotion gate가 authoritative). vitest 4(ready/integrity blocker/required·optional 그룹/non-active·all-omitted) + e2e(rebuild spec에 preflight 테스트 1, T-263 회귀 포함 5×2=10 passed). 프론트 type-check/lint/test(107)/build 통과. T-226 나머지(작업 재개 목록·role/permission 안내·빈/부분 실패 crosscutting)는 후속 분할 PR. (2026-06-16)
- [x] **T-226** — (2/N) 검증 case drilldown(Agent B/Claude). `/admin/consistency` ConsistencyPanel에 C1~C17 case 상세를 보강했다 — CriteriaPanel에 **추정 원인(likely_causes)·기본 심각도(default_severity)·sample 구조(sample_schema, `<details>`)**를 노출하고, DecisionPanel에 표본의 **구조화된 case_metric**(key/value dl) + source_snapshot을 `<details>`로 정리했다. 하드코딩 데이터가 아니라 기존 case-definitions/samples API 응답을 소비(백엔드 변경 없음). 부수: `lib/api.ts`의 hand-rolled `ConsistencyCaseDefinition`이 백엔드(api.gen) 대비 drift(phantom `threshold`, 누락 `default_severity`/`sample_schema`)였던 것을 계약에 맞게 정렬(threshold는 back-compat로 유지). e2e `consistency.spec.ts`에 drilldown 테스트 1 추가(+ 기존 3 회귀). 프론트 type-check/lint/test(103)/build 통과, Windows Playwright 4×2=8 passed. T-226 나머지(preflight checklist + confirmation preview, 작업 재개/role/빈·부분 실패)는 후속 분할 PR. (2026-06-16)
- [x] **T-245** — 복원 장애 주입 live 통합 테스트(Agent A/Codex). T-244 round-trip fixture를 재사용하는 `tests/integration/test_backup_restore_fault_injection.py`를 추가해 archive-level sha256 flip, truncated tar, 내부 `checksums.sha256` 위조, checksum 누락 4케이스가 모두 `run_restore_job` 실패로 끝나고 `restore_failed_target_cleanup="drop"` 정책에 따라 job-owned target DB가 남지 않음을 검증한다. 백업 cancel은 artifact `state=failed`·`manifest={"error":"cancelled"}`·최종 archive/`.part`/`backup_*` work dir 미존재를 확인하고, `replace_current`는 `target_dsn` 금지·typed confirmation·maintenance window confirmation matching guard를 live DB 표면에서 고정한다. 기본 CI는 `KTG_TEST_PG_DSN` 또는 `pg_dump`/`pg_restore`/`zstd` 부재 시 skip된다. 상세: `docs/t245-restore-fault-injection.md`. (2026-06-16)
- [x] **T-238** — 백업 manifest↔DB↔RustFS 3자 정합 reconcile opt-in(Agent A/Codex). `ManifestSourceFile.object_etag`를 manifest에 보존하고, `ktgctl backup reconcile-source`가 backup artifact 또는 `manifest.json`의 `source_match_set` per-file을 DB `ops.source_files`와 RustFS `HEAD` 결과에 대조한다. Report는 `present`/`missing`/`head_error`/`etag_mismatch`/`size_mismatch`/`db_missing`/`db_mismatch`/`object_key_missing` count와 row별 reason을 낸다. RustFS 비활성 또는 legacy manifest는 `skipped=true`로 graceful 처리한다. 기본 CI는 fake RustFS unit으로 object 1건 누락을 검증하고, 실제 DB/RustFS는 `KTG_TEST_RUSTFS_SOURCE_RECONCILE=1` opt-in integration으로만 실행한다. 상세: `docs/t238-backup-manifest-reconcile.md`. (2026-06-16)
- [x] **T-226** — (1/N) match set 비교/구성 diff(Agent B/Claude). 매칭 세트 탭에 `MatchSetComparePanel`을 추가해 두 source match set을 골라 카테고리별 추가/제거/변경/동일과 set-level 필드 delta(profile/state/hash/mixed_yyyymm)를 client-side로 비교한다. 기준(A) 기본값은 활성 세트, 비교(B)는 다른 세트. 비교 로직은 순수 함수 `lib/match-set-diff.ts`(`diffMatchSets`, 카테고리 인덱싱·changedFields role/effective_yyyymm/omitted/source_file_group_id·set meta)로 분리 — 기존 per-id 상세 엔드포인트만 쓰는 client diff라 **백엔드 변경 없음**. "현재 구성 diff"는 snapshot에 `source_match_set_id`가 없어 active↔previous 자동 chaining 대신 세트 선택 비교로 견고하게 커버. vitest 3(add/remove/change/same+counts·field changes·set meta) + e2e 2×2(diff 표시·세트<2 안내). 프론트 type-check/lint/test(103)/build 통과, Windows Playwright 4 passed(+ T-262 회귀 8 passed). T-226 나머지 하위기능은 후속 분할 PR. (2026-06-16)
- [x] **T-144** — 성능 우선 v2/API 계약 재설계 후보 검증(Agent A/Codex). `include_geometry=false`, `response_model_exclude_none=True`, geocode/search 상한 100을 성능 기준 profile로 고정하고, geometry endpoint 분리·field slim mode·detail expansion·pre-shaped response table은 T-105 후속 또는 새 구조 실험 근거가 생길 때 별도 breaking change로 다루기로 했다. `scripts/evaluate_t144_api_contract.py`가 REST benchmark `api-report.json`의 p99/평균 응답 크기 budget을 판정한다. ADR-059와 `docs/t144-api-contract-performance.md`에 migration note, golden response test, UI 반영 계획을 기록했다. (2026-06-16)
- [x] **T-162** — cold-start·cache warm 자동화·재기동 후 일관 성능(Agent A/Codex). `loaders.runtime_warm`과 API lifespan opt-in scheduler를 추가해 시작/swap 직후 서빙 read path를 데운다. 기본은 비활성이며, `RUNTIME_WARM` advisory lock으로 worker 중복 실행을 막고, `pg_prewarm`은 extension이 이미 있고 명시 설정이 켜진 경우에만 호출한다. 쿼리 예열은 geocode exact/search text/reverse nearest/region radius 상한 있는 읽기 전용 probe로 구성했다. `scripts/run_t162_runtime_warm.py`는 plan/execute/report/artifact 등록을, `scripts/evaluate_t162_cold_warm_ratio.py`는 재기동 직후 REST p99와 예열 후 REST p99 비율 gate를 제공한다. 상세: `docs/t162-runtime-warm.md`. (2026-06-16)
- [x] **T-156** — geocode/reverse hot-key 결과 캐시 전략·무효화(Agent A/Codex). 기존 `geo_cache` 테이블을 `AsyncAddressClient._geocode_v1()`/`_reverse_geocode_v1()` local OK 응답 경로에 연결했다. Cache key는 service·요청 파라미터 canonical JSON의 SHA-256 digest라 원문 주소를 key에 직접 노출하지 않는다. Hit 시 v1 geocode `x_extension.source`와 reverse item `source`는 `cache`로 표시하지만, v2 public source는 T-169 결정대로 `local`로 접는다. `refresh_mv()`가 concurrent refresh와 shadow swap 성공 뒤 `geo_cache`를 삭제해 적재/MV swap 뒤 stale 응답을 막는다. 상세: `docs/t156-hot-key-cache.md`. (2026-06-16)
- [x] **T-146** — post-load read-optimized maintenance pipeline(Agent A/Codex). `loaders.postload_maintenance`와 `scripts/run_t146_postload_maintenance.py`를 추가해 적재 직후 read-mostly maintenance를 plan/report로 표준화했다. 기본은 read-only catalog report이며, `execute-safe`에서만 `VACUUM (ANALYZE)` opt-in, link resolve, MV refresh/swap, table stats capture를 실행한다. Invalid/bloated index `REINDEX CONCURRENTLY`, `CLUSTER`/물리 정렬, `pg_prewarm`은 자동화하지 않고 수동 runbook 또는 T-162 범위로 분리했다. 상세: `docs/t146-postload-maintenance.md`. (2026-06-16)
- [x] **T-155** — psycopg server-side prepared statement·plan cache 튜닝(Agent A/Codex). `Settings.pg_prepare_threshold`/`KTG_PG_PREPARE_THRESHOLD`를 추가하고 `make_async_engine()`이 psycopg `prepare_threshold`로 전달하게 했다. SQL benchmark는 `--prepare-threshold`/`--disable-prepared-statements`와 `prepared-statements-before/after.json` session-local snapshot을 제공한다. WSL hot-query smoke는 같은 17개 corpus에서 `threshold=None` prepared count 0, 전체 p95 5.585ms이고, 기본 `threshold=5`는 prepared count 13, 전체 p95 5.383ms, error 0이었다. `threshold=1`은 count 17이지만 p95가 5.644ms라 기본으로 올리지 않는다. 상세: `docs/t155-prepared-plan-cache.md`. (2026-06-16)
- [x] **T-222** — 성능·검증 artifact Admin UI read-only 노출(Agent B/Claude). `/admin/ops` OpsPanel 상단에 **성능·검증 요약(read-only)** 패널(`PerfValidationSummary`)을 추가했다 — ① **성능 benchmark**: `GET /ops/artifacts?artifact_type=benchmark`(T-265)를 `kind/profile`로 그룹핑해 최신 run의 p95/p99/error_rate/qps + baseline 대비 delta(상승=▲/하락=▼, latency/error는 하락이 ok·qps는 상승이 ok로 색상)와 artifact 링크 노출. baseline은 latest의 `baseline_artifact_id` 우선, 없으면 직전 run. ② **C1~C17 검증**: 최신 정합성 리포트 severity 배지 + `/admin/consistency` 상세 링크. ③ **source match set 상태**: 활성 세트·integrity_alert·총 개수. 비교 로직은 순수 함수 `lib/perf-summary.ts`(`summarizeBenchmarkArtifacts`/`deltaTone`, free-form manifest 방어 파싱)로 분리. backup/restore artifact는 백업 트랙 담당이라 제외. vitest 4(그룹핑·explicit baseline·방어 파싱·deltaTone) + e2e 2×2(benchmark 비교/C1~C17/매칭세트 노출, 빈 benchmark 안내). 프론트 type-check/lint/test(99)/build 통과, Windows Playwright 4 passed(production build). (2026-06-16)
- [x] **T-142** — reverse-geocoder 공간 조회 최적화(Agent A/Codex). Reverse nearest runtime은 `knn_candidates` CTE에서 `pt_5179` KNN 후보를 먼저 추출하고 outer query에서 `distance_m <= radius_m`으로 경계 포함 반경을 적용한다. Q6 reverse radius benchmark는 별도 `_RADIUS_SQL`로 `ST_DWithin` prefilter plan을 유지해 nearest/radius surface를 분리 측정한다. 우편번호 point lookup은 `ST_Covers(tl_kodis_bas.geom, target.geom)`로 경계 좌표를 포함한다. WSL smoke는 reverse/zipcode/SPPN 7건 error 0이고 각 EXPLAIN이 기대 GiST index를 탔다. 상세: `docs/t142-reverse-spatial-optimization.md`. (2026-06-16)
- [x] **T-265** — benchmark artifact 등록·노출 백엔드(Agent B/Claude, T-222 선행 — 트랙 경계 넘어 사용자 지시로 선행). benchmark artifact가 API에 미노출(로컬 파일, ops.artifacts엔 db_backup만)이라 T-222 UI를 막던 의존을 해소했다. `POST /v1/admin/ops/benchmark-artifacts`(`BenchmarkArtifactRegisterRequest` → `OpsArtifact` 201)가 T-138/T-141/T-146 run을 `artifact_type="benchmark"` ops artifact로 등록한다. manifest에 run_id·kind(load_matrix/sql/rest/…)·profile·workload·phase·`metrics`(p50/p95/p99/max/error_rate/qps/samples, exclude_none)·baseline_artifact_id·captured_at·notes를 보존하고, 무거운 run 데이터는 `storage_uri` 참조만(storage_kind=local_file, 없으면 none). 조회는 기존 `GET /ops/artifacts?artifact_type=benchmark`. 보안은 기존 ops write 엔드포인트(maintenance-windows/capture)와 동일하게 request-level admin gate에 의존. `client.register_benchmark_artifact`는 `AdminRepository.insert_artifact` 재사용. 단위 테스트 4(manifest 구성·storage_kind·metrics 검증·endpoint 등록), openapi 재생성 + `api.gen.ts`/`schemas.gen.ts` regen. **ruff/mypy/lint-imports/pytest/openapi --check 통과.** T-222 UI가 이 위에서 latest-vs-baseline p95/p99를 read-only로 노출한다. (2026-06-16)
- [x] **T-143** — geocode/search query plan 안정화(Agent A/Codex). `/v2/search` exact preflight를 `rn_nrm`/`buld_nm_nrm`/`sigungu_buld_nm_nrm` branch의 `UNION ALL`로 분리해 OR 기반 planner 변동을 줄였다. Exact path는 `DISTINCT ON (bd_mgt_sn)`과 match priority로 중복 후보를 결정 정렬하고, score 계산은 equality 보장에 맞춰 `1.0`으로 고정했다. Broad fallback은 SQL 내부 공백 제거 대신 repository/benchmark 공통 `query_nrm` bind를 사용하며, 기존 benchmark corpus는 실행 직전 정규화 값을 합성해 호환된다. 상세: `docs/t143-geocode-search-plan.md`. (2026-06-16)
- [x] **T-165** — 주소 정규화/파싱 견고성 강화(Agent A/Codex). `core.normalize`가 NFKC 정규화, 전각 숫자·대시 접기, 쉼표류 구분자 공백화, 숫자 사이 하이픈 공백 제거, 괄호 노트 분리, 시도 약어·구/신 표기 별칭, 도로명-건물번호 무공백, `번`/`번지` 접미를 exact lookup key로 보존한다. 영문 혼용 prefix와 도로명 오타 입력도 한국어 도로명/본번/부번을 잃지 않아 fuzzy fallback으로 넘어간다. T-140 `T140-GEO-WHITESPACE-ALIAS-001`은 `서울시 동대문구 왕산로１８９－４ (청량리동)` 입력이 `왕산로 189-4`/`sig_cd=11230` road 후보를 반환해야 하는 기본 live case로 좁혔다. 상세: `docs/t165-normalization-robustness.md`. (2026-06-16)
- [x] **T-176** — reverse 경계·근접 정확도 정합(Agent A/Codex). Reverse nearest SQL은 KNN 정렬 뒤 `distance_m`, `pt_source='entrance'`, `bd_mgt_sn`, `rncode_full`, `bjd_cd`로 동률을 결정한다. `ST_DWithin` 반경은 경계 포함으로 문서화했고, `type="both"`는 base row limit 적용 후 `road`/`parcel` 순 fan-out으로 고정했다. 주소 후보가 없어도 국가지점번호 context가 있으면 `OK`/SPPN 후보, 둘 다 없으면 `NOT_FOUND`로 고정했다. T-140 `T140-REV-BOUNDARY-001`과 `T140-REV-SEA-001` 기대값도 좁혔다. 상세: `docs/t176-reverse-boundary.md`. (2026-06-16)
- [x] **T-175** — region hint 정확도·교차검증(Agent A/Codex). `RegionHint`가 `sig_cd`/`bjd_cd` prefix 일관성을 검증해 모순 hint를 DB 조회 전 입력 오류로 거절한다. v2 입력 모델도 생성 시점에 같은 검증을 실행하며, geocode/search/reverse/road geometry SQL의 공통 hint bind를 회귀 테스트로 고정했다. T-140 corpus는 정상 BJD hint와 모순 hint negative case를 추가해 25개가 됐다. 상세: `docs/t175-region-hint-validation.md`. (2026-06-16)
- [x] **T-173** — negative/악성/경계 입력 안전성 하니스(Agent A/Codex). Geocode text 입력의 ASCII control character를 DTO에서 거절하고, v2 reverse 좌표를 `FiniteFloat` + 한국 bounds로 검증해 악성·경계 입력이 DB 경로까지 내려가지 않게 했다. API 하니스는 v1/v2 geocode/reverse/SPPN 악성 case가 모두 구조화 4xx이고 500/crash가 없음을 고정한다. 상세: `docs/t173-input-safety-harness.md`. (2026-06-16)
- [x] **T-172** — confidence 산정 결정성·교정 중앙 모델(Agent A/Codex). `kortravelgeo.core.confidence`를 추가해 local exact, centroid cap, 국가지점번호 grid cell, external fallback, reverse distance, search/geometry score confidence를 중앙 helper로 고정했다. SPPN reverse 후보 confidence는 exact 주소와 구분되도록 `1.0`에서 `0.72`로 낮췄고, T-140 corpus의 `T140-GEO-SPPN-001`은 `confidence=0.72`를 golden으로 확인한다. 상세: `docs/t172-confidence-model.md`, ADR-058. (2026-06-16)
- [x] **T-171** — fuzzy ranking 결정성·품질 보강(Agent A/Codex). `mv_geocode_text_search`에 `buld_slno`/`buld_se_cd`를 포함하고 Alembic `0020_t171_fuzzy_ranking`으로 helper MV를 재생성하게 했다. `GeocodeRepository.fuzzy_roads()`는 도로명 trigram fallback에서도 `buld_mnnm`/`buld_slno`/`buld_se_cd`를 모두 맞춘 뒤 `similarity DESC → entrance 우선 → bd_mgt_sn`으로 결정 정렬한다. T-140 corpus의 `T140-GEO-ROAD-FUZZY-001`은 `왕산길 189-4` 입력이 `왕산로 189-4`를 1순위로 반환하고 `confidence >= 0.42`를 만족해야 하는 ranking case로 강화했다. 상세: `docs/t171-fuzzy-ranking.md`. (2026-06-16)
- [x] **T-263** — 단계별 e2e: DB 입력(rebuild-db)(Agent B/Claude). `tests/e2e/source-files-rebuild.spec.ts`(Chromium+Firefox)에서 T-225 공용 하네스로 매칭 세트 세부의 DB 재구성 흐름을 고정했다 — ① **force_promotion typed confirmation 게이팅**(force 체크 시 `REBUILD-PROMOTE <id>` 정확 입력 전 rebuild 차단, 오타 시 "확인 문구가 일치해야 합니다.") ② **enqueue**(rebuild-db 실행 → `최근 결과`에 `enqueued: true` + `job_id`) ③ **force_promotion enqueue**(확인 문구 후 요청 본문 `force_promotion: true`/`typed_confirmation` + 결과 `forced_promotion: true`) ④ **실패 경로**(rebuild-db 500 → `최근 결과`에 오류). enqueue/오류는 하네스 `responses`/`errors` knob으로 주입. enqueue된 load job의 라이브 진행률(SSE/polling)은 `/admin/load` 표면이라 여기서는 enqueue 응답까지 검증. **4 테스트 × 2 브라우저 = 8 passed**(Windows Playwright, production build). 프론트 type-check/lint/test(95)/build 통과. **섹션 2(source-files 단계별 e2e: T-225·T-259~263) 완료.** (2026-06-16)
- [x] **T-164** — adversarial/입력분포 변화 하 p99 안정성 회귀 가드 CI화(Agent A/Codex). `scripts/evaluate_t164_p99_regression.py`를 추가해 T-141 `matrix-report.json` baseline/current의 같은 `profile_id`를 비교한다. 기본 gate는 current p99가 `max(baseline * 1.20, baseline + 25ms)`를 넘거나, current error가 0이 아니거나, soak row의 T-163 `soak_guard.passed`가 true가 아니면 실패한다. `p99-guard.json`과 `summary.md`를 쓰며 `--mode enforce`는 실패 시 exit code 2로 종료한다. 상세: `docs/t164-p99-regression-guard.md`. (2026-06-16)
- [x] **T-262** — 단계별 e2e: 매칭 세트(Agent B/Claude). `tests/e2e/source-files-matchset.spec.ts`(Chromium+Firefox)에서 T-225 공용 하네스로 match set lifecycle을 고정했다 — ① 목록의 상태 라벨(활성/무효 등)과 `integrity_alert` 배지 구분 표시 ② 세부 패널의 무결성 경보 박스(`role=alert` + `integrity_alert_detail` hash_mismatch) ③ invalid 세트 `run-validation`이 `state: "revalidatable"` 판정+사유 노출 ④ `activate`가 `state: "active"` 전이 노출. 검증/활성 결과는 하네스 `responses` knob(`/run-validation`·`/activate` suffix)으로 주입. **match set '생성'은 매칭 세트 탭에 전용 UI가 없어(CLI/업로드 register로 out-of-band) lifecycle 액션만 고정.** **4 테스트 × 2 브라우저 = 8 passed**(Windows Playwright, production build). 프론트 type-check/lint/test(95)/build 통과. (2026-06-16)
- [x] **T-261** — 단계별 e2e: 구조 검증(Agent B/Claude). `tests/e2e/source-files-validation.spec.ts`(Chromium+Firefox)에서 T-225 공용 하네스로 원천 파일 그룹의 구조 검증을 성공/warning/failed로 구분·사유 표시하는 경로를 고정했다 — ① 목록 탭의 그룹 상태 배지가 성공(available)·실패(failed_structure)를 구분 표시 ② 재검증(groupValidate)이 `state: "warning"` + 사유("기준월 혼합…")를 `최근 결과`에 노출 ③ 재검증이 `state: "failed"` + 사유("필수 파일 누락…")를 노출. 검증 결과는 하네스 `responses` knob(`/validate` suffix override)으로 주입. **3 테스트 × 2 브라우저 = 6 passed**(Windows Playwright, production build). 프론트 type-check/lint/test(95)/build 통과. (2026-06-16)
- [x] **T-163** — 60분 soak 메모리/IO/CPU budget·누수 감지 가드(Agent A/Codex). `scripts/run_t141_load_matrix.py` schema v2에 `soak_guard_budget`과 profile별 `soak_guard` 결과를 추가했다. Soak profile은 `soak-resource-samples.json`과 `soak-guard.json`에 runner process current RSS, CPU seconds, `/proc/self/io` delta, RSS leak 판정, 실패 사유를 남긴다. 기본 60분 budget은 RSS 증가 256MiB, leak floor 64MiB, CPU 3600초, read/write 각 2GiB이며 `--soak-guard-mode enforce`는 실패 시 exit code 2로 종료한다. 상세: `docs/t163-soak-guard.md`. (2026-06-16)
- [x] **T-159** — DB 단절·복구·IO 지연 장애 주입 하 안정 저하 검증(Agent A/Codex). SQLAlchemy `DBAPIError` 계열 DB 드라이버/연결 오류를 HTTP 503 + `E0500`으로 구조화하고, VWorld 호환 경로는 기존 `SYSTEM_ERROR` envelope를 유지한다. `/metrics`에는 `kor_travel_geo_api_db_errors_total{method,route,error_type}`를 추가했다. `/v1/readyz` slow probe timeout과 복구 후 자동 회복을 단위 테스트로 고정하고, `scripts/run_t159_db_fault_injection.py`가 실제 DB/RustFS를 구동·중지하지 않는 ASGI 가짜 engine 하니스로 `ok → down → slow → ok` 시나리오를 검증한다. 상세: `docs/t159-db-fault-injection.md`. (2026-06-16)
- [x] **T-260** — 단계별 e2e: 업로드 대기·재개·409 충돌(Agent B/Claude). `tests/e2e/source-files-resume.spec.ts`(Chromium+Firefox)에서 T-225 공용 하네스로 ① **재개 목록**(비종료 세션이 '재개 가능한 업로드' 테이블에 category/기준월로 표시) ② **409 중복 충돌 dialog**(같은 category·기준월 새 세션 생성이 409 → '중복 업로드 세션' dialog가 기존 세션 id/상태/슬롯 진척 1/2 노출) ③ **기존 세션 재개**(재개 클릭 → `최근 결과`에 `resumed_session` 노출 + dialog 닫힘 = slot replace 진입점) ④ **닫기**(재개 없이 dialog 종료)를 고정했다. 409 본문은 하네스 `errors` knob(RegExp `/\/upload-sessions$/` + POST로 create만 타격)으로 주입. **4 테스트 × 2 브라우저 = 8 passed**(Windows Playwright, production build). 프론트 type-check/lint/test(95)/build 통과. (2026-06-16)
- [x] **T-259** — 단계별 e2e: 업로드 적재(Agent B/Claude). `tests/e2e/source-files-upload.spec.ts`(Chromium+Firefox)에서 T-225 공용 하네스로 업로드 적재 성공 경로를 고정했다 — 카테고리 카드에 기준월(user_yyyymm) 입력·파일 선택 → `POST upload-sessions`(category·user_yyyymm 검증) → multipart `initiate`/`part`/`complete` → `register` 까지 요청 시퀀스가 발동하고, 슬롯 진행바 '완료'와 `최근 결과` 패널의 `registration_state: "registered"`가 노출된다. 업로드 버튼 게이팅(파일+유효 기준월 전 비활성)도 검증. 하네스 `makeFileSlot`에 contract 필드 `slot`/`uploaded`를 보강(multipart 슬롯 id 사용). **2 테스트 × 2 브라우저 = 4 passed**(업로드+하네스+source-files 합산 26 passed; Windows Playwright, production build). 프론트 type-check/lint/test(95)/build 통과. (2026-06-16)
- [x] **T-161** — client disconnect·query cancellation 일관성·cancel 관측(Agent A/Codex). 공개 주소 API(`/v1/address/*`, `/v2/*`)에서 ASGI `http.disconnect`를 감지하면 진행 중인 요청 task를 cancel한다. 취소 요청은 `status_code=499` request metric, `kor_travel_geo_api_request_cancellations_total{method,route}`, `api_request_cancelled` 로그로 남고, SQLAlchemy query metric은 `asyncio.CancelledError`와 PostgreSQL "user request" `QueryCanceled`를 `status="cancelled"` 및 `kor_travel_geo_db_query_cancellations_total{operation,query_fingerprint}`로 기록한다. 선택형 PostGIS 통합 테스트는 `pg_sleep` 취소 뒤 orphan query/connection leak이 없는지 확인한다. 상세: `docs/t161-cancellation.md`. (2026-06-16)
- [x] **T-225** — source-files fixture harness(Agent B/Claude). `/admin/source-files` e2e가 백엔드 live에 의존하지 않도록 deterministic fake-API 공용 하네스 `tests/e2e/fixtures/source-files.ts`(`installSourceFilesMock` + fixture factory)를 만들었다. source-files admin 계약 전체(카테고리 카탈로그, upload-session 상태머신 + multipart initiate/part/complete, register, match set + 상세·validate/activate/retire/rebuild-db/run-validation, source-file-group, reconcile run/items/resolve, capacity, bulk-hard-delete, epost-fetch, consistency 리포트/케이스, ops releases/snapshots)를 한 곳에서 라우팅하고, knob으로 **per-fixture override·오류 주입(`errors`)·SSE 프레임 제어(`sse`, disconnect=status≥400)·action 응답 override(`responses`)·custom route(`onRoute`)**를 제공한다. 기본 fixture는 T-223 `source-files.spec.ts` 값과 동일해 그 spec을 하네스 소비로 리팩터(중복 제거, 8 테스트 parity 유지). 스모크 `source-files-harness.spec.ts`(기본 렌더·오류 주입 500 회복성·upload-session 상태머신+SSE 프레임 50% 반영). **(source-files 8 + 하네스 3) × 2 브라우저 = 22 passed**(Windows Playwright, production build). 프론트 type-check/lint/test(95)/build 통과. T-259~T-263 단계별 e2e가 이 하네스를 소비한다. (2026-06-16)
- [x] **T-145** — 운영 안정성·backpressure·fail-fast 보강(Agent A/Codex). 기존 `api_max_concurrency` 전역 admission을 보존하면서 `api_geocode_max_concurrency`/`api_reverse_max_concurrency`/`api_search_max_concurrency`/`api_zipcode_max_concurrency`/`api_pobox_max_concurrency`/`api_regions_max_concurrency` endpoint scope를 추가했다. Admission timeout은 HTTP 429 + `E0200` 또는 VWorld `OVER_REQUEST_LIMIT` envelope와 `Retry-After: 1`/`Cache-Control: no-store`로 반환한다. `/metrics`에는 admission wait histogram, rejection counter, scope별 in-progress gauge를 추가했고, `/v1/readyz`는 admission scope utilization을 `components.admission`으로 노출해 포화/고부하를 `degraded=true`로 보여 준다. DB 장애 주입은 T-159에서 완료했고, 장시간 soak resource gate는 T-163에서 완료했다. 상세: `docs/t145-backpressure-failfast.md`. (2026-06-16)
- [x] **T-258** — 백업/복원 접근성·회복성 Playwright e2e(Agent B/Claude). `tests/e2e/backups-a11y.spec.ts`(Chromium+Firefox)에서 신규 backups 표면(manifest 모달·탭·작업 카드)의 키보드·회복성을 백엔드 없이 mock fixture로 검증했다(T-255 하네스 재사용, 기존 source-files/consistency/ops a11y는 T-227이라 중복 회피). 함께 `ManifestViewer`(T-252)에 **모달 a11y를 강화**: 열면 닫기 버튼으로 focus 이동, **Escape로 닫기**, **Tab focus trap**, `aria-modal`, 닫을 때 trigger로 focus 복귀(best-effort — VirtualTable이 row를 re-window해 trigger 노드가 detach되면 `isConnected` 가드로 skip). 6 시나리오: ① 모달 open→닫기 버튼 focus→Esc 닫힘→닫은 뒤 콘솔 정상 조작, ② Tab/Shift+Tab이 모달 안에 갇힘+Enter로 닫기, ③ 탭 키보드(Enter) 전환, ④ 백업 목록 API 500이어도 콘솔 미crash+개요 Last Response에 오류 노출+이후 상호작용 가능, ⑤ SSE(/events) 500 끊김에도 작업 카드가 폴링 스냅샷으로 렌더, ⑥ refresh 후 서버 artifacts 재적재. **6 테스트 × 2 브라우저 = 12 passed**(Windows Playwright, production build). 프론트 type-check/lint/test(95)/build 통과. 섹션 1(백업/복원 e2e) 완료. (2026-06-16)
- [x] **T-154** — async DB pool 포화·checkout timeout 튜닝 + 풀 포화 fail-fast(Agent A/Codex). `Settings.pg_pool_timeout_ms`(기본 1000ms)를 추가하고 `make_async_engine()`이 `pool_size`/`max_overflow`/`pool_timeout`/`pool_pre_ping`/`pool_recycle`을 모두 명시하게 했다. SQLAlchemy pool checkout `TimeoutError`는 API exception handler에서 HTTP 503 + `E0500`으로 구조화하고, VWorld 호환 경로는 기존 `SYSTEM_ERROR` shape를 유지한다. `/metrics`에는 `kor_travel_geo_pg_pool_checkout_timeouts_total{method,route}` counter를 추가했고, `/v1/readyz` pool detail에는 `timeout_ms`를 노출한다. `E0409`는 advisory lock 동시 실행 충돌 전용으로 유지한다. 상세: `docs/t154-pool-failfast.md`. (2026-06-16)
- [x] **T-174** — 좌표계(EPSG:5179↔4326) 왕복 정밀도 검증·변환 경로 통일(Agent A/Codex). `infra.coordinates`에 PostGIS 기반 projection helper를 추가해 `project_point_to_5179`, `project_point_5179_to_4326`, `srid_from_crs`를 단일 진입점으로 두고, `GeocodeRepository.project_sppn_point_4326()`와 `ReverseRepository.project_reverse_point_5179()`가 자체 projection SQL 대신 shared helper만 호출하게 했다. `ROUNDTRIP_MAX_ERROR_M=0.001` 기준 opt-in PostGIS integration test가 서울·부산·제주·국가지점번호 회귀 샘플의 EPSG:5179→4326→5179 왕복 오차를 검증한다. 상세: `docs/t174-coordinate-transform.md`. (2026-06-16)
- [x] **T-257** — Hot-swap Playwright e2e(Agent B/Claude). `tests/e2e/hotswap.spec.ts`(Chromium+Firefox)에서 Hot-swap 탭(T-250)의 상태기계를 백엔드 없이 `page.route` mock fixture로 고정했다(T-255 하네스 재사용, plan 응답은 시나리오별 클로저 주입; 엔드포인트가 `/restores/*`·`/ops/*`라 route는 `**/api/proxy/v1/**` 광역 매칭). 4 시나리오: ① **plan 생성**(`can_execute=true` plan 카드 current/restore/previous alias·'가능' 배지·steps), ② **blocker**(`can_execute=false`면 '불가' 배지+blocker 목록+maintenance window·hot-swap 실행 버튼 차단), ③ **실행 순서 게이팅**(window 미오픈이면 정확한 typed confirmation에도 실행 차단 → maintenance window 열기(active) → 틀린 confirmation 차단·정확(`SWAP <db>`) 시 `POST /restores/hot-swap` 실행→'swap 완료'+smoke), ④ **source 재검증 + rollback**(`POST /restores/hot-swap-source-verify` '검증됨'+mismatch, rollback confirmation `ROLLBACK <db>` 게이팅→`POST /restores/hot-swap-rollback`). strict-mode locator는 4개 Panel을 heading regex로 scoped, leaf 텍스트 `exact:true`/`hasText` p·li로 ancestor 중복 회피. **4 테스트 × 2 브라우저 = 8 passed**(Windows Playwright, production build `next build`+`next start --port 12505`). 프론트 type-check/lint/test(95)/build 통과. (2026-06-16)
- [x] **T-160** — DB 의존 readiness/health 엔드포인트·degradation 신호(Agent A/Codex). `/v1/healthz`는 DB를 건드리지 않는 liveness로 유지하고, 새 `/v1/readyz`가 DB probe와 SQLAlchemy pool 상태를 `ready`/`degraded`/component 구조로 반환한다. DB 단절·timeout·API client 미시작은 HTTP 503과 `ready=false`, `degraded=true`로 표시하고, pool 포화는 새 DB checkout 없이 fail-fast로 `database.status="skipped"`를 반환한다. pool utilization 0.8 이상은 HTTP 200이지만 `degraded=true`로 운영 경고를 노출한다. `api_readiness_timeout_ms` 기본값은 1000ms다. 상세: `docs/t160-db-readiness.md`. (2026-06-16)
- [x] **T-256** — 복원 위저드 Playwright e2e(Agent B/Claude). `tests/e2e/restore.spec.ts`(Chromium+Firefox)에서 복원 위저드(T-249)의 4단계 흐름을 백엔드 없이 `page.route` mock fixture로 고정했다(T-255 `backups.spec.ts` 하네스 재사용, dryRun 응답은 시나리오별 클로저 주입). 4 시나리오: ① **new_database happy path**(artifact 선택→manifest 미리보기 profile/PG/PostGIS/row_counts→dry-run '복원 가능'+버전 비교→`POST /admin/restores` 제출→'복원 job 제출됨'), ② **replace_current typed confirmation 게이팅**(정확한 `RESTORE <db>` 입력 전 제출 차단, 오타도 차단, 정확 입력 시 제출+body `mode`/`confirmation` 검증), ③ **dry-run 복원 불가(blocker)**(`can_restore=false`면 verdict '복원 불가'+blocker 목록+확인 단계 alert+제출 차단), ④ **archive_path 직접 경로**(artifact 미선택 시 manifest 안내 문구+dry-run+제출 body `archive_path` 검증). strict-mode locator는 leaf 텍스트 `exact:true`/태그 scoped `hasText`로 ancestor 중복 회피, 위저드 Panel scoped. **4 테스트 × 2 브라우저 = 8 passed**(Windows Playwright, production build `next build`+`next start --port 12505`). 프론트 type-check/lint/test(95)/build 통과. (2026-06-16)
- [x] **T-157** — pg_stat_statements 상시 수집·persist·Admin/Prometheus 노출(Agent A/Codex). `ops.pg_stat_statements_snapshots` table/Alembic migration을 추가하고, API lifespan scheduler가 기본 5분마다 `x_extension.pg_stat_statements` top-N을 advisory lock으로 중복 없이 저장한다. `GET/POST /v1/admin/ops/pg-stat-statements`와 `AsyncAddressClient` 메서드, `/admin/ops` Top-N panel을 추가했다. `/metrics`는 최신 persisted snapshot을 `rank`/`operation`/`query_fingerprint` label만 가진 gauge로 노출하고, query 원문은 label에 넣지 않는다. Admin용 `query_preview`는 literal/숫자를 `?`로 마스킹하고 500자로 제한한다. 상세: `docs/t157-pgstat-observability.md`. (2026-06-16)
- [x] **T-255** — 백업 Playwright e2e(Agent B/Claude). `tests/e2e/backups.spec.ts`(Chromium+Firefox)에서 `/admin/backups` 콘솔의 핵심 흐름을 백엔드 없이 `page.route` mock fixture로 고정했다 — 5탭+개요 가이드 렌더, 백업 탭의 생성 폼+만료/검증 컬럼(retention/expires/인벤토리 '불일치'), 백업 생성 POST 요청 발생, VirtualTable 검색 필터링, manifest 재현성 뷰어(source_set·active serving lineage)·닫기, 작업 탭의 실시간 진행률 카드(SSE /events mock + 폴링 fallback, 단계·42%)·취소 POST. **다운로드**는 mock artifact의 download_url 노출까지, **삭제/취소**는 POST 요청 발생으로 검증. **6 테스트 × 2 브라우저 = 12 passed**(Windows Playwright). **중요**: e2e는 CI 게이트가 아니며, `next dev`의 HMR websocket 실패가 hydration을 깨므로 **production build(`next build` + `next start --port 12505`)에서 실행**해야 안정적이다(strict-mode locator는 page heading 'DB Backups'·JsonBlock·jobs 테이블 셀과의 중복을 피해 특정 텍스트로 한정). 의존 e2e fixture는 T-256~258에서 재사용. (2026-06-16)
- [x] **T-170** — v2 producer 1:N candidate-list 전환(Agent A/Codex). public wire `candidates` tuple은 유지하고 `core/v2.py`에 후보 dedup/병합 helper를 추가했다. `AsyncAddressClient.geocode()`는 local v1 primary 후보와 보조 road geometry 후보를 병합하며, dedup 후 `limit`을 적용한다. dedup 키는 국가지점번호, 건물관리번호, 도로명코드, 행정구역 코드, POI 이름/좌표, fallback metadata 순서이고 먼저 나온 v1 primary 후보를 보존한다. 상세: `docs/t170-v2-multicandidate-producer.md`, ADR-057. (2026-06-16)
- [x] **T-169** — v2 match_kind/point_precision enum 정직화(Agent A/Codex). `V2MatchKind`에서 미사용 `postal`/`category`를 제거하고 `detail`/`poi`를 추가했다. 장소 검색 결과는 `match_kind="poi"`로 변환하고, 국가지점번호 후보는 `point_precision="grid_cell"`을 사용한다. `V2Source`에서는 provider가 아닌 `cache`를 제거하고 v1 cache 결과를 v2 `local`로 접는다. ADR-056과 `docs/t169-v2-enum-honesty.md`에 결정과 검증 범위를 기록했다. (2026-06-16)
- [x] **T-254** — Admin 대용량 목록 가상화·필터·검색(Agent B/Claude). 공통 목록 컴포넌트 `components/ui/VirtualTable.tsx`를 **`@tanstack/react-table` ^8**(컬럼 모델·global-filter 검색·클릭 정렬) + **`@tanstack/react-virtual` ^3**(행 windowing)로 구현해 artifacts/jobs/sessions/reconcile 같은 대형 목록을 다룬다. 제네릭 `VirtualColumn<T>`(key/header/cell/sortValue/width) 선언형 API는 유지하고 내부에서 react-table `ColumnDef`로 변환(sortValue→accessorFn·`sortDescFirst:false`로 첫 클릭 asc·`sortUndefined:last`, getSearchText→globalFilterFn). 1차 적용으로 Backup Artifacts 목록을 VirtualTable로 교체(파일명 검색·size/expires/state/retention 정렬·검색결과 count). T-226 등 다른 admin 표면에서 재사용한다. cross-platform lockfile은 WSL(Linux) `npm install`로 all-platform(linux+win32) 동기화. vitest(렌더·global filter·클릭 정렬 + backups 통합). 프론트 type-check/lint(TanStack incompatible-library false-positive 파일 단위 억제)/test/build 통과. (2026-06-16)
- [x] **T-166~T-168** — 국가지점번호 계산 좌표 first-class 노출(Agent A/Codex). Forward geocode의 `TL_SPPN_MAKAREA` gate를 제거해 유효한 국가지점번호 문자열이면 EPSG:5179 10m cell 중심 계산값을 EPSG:4326으로 투영해 반환한다. `TL_SPPN_MAKAREA`는 `x_extension.sppn_makarea` enrich로만 남긴다. `core.sppn` parser/formatter에는 한국 SPPN 지원 envelope를 추가해 명백한 바다·국경 밖 grid code를 거절한다. Reverse geocode는 입력 좌표에서 `national_point_number`를 계산해 v1 `x_extension`과 v2 `match_kind="sppn"` 후보 metadata에 노출한다. 상세: `docs/t166-t168-sppn-first-class.md`. (2026-06-16)
- [x] **T-141** — SQL/REST 고부하 benchmark matrix runner 확장(Agent A/Codex). `scripts/run_t141_load_matrix.py`를 추가해 T-047/T-138 SQL/REST benchmark를 운영형 matrix로 묶었다. workload는 `actual_mix`/`worst_case_mix`/`adversarial_fuzzy`/`reverse_polygon_heavy`, phase는 steady/burst/recovery/soak, concurrency는 1/4/16/64/128/256을 지원한다. SQL profile은 p50/p95/p99/max/error와 pool checkout·DB execute·`pg_stat_statements` delta를, REST profile은 response size와 lightweight admin summary endpoint를 기록한다. Full plan artifact는 `F:\dev\geodata\t141-load-matrix\20260616-r1\full-plan\`(64 profile), quick plan은 `...\plan\`이다. 실제 T-213 r3 live smoke는 `127.0.0.1:5432`가 listen 중이 아니라 connection timeout으로 실패해 성능 결론은 내리지 않는다. 상세: `docs/t141-load-matrix.md`. (2026-06-16)
- [x] **T-140** — geocoder/reverse-geocoder golden corpus 확장(Agent A/Codex). `tests/fixtures/geocoder_golden_corpus.json`에 23개 case를 추가했다. 기본 live 대상은 T-138/T-213 r3 seed 기반 도로명 exact/fuzzy, 지번 exact, 복합 시군구 suffix, reverse nearest/boundary, search, zipcode, 국가지점번호, negative case이고, epost/건물명/ranking/boundary 후속 seed는 `optional-source`/`future-followup` 태그로 기본 live에서 제외한다. `scripts/run_geocoder_golden_corpus.py`는 fixture/schema mode와 live DB mode를 지원하며, stable response hash(`query_id` 제외)와 `golden_fields` snapshot을 artifact에 기록한다. Fixture run은 23/23 통과했고 artifact는 `F:\dev\geodata\t140-geocoder-golden-corpus\20260616-r1\fixture\`다. 현재 WSL `.env` DSN credential이 T-213 PostgreSQL 인증과 맞지 않아 live pass artifact는 남기지 못했다. 상세: `docs/t140-geocoder-golden-corpus.md`. (2026-06-16)
- [x] **T-253** — 복원 reconcile 결과 UI(Agent B/Claude). 복원 탭(위저드 아래)에 **복원 reconcile 결과** 패널(`components/admin/backups/RestoreReconcilePanel.tsx`)을 추가했다. `GET /v1/admin/ops/artifacts?artifact_type=db_restore_log`로 최근 복원 로그 artifact를 가져와, 각 manifest의 **`row_count_verification`**(T-233 `RestoreReconcileResult`)를 순수 `reconcileFromManifest`로 추출해 카드로 노출한다: 전체 PASS/FAIL 배지, ROW_COUNT_OBJECTS object별 expected vs actual + match/mismatch 배지 테이블, MV non-empty·mv_target/mv_text·sppn 행수, pt_source 분포(details), warnings, 대상 DB·시각. T-233 이전 legacy 복원 로그는 "reconcile 없음"으로 표시. `lib/api.ts`에 RestoreReconcileResult/RestoreRowCountDiff 타입 추가. restore-drill(T-242)은 결과가 artifact가 아닌 CLI JSON이라 이 패널에는 미포함(후속 import 여지). vitest 3건(reconcileFromManifest 추출/legacy null·FAIL+mismatch+warning 렌더·빈 목록). 프론트 type-check/lint/test(92)/build 통과. (2026-06-16)
- [x] **T-252** — 백업 manifest/재현성 뷰어 + 만료/검증 컬럼(Agent B/Claude). Backup Artifacts 테이블에 **만료/검증 컬럼**(retention_class·expires_at·source 인벤토리 검증 배지 ok/불일치/미검증)을 추가하고, 행별 **manifest 재현성 뷰어**(`components/admin/backups/ManifestViewer.tsx`, modal)를 열 수 있게 했다. 뷰어는 T-237/T-240 manifest context를 노출한다: source_set 기준월(kind별)·기준월 혼합 여부·retention/expires·**source_inventory_verification**(백업 시점 active match set 대조 결과 ok/missing)·**active_serving**(release/snapshot/source_match_set id lineage)·source_match_set 블록·전체 manifest(JsonBlock). `lib/api.ts` BackupArtifact에 T-240 필드(source_set_yyyymm/source_set_mixed/source_inventory_ok) 추가. 순수 `inventoryTone`(ok=검증됨/false=불일치/null=미검증). copy_count는 백엔드 미persist(T-236 후속)라 노출 보류. vitest 2건(inventoryTone 매핑·뷰어 재현성 섹션 렌더+close). 프론트 type-check/lint/test(89)/build 통과. (2026-06-16)
- [x] **T-251** — 백업/복원 job 실시간 진행률(SSE) UI(Agent B/Claude). 작업 탭이 3초 폴링만 하던 것을, 활성 job마다 실시간 진행률 카드를 추가했다(T-203 upload SSE 패턴 재사용). 신규 `lib/use-job-events.ts`가 `GET /v1/admin/jobs/{id}/events`의 `status` SSE 프레임을 구독해 최신 `LoadJobStatus`를 반환하고, terminal(done/failed/cancelled) 시 스트림을 닫는다(auto-reconnect 방지). SSE 불가(SSR/jsdom/EventSource 없음) 시 null→호출자의 기존 폴링이 fallback. `components/admin/backups/JobProgress.tsx`가 live 프레임(없으면 폴링 row)으로 단계(`stagePhase`)·progress bar·%·ETA·최신 log line(바이트 detail)을 표시하고, ETA는 effect의 1초 tick으로 갱신(render 밖, react-hooks/purity 준수). 순수 helper `lib/job-progress.ts`(`estimateEtaSeconds` elapsed/progress 기반·`formatEta`·`latestLogLine`·`progressPercent`). vitest 9건(ETA/format/log/percent 4 + SSE 스트림·terminal close·disabled no-open 2 + 기존 backups 3). 프론트 type-check/lint/test(87)/build 통과. (2026-06-16)
- [x] **T-138** — read-mostly serving 속도 튜닝·벤치마크·Index/MV/API 최적화(Agent A/Codex). T-213 r3 기준 DB에서 SQL 2,000 case/32,000 measurement와 REST 425 case/1,275 measurement를 재측정했다. SQL baseline worst c64 p95는 `Q4_SEARCH/search_fuzzy=289.146ms`, REST fixed run worst c64 p95는 `Q1_ROAD_EXACT/geocode_road=350.545ms`이며 오류는 0이다. Q4 threshold `0.42`와 `limit-before-join` 후보는 p95를 개선하지 못해 production index/MV/API SQL은 바꾸지 않는다. REST latency harness는 synthetic `search_fuzzy`의 `NOT_FOUND`를 정상 latency 표본으로 인정하도록 보정했다. 상세: `docs/t138-read-heavy-serving-performance.md`, artifact: `F:\dev\geodata\t138-read-heavy-serving-performance\20260616-r1\`. (2026-06-16)
- [x] **T-137** — C11 후속 종합 gate 및 ADR-051 재판정(Agent A/Codex). T-129~T-134와 Admin UI 반영 T-220/T-221을 묶어 C11 최종 gate를 닫았다. Blanket C11은 T-125/T-129/T-130 근거로 계속 no-go이고, guarded `centroid_c4_50_c6_c7_move_500` 정책은 T-131/T-132에서 correctness hard block 0을 재현했지만 100m 초과 이동 10,099건과 기준월 차이가 남는다. T-133 shadow serving은 rollback/cleanup은 통과했으나 SQL max p95 회귀 83.087%, REST max p95 회귀 132.447%로 성능 gate를 실패했다. 결론은 **validation-only 고정 / active serving 승격 금지**이며, ADR-051은 accepted로 전환하지 않는다. 상세: `docs/t137-c11-final-gate.md`. (2026-06-16)
- [x] **T-250** — hot-swap 전환 + maintenance window + source-verify UI(Agent B/Claude). Hot-swap 탭의 가이드 스텁을 실제 운영 UI(`components/admin/backups/HotSwapTab.tsx`)로 교체했다. **단계 게이팅**으로 라이브 serving DB 교체의 위험을 통제한다: ① **plan**(`POST /restores/hot-swap-plan`) — restore_database(+optional previous_alias) 입력→current/restore/previous·can_execute(StatusBadge)·blockers·steps 노출. ② **maintenance window**(`POST /ops/maintenance-windows` kind=restore, confirmation=plan.typed_confirmation) — can_execute일 때만 활성화. ③ **실행**(`POST /restores/hot-swap`, danger 버튼) — `plan.can_execute && active window && typed confirmation 정확 일치`일 때만 enable, 결과(swap 완료/자동 rollback/실패·smoke) 노출. ④ **source 재검증**(`POST /restores/hot-swap-source-verify`)·**rollback**(`POST /restores/hot-swap-rollback`, rollback_confirmation 정확 일치 게이팅, T-264). `lib/api.ts`에 RestoreHotSwapPlan/Result/RollbackResult·RestoreSourceVerificationResult 타입 추가. vitest 2건(plan→window→confirmation 3중 게이팅·blocker 노출+window 버튼 비활성). 프론트 type-check/lint/test(80)/build 통과. (2026-06-16)
- [x] **T-249** — 복원 위저드 UI(Agent B/Claude). 복원 탭의 단일 폼을 **4단계 위저드**(`components/admin/backups/RestoreWizard.tsx`)로 교체했다. ① **백업·모드 선택**: available artifact(또는 archive_path 직접) + 모드(new_database 안전 / replace_current 위험) + target_database. ② **manifest 미리보기**: 선택 백업의 profile·PG/PostGIS 버전·size·row_counts(legacy면 안내). ③ **dry-run**(T-232 `POST /restores/dry-run`): can_restore 판정(StatusBadge ok/error)·archive sha256/internal checksums/manifest 체크·백업↔대상 버전 비교·blockers·warnings. ④ **확인·실행**: replace_current면 정확한 typed confirmation(`RESTORE <current>`, dry-run의 target_database에서 도출) 입력 전 제출 차단, `can_restore=false`면 blocker 경고. 제출 성공 시 `onSubmitted`로 부모 새로고침. `lib/api.ts`에 `RestoreDryRunResult` 타입 추가. BackupsPanel 컨트롤러에서 미사용이 된 restore-form 상태·`RestoreFormPanel`를 정리(회귀 0). vitest 2건(new_database 미리보기→dry-run→제출 / replace_current confirmation 게이팅). 프론트 type-check/lint/test(78)/build 통과. (2026-06-16)
- [x] **T-134** — C11 v1/v2 노출 계약 및 `pt_source`/`coord_source_detail` 결정. `pt_source`는 coarse enum `entrance`/`centroid`만 유지하고 세부 원천명으로 확장하지 않기로 ADR-055를 accepted로 추가했다. 세부 출처는 `coord_source_detail`로 분리하며, C11 guarded 후보는 `c11_bundle_guarded`를 사용한다. v1은 최상위/result 필드를 추가하지 않고 필요 시 `response.x_extension.pt_source`/`coord_source_detail`에만 둔다. v1 reverse는 후보별 detail을 새로 노출하지 않고, v2는 `CandidateV2.point_precision`과 `metadata.pt_source`/`metadata.coord_source_detail`을 사용한다. 이번 PR은 계약 문서와 테스트 계획만 확정하고 OpenAPI/typegen/code는 바꾸지 않는다. 상세: `docs/t134-c11-coordinate-source-contract.md`. (2026-06-16)
- [x] **T-133** — C11 shadow serving 성능·rollback 리허설. `scripts/run_t133_c11_shadow_serving_rehearsal.py`를 추가해 T-132 guarded 정책을 `_ktg_t133_shadow` schema의 shadow `mv_geocode_target`/`mv_geocode_text_search`로 리허설했다. flag off public row/hash/active release는 전후 동일했고, shadow row count도 public과 같은 6,419,795건, guarded C11 적용 row는 3,482,270건이었다. 최종 run은 shadow schema drop과 `_ktg_t125_*`/`_ktg_t131_*` cleanup을 모두 확인했다. 다만 SQL/REST p95 성능 gate는 실패했다(SQL max regression 83.087%, REST T-216 c64-425 대비 max regression 132.447%). 오류 row는 0건이지만 latency 회귀가 커서 active serving promotion은 계속 금지한다. Artifact는 `F:\dev\geodata\t133-c11-shadow-serving-rehearsal\20260616-r1\`, 상세는 `docs/t133-c11-shadow-serving-rehearsal.md`. (2026-06-16)
- [x] **T-248** — `/admin/backups` 탭 셸 + 백업/복원/hot-swap 워크플로 가이드(Agent B/Claude). 단일 모놀리식 `BackupsPanel`(grid two)을 `SourceFilesPanel` 패턴을 미러링한 **탭 셸**로 재구성했다(백업/복원 UI의 root). 5개 탭(개요/백업/복원/Hot-swap/작업, `case-tab*` ARIA role=tablist/tab/tabpanel 재사용): **개요** = 상태 인지형 "다음 액션" 가이드(`BackupsWorkflowGuide`: 백업 없음→생성 유도 / 진행 중 job N개→작업 탭 / 사용가능 N개→검증·드릴 점검)와 4단계 워크플로(생성→`verify`→`restore-drill`→복원/hot-swap) + Last Response. **백업** = 생성 폼 + artifact 목록, **복원** = 복원 폼(전용 위저드는 T-249), **Hot-swap** = plan→window→실행→rollback 가이드 스텁(전용 UI는 T-250), **작업** = job 목록·취소. 기존 컨트롤러/하위 패널 로직은 그대로 유지(회귀 최소)하고 탭만 추가. globals.css에 `.backups-shell/-pane/-guide/-next-action` 추가. vitest 단위테스트 3건(5탭+개요 가이드 렌더·백업 탭 전환·hot-swap 가이드). 프론트 type-check/lint/test(76)/build 통과. 의존 후속 탭(T-249~254)이 각 탭 내용을 채운다. (2026-06-16)
- [x] **T-264** — 복원 hot-swap 수동 rollback 실행 endpoint(A+B/Claude, 이슈 #229 = T-246 선행). T-241은 smoke 실패 시 자동 rollback까지만 했고, 성공한 swap을 나중에 **수동으로 되돌리는** 경로가 없어 T-246(rollback round-trip·"retention 종료 후 rollback 거절")을 막던 gap을 메웠다. `POST /v1/admin/restores/hot-swap-rollback`(`destructive_admin`)이 `execute_hot_swap_rollback`로 가드 순서(정확 `rollback_confirmation`(`ROLLBACK_HOT_SWAP <current> FROM <previous_alias>`) → 순수 `hot_swap_rollback_blockers`: 세 DB distinct·**previous_alias 존재(retention 가드: drop됐으면 거절)**·restore_database 이름 free → active `restore` maintenance window(confirmation 일치) → `HOT_SWAP` advisory lock(동시 fail-fast))를 통과해야만, `_execute_swap_with_undo`를 rollback 방향(current→restore, previous→current; 2번째 rename 실패 시 1번째 되돌림)으로 실행한다. engine pool refresh + post-rollback smoke 후 `ops.serving_releases`에 `release_kind=rollback` release(`record_hot_swap_rollback_release`, previous_release_id·rollback_target lineage) + audit 3종(started/failed/succeeded)을 기록한다. 순수 단위테스트 5건(rollback confirmation·distinct·retention-expired 거절·target 점유 거절·정상). client `execute_hot_swap_rollback` 추가. backend pytest(805)/ruff/mypy(137)/lint-imports KEPT/openapi --check 0·typegen 통과. 라이브 rollback·retention 거절·동시 fail-fast는 T-246 통합에서. (2026-06-16)
- [x] **T-244** — backup→restore round-trip live 통합 테스트(opt-in marker)(A+B/Claude). `run_backup_job`/`run_restore_job` 전체 흐름 통합 테스트가 없던 gap을 메웠다. `tests/integration/test_backup_restore_roundtrip.py`가 schema(SCHEMA/INDEX/MV) + 제어용 probe 테이블(3행)을 만든 source DB에서 `run_backup_job`→`.tar.zst`/manifest→new_database `run_restore_job`(pg_restore/analyze/smoke)→원본 vs 복원 **ROW_COUNT_OBJECTS 10개 dict 동등** + probe 행수/데이터 일치를 검증하고, target DB를 항상 drop한다. **opt-in**: `KTG_TEST_PG_DSN` 미설정 또는 backup 도구(pg_dump/pg_restore/tar/zstd) 미설치 시 `pytest.skip`(CI green 유지). 재사용 helper(`tests/integration/_backup_roundtrip.py`: `build_minimal_serving_schema`/`make_backup`/`restore_into_new_database`/`run_backup_restore_round_trip`/`create_database`/`drop_database`)는 **손상·중단 통합(T-245)의 fixture 토대**다. probe 테이블은 제약 많은 serving 테이블 대신 데이터 이동을 직접 증명한다. CI에서 1 skipped로 collect/green 확인, ruff/openapi drift 0(테스트 전용). 라이브 통과는 `KTG_TEST_PG_DSN`+도구 환경에서 검증. (2026-06-16)
- [x] **T-243** — 부분 손상 아카이브 best-effort 복구(A+B/Claude). `verify_internal_checksums`는 파일 하나만 깨져도 복원 전체를 중단해, 유일한 백업본의 일부 테이블만 손상돼도 전량 손실되던 위험을 메웠다. `RestoreCreateRequest.allow_partial=true`(기본 false, 회귀 0)일 때만 `run_restore_job`이 첫 실패 중단 대신 `collect_internal_checksum_failures`로 **손상 파일 전체**를 모으고, 순수 `partition_checksum_failures`로 분류한다 — `manifest.json`/`dump/toc.dat` 손상은 **하드 실패**(신뢰할 TOC 없음), `dump/<dumpId>.dat`(테이블 데이터)만 손상이면 스킵 가능. `pg_restore -l`(`capture_pg_restore_toc`)로 TOC를 읽어 순수 `build_partial_restore_uselist`가 손상 dumpId 엔트리만 `;`로 주석 처리한 `--use-list`를 만들고, `pg_restore --use-list`로 **멀쩡한 테이블만 복원**(손상 테이블은 스키마만 생성·데이터 비움)한다. 복원 로그 manifest `partial_restore` 블록에 스킵 dumpId/파일/엔트리/개수를 기록하고, T-233 row-count reconcile이 스킵 테이블을 행 불일치 warning으로 드러낸다. 순수 정책(`infra/partial_restore.py`) 단위테스트 8건(data_id 매핑·critical/skippable 분류·toc/manifest 하드실패·use-list 주석·블록 기록). `build_pg_restore_command`에 `use_list`, `build_pg_restore_list_command` 추가. `docs/t046-db-backup-restore.md` 비상 부분 복원 절(최후 수단 명시). backend pytest(798)/ruff/mypy(137)/lint-imports KEPT/openapi --check 0·typegen 통과. 실 손상 archive 주입 통합은 T-245(fault injection)에서. (2026-06-16)
- [x] **T-242** — restore-test/restore-drill 자동화 + runbook(A+B/Claude). '복원 가능한가'는 복원을 해봐야 안다 — 운영 serving DB를 건드리지 않고 백업 복원 가능성을 증명하는 `ktgctl backup restore-drill`을 추가했다(개인 서버 = 낮은 HW 신뢰성이라 정기 드릴이 백업 정책의 핵심). 1회 명령으로 throwaway DB `<base>_restoretest_<ts>`를 `CREATE DATABASE`→`new_database` 복원→reconcile(T-233 `compare_restore_against_manifest`)/smoke(`smoke_test_restore`)→**성공/실패 무관 throwaway DB drop**(`cleanup_orphan_restore_target` action=drop, best-effort `cleanup_ok` 보고)을 완주하고, PASS/FAIL·소요시간·archive 크기를 담은 결과 artifact(JSON, `--output`)를 남기며 **FAIL 시 exit 1**(reconcile 불일치/smoke 실패/복원 실패). 가드: throwaway 이름이 현재 serving DB와 같으면 거부(`guard_drill_target`), 항상 `new_database`(`replace_current` 금지). 순수 정책(`infra/restore_drill.py`) `restore_drill_target_name`(63자 절단)·`guard_drill_target`·`classify_drill_outcome` 단위테스트 6건. client `run_restore_drill` 추가. `docs/runbooks/restore-drill-runbook.md`(주기·디스크 점검·실패 알림·수동 정리). API 미노출이라 openapi drift 0. backend pytest(790)/ruff/mypy(136)/lint-imports KEPT 통과. 라이브 restore→drop round-trip은 T-244 통합에서 검증. (2026-06-16)
- [x] **T-241** — 복원 hot-swap 실행 endpoint(A+B/Claude). ADR-036/T-058이 plan/preflight까지만(`t058:217`) 구현했던 것을 실제 실행으로 확장했다. `POST /v1/admin/restores/hot-swap`(`destructive_admin` 필요)이 `infra/hotswap.execute_restore_hot_swap`로 **가드 순서**(plan blockers → 정확 typed confirmation → active `restore` maintenance window(confirmation 일치) → PG major/PostGIS major.minor 호환(`restore_version_mismatch_blocker` 재사용, mismatch hard-fail·`allow_version_mismatch` 우회) → `HOT_SWAP` advisory lock)를 모두 통과해야만 `ALTER DATABASE RENAME` 2-step(current→previous_alias, restore→current)을 수행한다. 동시 두번째 호출은 lock으로 **fail-fast(409)**. rename은 maintenance(postgres) AUTOCOMMIT 연결에서 실행하고, **2번째 rename 실패 시 1번째를 되돌려**(previous→current) DB 누락을 막는다. 성공 후 app engine pool을 `dispose`로 refresh하고 post-swap smoke(`smoke_test_restore`)를 실행, **smoke 실패 시 자동 rollback**(reverse rename)으로 원본 서빙 DB를 복구한다. `ops.serving_releases`에 active restore release(`record_hot_swap_release`, previous_release_id lineage·previous_alias/pre_swap_release_id를 notes/metadata에 보존)와 audit 4종(started/succeeded/failed/rolled_back)을 기록한다. 순수 단위테스트 5건(정확 confirmation gate·forward swap SQL 순서·rollback이 swap의 역·rollback이 원래 이름 복구·restore DB 부재 blocker). backend pytest(784)/ruff/mypy(135)/lint-imports KEPT/openapi --check 0·typegen 통과. 실 rename·동시 fail-fast·smoke 실패 자동 rollback·lineage end-to-end는 round-trip 통합(T-244)+hot-swap 통합(T-246)에서 검증한다. (2026-06-16)
- [x] **T-132** — C11 guarded 후보 검증 harness 확장. `scripts/run_t132_c11_guarded_policy_validation.py`를 추가해 T-131 정책을 threshold flag로 반복 검증하고, sample CSV/GeoJSON, 결정적 `summary.json`, `coord_source_detail="c11_bundle_guarded"`, cleanup 검증을 산출하게 했다. T-213 r3 DB live 실행에서 `guarded_centroid_c4_50_c6_c7_move_500`은 후보 3,482,270건, candidate C4/C6/C7 오류 0건, p99 이동 64.981m, max 495.345m, 500m 초과 0건을 재현했다. 100m 초과 이동 10,099건 warning이 남아 active serving promotion은 계속 금지한다. Artifact는 `F:\dev\geodata\t132-c11-guarded-policy-validation\20260616-r1\`, 상세는 `docs/t132-c11-guarded-policy-validation.md`. 실행 후 `_ktg_t125_*`/`_ktg_t131_c11_policy_features` cleanup `passed=true`를 확인했다. (2026-06-16)
- [x] **T-239** — 스케줄 백업 due-check 트리거(A+B/Claude). 수동 백업만 있어 운영자가 잊으면 백업이 끊기던 gap을 메웠다(개인 서버 = 낮은 HW 신뢰성). 외부 cron이 호출하는 멱등 `POST /v1/admin/backups/scheduled/run-due`가 `backup_schedule_enabled`이고 `backup_schedule_interval_hours`가 마지막 스케줄 실행 후 경과했을 때만 `retention_class='scheduled'` 백업을 **정확히 1건** enqueue한다(미경과/비활성/진행중이면 no-op). decide+enqueue 임계구역은 신규 `BACKUP_SCHEDULE` advisory lock으로 직렬화해 동시 호출 중복 enqueue를 막고, lock 점유 시 `skipped_locked=true`(여전히 200)로 응답한다. 순수 정책 `decide_scheduled_backup`(`infra/backup_schedule.py`)은 disabled→in_progress→never-run(due_initial)→interval 경과 순으로 판정하며, enqueue→worker-start 윈도(아티팩트 미생성 구간)는 `load_jobs`의 active(queued/running) 스케줄 db_backup 조회로 닫는다. `run_backup_job`이 insert 시점에 `req.retention_class`를 기록(creating 상태부터 식별)하고 finalize에서도 유지해, T-230 janitor가 scheduled 백업을 keep_min 존중하며 만료한다(pinned 아님). `BackupCreateRequest.retention_class`(default/scheduled/pinned), settings 2개, `GET .../scheduled/status`(last/next_due/keep_min/due/in_progress), client `scheduled_backup_status` 추가. 순수 정책 단위테스트 8건(disabled/never-run/in-progress/within·exact·past interval/echo/payload tagging). backend pytest(767)/ruff/mypy(135)/lint-imports KEPT/openapi --check 0·typegen 통과. 실 enqueue·동시호출 통합은 round-trip 통합(T-244)과 함께. (2026-06-16)
- [x] **T-240** — 백업 카탈로그 조회 고도화(A+B/Claude). `GET /v1/admin/backups` 목록이 manifest 안에 있는 재현성 정보를 노출하지 않아 운영자가 카탈로그에서 source-set 기준월·인벤토리 상태를 알 수 없던 gap을 메웠다. 순수 helper `backup_catalog_summary(manifest)`(`api/routers/admin.py`)가 manifest의 `source_set.yyyymm_by_kind`/`mixed_yyyymm`와 `source_inventory_verification.ok`(T-237 산출)를 방어적으로 추출해 `BackupArtifact`에 **`source_set_yyyymm`/`source_set_mixed`/`source_inventory_ok`**로 노출한다(legacy/skipped/누락 manifest는 전부 `None`으로 degrade). `expires_at`/`retention_class`는 이미 OpsArtifact(T-229)에서 상속, `copy_count`/on-demand `verified` 상태는 T-236/T-231이 아직 persist하지 않아 후속(필요 시 별도 task)으로 분리했다. `list_backups`에 `expiring_within_days`(>=0) 필터를 추가해 만료 임박 백업만 조회한다(Python-side `expires_at <= now + days`, read-only). 순수 helper 단위테스트 4건(추출/ok=False/skipped=None/누락 graceful). backend pytest/ruff/mypy/lint-imports KEPT/openapi --check 0·typegen 통과. (2026-06-16)
- [x] **T-237** — 일관 스냅샷 백업 profile(A+B/Claude). pg_dump artifact만으로는 재현성이 부족하다(`backup-restore-source-inventory.md`)는 점을 메워, `build_backup_manifest`에 재현성 context 두 블록을 추가했다. ① **`source_inventory_verification`**: active match set의 RustFS object를 `head_object`로 확인해 순수 `summarize_source_inventory`(`_iter_match_set_files`로 nested block에서 file 추출, presence + size 비교 → ok/missing/size_mismatch)로 요약. ② **`active_serving`**: `build_active_serving_summary`가 active serving_release_id/dataset_snapshot_id/source_match_set_id를 요약. 둘 다 **best-effort**(RustFS 비활성·active match set 없음·쿼리 실패 시 `skipped`/`None`으로 degrade해 백업은 항상 성공)이고 **secret 원문은 기록 안 함**(`secret_included=false` 가드). 순수 helper 단위테스트 5건(전부 일치 ok/missing flag/size_mismatch flag/secret 미포함/nested walk). backend pytest/ruff/mypy/lint-imports KEPT/openapi --check 0 통과. RustFS HEAD 실연동·release 요약은 backup round-trip 통합(T-244)에서. (2026-06-16)
- [x] **T-236** — 외부/원격 대상 백업 안전 복사(A+B/Claude). 백업이 같은 디스크에만 있으면 디스크 사망 시 동반 소실(3-2-1 위배)이라, 기존 archive를 추가 대상으로 복사하는 비파괴 경로를 추가했다. `copy_backup_artifact`가 source를 `resolve_existing_archive_path`로 확인하고 대상을 `backup_copy_targets` allowlist(미설정 시 `backup_allowed_dirs` 재사용) 하위로만 허용(`resolve_backup_copy_target`, path-escape 거절·source==dest 거절·기존 파일 보호), `asyncio.to_thread(shutil.copyfile)`로 streaming 복사 후 **대상 sha256을 source와 재대조(불일치 시 대상 삭제+오류)**, 0600 권한 유지. RustFS/S3는 범위 밖. 표면: `POST /v1/admin/backups/{id}/copy`(`BackupCopyRequest`→`BackupCopyResult`, audit `db_backup.copy`), `client.copy_backup`, `ktgctl backup copy <id> <target_dir>`. settings `backup_copy_targets` 추가. 단위테스트 4건(복사+검증+0600/allowlist 밖 거절/손상 복사 monkeypatch 정리/copy_targets fallback). backend pytest/ruff/mypy/lint-imports KEPT/openapi --check 0·typegen 통과. (2026-06-16)
- [x] **T-235** — 복원 취소/실패 시 target DB 정리 정책(A+B/Claude). `t046:504` 미구현 항목. `run_restore_job`이 new_database 모드에서 `ensure_target_database_empty` 통과 시 `job_owns_target=True`로 표시하고, 취소(`CancelledError`)/실패 시 `_cleanup_restore_target_on_failure`로 정리한다. 순수 정책 `restore_target_cleanup_action`은 **replace_current면 항상 None(라이브 서빙 DB 절대 자동 정리 금지)**, job이 만든 빈 DB만 정책(quarantine|drop|keep, 기본 quarantine)에 따라 처리. `cleanup_orphan_restore_target`은 maintenance(postgres) AUTOCOMMIT 연결에서 `pg_terminate_backend` 후 `DROP DATABASE`/`ALTER DATABASE RENAME`을 수행하고 결과를 `db_restore.target_cleanup` audit에 기록(정리 실패는 원래 오류를 가리지 않게 best-effort suppress). settings `restore_failed_target_cleanup` 추가. 순수 정책 단위테스트 5건(replace_current 보호/unowned 무처리/quarantine·drop/keep·unknown). backend pytest/ruff/mypy/lint-imports KEPT/openapi --check 0 통과. 실 drop/rename·외부 비빈 DB 무변경 통합은 T-245. (2026-06-16)
- [x] **T-233** — 복원 후 row_count 대조·정합성 reconcile(A+B/Claude). restore가 ANALYZE+smoke만 하고 manifest 대조를 안 하던(`t046:438` 권장 미구현) silent partial restore 위험을 메웠다. `infra/restore_reconcile.py`의 순수 `diff_restore_row_counts`(ROW_COUNT_OBJECTS 10개 object별 expected/actual/match, legacy=unknown은 비-mismatch)와 `compare_restore_against_manifest`(MV non-empty/parity·`tl_sppn_makarea`·`pt_source` 분포·`source_set` yyyymm까지 수집)를 추가하고, `run_restore_job`이 `run_row_count_check`(기본 true) 시 호출해 결과를 restore-log manifest `row_count_verification`에 기록한다(불일치=warning, legacy/MV 부재 graceful). 순수 diff 단위테스트 5건(전부 일치/1건 불일치 FAIL/actual 결측=0 FAIL/unknown expected 비-flag/None graceful). backend pytest/ruff/mypy/lint-imports KEPT/openapi --check 0·typegen 통과. 실 복원 DB reconcile(row 1건 삭제 주입 FAIL)은 T-244 통합. (2026-06-16)
- [x] **T-234** — 복원 PostgreSQL/PostGIS major version mismatch hard-fail 가드(A+B/Claude). `t046:505` 미구현 항목. `run_restore_job`이 dump-dir 확인 직후(pg_restore 전) target cluster 버전을 조회해 `restore_version_mismatch_blocker`(T-232 `check_restore_version_compatibility` 재사용)로 manifest vs target의 PostgreSQL major·PostGIS major.minor 불일치를 검사하고, 불일치 시 기본 `InvalidInputError`로 차단한다. `allow_version_mismatch`(요청) 또는 `KTG_RESTORE_ALLOW_VERSION_MISMATCH`(설정)로 명시 우회, PostgreSQL minor patch(16.3 vs 16.4)는 허용. T-232 dry-run도 같은 정책으로 mismatch를 (우회 미설정 시) blocker로 보고하도록 정렬. `RestoreCreateRequest.allow_version_mismatch`·settings 추가. 가드 단위테스트 3건(major 차단/우회 허용/minor·동일 통과). backend pytest(11)/ruff/mypy/lint-imports KEPT/openapi --check 0·typegen 통과. 실 major-mismatch DB 차단 통합은 T-246. (2026-06-16)
- [x] **T-130** — C11 C4/C6/C7 회귀 샘플 원인 분석. C4 over500 68건은 candidate regression 52건, shared 16건으로 분리됐다. C6 candidate error 3,635건 중 candidate regression은 2,834건이고, 이 중 2,827건은 baseline 출입구가 없어 기존 C6 평가 대상이 아니던 row가 C11 후보로 새로 평가된 결과다. C7 candidate error 9,896건 중 candidate regression은 3,087건이고, 이 중 3,077건도 baseline 출입구 결측 row다. Artifact는 `F:\dev\geodata\t130-c11-regression-root-cause\20260616-r1\`, 상세는 `docs/t130-c11-regression-root-cause.md`. Windows Python cp949 GitHub JSON 디코딩 실패와 `gh pr merge` repo 생략 실패 패턴은 `docs/runbooks/agent-failure-patterns.md`에 문서화했다. (2026-06-16)
- [x] **T-232** — 복원 dry-run(preflight 전용, A+B/Claude). 실제 pg_restore 없이 복원 가능성을 미리 판정한다. `run_restore_dry_run`이 archive 해석+sha256(`verify_archive_checksum`), 임시 extract 후 내부 `checksums.sha256`+`manifest.json` 필수필드, target 복원성(new_database=빈 DB 확인/replace_current=현재 DB 일치), 버전 호환(`check_restore_version_compatibility`: PostgreSQL major·PostGIS major.minor 불일치)을 검사해 `can_restore`+`blockers`+`warnings`를 반환한다(extract temp는 finally 정리, **pg_restore 미실행·target 무변경**). 버전 헬퍼는 T-234 hard-fail 가드와 공유. 표면: `POST /v1/admin/restores/dry-run`(`RestoreCreateRequest`→`RestoreDryRunResult`, audit `db_restore.dry_run`), `client.restore_dry_run`. 버전 헬퍼 단위테스트 8건(동일/PG minor 허용/PG major·PostGIS major.minor 불일치/patch 허용/None/파서). backend pytest/ruff/mypy/lint-imports KEPT/openapi --check 0·typegen 통과. 전체 dry-run(실 archive+DB) 통합은 T-244. (2026-06-16)
- [x] **T-231** — 백업 무결성 온디맨드 검증(quick/deep, A+B/Claude). checksum 검증이 restore 경로 안에서만 일어나 silent corruption(bit rot)을 복원 전 알 수 없던 문제를 메웠다. `verify_backup_artifact(artifact, settings, mode)`(`infra/backup.py`)가 비파괴로 archive sha256 재대조(quick) + 내부 `checksums.sha256` 대조·`manifest.json` 필수필드(database/backup/row_counts) 확인(deep, 임시 extract 후 정리)을 수행하고, **손상을 예외가 아니라 구조화 결과(`ok=False`+`errors`)로 반환**한다. 표면: `POST /v1/admin/backups/{id}/verify`(`BackupVerifyRequest`→`BackupVerifyResult`, audit `db_backup.verify`), `client.verify_backup`, `ktgctl backup verify <id> [--deep]`. quick-mode 단위테스트 5건(sha256 일치/불일치 구조화/storage_uri 없음/archive 없음/sha256 미기록=unknown). deep-mode의 손상 archive 검출은 T-245 fault-injection 통합에서. backend pytest/ruff/mypy/lint-imports KEPT/openapi --check 0·typegen 통과. (2026-06-16)
- [x] **T-230** — 만료 백업 보존정책 janitor(A+B/Claude). T-229가 채운 `expires_at`을 소비하는 백업 전용 retention janitor를 추가했다. `infra/backup_janitor.py`의 순수 정책 `select_expired_backups`(최신 `keep_min_count` 보호·`pinned` 보호·`expires_at≤now`만 eligible)와 `run_backup_retention_janitor`(`BACKUP_JANITOR` advisory lock으로 직렬화, eligible 백업 archive unlink + `state='expired'` 전이 + `db_backup.expire` audit, 실패 격리). `--dry-run`은 파일 미변경·대상만 보고, lock 점유 시 `skipped_locked`. 표면: `POST /v1/admin/backups/janitor/run`(`BackupRetentionRunRequest`→`BackupRetentionResult`), `client.run_backup_retention_janitor`, `ktgctl backup janitor [--dry-run] [--keep-min N]`. settings `backup_retention_keep_min`(기본 3), 백업본은 재생성 가능하므로 파일 정리 기본 허용(ADR-052와 별개). 정책 단위테스트 5건(만료/pinned/keep_min 0·초과/미만료). backend pytest/ruff/mypy/lint-imports KEPT/openapi --check 0·typegen 통과. (2026-06-16)
- [x] **T-229** — 백업 artifact expires_at·retention_class 기록(A+B/Claude). `admin_repo.update_artifact`(`admin_repo.py:682`)에 `expires_at`/`retention_class` 파라미터가 없어 모든 백업 artifact의 expires_at이 NULL로 남던 비대칭(insert는 지원)을 메웠다. `run_backup_job` 성공 finalize가 `artifact_expires_at(settings, req.retention_days)`(= finalize 시각 + retention_days, 미지정 시 `backup_artifact_ttl_days`=30)와 `retention_class='default'`(`DEFAULT_BACKUP_RETENTION_CLASS`)를 기록한다. 이로써 `ops.artifacts` expired 카운트와 T-230 보존 janitor가 동작할 근거가 생긴다. `artifact_expires_at` 단위테스트 4건. DB-level 검증(만료 카운트)은 round-trip 통합(T-244)에서. backend pytest/ruff/mypy/lint-imports KEPT 통과. (2026-06-16)
- [x] **T-228** — 백업 preflight 디스크 여유 공간 사전 추정 가드(fail-fast, A+B/Claude). `run_backup_job`이 dump 시작 전(디렉터리 생성 전)에 `pg_database_size × backup_space_safety_factor(기본 1.3)`로 temp(dump)·destination(archive) 여유를 `estimate_backup_space_requirement`(`shutil.disk_usage`)로 추정하고, 부족하면 `InvalidInputError`로 fail-fast한다. temp·destination 동일 파일시스템이면 dump+archive 동시 점유를 합산. `KTG_BACKUP_REQUIRE_FREE_SPACE_CHECK=false`로 우회. settings에 `backup_space_safety_factor`/`backup_require_free_space_check` 추가. mock `disk_usage` 단위테스트 6건(추정·동일/다른 FS·zero·ancestor·defaults), `t046` 미구현 항목 갱신. backend pytest/ruff/mypy/lint-imports/openapi 0-drift 통과. (2026-06-16)
- [x] **T-223** — source-files e2e 교차흐름·스모크 상위 spec(Agent B). 기존 `/admin/source-files` Playwright spec(T-209/T-184, page.route 목킹)에 ① serving_usage 분류+현재 서빙 포함/미포함 구분(T-221/T-224: roadname=활용 중+현재 서빙 포함, epost=별도 기능 후보+현재 서빙 미포함+"등록됨 ≠ 활용 중") ② 6개 탭 교차 흐름 smoke(탭 선택 상태 유지)를 추가하고, 카탈로그 목킹에 serving_usage를 반영했다. 세트명 list+상세 중복으로 인한 strict-mode 다중매치는 `.first()`로 한정. **Windows Playwright chromium 8 + firefox 8 통과**(로컬; e2e는 CI 게이트 아님). 단계별 상세 e2e는 T-259~T-263. (2026-06-16)
- [x] **T-224** — 파일 적재 UX 고도화(Agent B). T-221 serving_usage 분류 위에, UploadTab 각 카드에 활성 매칭 세트 기준 **동적 "현재 서빙 포함/미포함"** 배지(active match set의 non-omitted item cross-reference, `activeServingCategorySet`)와 "등록해도 활성화 전에는 서빙 미반영(등록됨 ≠ 활용 중)" 강조 안내를 추가했다. 기준월 입력·기대 멤버·serving_usage 금지선 note는 기존/T-221에서 제공. 프론트 type-check/lint/vitest(73)/build 통과. 남은 UX polish(카테고리 wizard·drag-and-drop validation preview·예상 DB 입력 영향 카드)는 후속 이슈 #201로 분리. (2026-06-16)
- [x] **T-221** — T-125 적재 변경점 Admin UI 반영(Agent B). T-220 감사가 찾은 백엔드 데이터 gap을 메웠다 — ADR-054 5분류 `serving_usage`(serving_core/validation_only/typed_feature_candidate/separate_feature_candidate/promotion_blocked_no_go)를 `SERVING_USAGE_BY_CODE` 단일 출처로 정의해 `SourceFileCategoryInfo`·카탈로그 API·client에 노출(openapi/typegen 재생성). UI는 UploadTab 카드에 serving_usage 배지(serving_core만 녹색, no-go는 red, 나머지 amber — `StatusBadge` tone 추가)와 ADR-054 금지선 note(국가지점번호=core.sppn 계산값, C11=T-125 no-go, 민원행정기관=대표좌표 대체 금지 등)를 노출하고, `구성 역할`을 별도 표기했다. 매칭/목록/현재구성 3탭의 `{item.role}` enum 원문을 `sourceRoleLabel`로 변환했다. `severityClass`를 비-string에 robust하게 보강. 백엔드 pytest/ruff/mypy/lint-imports, 프론트 type-check/lint/vitest(72)/build 통과. **잔여**: 업로드 그룹별 동적 "active serving 포함/미포함" 컬럼은 T-224(파일 적재 UX)로 위임. (2026-06-16)
- [x] **T-220** — 실제 활용 파일 ↔ Admin UI 정합성 감사(Agent B). 다중 에이전트 grounding 감사(UI 라벨링/백엔드 카탈로그·DTO/ADR-054)로 `/admin/source-files`가 source의 serving 활용도를 오해시키는지 점검했다. **verdict: 오해 가능(NEEDS FIX → T-221)**. 근본 원인은 백엔드 데이터 gap — `SourceFileCategoryInfo`에 serving_usage/promotion_status 필드가 없고 카탈로그 `role`이 active match set과 무관한 정적값(`admin.py:259-272`), 역할 배지가 전부 녹색(`severityClass`), C11 T-125 no-go·국가지점번호 좌표=`core.sppn` 계산값·`roadaddr_entrance` 조건부 fallback이 어디에도 안 보임. H 2건(C11 no-go 미표시, 민원행정기관 '보강' 오해), M 4건, L 3건. source별 분류표·백엔드 gap·T-221 핸드오프 8항목·응답 구조 snapshot을 `docs/t220-admin-ui-source-usage-audit.md`에 정리. (2026-06-16)
- [x] **T-129** — C11 100m 초과 outlier 분류 및 원인 태깅. T-213 r3 DB와 T-125 C11 후보 기준으로 14,433건 전체를 자동 태깅했다. primary tag는 `candidate_coordinate_error=13,000`, `current_representative_error=899`, `source_month_drift_possible=287`, `key_mismatch=210`, `crs_or_source_coordinate_error=33`, `manual_review=4`다. 후보 202604와 텍스트 202605 기준월 차이는 전체 row의 secondary tag로 보존했고, 공간/key 신호와 결합될 때만 primary 원인으로 승격했다. Artifact는 `F:\dev\geodata\t129-c11-outlier-triage\20260616-r1\`, 상세는 `docs/t129-c11-outlier-triage.md`. (2026-06-16)
- [x] **T-128** — optional 원천 사용·미사용 최종 판정. PR #193/#194의 Claude Code clean-slate v2 분석을 반영하고, 두 PR의 comment/review/thread가 0건임을 확인했다. 최종 문서 `docs/optional-source-usage-decision.md`를 추가해 국가지점번호 좌표는 `core.sppn` 계산값으로 활용, `TL_SPPN_MAKAREA`는 context 유지, `도로명주소 건물 도형` C11 출입구 blanket 승격은 T-125 no-go로 보류, `상세주소DB`/`건물군 내 상세주소 동 도형`은 상세주소 typed feature 후보, `주소DB`/`건물DB`/`민원행정기관전자지도`/국가지점번호 grid·center는 검증·별도 기능 후보로 확정했다. ADR-054를 accepted로 추가하고 기존 검토 문서는 최종 판정 문서를 우선 참조하게 했다. (2026-06-15)
- [x] **T-125** — C11 serving 편입 승인 전 사전 검증. T-213 r3 DB(`kor_travel_geo_t213_20260615_r3`)에서 `roadaddr_building_shape_bundle` C11 후보를 staging으로 만들고 기존 `mv_geocode_target` 대표점과 비교했다. Coverage는 matched 6,404,009건, current-only 15,786건, candidate-only 2,156건이다. 거리 impact는 p50 `2.348m`, p95 `22.801m`, p99 `54.283m`, 100m 초과 14,433건이라 ADR-051 초안 임계값을 넘었다. C3 결측은 3,513,854건에서 15,786건으로 개선됐지만 C4 over500 16→68, C6 ERROR 803→3,635, C7 ERROR 6,815→9,896으로 악화되어 gate는 `blocked / no-go`다. Artifact는 `F:\dev\geodata\t125-c11-serving-preflight\20260615-r2\`, 상세는 `docs/t125-c11-serving-preflight-result.md`. ADR-051은 proposed 유지, T-119는 계속 보류. (2026-06-15)
- [x] **T-218** — T-215 acceptance 독립 재실행(Agent B). PR #185 접속 정보로 live T-213 r3 DB(`kor_travel_geo_t213_20260615_r3`)에 붙어 T-215 phase ② 최종 검증 acceptance를 read-only로 재현했다. Preflight(`mv_geocode_target`=`mv_geocode_text_search`=6,419,795, `tl_sppn_makarea`=24,204, active release `54e17e80…`, custom match set `0c7d7ee7…` core 6+augment 8)는 T-215/T-216 baseline과 일치하고, C1~C10(`run_all_cases`)은 `severity_max=ERROR`이며 각 case count가 T-215(#183)와 byte-identical(C1 33,897 / C2 32,496 / C3 3,513,854 / C4 3,416 / C5 202 / C6 803 / C7 6,815 / C8 24,483 / C9 0 / C10 7)이다. v1/v2 smoke 7종은 전부 200/`OK`(v1 reverse 첫 후보 `경기도 용인시 수지구 성복1로 35` round-trip 일치)이고, C11~C17은 match set 구조(augment 8 category)로 runnable을 재확인했다(전체 run-validation은 공유 baseline write 회피 위해 T-216 #187 결과 인용). 성능(SQL c64)은 T-217에서 별도 무회귀 확인. 상세: `docs/t218-t215-acceptance-rerun.md`. (2026-06-15)
- [x] **T-217** — T-214 SQL benchmark 독립 재실행(Agent B). PR #185 접속 정보로 live T-213 r3 DB(`kor_travel_geo_t213_20260615_r3`, mv 6,419,795 식별성 검증)에 하네스 TCP 접속을 확인하고, `benchmark_query_performance.py`를 T-214 동일 설정(cases-per-group=100, iterations=3, warmup=1, concurrency 1/4/16/64, pool 20/64, statement_timeout 5s)으로 read-only 재측정했다. query group 8종(Q1~Q8), total error 0, worst c64 p95 `Q4_SEARCH/search_fuzzy=268.370ms`로 T-214(`245.895ms`)~T-215(`308.617ms`) band 내·무회귀를 독립 확인했다. REST는 T-216(#187, `415.022ms`≤`534.031ms`)에서 수용 완료라 재실행 생략, MV swap/RustFS reconcile은 공유 baseline DB write·RustFS 비활성으로 제외했다. 상세: `docs/t217-t214-sql-rerun.md`. (2026-06-15)
- [x] **T-207** — epost 수동 server-fetch(pobox/bulk) — `/v1/admin/source-files/epost-fetch`와 업로드 탭 `epost 받기` 버튼을 추가했다. 서버가 epost ZIP을 내려받아 사서함/다량배달처 텍스트 파일을 찾고, T-120 검증 모듈로 검증한 뒤 RustFS `single_file` source registry에 등록하고 `pobox_load`/`bulk_load` job을 enqueue한다. fetch 실패/ZIP 구조 불일치/기준월 mismatch는 upload session failed state와 warning payload로 남기며, 자동/스케줄 다운로드와 핵심 rebuild 편입은 범위 밖으로 유지한다. 상세: `docs/t207-epost-server-fetch.md`. (2026-06-15)
- [x] **T-106** — v1 vworld geocoding/reverse 호환 재점검·코드 반영. ADR-053으로 호환 수준을 "REST v1 geocode/reverse의 VWorld HTTP envelope/key/대소문자 호환 + `x_extension` 유지"로 확정했다. `/v1/address/geocode`와 `/v1/address/reverse` 정상 응답은 `{"response": ...}`로 감싸고 `service.name=address`, `operation=getCoord/getAddress`, 응답 `type` 대문자 직렬화, geocode `simple`/`refine` 생략 규칙, reverse `simple` 파라미터, VWorld식 `error.level/code/text` 요청 검증 에러를 반영했다. OpenAPI와 UI 생성 타입을 갱신하고 DB 없는 v1 HTTP 회귀 테스트를 추가했다. (2026-06-15)
- [x] **T-216/T-126** — phase ② live acceptance. RustFS endpoint/bucket 접근을 확인한 뒤 T-213 기준 DB `kor_travel_geo_t213_20260615_r3`에서 optional source 8개 category/40개 archive를 source registry에 등록했다. base source match set `a0c2d514-a91d-44c4-bdb6-0bc4771ae61a`에 optional group을 더한 custom source match set `0c7d7ee7-75bf-4a1e-ae0b-015485e73656`으로 C11~C17 run-validation을 실행했고 `runnable=7`, `skipped=0`, `failed=0`이다. REST c64 동일 표본 425 case 재측정은 error 0, worst p95 `Q4_SEARCH/search_hint=415.022ms`로 T-214 기준 `534.031ms` 이하라 수용했다. 공급자 원본 SHP 파일명 token에서 layer명을 추출하도록 `source_member_scan`도 보강했다. Artifact는 `F:\dev\geodata\t216-acceptance\20260615-r2\`, 상세는 `docs/t216-live-acceptance.md`. (2026-06-15)
- [x] **T-215** — phase ② 튜닝·최종 검증 평가. T-213 r3 전용 baseline(`kor_travel_geo_t213_20260615_r3`, serving release `54e17e80-312e-46da-a58f-d8b10be37c85`)에서 preflight, C1~C10 재실행, C11~C17 run-validation, v1/v2 geocode/search/reverse/zipcode smoke, SQL/REST c64 재측정을 수행했다. Preflight와 v1/v2 smoke는 통과했지만 C1~C10은 known data-quality 상태로 `severity_max=ERROR`이고, C11~C17은 현 serving match set에 보강 원천이 없어 7건 모두 `skipped`다. SQL c64 error는 0건, worst p95는 `Q4_SEARCH/search_fuzzy=308.617ms`다. REST c64 sample은 error 0건이지만 pool `20/64`에서도 worst p95가 `Q3_FUZZY_GEOCODE/geocode_fuzzy_hint=3631.900ms`로 T-214보다 크게 악화되어 성능 수용은 T-126으로 분리했다. Artifact는 `F:\dev\geodata\t215-acceptance\20260615-r1\`, 상세는 `docs/t215-phase2-final-acceptance.md`. (2026-06-15)
- [x] **T-209** — Admin UI `/admin/source-files`. 5탭(업로드·목록·매칭·reconcile·현재 구성) + 동적 검증 케이스 탭, category 카드·multipart progress·재개 목록·409 dialog, integrity_alert, 현재 구성 탭 T-208 파생 표시(`restored_from_backup`/`source_file_unavailable`/`알수없음`/`추정`), reconcile 탭 T-212 "정리 대상" 일괄 hard-delete + capacity over-threshold 경고, 업로드 탭 epost 받기(T-207) 버튼·라이브 SSE 진행률(`source_upload.progress` EventSource + polling fallback)·인라인 에러·per-card pending, full-prefix rename(api.gen.ts), 프론트 단위 테스트 + Playwright e2e(`tests/e2e/source-files.spec.ts`, chromium/firefox 통과). PR #156/#167/#170/#176 + e2e. (2026-06-15)
- [x] **T-214** — phase ② 성능평가·벤치. T-213 r3 전용 baseline(`kor_travel_geo_t213_20260615_r3`, RustFS `kor-travel-geo/t213/20260615-rerun3`, serving release `54e17e80-312e-46da-a58f-d8b10be37c85`)을 preflight로 확인한 뒤 full-load/rebuild-db 로그, T-047 SQL benchmark, REST API benchmark, T-035 MV refresh/swap benchmark, source registry deep rehash/multipart synthetic benchmark, RustFS quick/deep reconcile을 실행했다. SQL/REST benchmark error는 0건이고, SQL c64 worst p95는 `Q4_SEARCH/search_fuzzy=245.895ms`, REST c64 worst p95는 `Q4_SEARCH/search_fuzzy=534.031ms`다. MV는 `concurrent=126.414s`, `swap-rerun=340.128s`이며 row count는 유지됐다. Reconcile은 등록 DB file missing 없이 prefix orphan object warning 2건(`object_missing_db`)만 남겼다. Artifact는 `F:\dev\geodata\t214-benchmark\20260615-r3\`, 상세는 `docs/t214-phase2-performance-benchmark.md`. (2026-06-15)
- [x] **T-213** — phase ② 전국 라이브데이터 로딩. `scripts/run_t213_live_pipeline.py`를 추가해 전국 실 원천 archive 6종을 RustFS upload/register → source match set validate/activate → rebuild-db 경로로 실행했다. `source_match_set_id=6eb2b07b-f34f-460a-91ab-a5847a1e979e` 기준 source load 6개 job은 모두 성공했고, post-load recovery로 consistency report `consistency_7238f3fb50e347ccb8b3c6808402e656`와 `mv_refresh`를 완료해 active serving release `96e60a10-695c-4a45-ad26-91422eb2f855`를 생성했다. 최종 row count는 `mv_geocode_target=6,419,795`, `mv_geocode_text_search=6,419,795`, `tl_sppn_makarea=24,204`다. 실행 중 발견한 batch consistency timeout, fresh rebuild DB의 MV 없는 sample 보강, 전자지도 staging parent 처리, `registered` upload session terminal state 누락을 보강했다. 초기 batch root는 실패 이력을 남기지만 active release와 snapshot FK는 정상이다. 상세: `docs/t213-phase2-live-loading.md`. (2026-06-15)
- [x] **T-212** — RustFS 원천 archive 보존·정리 정책(ADR-052) + 관리 표면. 등록 archive 자동 삭제 금지 원칙 하에 `destructive_admin` typed-confirmation(`HARD-DELETE-SOURCES`) 기반 수동 일괄 hard-delete(`POST /v1/admin/source-files/bulk-hard-delete`: active-정본 guard + manifest/ack 게이트 + `source.hard_delete` audit + `kor_travel_geo_source_hard_deletes_total` metric)와 capacity retention recommendation을 구현하고, reconcile 탭 "정리 대상" 일괄 삭제 다이얼로그 + capacity over-threshold 경고(retention recommendation UI 노출) + 구조화된 삭제 결과 요약을 UI에 추가했다. bulk restore·archive tier 전환은 ADR-052에서 명시적 범위 밖. PR #158(백엔드)/#167(다이얼로그)/#170(UI 경고). (2026-06-14)
- [x] **T-211** — source registry 관측성(metric/용량). upload session state·janitor abort/`registration_expired` 전이·reconcile issue_type·저장소 용량(category별 object/byte·30일 증가량·quarantined/soft_deleted/미등록) prometheus gauge/counter를 추가하고, source-files admin UI에 용량/이슈 요약 카드를 노출했다. PR #157. (2026-06-14)
- [x] **T-208** — backup/restore manifest + restored_from_backup. backup manifest에 source_match_set block을 넣고, restore 후 `restored_from_backup` stub lifecycle(두 상태머신 분리, hash 산출 후 M-A 옵션2 revalidatable)과 restore entrypoint별 source 검증 매트릭스(pg_restore / ADR-036 rename hot-swap 직후 quick reconcile)를 구현했다. PR #154. (2026-06-14)
- [x] **T-206** — consistency case registry 정식화 + C11~C17 + dynamic UI. `consistency_case_definitions/inputs` seed, `GET /v1/admin/consistency/case-definitions`, run-validation(사용 직전 무결성 게이트·failed vs skipped·`validator_version` 변경 시 재검증 표시), UI 동적 case tab(C1~C10 하드코딩 제거)을 구현했다. PR #153. (2026-06-14)
- [x] **T-205** — match set builder + rebuild bridge. match set CRUD/validate(active validate-in-place로 `integrity_alert` 해제 포함)/activate atomic swap(advisory lock, 외부 관찰 active gap 금지)/retire, `source_set_hash`, invalid·revalidatable 복구, rebuild-db(무결성 게이트·forced_promotion audit·source integrity 우회 불가), `dataset_snapshots.source_match_set_id` FK·rollback swap. PR #151(a)/#152(b). (2026-06-14)
- [x] **T-204** — RustFS reconciliation. quick/deep(+경과 강제/rolling deep), 12 issue_type, resolve(read-after-write·restore_soft_deleted·retry_delete·extend_deadline·duplicate active 정본 guard), capacity preflight, bucket 전체/prefix 대량 손상 시 `source_file_unavailable`+integrity_alert/invalid 전파. PR #149. (2026-06-14)
- [x] **T-203** — upload session 코어. RustfsClient 확장(head/delete/multipart/ListParts/rehash), session 생성/재개 + multipart/resumable + `failed_storage_state` + 409 + slot replace, 전자지도(11 layer)/navi(7z) validator, register(group_sha256) + `recompute_group_aggregates` 단일 service, advisory-lock janitor, soft-delete/restore, upload-session SSE events endpoint. PR #139(a)/#142(b)/#145(c). (2026-06-14)
- [x] **T-202** — admin 권한 모델. trusted proxy `X-KTG-Actor`/`X-KTG-Roles` → `RequestContext` → `require_role` 4종, GeoIP gate가 role gate 선행, 헤더 부재/미인식 role 403, source 관리 액션 audit `event_type` 집합·`actor_type` CHECK(`system:<job_kind>` 수용). PR #135. (2026-06-14)
- [x] **T-201** — category catalog + DTO + guess_source_kind 제거. 6 build + optional/enrichment category catalog, Source* DTO, `GET /v1/admin/source-file-categories`. legacy `/v1/admin/uploads` + 공개 upload-set client 메서드·`ktgctl load full-set` CLI 제거(breaking, changelog/migration-guide 명시). PR #136. (2026-06-14)
- [x] **T-200** — ops 스키마/migration 기반 + full-prefix ID rename(BREAKING). `ops.source_*` DDL을 Alembic + `infra/sql.py` SCHEMA_SQL + `sql/ddl` 3중 작성(명시 constraint/index·`char_length()`), `dataset_snapshots.source_match_set_id` FK·`state=available`↔`validation_state` CHECK·`integrity_alert`, full-prefix `ops` ID rename(snapshot_id→dataset_snapshot_id 등; admin/DTO/OpenAPI/UI/CLI 동반, CHANGELOG/migration-guide). fresh init-db↔Alembic head drift 게이트 포함. PR #134(schema)/#159(rename). (2026-06-14)
- [x] **T-124** — T-110~T-123 Claude 리뷰 후속 반영. PR #137/#138/#140/#141/#143/#144/#146/#147/#148/#150/#155/#160/#161의 Claude post-merge review와 review thread를 재확인했고 unresolved inline thread는 0건이었다. 블로킹 이슈는 없었지만 비차단 코멘트를 반영해 공통 SHP/DBF 파일·ZIP iterator와 C15 POI reader를 stream 경로로 바꾸고, C12 `road_geometry_missing`, C13 상세주소 숫자 필드 조기 검증, C14 deleted DBF row 제외 row count를 추가했다. T-121 runner는 C17 분기와 순차 staging 전제를 명시했고, T-122 benchmark는 sampler 종료 timeout, 비-kB RSS 파싱, Markdown 표 helper, opt-in 테스트를 보강했다. T-123 리뷰의 C12/C16 중복 유틸은 `augment_harness` import로 일원화했고, T110~T118 prototype 문서에 key overlap, full/weak key, tolerance, row count, sample SQL 해석 경계를 보강했다. (2026-06-15)
- [x] **T-123** — phase ① 튜닝·최종 검증 평가. `augment_harness`에 staging key index/`ANALYZE` helper를 추가하고 C11/C12/C16 prototype에 적용했다. T-122 cold materialization 기준선과 T-123 warm-cache 재측정을 분리했고, WSL ext4 테스트 미러 `artifacts/perf/t123-phase1-tuned-live/`에서 C11~C17 전체를 3090.891초에 실패 0건으로 완료했다. C11은 bundle ↔ 전자지도 full key 6,405,305건 거리 p95/max 0.0m로 조건부 serving 후보를 유지하지만, 기존 대표점 대비 impact, C3/C4/C6/C7 회귀, T-047/T-214 계열 성능 회귀, feature flag rollback, v1/v2 노출 정책 검증이 아직 없어 ADR-051은 proposed로 유지하고 T-119는 보류한다. C12~C17은 검증 전용으로 최종 확정했다. 상세: `docs/t123-phase1-acceptance.md`. (2026-06-14)
- [x] **T-122** — phase ① 보강 성능평가·벤치. `scripts/benchmark_phase1_augment_performance.py`를 추가해 T-121 runner를 재사용하면서 preparation(materialization)과 C11~C17 case별 wall-time, runner process RSS, `/proc/self/io` I/O delta를 artifact로 기록했다. 전국 실행은 WSL ext4 테스트 미러 `artifacts/perf/t122-phase1-live/`에서 3961.937초에 완료됐고, preparation은 848.988초/16.0GiB local write, C11은 1284.931초, C12 peak RSS는 2.2GiB였다. 상세: `docs/t122-phase1-augment-benchmark.md`. (2026-06-14)
- [x] **T-121** — phase ① 전국 라이브데이터 보강 실행. T-111~T-117 prototype을 `F:\dev\kor-travel-geo\data\juso` 전국 실 원천으로 실행해 C11~C17 `AugmentReport`와 `source_yyyymm`을 산출했다. C11 full key bundle ↔ 전자지도 거리는 p95/max 0.0m이고, C12~C17은 전국 key overlap·coverage·거리 metric을 artifact로 남겼다. C13 실제 상세주소 동 도형의 `MULTIPOLYGON`과 C15 staging SQL type은 prototype 보정으로 반영했다. 상세: `docs/t121-phase1-live-augment.md`. (2026-06-14)
- [x] **T-120** — epost 우편번호 수동 적재·검증(pobox/bulk, CLI). 사서함·다량배달처 텍스트 파일 검증 모듈을 `epost_validation`으로 분리해 T-207 server-fetch 흐름에서 재사용할 수 있게 했다. `ktgctl load pobox`, `load bulk`, `load epost`는 적재 전 행수·필수 컬럼·우편번호 형식·사서함 종류·정수 필드·중복 key sanity 요약을 출력하고 실패 시 COPY를 실행하지 않는다. `download_epost_zip()`은 직접 ZIP 응답과 `fileLocplc` XML 응답을 모두 처리한다. 상세: `docs/t120-epost-postal-validation.md`. (2026-06-14)
- [x] **T-118** — phase 1 go/no-go 종합 + serving 편입 ADR 게이트 문서. T-111~T-117을 source별로 "검증 전용 / 조건부 serving 후보"로 판정했고, C11만 ADR 승인·전국 metric·feature flag·기준월 gate를 전제로 한 조건부 후보로 남겼다. C12~C17은 phase ② registry/운영 검증 전용으로 정리했다. 전자지도 잔여 layer `TL_SPBD_EQB`는 구조 검증 필수 evidence이지만 serving 후보가 아니며, 필요하면 후속 C18 또는 C13 확장으로 분리한다고 결정했다. ADR-051은 proposed 초안으로 추가했고 T-119는 사용자 승인 전까지 보류한다. 상세: `docs/t118-phase1-go-no-go.md`. (2026-06-14)
- [x] **T-117** — C17 내비 지번 member coverage 검증 prototype. `navi_full` 내부 optional member인 `match_jibun_*.txt`를 독립 category로 만들지 않고 staging table에 key만 COPY해 `tl_juso_parcel_link`와 `bd_mgt_sn+pnu`, `pnu+road key` coverage를 비교한다. member가 없으면 실패가 아니라 `skipped`로 기록하고, 7z는 register/materialization 단계에서 해제된 디렉터리를 입력으로 받는 계약을 유지한다. 좌표 적재 없이 `coordinate_load=False`, `serving_promotion=False`를 고정했다. 상세: `docs/t117-navi-jibun-coverage.md`. (2026-06-14)
- [x] **T-116** — C16 주소DB/건물DB row·key drift 검증 prototype. `주소DB_전체분`/`건물DB_전체분` ZIP text member를 streaming으로 읽어 검증 전용 staging table에 key만 COPY하고, `tl_juso_text`/`tl_juso_parcel_link`/`tl_spbd_buld_polygon`과 distinct key overlap 및 `EXCEPT` 기반 left/right-only sample을 산출한다. 주소DB ZIP의 mojibake member 이름은 `cp437`→`cp949`로 복원하고, 좌표 적재 없이 `coordinate_load=False`, `serving_promotion=False`를 고정했다. 상세: `docs/t116-address-building-drift.md`. (2026-06-14)
- [x] **T-115** — C15 민원행정기관 POI 거리 검증 prototype. `민원행정기관전자지도`의 CP949 한글 DBF field name과 SHP point를 읽어 staging하고, `도로명주소`를 기존 parser로 해석한 뒤 `mv_geocode_target` exact road geocoder 계약과 batch join해 POI 좌표와 geocoder 대표점 거리 p50/p95/max, geocode missing, parse failed, outlier sample을 산출한다. 주소 정본/일반 후보에는 혼입하지 않고 `serving_promotion=False`를 고정했다. 상세: `docs/t115-civil-service-poi.md`. (2026-06-14)
- [x] **T-114** — C14 국가지점번호 grid/center 검증 harness. `국가지점번호 도형` 100km/10km/1km/100m SHP/DBF와 `국가지점번호 중심점` TXT를 상시 적재 없이 streaming 검증하는 모듈을 추가했다. Grid prefix에서 EPSG:5179 bbox/center를 계산하고, SHP bbox·중심점 좌표·`core/sppn.py` formatter parent prefix·resolution별 row coverage를 검증한다. `TL_SPPN_GRID_100M` 1천만 polygon은 ZIP member 전체를 inflate하지 않는 전용 iterator로 sampling/full stream 모두 가능하게 했고, 10m 좌표 개선 원천이 아니라 parser/formatter 회귀와 overlay 후보 검증 전용(`serving_promotion=False`)으로 고정했다. 상세: `docs/t114-national-point-grid.md`. (2026-06-14)
- [x] **T-113** — C13 상세주소 동 containment 검증 prototype. `TL_SGCO_RNADR_DONG` polygon, `TL_SPBD_ENTRC_DONG` point, `상세주소DB` `adrdc_*.txt`를 staging/streaming 검증에 연결했다. TXT에는 좌표가 없으므로 `ST_Covers`는 `SIG_CD + BUL_MAN_NO`로 join한 동 출입구 point containment를 측정하고, 상세주소DB는 `BD_MGT_SN`/도로명주소 연계키 overlap과 address-matched coverage context로 사용한다. 측정 전용이며 serving SQL은 변경하지 않는다. 상세: `docs/t113-detail-dong-containment.md`. (2026-06-14)
- [x] **T-112** — C12 건물 도형 connection line 검증 prototype. `TL_SPOT_CNTC` connection line을 staging 적재하고 전자지도 `TL_SPRD_MANAGE` 도로 관리선과 `RDS_SIG_CD + RDS_MAN_NO` key overlap, line-to-line 거리 분포, road key 결손 또는 tolerance 초과 dangling connection을 측정한다. 측정 전용이며 운영 C8/serving SQL은 변경하지 않는다. 상세: `docs/t112-c12-connection-lines.md`. (2026-06-14)
- [x] **T-111** — C11 출입구 원천 간 거리 검증 prototype. 건물 도형 bundle `TL_SPBD_ENTRC`와 전자지도 `TL_SPBD_ENTRC`는 `ENTRANCE_KEY_FIELDS` full key로, `tl_locsum_entrc`/`tl_roadaddr_entrc`는 운영 테이블 제약상 `sig_cd + ent_man_no` weak key로 key overlap 및 `ST_Distance` 분포를 측정한다. `AugmentReport` payload를 제공하되 serving 좌표 승격은 하지 않는다. 상세: `docs/t111-c11-entrance-sources.md`. (2026-06-14)
- [x] **T-110** — 보강 검증 공통 harness. `src/kortravelgeo/loaders/augment_harness.py`에 시도 17개 group 순회 driver, `AugmentReport`, SHP `Point`/`PolyLine`/`Polygon` body parser, DBF row alignment, ZIP layer feature iterator, staging table 생성/COPY helper, key join 기반 `ST_Distance`/`ST_Covers` 측정 helper를 추가했다. PostGIS smoke는 `KTG_SLOW_REAL_DATA=1` + `KTG_TEST_PG_DSN` 선택형 테스트로 분리했다. 상세: `docs/t110-augment-harness.md`. (2026-06-14)
- [x] **T-210** — 통합/성능 검증(부분 완료, Agent B). 백엔드 fixture 통합 27 시나리오(#27 epost 포함) + `KTG_SLOW_REAL_DATA` 실데이터, 백엔드 `openapi.json` drift 0 + 통합 후 `api.gen.ts` 재생성 drift 0(T-209가 갱신한 api.gen.ts 기준이라 T-209 머지 후 검증; UI e2e/프론트 단위 테스트 자체는 T-209 소유), 장비 비종속 성능(fixture 기반 deep rehash·multipart 대용량 회귀·메모리 상한)은 여기서 수행하고 실측 throughput만 N150/Odroid(T-063)로 연계. **[부분 완료]** 백엔드 통합 18 시나리오(라이브 PostGIS + FakeS3Store harness) + 런타임 버그 2건 수정을 #162로 머지. #27 epost 시나리오는 T-207 unit/API fake 테스트로 위임(통합 suite는 외부 epost OpenAPI를 호출하지 않음). T-209 머지 후 `openapi.json`/`api.gen.ts` drift 0 검증 완료. 장비 비종속 fixture 성능(deep rehash `sha256_file`·multipart 대용량 `_read_file_chunks`·메모리 상한)은 `scripts/benchmark_source_registry_perf.py` + 상시 tracemalloc 가드(`tests/unit/test_t210_source_registry_perf.py`)로 구현(`docs/t210-device-independent-perf.md`). **잔여**(rebuild-db SHP/text 로더 전국 적재 통합·`KTG_SLOW_REAL_DATA` 실데이터)는 GDAL·전국 데이터 필요한 A+B 공동이며 T-213(#172) 결과와 합쳤다; 실측 throughput은 T-063. (의존: T-205·T-206·T-207·T-208·T-209) (2026-06-15)
- [x] **PR #142/#145/#149 리뷰 후속 반영.** register coverage-only 검증, `revalidate_group` recompute 순서, janitor multipart abort object key, reconcile `object_limit`, `import_object` resolve open 유지, RustFS client 없는 `delete_object` 차단을 반영했다. 상세: `docs/postmerge-review-fixups-pr142-pr149.md`. (2026-06-16)
- [x] **T-131** — C11 guarded candidate policy 설계·오프라인 simulation. blanket C11은 candidate C4/C6/C7 오류 68/3,635/9,896으로 계속 no-go다. `centroid_c4_50_c6_c7_move_500`은 C3 결측 3,482,270건을 채우면서 candidate C4/C6/C7 오류 0건, p99 이동 64.981m, max 495.345m, 500m 초과 0건으로 T-132 반복 검증의 1차 후보가 됐다. 다만 100m 초과 이동이 10,099건 남아 active serving promotion은 금지한다. Artifact는 `F:\dev\geodata\t131-c11-guarded-policy-simulation\20260616-r1\`, 상세는 `docs/t131-c11-guarded-policy-simulation.md`. (2026-06-16)
- [x] **T-108** — 운영 배포 자동화 (Sprint 6) — **Odroid M1S + N150 16GB 양쪽**(`pinvi` 원문에서 가져왔으며, 사용자 추가 지시에 따라 streaming replication은 제외). `pinvi`의 T-108 원문을 가져와 등록했고, 이 저장소에서는 DB/RustFS 생명주기 직접 관리 금지 원칙을 지키며 API/UI 멀티플랫폼 이미지 buildx 계획·빌드·SSH 배포 자동화를 `scripts/deploy_app.py`로 구현했다. 상세: `docs/t108-deploy-automation.md`. (2026-06-13)
- [x] **T-077** — `kor-travel-geo` 식별자 전환. Python 배포명과 GitHub URL 참조는 `kor-travel-geo`, import root는 `kortravelgeo`, 권장 alias는 `import kortravelgeo as ktg`, CLI는 `ktgctl`, 환경변수 prefix는 `KTG_*`, PostgreSQL 기본 DB명은 `kor_travel_geo`, RustFS bucket/prefix 기본값은 `kor-travel-geo`, UI package는 `kor-travel-geo-ui`로 통일했다. API 요청 성능 metric/logging을 추가하고, 이전 이름 계열 전수조사 2회와 Python/UI/Docker smoke 검증을 완료했다. 상세: `docs/t077-kor-travel-geo-rename.md`, ADR-047. (2026-06-13)
- [x] **T-076** — RustFS 업로드 저장소 접속 설정. upload set 저장소를 `local`/`rustfs`로 선택할 수 있게 하고, RustFS 설정·연결 확인·prefix import·기존 로컬 파일 sync API와 admin UI를 추가했다. 이 프로젝트는 RustFS를 직접 구동하지 않고 이미 동작 중인 bucket의 접속 설정만 사용한다. Windows Playwright Chromium/Firefox e2e를 통과했다. 상세: `docs/t076-rustfs-upload-storage.md`, ADR-044/ADR-045. (2026-06-03, 2026-06-10 갱신)
- [x] **T-075** — `/v2/regions/within-radius` DB 튜닝. `region_radius_parts` serving accelerator를 추가해 시도·시군구·읍면동 polygon을 `ST_Subdivide`로 쪼개고, 단일 SQL/단일 좌표 변환/parent code 필터로 반경 후보를 조회한다. 실제 T-027 DB에서 accelerator row count와 원본 `tl_scco_*` 직접 조회 결과 일치 테스트를 확인했고, `seoul_20km` p95는 122.05ms → 28.61ms, `busan_10km` p95는 45.80ms → 14.89ms로 줄었다. ADR-043. (2026-06-02)
- [x] **PR #114~#115 리뷰 감사와 실제 DB 테스트 보강.** PR #114부터 최신 PR #115까지 conversation/review/thread 표면을 확인했고 코멘트 0건을 기록했다. `regions_within_radius`는 선택형 실제 PostgreSQL 테스트를 추가해 실제 `tl_scco_*` 행정구역 도형 기반 contains 결과를 검증한다. 상세: `docs/postmerge-review-fixups-pr114-pr115.md`. (2026-06-02)
- [x] **T-073** — T-027/T-047 국가지점번호 포함 재적재·튜닝 재측정. 새 Docker DB `kor-travel-geo-t027-retune`(port `15435`)에서 전체 적재와 20260401~20260506 daily 전체 적용을 재실행했다. 최종 `mv_geocode_target=6,418,735`, `mv_geocode_text_search=6,418,735`, `tl_sppn_makarea=24,204`이며, T-047 SQL benchmark는 2,000 case/18,000 measurement/error 0이었다. Q11 c64 p95는 `sppn_geocode=90.22ms`, `sppn_reverse=87.45ms`다. 상세: `docs/t027-t047-sppn-retune-20260601.md`. (2026-06-01)
- [x] **T-072** — NTFS main repo와 에이전트 worktree 전환. Git source of truth를 `/mnt/f/dev/kor-travel-geo` 계열 NTFS checkout으로 두고, 테스트와 장기 실행은 WSL ext4 테스트 미러로 복사해 수행하는 정책으로 바꿨다. `/mnt/f/dev/kor-travel-geo-codex`, `/mnt/f/dev/kor-travel-geo-claude`, `/mnt/f/dev/kor-travel-geo-antigravity` worktree를 만들고 local secret/env 파일과 CodeGraph 인덱스를 준비했다. ADR-041과 개발 문서를 갱신했다. (2026-05-31)
- [x] **T-067** — 디버그 UI point+geometry overlay 및 v2 geocode 도형 옵션 공식화. `/v2/geocode`에 `include_geometry` 옵션을 추가해 기존 대표점(`point`)을 유지하면서 행정구역/도로/건물 도형을 `geometry`/`bbox`로 함께 반환한다. `/debug/geocode`는 기본으로 이 옵션을 켜고 point marker + GeoJSON overlay를 지도에 표시하며, geocode/reverse 화면은 응답을 입력 아래에 두고 지도를 크게 배치한다. 실제 Docker DB에서 `성복동`→행정구역 polygon, `성복1로`→도로 line, `성복1로 35`→건물 polygon을 확인했다. 상세: `docs/t067-v2-geocode-geometry-overlay.md`. (2026-05-30)
- [x] **T-066** — Consistency 탭 진입 프리즈 완화. `/admin/consistency` 진입 직후 첫 point sample을 자동 지도 로드에 사용하던 흐름을 끊고, 사용자가 sample을 선택하기 전에는 가벼운 placeholder만 렌더한다. `LazyCoordinateMap`은 sample 선택 후에만 로드되도록 `ConsistencyPanel`을 수정하고 unit test로 고정했다. 상세: `docs/t066-consistency-tab-freeze.md`. (2026-05-30)
- [x] **T-065** — 내비게이션용DB `시군구용건물명` 검색 반영. `match_build_*.txt`의 20번째 컬럼을 `sigungu_buld_nm`으로 적재하고 `sigungu_buld_nm_nrm`을 `mv_geocode_target`/`mv_geocode_text_search` 검색 후보에 포함했다. 실제 Docker DB에서 NAVI 10,687,317행 재적재, helper MV 재생성, `엄마집`/`P-101동` + `sig_cd=26110` 전후 recall 개선과 latency를 기록했다. 상세: `docs/t065-navi-building-name-search.md`. (2026-05-30)
- [x] **T-064** — 상위 주소 geocode 후보. `/v2/geocode`에서 상세번호가 없는 상위 주소 입력은 별도 endpoint 없이 `district` 검색 후보로 승격한다. `tl_scco_ctprvn/sig/emd/li` polygon의 `ST_PointOnSurface` 대표점을 사용하고, `수지구` 실제 DB smoke에서 첫 후보 `용인시 수지구(sig_cd=41465)`를 확인했다. 상세: `docs/t064-region-only-geocode.md`. (2026-05-30)
- [x] **Python 라이브러리 API v2 단일화.** `AsyncAddressClient.geocode/reverse/search`를 후보 목록 응답으로 승격하고, 공개 Python API에서 `*_v2` 접미사와 v1-style `reverse_geocode`를 제거했다. REST `/v1/*`는 내부 어댑터로 vworld 호환 응답을 유지한다. ADR-039와 API reference를 갱신했다. (2026-05-29)
- [x] **PR #69~#86 post-merge 리뷰 audit/fixup.** PR #69부터 최신 PR #86까지 conversation/review/latestReview와 GraphQL review thread를 다시 확인했고, 대상 PR 모두 thread 0건이었다. PR #84 리뷰 후속으로 GeoIP gate를 admission control보다 먼저 실행하도록 middleware 순서를 바꾸고, `testclient` 특별 허용을 제거했으며, `X-Forwarded-For`의 `host:port`/`[IPv6]:port` 파싱을 보강했다. 상세: `docs/postmerge-review-fixups-pr69-pr86.md`. (2026-05-29)
- [x] **T-027** — 최종 실 데이터 클린 재적재 검증. 새 Docker compose project `kor-travel-geo-t027-final`과 전용 `pgdata-final-20260529`에서 실제 전국 `data/juso`와 `20260401_dailyjusukrdata.zip`을 처음부터 적재했다. 전체 3,963초, `mv_geocode_target=6,416,642`, `mv_geocode_text_search=6,416,642`, `tl_sppn_makarea=24,204`, active serving release `faa1f42b-f5b9-4ef0-af0b-1a422d938ed3`, smoke `OK`를 확인했다. C1~C10은 실제 원천 품질 이슈로 `severity_max=ERROR`이며 C2/C4/C6/C7 data-quality CSV 8개와 DB size snapshot을 남겼다. 상세: `docs/t027-fullload-plan.md`. (2026-05-29)
- [x] **T-055** — N150/Odroid 운영 환경 비교 준비. 장비 도착 전 수행 가능한 범위를 완료했다. `scripts/capture_deployment_envelope.py`가 시스템 envelope를 `system-envelope.json/md`로 캡처하고, `fio`/`sysbench`는 `--run-probes`일 때만 실행한다. T-047 SQL/REST benchmark, MV refresh benchmark, T-027 full-load script를 장비별 같은 산출물 구조로 실행하는 runbook을 `docs/t055-deployment-n150-odroid.md`에 고정했다. 실제 하드웨어 실측은 T-063으로 보류한다. (2026-05-29)
- [x] **T-054** — 한국 IP 외부 접근 차단(GeoIP gate). FastAPI middleware가 내부/loopback은 허용하고 외부 공용 IP는 GeoIP country `KR`만 통과시키게 했다. 기본 `strict` 모드에서는 GeoIP DB가 없으면 공용 IP를 `E0403/403`으로 차단하며, allow/deny CIDR, trusted proxy `X-Forwarded-For`, `geoip.denied` audit, `ktgctl geoip check`를 지원한다. 상세: `docs/t054-korea-only-geoip.md`, ADR-037. (2026-05-29)
- [x] **T-059** — CLI/Job 동시 실행 보호 표준화. `infra.concurrency`의 PostgreSQL session advisory lock helper를 추가하고, 주요 CLI 운영 명령과 FastAPI `JobQueue` handler가 같은 lock key를 공유하도록 했다. 같은 key를 다른 connection이 이미 잡고 있으면 `E0409/HTTP 409` 또는 CLI exit code 2로 fail-fast한다. Docker PostgreSQL smoke에서 `MV_REFRESH` 중복 lock 차단을 확인했다. 상세: `docs/t059-concurrent-job-protection.md`. (2026-05-29)
- [x] **PR #69~#82 post-merge 리뷰 audit/fixup.** PR #69부터 최신 PR #82까지 formal review와 review thread를 재확인했고 unresolved thread 0건을 기록했다. PR #81 리뷰에서 발견된 `maintenance_window.authorize` audit의 `actor_type="job"` CHECK 위반을 `system`으로 고쳤다. 상세: `docs/postmerge-review-fixups-pr69-pr82.md`. (2026-05-29)
- [x] **PR #69~#80 post-merge 리뷰 audit/fixup.** PR #69부터 최신 PR #80까지 formal review와 review thread를 재확인했고 unresolved thread 0건을 기록했다. 수동 table stats capture lock 충돌은 `409 E0409`로 구분하고, `replace_current` restore의 maintenance window 인가 통과는 `maintenance_window.authorize` audit event로 남긴다. 상세: `docs/postmerge-review-fixups-pr69-pr80.md`. (2026-05-29)
- [x] **T-058** — 적재 완료 DB restore hot-swap plan/preflight. 같은 cluster 안 `ALTER DATABASE ... RENAME` 패턴을 1차 운영 절차로 고정하고, `/v1/admin/restores/hot-swap-plan`과 `ktgctl serving hot-swap-plan`이 current DB, restore DB, previous alias, typed confirmation, rollback confirmation, blockers, SQL/steps를 산출하도록 했다. 실제 rename 실행은 metadata 위치와 worker별 engine refresh를 더 검증한 뒤 후속 실행 표면으로 분리한다. 상세: `docs/t058-restore-hot-swap.md`, ADR-036. (2026-05-29)
- [x] **T-050** — 운영 hardening 7차 실제 PostgreSQL 제약 통합 테스트. `KTG_TEST_PG_DSN` 기반 선택형 테스트를 추가해 실제 PostgreSQL에서 `ops.audit_events.job_id` FK, append-only trigger, `ops.serving_releases` active partial unique index, `ops.table_stats_snapshots.snapshot_id` FK를 검증한다. Docker PostgreSQL 별도 DB `kor_travel_geo_t050_ops_constraints`에서 `1 passed`를 확인했다. 상세: `docs/t050-ops-hardening.md`. (2026-05-29)
- [x] **T-050** — 운영 hardening 6차 destructive confirmation flow. `db_restore`의 `replace_current` 위험 경로가 `target_dsn` 없이 현재 DB명 target, `RESTORE <현재 DB 이름>` typed confirmation, active `restore` maintenance window를 모두 만족해야 실행되도록 보강했다. 상세: `docs/t050-ops-hardening.md`. (2026-05-29)
- [x] **T-050** — 운영 hardening 5차 table stats 주기 capture. API lifespan에서 opt-in scheduler를 띄워 `ops.table_stats_snapshots`를 주기 수집할 수 있게 했다. 기본 interval은 0으로 비활성화하고, 수동/주기 capture에서 `snapshot_id`를 생략하면 현재 active serving release snapshot에 자동 연결한다. 연결 방식은 `stats.snapshot_link`에 남긴다. 상세: `docs/t050-ops-hardening.md`. (2026-05-29)
- [x] **PR #69~#75 post-merge 리뷰 audit/fixup.** PR #69부터 최신 PR #75까지 formal review와 review thread를 재확인했고 unresolved thread 0건을 기록했다. `maplibre-vworld` lockfile URL, consistency sample 조회 최적화, backup progress sample 캐시, release hook gate/count 보강, 운영 runbook 문서화를 반영했다. 상세: `docs/postmerge-review-fixups-pr69-pr75.md`. (2026-05-29)
- [x] **T-050** — 운영 hardening 4차 snapshot/release hook. full-load/MV/restore 완료 지점을 `ops.dataset_snapshots`/`ops.serving_releases`와 자동 연결했다. `mv_refresh` 성공 시 active release를 만들고 restore 성공 시 pending restore release 후보를 기록한다. PR #75 리뷰 후속으로 load-batch ERROR gate를 swap 이전으로 옮기고 `mv_hash` 계산에서 대형 MV count를 재사용하도록 보강했다. 상세: `docs/t050-ops-hardening.md`. (2026-05-29)
- [x] **T-061** — Q3 fuzzy slim text-search 구조. `mv_geocode_target`에서 재생성 가능한 read-only helper MV `mv_geocode_text_search`를 추가하고, Q3 fuzzy geocode와 Q4 broad search fallback 후보 추출에 사용하도록 분리했다. Q4 exact preflight는 기존 target exact index를 유지했다. T-057 corpus 기준 Q3 fuzzy c64 p95는 359.25ms → 227.57ms, `sig_cd` hint는 193.36ms → 182.27ms, wide는 255.36ms → 200.69ms로 개선됐다. helper는 6,416,637행, heap 854MiB, index 1,572MiB, total 2,426MiB이며 helper 포함 shadow swap은 497.54초로 측정했다. 상세: `docs/t061-slim-text-search.md`. (2026-05-28)
- [x] **T-053** — Admin Web UI C1~C10 상세 분석/수동 판정 콘솔. `docs/t053-admin-ui-ops-statistics.md`에 사용자 재확인 의도를 기준 설명·지도 overlay·테이블 비교·수동 승인/거절/보류·v1/v2 API 경계로 구체화했다. `ops.consistency_case_samples` row-per-sample 저장, case definitions/sample list/summary/single·bulk decision/recheck/CSV admin API, OpenAPI/프론트 타입, `/admin/consistency/[report_id]` 상세 UI(TanStack Query, TanStack Table, Zustand, maplibre-vworld-js wrapper 기반 지도)를 추가했다. 상세: `docs/t053-admin-ui-ops-statistics.md`. (2026-05-28)
- [x] **T-052** — 외부 API 스타일 비교 + API v1(vworld 호환)/v2(신규) 분리 + AI-friendly 문서화. 사용자 재확인에 따라 v2는 Kakao/Naver/Google/VWorld 직접 wrapper가 아니라 각 API 스타일의 장점을 참고한 자체 candidate schema로 정리했다. `dto/v2.py`, `/v2/geocode|reverse|search`, `AsyncAddressClient.*_v2`, `docs/api-reference/`, OpenAPI와 frontend 생성 타입을 추가했다. 상세: `docs/t052-api-providers-v1-v2.md`. (2026-05-28)
- [x] **T-056** — `python-legacy-address-base` Address 코드 helper 정리. 실제 `~/dev/python-legacy-address-base`는 Git checkout이 아니고 license가 `GPL-3.0-or-later`라 원본 코드를 복사하지 않았다. 대신 `core/address/codes.py`에 시군구/법정동/도로명관리번호/도로명주소관리번호 helper를 공개 주소 코드 규칙 기반 독립 구현으로 두고, Juso fallback 좌표 API 파라미터 정규화에 연결했다. 상세: `docs/t056-legacy-address-base-address-merge.md`, ADR-035. (2026-05-28)
- [x] **T-044** — `maplibre-vworld-js` 0.1.0 기준 코드/API 재확인과 문서-only 보강. GitHub tag `v0.1.0` commit `8559bf4f8d5a32011a51669552bb7e1aedd42cfb`를 기준으로 package manifest, `src/index.ts`, `VWorldMap`, marker/layer primitive, helper export를 확인했다. npm registry에는 아직 `maplibre-vworld@0.1.0`이 없어 실제 dependency 갱신은 하지 않았고, `maplibre-vworld-js` upstream 코드는 직접 수정하지 않았다. T-044 결론과 후속 wrapper 구현 메모는 문서에만 남겼다. 상세: `docs/t044-maplibre-vworld-010-review.md`. (2026-05-28)
- [x] **T-062** — PR #53~#64 post-merge 리뷰 코멘트 audit/fixup. T-057 종료 직후 PR #53부터 #64까지 conversation/review/inline/thread 표면과 GraphQL `reviewThreads`를 재확인했고 unresolved thread 0건을 기록했다. PR #53의 exact preflight 정규화/benchmark blind spot, PR #55의 `pg_stat_statements` schema prefix, PR #59의 Pydantic validation string matching, PR #62의 c64 중심 비교 설명, PR #63의 checksum 단계와 `tar.zst` 해석을 코드/문서로 보강했다. 상세: `docs/postmerge-review-fixups-pr53-pr64.md`. (2026-05-28)
- [x] **T-057** — 행정구역 hint 기반 검색 가속 1차 구현과 실측. `RegionHint(sig_cd,bjd_cd)` DTO를 추가하고 `AsyncAddressClient.geocode/search/reverse_geocode`, `/v1/address/geocode`, `/v1/address/search`, `/v1/address/reverse`에 선택 hint를 연결했다. 현재 `mv_geocode_target`에는 물리 `sig_cd`가 없어 `bjd_cd` prefix filter로 적용했고, 응답 구조는 vworld 호환 그대로 유지했다. SQL standard run은 900 case/8,100 measurement/error 0이었고 Q3 fuzzy c64 p95는 307.45ms → 267.99ms로 개선됐다. REST smoke는 320 case/1,920 measurement/error 0이었고 Q1/Q3/Q4/Q6은 개선, Q2/Q5는 악화 구간이 있어 반복 측정 후보로 남겼다. Q3 전용 slim text-search 구조는 T-061로 분리한다. 상세: `docs/t057-region-hint-search.md`. (2026-05-28)
- [x] **T-047** — backup archive 압축 측정. `apt download zstd`로 로컬 `zstd v1.5.5`를 확보한 뒤 T-047 operational impact의 `pg_dump -Fd` directory를 실제 `tar.zst`로 포장했다. archive wall time은 33.31초, RSS max는 112,768KiB, archive 크기는 4,308,457,630 bytes였고 SHA256은 `94f404bdf9a4a3956009f961f966e7bca3b90f42eecfc083e83add7b1ea87883`였다. dump 내부 `.dat.gz`가 이미 압축되어 있어 크기 감소는 작았다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-047** — REST admission candidate 반복 측정. 기본 profile, `w2/p8/a8`, `w4/p4/a4`를 같은 REST corpus로 `iterations=3` 재측정했다. 세 run 모두 16,000 measurement/error 0이었다. `w2/p8/a8`은 Q1/Q4 p95와 Q1~Q4 p99가 더 안정적이었고, `w4/p4/a4`는 Q7/Q8/Q11에서 강했다. Q3 fuzzy는 p95 기준 기본 profile이 가장 낮아 worker/pool/admission만으로 확정 개선했다고 보지 않고, T-057 region hint 또는 text-search slim MV 후속으로 넘긴다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-047** — REST worker/pool/admission grid. `/v1/address/*` 전용 optional admission control을 추가하고 같은 REST corpus로 `w1/p16/a16`, `w2/p8/a8`, `w4/p4/a4`를 측정했다. 세 run 모두 error 0이었다. `w4/p4/a4`는 Q4 search c64 p95를 753.25ms → 435.63ms, Q3 fuzzy를 810.53ms → 550.35ms로 낮췄지만 Q5 reverse/Q8 no-result는 악화됐다. 기본값은 admission 비활성으로 유지하고, 권장 profile은 `w4/p4/a4`와 `w2/p8/a8`의 `iterations=3` 재측정 후 확정한다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-047** — REST API pool64 비교. 같은 1,000 REST case/8,000 measurement corpus를 uvicorn 단일 process에서 DB pool 64(`max_overflow=0`)로 재측정했다. error 0이었고 Q3 fuzzy c64 p95는 810.53ms → 557.25ms로 개선됐지만, Q1/Q2/Q4/Q5/Q7/Q8은 대부분 악화되어 운영 기본 pool을 단순히 64로 올리지 않기로 했다. 다음 실험은 `workers × pool size × admission limit` grid와 T-057 region hint 비교로 좁혔다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-047** — REST API e2e latency. `scripts/benchmark_api_latency.py`를 추가해 저장 corpus를 `/v1/address/*` 요청으로 변환하고, 1,000 REST case/8,000 measurement를 측정했다. error 0, c1 p95 6.95~16.18ms, c16 p95 43.79~97.13ms, c64 p95 479.65~810.53ms였다. 한국 밖 reverse 좌표가 내부 `pydantic.ValidationError`로 500을 반환하던 문제도 HTTP 400 `E0102`로 보정했다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-047** — stress corpus benchmark. 11,000건 corpus SHA `2123e09...`와 88,000 measurement로 기본 pool `c1/c4/c16/c64`를 측정했다. error는 0이었고 c16까지 모든 query군 p95가 34ms 이하였으며, c64 tail은 대부분 checkout 대기였다. Q3 fuzzy c64는 p95 335.01ms 중 checkout p95 304.91ms/execute p95 32.07ms, Q4 search c64는 p95 302.21ms 중 checkout p95 280.41ms/execute p95 27.77ms였다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-047** — 인덱스 운영 영향 측정. T-047 exact btree index 3개 포함 상태에서 MV refresh/swap, 디스크, 백업 envelope를 측정했다. `CONCURRENTLY` refresh는 T-035 기준 111.64초에서 133.28초로 증가했고, shadow `swap`은 137.15초에서 352.85초로 증가했다. exact index 3개 build phase 합계는 180.35초, exact index total size는 1.43GiB, `pg_dump -Fd --jobs=4` dump directory는 2분 21.60초/4.02GiB였다. `tar.zst` archive 측정은 후속 T-047 backup archive 압축 측정에서 완료했다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-047** — active observability run. `pg_stat_statements` preload로 Docker DB를 재시작하고 extension을 활성화한 뒤, 1,100건 corpus SHA `ef460f8...`로 `standard --iterations 3`를 실행했다. 기본 pool c64 tail은 대부분 checkout 대기였고(Q4 p95 330.80ms, checkout p95 307.88ms, execute p95 28.09ms), pool64 c64에서는 checkout p95가 28.12ms로 줄고 Q4 p95가 162.50ms로 낮아졌다. Alembic 33자 revision ID 문제도 32자 이하로 정정했다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-047** — 관측성 benchmark 보강. `scripts/benchmark_query_performance.py` artifact schema 2에 measurement별 `checkout_ms`/`execute_ms`, summary별 `p95_checkout_ms`/`p95_execute_ms`를 추가해 pool wait와 SQL execution을 분리했다. `pg_stat_statements` before/after/delta artifact, reset 옵션, Docker preload 설정, fresh schema/Alembic extension 경로를 추가했다. 기존 T-027 DB smoke에서는 extension 미설치 상태를 artifact에 기록했고 11개 query군 error 0을 확인했다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-060** — PR #51/#52 리뷰 코멘트 audit/fixup. PR #51/#52의 conversation/review/inline/thread 표면을 다시 확인했고, 두 PR 모두 conversation post-merge review 1건씩, review 0건, review thread 0건이었다. Q4 search split은 PR #53에서 exact preflight로 반영됐고, 남은 항목은 `pg_stat_statements`, T-047 index 운영 영향, stress corpus, pool wait/DB execution 분리, SQL 상수 public module 추출, Q3 fuzzy/T-057 region hint 후속으로 정리했다. 상세: `docs/postmerge-review-fixups-pr51-pr52.md`. (2026-05-28)
- [x] **T-047** — Q4 search exact preflight 튜닝. `rn_nrm`/`buld_nm_nrm` exact btree index와 저장소 2단계 search 경로를 추가했다. Q4 100건 standard corpus는 모두 exact preflight로 처리됐고, `Q4-search-038` plan execution은 broad trigram 42.39ms에서 exact 0.56ms로 감소했다. Q4 p95는 default pool c1/c4/c16에서 62.12/70.62/116.06ms → 12.23/22.39/52.27ms, pool64 c64에서 481.22ms → 295.85ms로 개선됐다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-047** — standard corpus와 pool 비교. PR #51에서 추가한 harness로 1,100건 corpus(`cases_per_group=100`)를 만들고 동시성 1/4/16/64를 측정했다. 기본 pool에서는 동시성 16까지 모든 query군 p95가 ADR-031 1차 목표 안에 들었고, 동시성 64 tail은 pool 대기와 DB 경합이 섞였다. `--pool-size`/`--max-overflow` 옵션을 추가해 같은 corpus를 pool 64로 재측정했고, Q2/Q8은 개선됐지만 Q3/Q4는 악화되어 query split/text-search slim MV가 다음 튜닝 후보로 남았다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-28)
- [x] **T-047** — 1차 query benchmark harness와 지번 exact 튜닝. `scripts/benchmark_query_performance.py`와 단위 테스트를 추가하고, T-027 최종 클린 DB(`mv_geocode_target=6,416,637`, `tl_sppn_makarea=24,204`)에서 smoke/concurrency benchmark를 실행했다. `idx_mv_jibun_name_exact`를 추가해 Q2 지번 exact 단일 샘플 client latency를 2830.59ms에서 5.58ms로 줄였고, post-index small concurrency run에서 단일 동시성 모든 query군 p95가 ADR-031 1차 목표 안에 들어왔다. 상세: `docs/t047-query-performance-tuning.md`. (2026-05-27)
- [x] **T-051** — 에이전트별 고정 worktree와 CodeGraph 운용 문서화. 초기 `geo-*` worktree 정책을 ADR-034와 개발 문서에 추가했다. 이 정책은 T-072/ADR-041에서 NTFS `kor-travel-geo-*` worktree 정책으로 대체됐다. (2026-05-27)
- [x] **PR #34~#47 post-merge 리뷰 audit/fixup.** GitHub conversation comment, review body, inline review thread, GraphQL `reviewThreads`를 모두 확인했고 unresolved current thread 0개를 기록했다. PR #35의 `source_set` typed schema 약화는 nested JSON 보존으로 보강했고, PR #38의 `maplibre-vworld-js` 최신 SHA 확인·갱신과 WSL frontend 검증 helper를 반영했으며, PR #43의 `ops.audit_events.job_id` FK는 `ON DELETE NO ACTION`으로 바꿨다. 상세: `docs/postmerge-review-fixups-pr34-latest.md`. (2026-05-27)
- [x] **T-042** — `TL_SPPN_MAKAREA` 국가지점번호 보조 데이터 적재/조회 구현. `tl_sppn_makarea` DDL/Alembic, GDAL Python binding 기반 loader, `ktgctl load sppn-makarea`, API job kind `sppn_makarea_load`, source set optional child, 국가지점번호 parser/formatter, geocode/reverse `x_extension.sppn_makarea` 보조 조회를 추가했다. Docker PostGIS `kor_travel_geo_t042_sppn`에서 세종 `구역의 도형` 실제 ZIP을 적재해 146행/146 distinct key/전체 valid MultiPolygon을 확인했고, `금이산` polygon 내부 점을 `다바 7363 4856`으로 formatter → geocode/reverse 조회까지 검증했다. 상세: `docs/t042-sppn-makarea.md`. (2026-05-27)
- [x] **T-046** — 적재 완료 DB 백업/복원 및 UI. `pg_dump -Fd --jobs` directory dump를 `tar.zst` archive로 묶고 `ops.artifacts`에 `db_backup` metadata를 저장하는 `infra.backup` 실행 경로를 추가했다. `/v1/admin/backups`, `/v1/admin/restores`, `/v1/admin/jobs/{job_id}/events`, `ktgctl backup/restore`, `/admin/backups` UI, HMAC download token, allowlist path/symlink/callback host 검증, command password redaction, checksum/manifest 검증 테스트를 포함한다. Docker PostGIS에서 대구광역시 부분 DB를 실제 적재해 `t046_daegu_backup.tar.zst` 83MiB 백업, 새 DB 복원, row count 일치, geocode/reverse smoke `OK`를 확인했다. 상세: `docs/t046-db-backup-restore.md`. (2026-05-27)
- [x] **T-045** — 원천 자료 기준월 선택과 대용량 업로드/적재 UX. `SourceCandidate`/`SourceSetDiscovery`/`SourceSetPlan`/`UploadSetStatus`/`UploadFileStatus` DTO, `infra.source_set` 탐지·계획 helper, JSON manifest 기반 upload set 저장소, `/v1/admin/uploads/*`와 `/v1/admin/load-sources/*` REST API, `AsyncAddressClient` 메서드, `ktgctl load full-set`, `/admin/load` 다중 파일/DND 업로드와 기준월 확인 modal을 구현했다. 혼합 기준월은 정확한 token 없이는 plan 생성이 실패하고, batch payload에는 source set 감사 필드와 명시 child job 목록이 남는다. 상세: `docs/t045-source-set-load-ux.md`. (2026-05-27)
- [x] **T-049** — 운영 메타데이터·감사·릴리스 스키마 구현. `ops` 스키마와 `ops.audit_events`, `ops.dataset_snapshots`, `ops.serving_releases`, `ops.artifacts`, `ops.maintenance_windows`, `ops.table_stats_snapshots` DDL/Alembic migration을 추가했다. `/v1/admin/ops/*` API, `AsyncAddressClient` 메서드, `/admin/ops` 관리 UI, audit redaction/hash helper, active release partial unique index, append-only audit trigger, table stats snapshot capture, typed maintenance confirmation hash를 함께 구현했다. secret/DSN/token/address 원문이 audit payload에 남지 않는 테스트를 추가했다. 상세: `docs/t049-ops-metadata-schema.md`. (2026-05-27)
- [x] **T-043** — PR #23~#41 리뷰 코멘트 일괄 audit/fixup. GitHub conversation comment, formal review body, flat inline comment, GraphQL reviewThreads를 모두 재확인했고 unresolved thread가 0개임을 기록했다. PR #23/#24/#25/#28/#32/#33의 소규모 반영 가능 항목을 코드/문서에 직접 반영하고, 나머지는 T-049/T-045/T-042/T-027/T-047/T-044 후속으로 이관했다. 상세: `docs/postmerge-review-fixups-pr23-latest.md`. (2026-05-27)
- [x] **T-048** — `maplibre-vworld-js` 최신 동기화와 책임 경계 재정의. `kor-travel-geo-ui`의 `maplibre-vworld` dependency를 upstream `main` 최신 commit `7947b2e170ddb36ab28a7a9034dd4dbf8f18370b`로 갱신하고, ADR-032로 "공용 VWorld/MapLibre 기능은 upstream, 지오코딩/역지오코딩/관리 UI 특화 기능은 이 저장소" 원칙을 확정했다. 최신성 확인 명령과 frontend 검증 기준을 문서화했다. (2026-05-27)
- [x] **T-037** — geometry 포함 SHP 대형 레이어 적재 튜닝. `TL_SPBD_BULD`를 운영 테이블 직접 append 대신 projection staging table + 운영 테이블 insert-select 경로로 분기했다. 세종 단일 레이어는 기존 38.36초에서 18.59초로 줄었고, 경기도 1,649,975행은 40분 17.15초에 성공했다. 상세: `docs/t037-shp-geometry-tuning.md`. (2026-05-26)
- [x] **T-041** — 상세주소 동 도형/구역 추가 레이어 검토. 세종/경남 실제 `건물군 내 상세주소 동 도형`이 전자지도 `TL_SPBD_BULD`의 부분집합임을 확인했고, `구역의 도형` 중 기존 행정/기초구역 5개 레이어는 전자지도와 key 기준 완전 중복임을 확인했다. `TL_SCCO_GEMD`는 별도 overlay/분석 후보로 보류하고, `TL_SPPN_MAKAREA`는 ADR-027에서 국가지점번호 보조 데이터 후보로 승격했다. 상세: `docs/t041-detail-zone-shape-layers.md`. (2026-05-26)
- [x] **T-040** — `도로명주소 건물 도형` bundle 비교. 세종/경남 실제 `TL_SGCO_RNADR_MST`, `TL_SPBD_ENTRC`, `TL_SPOT_CNTC`를 전자지도 `TL_SPBD_BULD`/`TL_SPBD_ENTRC`와 natural key로 비교했고, 단순 중복이 아니므로 현행 serving table에는 섞지 않기로 ADR-025에서 결정했다. 비교 helper/script와 실제 파일 테스트를 추가했다. 상세: `docs/t040-building-shape-bundle.md`. (2026-05-26)
- [x] **T-039** — `도로명주소 출입구 정보` direct entrance loader 구현. `RNENTDATA_2605_*.txt`를 `tl_roadaddr_entrc`에 별도 적재한다. T-027 최종 클린 적재 재검증 결과 기준월이 다른 direct 출입구를 바로 serving 좌표로 승격하면 C4/C6/C7이 증가하므로, MV 대표 좌표는 `tl_locsum_entrc` → same-month `tl_roadaddr_entrc` → `tl_navi_buld_centroid` 순서로 선택한다. 실제 전국 17개 ZIP 6,418,169행 구조, 세종 유효 좌표 27,779행, Docker DB 샘플 적재와 same-month gate를 검증했다. 상세: `docs/t039-roadaddr-entrance-loader.md`. (2026-05-26, 2026-05-27 보정)
- [x] **T-038** — `tl_juso_parcel_link` DDL/로더 구현. `jibun_rnaddrkor_*` full snapshot과 daily `TH_SGCO_RNADR_LNBR.TXT` delta를 별도 1:N 테이블에 적재하고, CLI/API job kind/full-load batch/UI 기본 payload를 연결했다. 실제 Docker DB에서 `jibun_rnaddrkor_seoul.txt`와 `20260401_dailyjusukrdata.zip` LNBR 샘플 적재를 검증했다. 상세: `docs/t038-parcel-link-loader.md`. (2026-05-26)
- [x] **T-030** — 상세주소 동 도형/별도 건물 도형 로더 검토. 세종 실제 ZIP 기준으로 `건물군 내 상세주소 동 도형`, `구역의 도형`, `도로명주소 건물 도형`, `도로명주소 출입구 정보`의 layer/geometry/text 구조를 확인하고, 기본 full-load에 즉시 섞지 않고 T-039~T-041로 분리하기로 ADR-023에서 확정했다. 상세: `docs/t030-extra-shape-sources.md`. (2026-05-26)
- [x] **T-029** — `jibun_rnaddrkor_*` 활용 여부 결정. 실제 전국 `jibun_rnaddrkor_*` 1,769,370행과 daily `LNBR` 구조를 확인하고, `tl_juso_text.pnu`에 덮어쓰지 않고 후속 `tl_juso_parcel_link` 1:N 테이블로 분리하기로 ADR-022에서 확정했다. 상세: `docs/t029-jibun-rnaddrkor-decision.md`. (2026-05-26)
- [x] **T-028** — 일변동 ZIP 로더. `data/juso/daily/*.zip`의 `TH_SGCO_RNADR_MST.TXT`를 `tl_juso_text`에 UPSERT/DELETE로 적용하고, `TH_SGCO_RNADR_LNBR.TXT`는 T-038 전까지 manifest에 미지원 행 수로 기록한다. 실제 `20260401_dailyjusukrdata.zip` MST 422행과 `20260404` `No Data` member를 검증했다. 상세: `docs/t028-daily-juso-delta.md`. (2026-05-26)
- [x] **PR #20~#22 post-merge 리뷰 반영.** PR #22 → PR #21 → PR #20 순서로 리뷰 코멘트를 확인하고, T-035 benchmark metadata/public helper/lock timeout, T-034 DBF COPY 오류 문맥/row dataclass/deleted record test, T-033 full-load phase timer/C10 설명을 보강했다. 상세: `docs/postmerge-review-fixups-pr20-pr22.md`. (2026-05-26)
- [x] **T-036** — `maplibre-vworld-js` main 동기화. `kor-travel-geo-ui`의 `maplibre-vworld` dependency를 upstream main commit `c91c9f304669ce3f5fc4915f21186b23731d5816`로 갱신하고, `redactVWorldUrl()` helper를 기존 내부 이름 `redactVWorldTileUrl`로 alias해 디버그 UI 계약을 유지했다. 최신 upstream redaction 표기 `***`를 테스트로 고정하고 frontend `npm ci`/lint/type/test/build를 검증했다. 상세: `docs/t036-maplibre-vworld-sync.md`. (2026-05-26)
- [x] **T-035** — MV refresh/swap 벤치마크. `scripts/benchmark_mv_refresh.py`로 전국 DB `kor_travel_geo_t033`에서 `CONCURRENTLY`와 shadow swap을 비교했다. `CONCURRENTLY`는 1분 49.64초, shadow swap은 2분 16.28초였고, swap rename/index rename 구간은 약 0.016초였다. `shadow_swap_mv()`는 `ANALYZE`를 별도 transaction으로 분리했다. 상세: `docs/t035-mv-refresh-benchmark.md`. (2026-05-26)
- [x] **T-034** — SHP GDAL append 병목 튜닝. `TL_SPRD_INTRVL`은 geometry 없는 DBF 속성 레이어라 GDAL append 대신 직접 DBF scan + `psycopg COPY` 경로로 분기했다. 세종 단일 레이어는 36.12초에서 1.59초로 줄었고, 경기도 2,677,715행은 새 경로에서 15.88초에 적재됐다. 상세: `docs/t034-shp-append-tuning.md`. (2026-05-26)
- [x] **T-033** — 전국 full-load 성능 재검증. PR #20에서 `kor_travel_geo_t033` 빈 DB에 실제 전국 데이터 full-load를 수행했다. 전체 4시간 8분 2초, SHP 153 layers, MV 6,416,637행, smoke test 통과, data-quality CSV 8개 export를 기록했다. 상세: `docs/t033-full-load-revalidation.md`. (2026-05-26)
- [x] **T-032** — full-load/정합성 성능 튜닝. PR #19에서 C4/C6/C7 중복 공간 스캔 제거, 정합성 CTE materialization, SHP 다중 시도 적재 마지막 1회 `ANALYZE`, postload timeout 보강, 세종특별시·경상남도 축소 검증 1회를 완료했다. 전국 full test와 반복 trial은 T-033~T-035로 분리했다. 상세: `docs/t032-performance-tuning.md`. (2026-05-25)
- [x] **T-031** — T-027 데이터 품질 후속 분석. PR #17에서 C2/C4/C6/C7 CSV export CLI, SHP `source_file` 추적성, 실제 Docker DB 1차 실행 결과를 정리했다. 상세: `docs/t027-data-quality-followup.md`. (2026-05-25)
- [x] **T-026** — 디버그 UI `/admin/consistency` 페이지 구현. `GET /v1/admin/consistency`, `GET /v1/admin/consistency/{report_id}`, `POST /v1/admin/consistency/run`을 사용해 C1~C10 리포트 목록, 케이스별 severity/count, 원본 JSON을 확인한다. (2026-05-23)
- [x] **T-025** — `prometheus-client` 메트릭 구현. 외부 API 호출 success/failure counter, `geo_cache` entries/hits/expired gauge, `load_jobs` kind/state gauge를 `/metrics`에서 노출한다. 라이브러리 단독 설치 환경에서는 no-op fallback으로 import 실패를 피한다. (2026-05-23)
- [x] **T-024** — `pre-commit`, `import-linter`, `mypy` CI 정착. 루트 `.pre-commit-config.yaml`과 `.github/workflows/ci.yml`을 추가하고 backend/frontend lint·type-check·test·build·OpenAPI type drift 검사를 묶었다. (2026-05-23)
- [x] **T-023** — 프론트엔드 `/admin/load`, `/admin/tables`, `/admin/cache`, `/admin/logs` 구현. full-load batch payload 입력, raw ZIP 업로드, MV refresh enqueue, 테이블 통계, 캐시 메트릭, `load_jobs.log_tail` 조회를 제공한다. (2026-05-23)
- [x] **T-022** — 프론트엔드 `/debug/geocode`, `/debug/reverse`, `/debug/normalize`, `/debug/explain` 구현. 지오코딩/역지오코딩/정규화/EXPLAIN 요청을 Next.js Route Handler 프록시로 백엔드에 전달하고 JSON 응답을 즉시 확인한다. (2026-05-23)
- [x] **T-021** — 프론트엔드 패키지 `kor-travel-geo-ui` 부트스트랩. Next.js 16 + React 18 + Tailwind + TanStack Query + MapLibre GL JS + VWorld WMTS + OpenAPI 타입 생성 스크립트 기반의 별도 Node.js 패키지를 추가했다. `digitie/maplibre-vworld-js`는 범용 VWorld/MapLibre 문제 발생 시 적극 수정 대상으로 둔다. (2026-05-23, 2026-05-25 갱신)
- [x] **T-020** — OpenAPI export 스크립트 + `openapi.json` 생성 + GitHub Actions drift 검사 (`scripts/export_openapi.py`, `.github/workflows/openapi.yml`) 구현. (2026-05-23)
- [x] **T-019** — 외부 API 폴백(`fallback="api"`) — vworld 주소 좌표 API와 juso 검색+좌표 API 어댑터 구현. 로컬 `NOT_FOUND`일 때만 호출하고 `x_extension.source`에 공급자 출처 기록. (2026-05-23)
- [x] **T-018** — CLI 운영 명령 구현 — `load all-sidos`, `load shp`, `load shp-all`, `load pobox`, `load bulk`, `load epost --kind=full`, `refresh mv --swap`, `validate consistency --cases/--scope`. (2026-05-23)
- [x] **PR #10 리뷰 fixup:** ADR-017 batch DAG(`load_batch_id`, `parent_job_id`, `full_load_batch`), C1~C10 정합성 검증, PNU `mntn_yn IS NULL` guard, reverse `both`, 인코딩 fallback, `load_jobs.log_tail` 갱신 경로, ADR-018 문서화. (2026-05-23)
- [x] **T-017** — `loaders/pobox_loader.py`, `loaders/bulk_loader.py` (epost 보조 우편번호 COPY 로더) 구현. (2026-05-23)
- [x] **T-016** — reverse / search / zipcode / pobox 코어와 raw SQL repo, REST 라우터 구현. (2026-05-23)
- [x] **T-015** — `api/_jobs.py` 작업 큐(`load_jobs` 영속화, startup running 복구, advisory lock + `FOR UPDATE SKIP LOCKED`)와 `/v1/admin/loads`, `/v1/admin/consistency/*` 표면 구현. (2026-05-23)
- [x] **T-014** — `loaders/shp/delta_loader.py` (settings/DB 기반 `MVM_RES_CD` action 매핑을 받는 polygon delta merge helper) 구현. (2026-05-23)
- [x] **T-013d** — `loaders/shp/polygons_loader.py` (GDAL `VectorTranslate`, ADR-012 보조 SHP 9종 load plan) 구현 + 실제 강원 SHP load plan 검증. (2026-05-23)
- [x] **T-013c** — `loaders/text/navi_loader.py` (내비게이션용DB centroid + 진입점 parser/COPY) 구현 + 실제 서울 파일 검증. (2026-05-23)
- [x] **T-013b** — `loaders/text/locsum_loader.py` (위치정보요약DB 출입구 좌표 parser/COPY, `bd_mgt_sn` 후해소 구조) 구현 + 실제 ZIP member 검증. (2026-05-23)
- [x] **T-013a** — `loaders/text/juso_hangul_loader.py` (도로명주소 한글_전체분 parser/COPY, NULL-safe PNU 검증) 구현 + 실제 서울 파일 검증. (2026-05-23)
- [x] **T-012** — `api/app.py`, geocode/reverse/search/zipcode/pobox/admin 라우터 구현. (2026-05-23)
- [x] **T-011** — `AsyncAddressClient` 실제 engine/repo 연결, geocode/reverse/search/zipcode/pobox/load/consistency 메서드 구현. (2026-05-23)
- [x] **T-010** — `core/geocoder.py` 구현 + Fake repo 단위 테스트. (2026-05-23)
- [x] **T-009** — `core/normalize.py` 주소 정규화 순수 함수 구현. (2026-05-23)
- [x] **T-008** — `infra/geocode_repo.py` 및 reverse/search/zip/pobox/admin raw SQL repo 구현. (2026-05-23)
- [x] **T-007** — `mv_geocode_target` MV 정의(`pt_5179`/`pt_4326`/`pt_source`, partial GiST index) + 실제 PostgreSQL 샘플 load/MV 생성 검증. (2026-05-23)
- [x] **T-006** — 텍스트 4 + SHP polygon/폴리라인 9 + 보조 2 + 메타 5 = 20개 테이블 DDL + Alembic 0001 작성. `tl_juso_text.pnu` NULL-safe generated column, `load_jobs`, `load_consistency_reports` 포함. (2026-05-23)
- [x] **T-005** — `infra/engine.py` async engine factory 작성 (`Settings.normalize_pg_dsn` 신뢰, `x_extension` search_path, statement timeout). (2026-05-23)
- [x] **T-004** — `dto/geocode.py`, `dto/reverse.py`, `dto/search.py`, `dto/zipcode.py`, `dto/pobox.py`, `dto/admin.py` 작성. (2026-05-23)
- [x] **T-003** — `dto/common.py`, `dto/address.py` 작성 + 단위 테스트. (2026-05-22)
- [x] **T-002** — `Settings` (pydantic-settings) + `.env.example` 작성. (2026-05-22)
- [x] **T-001** — `pyproject.toml` 작성 (`kor-travel-geo` 패키지, optional extras `api`/`loaders`/`dev`). (2026-05-22)
