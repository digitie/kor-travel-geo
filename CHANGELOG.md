## 2026-12-26 — 원천 검사 응답, 공용 패키지

매칭 세트의 원천 검사가 다시 검증할 그룹과 확인하지 못한 저장소를 알린다. 저장소가 꺼져 있거나 답하지 않으면 검사를 마쳤다고 하지 않는다. 재검증을 기다리는 그룹은 파일이 맞으면 격리하지 않는다. 오류 안내의 요청 번호는 문구와 다른 줄에 나온다. API 문서에 `/readyz`의 503 응답을 적었다. 공용 패키지는 Python 1.17.0, UI 1.15.0이다. API와 관리 화면을 함께 바꾼다. DB는 바꾸지 않는다.

## 2026-12-25 — 오류의 요청 번호, 수집 화면

관리 화면의 오류 안내에 요청 번호와 복사 단추가 보인다. 로그 화면에서 같은 이름으로 찾는다. 수집 목록과 주기 바꾸기 창은 겹침을 세는 동안에도 바로 열리고 "계산 중"으로 보인다. 공용 패키지는 Python 1.16.0, UI 1.14.0이다. API와 관리 화면을 함께 바꾼다. DB는 바꾸지 않는다.

## 2026-12-25 — 라이선스 표기

라이선스를 `GPL-3.0-or-later`로 적는다. `LICENSE` 본문은 그대로다.

## 2026-12-25 — 운영 경로와 API 문서

`/health`, `/readyz`, `/version`을 더했다. `/v1/healthz`와 `/v1/readyz`는 그대로 쓸 수 있다. 문서 화면(`/v1/docs`, `/v1/redoc`)은 `KTG_API_DOCS_ENABLED=true`로 켠 곳에서만 연다. 관리 API는 시간대가 없는 시각을 받지 않는다. API 문서(OpenAPI)에 경로마다 필요한 인증을 적었다. 새 이미지보다 `.env.prod.example`에 더한 값을 먼저 넣는다.

## 2026-12-25 — 옛 백업을 새 이미지 하나로 복원

`0044_collection_screen` 이전에 만든 백업을 새 DB에 복원하면 권한을 주는 단계에서 실패했다. 이제 복원 작업이 `alembic upgrade head`까지 돌린 뒤 권한을 준다. Dagster 코드 서버 이미지에도 migration 파일을 넣었다. 덮어 복원은 전처럼 판이 같을 때만 된다. DB는 바꾸지 않는다.

## 2026-12-25 — 법정동 이름이 "로"로 끝나는 지번, 비슷한 도로명의 모호한 답

`중구 시장북로 31`처럼 남성로·시장북로(대구 중구)와 세종로(서울 종로구)의 지번을 찾는다. 도로명 주소와 지번이 모두 있으면 종류를 밝히지 않은 질의에는 `ambiguous`로 알리고 둘 다 준다. 적은 도로명이 없을 때 가장 비슷한 도로가 여러 시군구에 있어도 그렇다. v1의 `alternatives`에 주소 종류 `type`이 생겼다.
수집 목록의 첫 화면을 API가 뜰 때 미리 준비한다. 결과를 적지 못하고 시한이 지난 동작은 "결과 미확정"으로 보인다.
공용 패키지는 Python 1.15.0, UI 1.13.0이다. 새 이미지보다 먼저 Alembic `0045_ops_action_effect_insert`를 적용한다. 권한만 늘리므로 되돌릴 때는 이미지만 바꾼다.

## 2026-12-23 — 수집 일정 화면

관리 화면에 수집 일정 화면을 더했다. 백업, 복원 연습, 오래된 백업 정리의 다음 실행과 최근 실행, 같은 서버의 다른 앱과 겹치는 시간, 실행마다 쓴 CPU와 메모리를 본다. 주기는 바꾸지 못한다. API는 `GET /v1/ops/collections`와 그 아래 경로다.
기존 DB에는 Alembic `0044_collection_screen`을 적용한다. 운영 콘솔이 별도 DB 역할을 쓰면 권한도 함께 준다. API와 관리 화면은 함께 바꾼다. 되돌릴 때는 이미지보다 DB를 먼저 `0041_provider_keys`까지 내린다([순서](docs/runbooks/stored-credentials.md#되돌리기)).
DB 접속에 이름을 붙여 API, Dagster, 백업을 구분한다. 이름은 [구조 문서](docs/architecture/architecture.md)에 있다.
관리자 비밀번호를 바꾸면 다른 기기의 로그인이 끝난다. 바꾼 기기는 새 로그인으로 이어진다.
API 로그에서 키와 함께 찾은 주소, 좌표, 건물 관리 번호도 가린다. 구역 코드와 종류 같은 나머지 인자는 남긴다. Dagster 응답은 10초까지 기다린다.

## 2026-12-23 — 공개 API 키의 한도와 사용량

관리 화면의 설정에서 공개 API 키마다 분·하루 호출 한도, 허용 사이트, 만료를 정하고 날짜와 경로별 호출 수를 본다. 이미 발급한 키는 그대로 통한다. 새 키는 사이트를 적지 않으면 `X-KTG-API-Key` header로만 받는다. 한도를 넘으면 429와 `Retry-After`를 준다. 주소 조회마다 키를 DB에서 찾지 않는다.
`/v1/admin/public-api-keys`의 응답이 바뀐다: `public_api_key_id` → `id`, `state` → `status`, 발급 응답의 `key` → `api_key`. 발급할 때 이름과 두 한도(`null`이면 제한 없음)를 꼭 보낸다. 뜻과 오류는 [API key](docs/api-reference/operators/api-keys.md#공개-rest-api-key)에 있다.
기존 DB에는 Alembic `0043_public_api_key_limits`를 적용한다. 0042까지 내리려면 한도, 허용 사이트, 만료가 있는 키를 먼저 폐기한다. 옛 이미지가 그 키를 제한 없이 받기 때문이며, 남아 있으면 내리기가 멈춘다.

## 2026-12-23 — 외부 API 키를 관리 화면에서 저장

VWorld·juso·우체국 키를 관리 화면의 설정에서 저장하고 바꾸고 지운다. 암호화해 저장하며 다시 보여 주지 않는다. 저장한 키가 환경 변수보다 먼저이고, 바꾼 키는 30초 안에 적용된다. 저장하지 않으면 전과 같다. RustFS 비밀 키도 같은 방식으로 저장한다. API는 `GET·PATCH /v1/admin/settings`다.
API에 `KTG_CREDENTIAL_ENCRYPTION_KEY`를 넣어야 저장할 수 있다. 만들기, 보관, 교체, 되돌리기는 [런북](docs/runbooks/stored-credentials.md)에 있다. 기존 DB에는 Alembic `0041_provider_keys`를 적용한다.

## 2026-12-23 — 오래된 백업 경보

마지막으로 쓸 수 있는 DB 백업이 너무 오래되면 `GeoBackupStale` 경보가 울린다. 기준은 정기 백업 간격에 여유(간격만큼, 최대 3일)를 더한 것이다. 관리 화면의 `stale`도 같은 기준으로 바뀐다. 간격이 3일 이하면 전과 같고, 더 길면 더 일찍 표시된다. 새 지표는 `ktg_backup_latest_available_timestamp_seconds`와 `ktg_backup_schedule_interval_seconds`다.
배포 전후에 Dagster 일정이 그대로인지 `scripts/dagster_schedule_state.py`로 확인할 수 있다. 백업의 디스크 사전 점검 값은 manifest의 `disk_preflight`에 남는다.

## 2026-12-23 — 폐지된 법정동 목록으로 옛 주소 찾기

지금은 없는 시군구·읍·면·동·리 이름으로 적은 주소를 [공식 폐지 목록](docs/former-legal-dongs.md)으로 지금 법정동에 잇는다. `충주시 가금면 탑평리`는 추정(0.7)에서 정확 일치로 바뀌고, `인천광역시 중구 운서동`과 `충청북도 청원군`의 도로명 주소도 찾는다. 옛 구역이 여러 곳으로 나뉘어 정할 수 없으면 `ambiguous=true`다. 도로명 주소도 이때 `ambiguous`가 될 수 있다.
외부(VWorld·Juso) 답은 입력이 가리키는 구역이 여러 곳이면 `ambiguous=true`, `confidence` 0.5 이하로 준다. 예전에는 시도를 적지 않은 주소에 첫 답을 0.7로 주었다. 실제로 없는 행정구역 이름이 든 주소는 외부에 보내지 않는다. DB 변경은 없다.
일반구가 있는 시를 구 없이 적은 도로명 주소(`창원시 월영로 1`)를 그 시의 모든 구에서 찾는다. 여러 구에 같은 주소가 있으면 `ambiguous=true`다. `인천광역시 동구`로 적은 주소에 남동구의 답을 주던 문제도 고쳤다.

## 2026-12-23 — 행정구역 이름 조회 개선

행정구역 이름 검색(`/v2/geocode`, `/v1/address/search`와 `/v2/search`의 `district`)이 이름이 통째로 맞는 구역을 부분 일치보다 먼저 준다. `부산`은 부산광역시, `강남`은 강남구가 첫 후보다. `충북`, `부산시`처럼 이름에 그대로 들어 있지 않은 줄임말과 `서울 중구`처럼 줄임말로 시작하는 검색어도 찾는다. 낱말 가운데에서 끝 글자만 같은 것(`대구` → 해운대구)은 0.95가 아니라 0.85다.
`/v2/geocode`는 가장 잘 맞는 구역이 둘 이상이면 `ambiguous=true`로 알리고 `confidence`를 0.5 이하로 낮춘다(예: 여러 시군구에 있는 `신흥리`, `중구`, 옛 광역시와 경기도 광주시가 모두 맞는 `광주`). 예전에는 0.98이었다. `fallback="api"`도 VWorld와 Juso의 답이 입력한 시도·시군구·읍·면·동·리와 다르면 버린다. 면이 같은 이름의 읍으로 승격된 곳(달성군 유가면 → 유가읍)을 옛 이름으로 적은 지번은 추정이 아니라 정확한 답(`exact`)으로 준다.
시군구 없이 읍·면·리만 적은 지번과, 찾지 못한 지번의 행정구역 후보 검색이 경계 표 전체를 읽지 않는다. 이 두 조회의 결과는 바뀌지 않는다. 기존 DB에는 Alembic `0040_t331_region_name_idx`를 적용한다. 조회는 막히지 않는다. 경계 SHP 적재가 돌고 있으면 5초 뒤 바뀐 것 없이 실패하므로 적재가 없을 때 배포하고, 실패하면 적재가 끝난 뒤 다시 돌린다. 0040으로 올린 뒤 이미지를 바꾸고, 되돌릴 때는 새 이미지로 `0039_ops_action_resolution`까지 내린 뒤 옛 이미지로 바꾼다. 제자리 복원은 백업과 DB의 revision이 같아야 하므로 배포한 뒤 백업을 새로 뜬다.

## 2026-12-22 — 지번의 읍·면 비교와 옛 시도 이름 조회

지번 조회가 입력한 읍·면을 반드시 비교한다. 예전에는 한 시군구에 같은 이름의 리가 둘이면 다른 면의 좌표를 정확한 답으로 줄 수 있었다. 읍·면이 없어 하나로 정할 수 없으면 v2는 `ambiguous=true`와 후보 모두를, v1은 `x_extension.region_match="ambiguous"`와 `alternatives`를 준다. 충주시 가금면처럼 그 시군구에 없는 읍·면은 맞는 법정동이 한 곳뿐일 때만 이름이 바뀐 것으로 추정한다(`eup_myeon_changed`, 신뢰도 0.7 이하). 다른 시군구의 같은 읍·면·리나 같은 이름의 동이 있으면 모두 후보로 주고 모호하다고 알린다.
강원도·전라북도·전라남도·광주광역시·경상북도 군위군으로 적은 주소를 지금 이름으로 찾는다. 로컬에 없으면 `/v2/geocode`가 VWorld에 묻는다(`fallback`의 새 기본값 `auto`). 결과는 `external_lookup`에 적고, 확인하지 못했으면 `unavailable`로 구분한다. 외부 호출을 막으려면 `fallback="none"`을 준다.
Dagster 회수 점검은 여러 실행의 상태를 요청 한 번으로 확인하고, 끝난 것을 확인한 실행은 다시 묻지 않는다. 관리 화면에는 요청 출처 확인을 추가했다.

## 2026-12-21 — 관리 화면 가로 탭

선택한 탭이 화면 밖으로 밀리면 해당 방향에 ‘선택 탭’ 버튼이 나타납니다. 버튼을 누르면 같은 탭으로 돌아가며, 방향키로 옮긴 탭도 화면 안에 표시됩니다.
원천 파일과 정합성 검증 탭에서 긴 이름은 줄여 표시하고, 공간이 부족하면 상태와 건수를 다음 줄에 배치합니다. 전체 이름은 선택한 탭 아래에서 확인할 수 있습니다.

## 2026-12-16 — 운영 화면 접근성과 인증 입력 검증

실시간 연결 허용 목록에 잘못된 출처가 있으면 설정을 거부한다. 관리자 비밀번호 해시가 손상되면 로그인은 인증 실패로 끝난다.
정합성 판정과 원천 영구 삭제 창을 닫을 때 스크롤을 유지하고, 지도 타일 오류는 보조 기술에 알린다. 타일 경고에는 상태 코드만 남긴다.

## 2026-12-13 — Common dev10·UI 0.2.12 운영 콘솔 적용

정상 취소를 추가하고 조작 재조회 확정을 Common 감사 계약에 맞췄다. 기존 DB에는 Alembic 0036을 적용한다.

# CHANGELOG

본 문서는 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/) 형식을 따른다. 버전은 [Semantic Versioning](https://semver.org/lang/ko/)을 따른다.

## Unreleased — 역할 형식 오류 경보

경보 규칙 정본 `deploy/prometheus/alerts.yml`을 새로 두고 `GeoUiAdminRolesIssue`(관리 UI 역할 형식 오류 지표가 지난 1시간에 늘면 issue별로 바로, `warning`)와 그 짝 `GeoUiScrapeDown`(UI 지표 수집 5분 단절)을 넣었다. 평가는 n150 중앙 Prometheus이며 Manager의 규칙 사본으로 반영한다.

## Unreleased — 역할 형식 오류 지표·감사 경고 줄 상한

관리 UI가 세션 역할 형식 오류를 본 문서 수를 `ktg_ui_admin_roles_issues_total{issue}`로 센다(라벨은 오류 종류 닫힌 목록 하나, 60초마다 세션당 5건·프로세스당 30건 상한, 넘친 보고는 `ktg_ui_admin_roles_issue_reports_dropped_total`). 정상 운영에서는 0이어야 하며 0이 아니면 역할 목록 불일치 결함이다. 로그인 감사 기록 확인 실패 경고는 60초마다 사건·원인 조합별 첫 줄과 조합별 생략 건수 요약 1줄만 남긴다.

## Unreleased — Common 공용 웹 계층·가림·advisory lock 채택

공개 API의 동시성 입장 제한·대한민국 IP 게이트·결과 캐시·느린 요청 표본과 로그 가림, 배타 advisory lock을 Common 구현으로 바꿨다. 설정 이름·지표 이름·VWorld 오류 봉투는 같다. 입장 자리는 응답 본문 전송이 끝날 때까지 쥔다. 신뢰 proxy 바로 왼쪽의 `X-Forwarded-For` 값을 해석할 수 없으면 GeoIP 게이트가 `invalid_client_ip`로 거절한다(예전에는 건너뛰고 client가 적은 값이나 proxy 자신의 사설 IP로 판정해 통과시킬 수 있었다). WebSocket 거절도 `geoip.denied` 감사에 남는다. 느린 요청 표본(`ops.slow_observability_samples`)에 SQL 수·시간·pool 대기·CPU가 함께 남는다(결과 캐시 적재를 기다린 요청은 `result_cache_load: 1` — SQL 값은 요청 자체의 몫만이다). Common의 느린 요청 WARNING 줄은 끈다.

## Unreleased — Common Python 1.8.1·UI 1.6.1 채택

Python은 Common `py-v1.8.1`, 관리 UI는 UI·tokens·toast 1.6.1 release asset으로 고정했다. 관리 UI는 세션 역할을 공용 parser로 다시 읽어 형식이 틀리면 최소 권한과 다시 시도 안내를 보이고, 세션 역할 환경변수가 틀리면(다시 받아도 고쳐지지 않음) 필요 역할 안내에 그 이유를 보인다(계정 표시는 `권한 확인 불가`), 역할을 모르면 공개 API 키 쓰기를 잠근다. 앱 전용 메뉴 그룹 이름은 `원천·적재 도구`다. 백업 artifact 목록은 공용 `BackupHistoryTable`이다(열·영어 상태 값 그대로, 정렬 가능). 로그인 감사 기록이 남지 않으면(2초 상한 포함) UI 로그에 분류만 경고로 남긴다.

## Unreleased — Common Python 1.8.0 후속 채택

원천 적재의 공유 advisory lock도 Common `pg_advisory`(공유 모드)로 바꿨다(키 정수 같음). 로그 가림은 query 값 안 TAB 뒤 꼬리도 가린다(바로 뒤에 `&이름=`이 올 때만). 운영 원장 0039 downgrade는 Common `store_patch_downgrade_sql`로 1.7.0 patch를 되돌린다(운영자 확정 행이 있으면 거절).

## 2026-12-12 — Geo 관리 UI Common 0.2.10 적용

관리 UI에 Common UI 0.2.10, tokens 0.1.11, toast 0.1.10 정본을 적용했다(운영 콘솔 P0 부품 `@kor-travel/ui/ops` 추가, 기존 화면 동작은 같다). 프론트엔드 정책 검사 기준도 이 카탈로그를 동결한 Common `02d08af`로 옮겼다.

## 2026-12-04 — Geo 관리 UI Common 0.2.9 적용

관리 UI에 Common UI 0.2.9, tokens 0.1.10, toast 0.1.9 정본을 적용했다. 수집 파이프라인의 ‘오류 로그만 보기’ 버튼은 켜짐 상태를 밝은 테마와 어두운 테마 모두에서 표시한다.

## 2026-11-28 — Dagster 실행과 서비스 제어

Geo 관리자 화면의 수집 파이프라인 메뉴와 Dagster 조작 화면을 Common UI로 구성한다. 데몬 하트비트와 단계별 오류 로그를 확인하고, 실행의 즉시 취소를 요청하거나 실패한 실행을 처음부터 재실행할 수 있다. 적재와 복원 상태를 보유한 실행의 재실행은 해당 작업 화면에서 처리한다.
서비스 상태·로그·강제 종료·재시작은 Manager 로그인 후 관리한다. Geo UI에 `KTG_DOCKER_MANAGER_UI_URL`을 지정하면 코드 서버와 공용 데몬 상세 화면을 바로 열 수 있다.

## 2026-11-28 — Geo 관리 UI Common 0.2.7 적용

관리 UI는 Common 카탈로그의 UI 0.2.7, tokens 0.1.8, toast 0.1.7로 갱신했다. 넓은 내용이 포함된 대화상자의 가로 넘침 수정이 포함된다. Python 패키지는 정본 0.1.0.dev2를 사용한다.

## [Unreleased]

### 변경

- 백업 보존 janitor가 정책 적용 전에 카탈로그를 디스크와 맞춘다. 파일이 사라진 `available` 백업은 `deleted`(감사 `db_backup.archive_missing`), 실패·취소된 작업의 `creating` 백업은 `failed`(감사 `db_backup.orphan_settled`)로 바꾸고 결과에 `missing_*`·`orphaned_*`를 싣는다. 사라진 파일이 `keep_min` 자리를 차지하거나 restore drill이 없는 파일을 고르는 일을 막는다. 백업 루트가 없거나 둘 이상의 후보가 한꺼번에 사라졌으면(마운트 이상 의심) 건드리지 않는다.
- 관리 UI에 Common UI 0.2.5·tokens 0.1.6·toast 0.1.5 정본을 적용한다. 공용 입력과 선택 컨트롤의 키보드 포커스 스타일은 Common을 따른다.

### 추가

- 관리 UI 모든 화면의 상단 바 제목을 "지오 - 페이지" 한 줄로 맞추고(탭 제목 동일) 셸의 앱 설명 워드마크("Geocoder Admin UI")를 영역 이름으로 바꾼다. 공통 버튼의 hover·active·focus를 덮던 전역 `[data-slot="button"]`·`.button` 규칙을 걷어 테두리가 굵어지거나 이중이 되지 않게 하고, 전역 focus outline은 `@layer base`로 옮긴다(common FS-7.8). 조회 화면 제출 버튼도 공통 `Button`으로 바꾼다.
- Geo 관리자 메뉴·제목 표시를 Common AdminShell로 통일한다. 데스크톱 접기 rail과 모바일 drawer를 제공하며 기존 경로·전체 문서 이동·로그인·로그아웃 흐름을 유지한다. 실제 사용 UI0.2.3·tokens0.1.4·toast0.1.3 정본과 잠금 파일을 함께 맞춘다.

- 관리자 UI 부품·가상 표를 common shadcn/Radix와 공통 TanStack 엔진으로 연결하고 지도는 공개 배포물을 사용한다. 헤더 포커스·열 너비를 보존하며 설치 후 지도 source 변경을 제거한다.

- 조회 성능 개선의 운영 반영·실제 UI 검증과 원본 화면 32개, 반복 조회 따라 하기·실패 재개 방법·HTTP 전후 측정을 Geo DB 업데이트 Wiki에 추가한다. 기존 전체 DB 로드 실측과 원본 화면은 보존한다.
- 릴리스와 전체 조회 옵션별로 정상 결과를 보관하는 기본 64MiB 메모리 캐시와 동일 요청 공유를 추가한다. 반복 조회의 DB 왕복·쓰기를 줄이며 `KTG_CACHE_MEMORY_MAX_BYTES=0`으로 끌 수 있다. 요청마다 추적 ID·가변 응답을 분리하고 선택적 geometry 실패는 다음 요청에서 재시도한다.
- Geo DB 업데이트 Wiki 뒤에 처음 사용하는 사람을 위한 화면별 클릭 순서·완료 기준·실패 지점 재개·작업 기록표를 추가한다.
- 취소된 전자지도만 복구한 배치도 기존 완료 원천과 새 복구 작업의 실제 이력을 검증해 정합성부터 재개한다. 보존·복구 시도 목록과 원천 식별자·해시·월, 취소 시점·미실행 자식·현재 manifest를 대조하며 확인되지 않은 다른 쓰기는 계속 차단한다.
- 전체 원천 적재가 완료된 실패·취소 배치를 정합성 단계부터 재개한다. 같은 원천·해시·기준월과 manifest를 검증하고 이전 실패 이력을 보존하며 새 배치에서 정상 정합성 게이트·MV·릴리스 게시를 실행한다. 원천 변경·부분 적재·동시 쓰기와 강제 승격을 동반한 재개는 차단한다.

### Fixed
- 도로·지번을 못 찾은 geocode가 떨어지는 행정구역 후보 조회가 시도~리 2만여 행마다 대표점(ST_PointOnSurface)과 공백 제거를 반복해, 호스트 CPU가 포화되면 statement_timeout 5초를 넘겨 504를 내던 문제를 수정한다. 대표점은 페이지 행에만 계산하고 공백 제거는 행마다 한 번, 길이 하한으로 미리 거른다. 점수·순서·total·대표점·지역 힌트는 그대로다.
- 기존 SDK가 허용하는 NaN·무한값 bbox가 새 메모리 캐시에서 null로 변환되어 응답 검증에 실패하던 회귀를 수정한다. 이 입력만 최종 응답 캐시를 우회하며 유한 bbox의 캐시는 유지한다.
- 정확 도로명주소 조회에 도로명·본번·부번·지하 여부 복합 인덱스를 사용해 건물번호 후처리와 불필요한 버퍼 접근을 줄인다. 신규 MV 생성과 기존 DB 마이그레이션에 같은 정의를 적용한다.
- 지역 조건이 있는 역지오코딩에서 후보 단계에 반경 조건을 적용해 불필요한 지역 전체 정렬을 줄인다. 조건 없는 조회와 반경 경계·우선순위는 유지한다.
- 전체 도로명 주소 검색에서 기존 시도 약칭 파서를 재사용하고 행정구역·본번·부번·지하 여부를 정확히 대조한다. 번호가 없는 도로명·건물명 자동완성은 기존 검색을 유지한다.
- API 접근 로그(uvicorn access log)가 `?key=` 같은 요청 쿼리의 공개 API 키를 평문으로 남기던 문제를 수정한다. 이름이 key·token·secret·password(passwd)로 끝나는 쿼리 파라미터(`key`·`apikey`·`api_key`·`serviceKey`·`confmKey`·`access_token` 등)의 값은 대소문자·`-`/`_`·percent-encoding과 무관하게 `***`로 가리고, 클라이언트 주소·경로·파라미터 이름·상태 코드는 그대로 남긴다. uvicorn 오류 로그(WebSocket 요청 줄, 예외 traceback 속 provider URL)와 httpx 요청 로그에도 같은 마스킹을 적용하고 httpx·httpcore logger는 WARNING으로 둔다. 이미 기록된 운영 로그 정리와 키 교체는 포함하지 않는다.
- C1에서 같은 법정동의 모든 건물과 도로를 비교하던 연결을 도로 코드별 존재 검사로 바꾼다. 원본 도로 코드와 소재지 코드 조합, NULL 건물번호·법정동 판정과 보고서 필드는 유지한다.
- 대표 출입구 좌표가 있으면 NAVI 전체를 정렬·연결하지 않고, 좌표가 없는 주소만 조회한다. NULL 주소키·원천 우선순위·가장 작은 NAVI 식별자 선택과 좌표 격리 판정은 유지한다.
- 테이블 통계에서 분석 이력이 있는 행 수도 추정치로 표시하고 갱신 열을 통계 갱신 시각으로 명확히 한다. 통계 수치를 적재 완료 건수·시각으로 오인하지 않도록 안내한다.
- SHP 헤더를 확인할 때 대형 파일 전체를 읽던 문제를 수정해 고정 헤더 100바이트만 읽는다. 기존 헤더 길이·좌표계 판독과 오류 처리는 유지한다.
- 전체분의 좌표 판정 ID를 MV 생성에만 전달해, 정상 MV 생성 뒤 릴리스 기록에서 지원하지 않는 인자 오류로 실패하는 문제를 수정한다. 게시 소유권 검사는 두 단계 모두 유지한다.
- 원천의 불량 좌표를 보존한 채 서빙에서 격리하고, 같은 주소·기준월의 건물·우편번호·읍면동 도형으로 검증된 NAVI 좌표만 대체 사용한다. 대체가 없으면 좌표를 제공하지 않으며, 정합성 보고서와 CSV에 격리·대체·미제공과 원본 위반을 남긴다. 정본에 연결되지 않는 건물 도형은 일반 서빙 조회에서 제외한다.
- 건물 도형의 도로 관할 코드와 주소 소재지 시군구 코드가 달라도 같은 법정동·도로·건물번호로 연결한다. 기존 도로 코드 조회와 원본 식별자를 보존하고, 정합성과 품질 표본·실제 건물 도형 조회에 같은 조건을 적용한다.
- 정합성 검사 전에 주소·도형 연결을 해소한다. 위치정보요약·내비게이션 출입구의 읍면동 코드와 상세 리 코드 차이로 같은 주소의 연결을 놓치는 문제를 수정하고, 위치정보요약 재적재 시 이전 파생 연결을 비운다.
- 전국 전체분 재구축의 자동 종료 상한을 48시간으로 늘려, 약 20시간의 원천 적재 뒤 정합성 검사·MV 갱신을 이어갈 시간을 확보한다. 개별 원천·복원 작업의 24시간 상한과 재시도 정책은 유지한다.
- Dagster 상세 이벤트의 밀리초 타임스탬프를 올바른 날짜로 표시하고 상세 시간 열에 UTC를 명시한다. 실행 시작·갱신 시간의 초 단위 처리는 유지한다.
- Next.js 빌드에서도 MapLibre worker를 같은 설치 버전의 번들 자산으로 불러온다. worker 주소가 빈 값이 되어 주소 조회 성공 뒤 지도가 로딩 실패로 남던 문제를 수정했다.
- 전체분 재구축 배치가 완료된 준비 작업을 적재 자식으로 잘못 실행해 시작 직후 실패하던 문제를 수정했다. 실제 부모 작업이 해당 배치인 자식만 원래 순서대로 실행한다.
- Dagster 이미지의 기본 데이터 디렉터리를 실행 사용자 소유로 미리 준비해, 백업 볼륨 연결 뒤 재구축 원천 캐시 디렉터리 생성이 권한 오류로 실패하던 문제를 수정했다.
- 대용량 원천 점검·등록의 응답 헤더 대기를 30분으로 늘려 16개 시도 파일 전송 뒤 기본 5분 제한으로 중단되던 문제를 수정했다. 완료한 파일을 보존하고 사전 점검부터 재시도할 수 있다.
- 중복 업로드 응답의 `existing_session`에서 전체 슬롯 정보를 읽어 실패한 업로드를 재개한다. 요약 정보만 세션으로 읽어 파일 선택 직후 실패하던 문제를 수정했다.
- 레지스트리 전체분 DB 재구축은 새 원천에 없는 이전 주소·위치·내비게이션 키를 정리한다. 빈 입력·부분 적재로 교체할 수 없고, COPY 도중 실패하면 기존 행과 적재 manifest를 보존한다.
- 매칭 세트 화면에서 등록한 카테고리별 원천 그룹을 선택해 초안을 생성할 수 있다. 필수 원천과 혼합 기준월을 확인하고 기존 검증·재구축 흐름으로 이어간다.
- 업로드 마법사에서 시도별 모든 파일을 지정하고 기존 세션의 미완료 슬롯부터 재개할 수 있다. 재선택한 손상 파일은 해당 슬롯만 교체하며, 필수 멤버 점검 실패 상태에서는 등록 단계로 넘어가지 않는다.
- 원천 업로드를 8MiB 파트 순차 전송으로 바꿔 Next.js 프록시 기본 본문 한도에서 원본이 잘리는 문제를 수정했다. 수신 크기 불일치는 완료 전에 실패로 표시한다.
- multipart 완료 시 마지막 파트 크기를 중복 집계하지 않으며, 등록 체크섬은 조립된 원본 전체에서 계산한다. 완료한 파일 수와 등록 대기 상태도 갱신한다.
- 2026년 7월 이후 원천은 전남광주통합특별시 코드 `12`를 포함한 16개 시도로 검증하며, 이전 17개 시도 원천도 기준월에 따라 처리한다. 확장자 없이 저장된 내비게이션 7z 원본의 멤버 조회와 실행 이미지의 압축 도구도 보강했다.
- 반경 파생 테이블(`region_radius_parts`)을 `_next` 표에 먼저 재구축하고 짧은 이름 교체로 게시한다. 재구축 계산
  동안 반경 조회가 막히지 않고 배타 잠금은 교체 순간만 잡는다. 실패하면 기존 표가 그대로 남는다(G-01 후속 a2).
- 반경 파생 테이블 재구축의 잠금 획득 대기를 2초로 제한하고, 잠금 충돌만 30초 간격으로 최대 1시간 재시도한다. 연결 준비 중 재시도 예산을 넘겨도 새 잠금을 요청하지 않으며, 획득 후 기존 transaction의 lock_timeout을 복원한다.
- Dagster 유지보수 연결에서 PostgreSQL client_connection_check_interval을 10초로 설정해, worker 종료로 클라이언트 연결이 끊긴 뒤에도 장시간 쿼리가 남는 문제를 줄인다. 서버가 연결 단절을 감지하는 기능이며 모든 장애를 정확히 10초 안에 정리한다는 보장은 아니다. API 기본 연결 정책과 기존 SQL 시간 상한은 유지한다.

### Added
- 202610 DB 정상 게시와 원천 7종·전자지도 144개 레이어 전수 대조 결과, 실제 완료 화면과 전체 경과 85시간 11분 29초를 Wiki에 기록한다. 완료 원천 6종 재사용·유실분 복구 배치·실패·취소·중첩 구간을 구분한다. 새 ARM 이미지 배포·Geo 전용 키의 실제 서버 요청·두 브라우저 18개 실제 UI 검증과 원본 화면을 추가한다.
- [GitHub Wiki 운영 매뉴얼](https://github.com/digitie/kor-travel-geo/wiki/202610-Geo-DB-%EC%97%85%EB%8D%B0%EC%9D%B4%ED%8A%B8)에 실제 백업·주소 조회·원천 등록 성공 화면과 기준월·지원 범위·재개와 동일 실행 관찰 복구 절차·전체 DB 로드 및 단계별 실측 시간을 기록한다.
- API/CS 이미지 빌드에서 최종 Python의 stdlib checked-hash bytecode를 명시적으로 준비한다.
  API extra에 Common core와 기본 HTTP 생존 확인을 연결하며 Compose override 정산과 운영 효과는 별도다.
- 실제 repository origin을 명시한 경우에만 Common native incarnation 복구 센서를
  기본 STOPPED로 등록한다. 잘못된 설정은 센서만 건너뛰고 기존 정의 로딩을 보존한다.
- API shell CMD가 exec로 Uvicorn에 직접 종료 신호를 전달하도록 하고 host/port 확장을 보존한다.
- ARM64 GDAL wheel 빌드의 실제 2GiB OOM에 대응해 API/CS의 해당 pip 빌드만 직렬 컴파일한다.
  임시 setuptools 설정은 같은 layer에서 제거하며 런타임 동시성과 의존성 버전은 유지한다.
- Dagster 상세와 내장 콘솔을 사용자가 열 때 조회한다. 종료 실행은 자동 상세 조회를
  멈추고, 조회 장애는 다음 주기 또는 수동 갱신으로 복구하며 즉시 재시도 요청을 줄인다.
- 관리 지오코딩 화면에서 보조 도형 timeout 경고와 좌표를 함께 표시한다. 실행 취소와
  새 제출·화면 이탈의 요청 취소/늦은 응답 격리를 추가하고 사용자가 다시 실행해 복구할 수 있다.
- v2 후보에 optional `geometry_error`를 추가한다. point 확보 후 확인된 보조 geometry statement
  timeout이면 좌표를 보존하고 부분 실패를 명시한다. 다른 오류·사용자 취소는 성공으로 바꾸지 않는다.
- 관리 UI 서빙 릴리스 표·상세에서 데이터 지문과 실제 이전 릴리스의 동일성, 지문 누락을 표시한다. 현재와 이전 활성화의 지문이 모두 없으면 판정 불가 경고를 표시한다(T-325c).
- **데이터셋 `data_token` — 서빙 내용 지문(T-325a, ADR-069).** 활성 릴리스마다 v2 응답을 만드는 9표
  (`mv_geocode_target`·`tl_scco_{ctprvn,sig,emd,li}`·`region_radius_parts`·`tl_sppn_makarea`·`tl_spbd_buld_polygon`·
  `tl_sprd_manage`; v1 우편번호 전용 `postal_bulk_delivery`·`tl_kodis_bas`는 제외)의 내용 지문을 `ops.dataset_snapshots.data_fingerprint`
  (Alembic `0029_t325a_data_fingerprint`)에 저장하고 `data_token = "dd1-" + sha256(지문)[:32]`로 공개한다. 같은 데이터의
  재빌드·restore·rollback은 같은 토큰, 일변동·보조 표 단독 적재는 새 토큰이다. 지문은 10분(2026-10-18부터 30분) 안에 못 끝나거나 실패하면
  NULL로 활성화를 통과시키고(fail-open) `serving_releases.notes`에 `data_fingerprint_failed: <code>`를 붙인다(`timeout`·
  `schema_drift:<표>`·`superseded_during_scan`(스캔 중 다른 활성화)·`schema_missing`(0029 이전 DB)·`exception:<Class>`).
  `POST /v2/dataset/version`·`/v2/dataset/history`의 `DatasetVersionEntry.data_token`(지문 없는 릴리스는 생략)과 admin
  `ServingRelease.data_token`이 additive로 생겼다. 소비자 규약: `data_token` 동등성으로 판정, 없으면 판정 불가,
  `version_token`은 관측용.
- **v2 조회 응답의 `dataset{version_token, data_token}`(T-325b, ADR-069 D7).** `/v2/geocode`·`/v2/reverse`·`/v2/search`·
  `/v2/regions/within-radius` 응답 최상위에 그 답을 만든 로컬 데이터셋의 토큰을 싣는다(프로세스 캐시 TTL 10초, 활성
  릴리스가 없으면 생략, 외부 출처 후보가 섞여도 로컬 데이터셋 기준). additive 필드.
- **`ktgctl serving fingerprint-active [--dry-run]`(ADR-069 D9).** 배포 전 활성 릴리스 1건의 지문을 backfill하고
  `geo_cache`를 비운다. `--dry-run`은 READ ONLY transaction에서 같은 SQL·같은 timeout으로 경과 시간과 표별 해시만 출력한다.

### Changed

- **post-load 유지보수 SQL 문장 상한 30분 → 6시간**(`MAINTENANCE_STATEMENT_TIMEOUT`, G-01/#583, ADR-068 개정) — odroid
  `mv_refresh`가 30분 문장 상한에 취소되던 문제.
- **`data_token` 지문에서 `region_radius_parts` 제외**(ADR-069 개정 2026-10-18) — refresh마다 원천 `tl_scco_*`에서
  `ST_Subdivide`로 다시 만드는 파생 표다. 원천 무변경인데 호스트 간 비교에서 이 표의 지문만 달랐으며 플랫폼 차이로 추정한다
  (같은 호스트 재실행 결정성은 미확인). 지문 표 9 → 8,
  정의 변경으로 같은 데이터의 토큰이 한 번 바뀐다.
- **데이터 지문 쿼리 상한 10분 → 30분**(`DATA_FINGERPRINT_STATEMENT_TIMEOUT`, 소유자 결정 2026-10-18, ADR-069 D5 개정) —
  odroid 조용한 실측 240 s로 여유가 2.5배뿐이라 경합 시 NULL `data_token`(소비자 "판정 불가")을 줄인다.
- Dagster 구성요소가 Common의 선택 gRPC 상태 조회 CLI를 설치하도록 준비한다.
  live는 순수 생존 확인이며 정의/worker/DB readiness·자동 복구를 보장하지 않는다.
  실제 Manager 선언 적용과 운영 효과 검증은 후속이다.
- UI production build의 page 작업자를 2개로 제한해 제한된 builder의 메모리 포화를 줄인다.
- v2 보조 geometry는 같은 요청의 동일 building 조회와 miss를 공유하고 기존 geometry 재조회를
  생략한다. 요청을 넘는 cache나 pool·SQL·동시성 설정 변경은 없다.
- 보조 도형 timeout은 구조화된 driver primary 메시지로만 확인하며, 진단이 없거나 무관한
  DETAIL에 timeout 문구가 있는 DB 오류를 부분 성공으로 바꾸지 않는다.
- **`geo_cache` 키에 활성 릴리스(`version_token`)가 들어간다(T-325, ADR-069 구현 기록 10).** 활성화 직후 in-flight
  요청이 옛 답을 늦게 써도 새 릴리스에서는 닿지 않는다. 배포 직후 기존 캐시 행은 모두 miss다.
- **hot-swap preflight가 restore DB의 Alembic revision 불일치를 거부한다(T-325, ADR-069 구현 기록 14).** 0029 이전
  백업은 restore DB에 `alembic upgrade head` 뒤 swap한다(새 요청 필드 `allow_schema_revision_mismatch`로만 우회).
  hot-swap·rollback은 서빙될 DB의 활성 snapshot 지문을 상속하고, 없을 때만 rename 전에 2분 예산으로 스캔한다(넘으면 fail-open
  → `ktgctl serving fingerprint-active`). 지문 없이 기록된 활성화는 경고 로그와 `ktg_data_fingerprint_failures_total{reason}`로
  드러난다. 활성 릴리스 스탬프가 없으면 결과 캐시를 읽지도 쓰지도 않는다.
- **활성 릴리스마다 `geo_cache`(geocode·reverse 결과 캐시)를 비운다(T-325a, ADR-069 D6).** 기록과 같은 transaction에서
  지운다 — 지금까지는 `refresh_mv`만 비워서, MV refresh 없이 릴리스를 만드는 standalone 적재(SPPN 구역·우편번호·
  건물 SHP 등) 뒤에는 최대 30일 동안 옛 답이 캐시에서 나갔다. 활성화 직후 첫 조회는 캐시 miss다.
- **Dagster 복구·공통 운영 UI 채택(ADR-068).** 조회 장애를 UNKNOWN으로 격리하고 worker
  소유권·관측 lease를 원자적으로 확인한다. 복구 이력 100건 순회, DB/RPC 상한, step
  동시성 1, backup_verify에 한정된 인프라 재시도를 적용한다. common 로그인·메뉴·
  50행 Dagster 목록/상세를 사용하며 오류 시 마지막 정상 snapshot을 보존한다.
  React 19·Node 22로 이관한다. API DTO 변경 없음.
- **공유 Dagster plane 선행 작업(T-324).** Dagster 이미지가 `constraints-dagster.txt`로 dagster 1.13.24 계열과
  주요 라이브러리를 exact 설치하고 base image를 digest로 고정한다. `/v1/ops/dagster/summary`·`/runs/{run_id}`는
  geo code location의 repository·run만 보여 준다(다른 location의 run id는 `not_found`). `scheduled_backup`·
  `backup_retention_janitor_daily`·`run_failure_sensor`는 코드 기본값이 RUNNING이 됐고(운영 상태 그대로),
  run-failure sensor는 자기 location의 run만 감시한다. 응답 스키마 변경 없음.
  공유 instance의 run 최대 실행 시간 기본값(6시간)을 넘을 수 있는 `full_load_batch`·`load_source`·`db_restore`·
  `backup_restore_drill`은 job tag `dagster/max_runtime=86400`(24시간)을 싣는다. 나머지 job은 공유 기본값.
- **지번 주소의 번지를 읍면동·리 바로 다음 토큰으로 읽는다(T-320).** `parse_address`가 마지막 숫자를
  번지로 잡아 `서울특별시 노원구 상계동 1234 주공아파트 101동 1203호`가 v1 `type=parcel`·v2
  `jibun_address`에서 1203번지(운영: 노원검문소, 동일로 1794)로 오답 OK됐다. 이제 읍면동·리가 있는 지번
  파싱은 그 바로 다음 토큰(`681`, `199-40`, `산 12-3`, `31-2번지`, 부번까지 적은 `642-16호`)을 번지로 쓰고
  뒤따르는 호수·층·동 번호는 `detail`로 남긴다(같은 입력은 1234번지로 찾아 해당 행이 없으면 NOT_FOUND).
  번지에 붙은 문장부호·글자(`737.`, `737번지.`, `'737'`, `산1-1번지일원`, `123일대`)는 예전처럼 번지 뒤
  `detail`이고, 번호에 바로 붙은 `1203호`·`2층`·`101동`·`3번출구`·`737번지2층`만 번지가 아니다. 그
  자리에 번지가 없는 입력(`… 역삼동 스타벅스 2층`, `… 상계동 1203호`)과 동·리 이름 속 숫자뿐인 입력(`서울특별시
  관악구 신림1동`, `… 애월읍 하귀1리`)은 번호 없는 주소(`서울특별시 관악구 신림동`과 같은 취급)다 — v1
  `/v1/address/geocode`는 NOT_FOUND 대신 VWorld `ERROR`/`INVALID_TYPE`(HTTP 400), `/v1/address/zipcode`는
  NOT_FOUND 대신, `/v1/admin/normalize`는 200 대신 `E0101`(400)을 돌려주고, v2 `query`는 예전처럼 행정구역
  후보 fallback으로 간다. 도로명 파싱과 읍면동·리가 없는 입력(`코엑스 123`)은 그대로다.
  v2 `query` gate는 이 parser 결과를 그대로 쓰도록 단순화해 `… 삼평동 681 101호`·`… 역삼동 737 2층`·`… 신천동
  29 롯데월드타워 123층`도 앞 번지로 지번 lookup한다.
- **세종특별자치시 지번 주소를 v2 `query`로도 찾고, 지번 lookup이 시군구 없이 index를 끝까지 탄다(T-320).**
  세종은 시군구가 없어(MV `sgg_nm` NULL, 운영 27,879행) T-317 gate를 통과하지 못했고, v1 `type=parcel`·
  `jibun_address`는 `idx_mv_jibun_name_exact`를 시도 범위 전체로 훑으면서 리 이름만 봐 `세종특별자치시
  전의면 신흥리 123`이 조치원읍 신흥리 123(군청로 87-16)으로 오답 OK됐다. 이제 세종 지번 lookup은
  `sgg_nm IS NULL`과 읍면동·리를 함께 거는 별도 SQL을 쓴다(운영 EXPLAIN: Index Cond에 `sgg_nm IS NULL`·번지·
  `li_nm`, 13 buffers/0.18ms — 기존 경로 434 buffers/5.3ms). 다른 시도에서 시군구를 빠뜨린 입력은 그대로
  시군구 조건 없이 찾는다.
- **원천 기준월을 `load_manifest`에서 읽어 MV refresh·백업의 대형 테이블 전수 scan을 없앴다(T-319).**
  serving release 기록(MV refresh 끝단, 적재 CLI, 직접 서빙 적재)과 백업 preflight manifest가 원천 테이블마다
  `SELECT max(source_yyyymm)`을 parallel seq scan했다(인덱스 없음 — `tl_navi_buld_centroid`·
  `tl_spbd_buld_polygon` 각 1,070만 행; 2026-09-28 운영 백업 preflight 11분). 이제 두 곳 모두
  `load_manifest.source_yyyymm` 한 번 조회로 끝난다. manifest 행이 없는 테이블은 scan하지 않고, 행이 있으면
  active serving release의 기준월을 이어 쓰며(T-319 이전 백업을 복원만 한 DB), 비었거나 release에도 없으면
  "모름"(`null`)으로 둔다. 도로명주소 한글·위치정보요약·내비게이션 건물·SHP 건물 polygon 적재기가 적재
  row의 최댓값을 같은 transaction에서 manifest에 남기고(지번·출입구·일변동·구역은 원래 남겼다), SHP·구역
  full 적재의 `TRUNCATE`는 같은 transaction에서 manifest 행도 지운다. 마지막 적재가 이기는 값이라 평소(전국
  적재·같거나 새 기준월 재적재·일변동)는 옛 `max()`와 같고, 더 옛 기준월을 upsert로 덮어 새 row가 남는 경우만
  다르다. Alembic `0028`이 manifest 행이 없는 테이블에 한해 옛 조회와 같은 값을 한 번 backfill하고(배포 때 그
  테이블들 seq scan 1회), T-319 이전 일변동이 남긴 도로명주소 한글 행은 다시 계산해 `GREATEST(기존, max)`로
  올린다. 복원·hot-swap은 migration을 돌리지 않으므로 옛 백업을 복원한 DB는 serving으로 올리기 전에
  `alembic upgrade head`를 돌린다. 출력 형태(`source_set.yyyymm_by_kind`)는 그대로다.
- **DB 수명주기 capability 후속 정리(T-321, T-312 리뷰 low).**
  hot-swap plan/execute/rollback은 요청의 `maintenance_database`(`--maintenance-db`)를 실제로 조회한다 — 전에는
  항상 `postgres`를 봐서 hardened cluster에서 다른 maintenance DB를 쓰면 잘못 거절되거나 잘못 통과했다. 이름은 조회
  전에 식별자 검증하고(형식 오류는 `E0100`), cluster에 없는 DB도 instance 미지원(`E0410`)이 아니라 입력 오류
  `E0100`이다(`CREATEDB`가 없는 공용 instance는 그대로 `E0410`). 요청이 고른 이름은 capability 캐시에 넣지 않는다(`GET /v1/admin/db-capabilities`는 계속 `postgres`
  기준). `db_restore`의
  `E0410` `hint`와 admin UI 복원 위저드가 공용 instance 복원 절차(cluster admin이 app role 소유의 빈 DB를 만든 뒤
  `ktgctl restore create --target-dsn`)를 안내한다 — UI는 DSN 자격증명을 받지 않고 게이트 범위도 그대로다.
  E0410으로 거절된 hot-swap plan도 dry-run처럼 `serving_release.hot_swap_plan` `denied` 감사 행을 남긴다. Dagster
  daily restore drill schedule은 미지원 instance에서 tick을 `SkipReason`으로 건너뛰어 매일 `Failure` run이 쌓이지
  않는다(op guard는 2차 방어선으로 유지). 공용 instance 백업을 dump owner role(`kor_travel_geo_app`,
  `shared_admin`)이 없는 다른 cluster에 superuser로 복원할 때 그 role을 `NOLOGIN`으로 먼저 만드는 절차를
  `docs/t046-db-backup-restore.md`에 추가했다.
- **공용 DB instance에서 불가능한 DB 수명주기 기능을 일찍 거절하고, app role 백업을 복원 가능한 형식으로 바꿨다(T-312).**
  hot-swap plan/execute/rollback·restore drill·blue-green scratch full-load·`db_restore`는 `CREATEDB`와 maintenance
  DB `postgres` `CONNECT`가 필요한데, 공용 instance(T-308)의 app role에는 둘 다 없어 job을 만든 뒤 raw DB 오류로
  늦게 실패했다. 이제 연결 role을 조회(5분 캐시)해 부족하면 job 생성 전에 `E0410`(HTTP 409, "공용 DB instance에서는
  지원하지 않음 — 운영자가 manager ktdctl로 수행")으로 거절하고, Dagster `db_restore`/`backup_restore_drill`/
  `full_load_batch`(scratch) op도 시작 시 같은 사유로 멈춘다. `KTG_DB_LIFECYCLE_MODE=auto|enabled|disabled`(기본
  `auto` — 전용 superuser instance는 그대로 전부 허용), `GET /v1/admin/db-capabilities`를 추가했고 admin UI 백업/복원
  화면이 이를 읽어 복원 제출·hot-swap 버튼을 비활성화하고 안내한다. `pg_dump` 형식은 그대로(owner·ACL 포함 —
  admin의 `x_extension` USAGE grant가 superuser 복원에서 살아남는다)이고, 비-superuser로 복원할 때만
  `pg_restore --no-owner --no-privileges` + 대상 DB에 미리 만들어진 extension/`x_extension` TOC entry
  제외(`--use-list`)로 복원한다(superuser 복원은 기존과 동일). 복원 smoke test는 대상 DB owner의 extension schema
  `USAGE`도 확인한다. cluster admin 복원 절차는 `docs/t046-db-backup-restore.md` "공용 DB instance (T-312)".
- **`/metrics` scrape가 DB를 조회하지 않고, `geo_cache` 전수 scan을 기본 경로에서 없앴다(T-310).**
  15초 scrape마다 돌던 `geo_cache` 전수 집계가 공용 PostgreSQL instance에서 geo tenant 논리 읽기의
  대부분이었고, statement timeout·crash 창의 `OperationalError`가 그대로 `/metrics` 503이 됐다. 이제
  DB 기반 gauge는 API lifespan refresher가 `KTG_METRICS_DB_REFRESH_INTERVAL_SECONDS`(기본 60초)마다
  source별 5초 상한으로 갱신하고, 실패하면 last-good 값을 유지한 채
  `ktg_metrics_db_refresh_errors_total{source,error_type}`로만 센다(새 gauge
  `ktg_metrics_db_refresh_last_success_timestamp_seconds{source}`). 기존 metric 이름·label은 그대로지만
  `ktg_cache_entries`는 통계 추정치, `ktg_cache_hits`는 마지막 통계 초기화 이후 `geo_cache` UPDATE 누적
  수로 의미가 바뀐다. `GET /v1/admin/cache/metrics`도 기본은 추정치(`exact=false`)이고 `?exact=true`만
  전수 집계를 돌린다 — 관리 UI 캐시 화면에 "정확히 세기" 버튼을 추가했다.
- **`pg_stat_statements` capture를 이 tenant의 role로 한정하고 기본 주기를 5분 → 15분으로 늘렸다(T-310).**
  공용 instance에서는 같은 DB에도 다른 role의 statement가 쌓여 snapshot top-N에
  `<insufficient privilege>` 항목이 섞였다. `KTG_OPS_PG_STAT_STATEMENTS_CAPTURE_INTERVAL_MINUTES`를
  명시한 배포는 그 값이 유지된다.
- **DB 오류 응답을 원인별로 나눴다(T-309).** 연결은 됐지만 `statement_timeout`(57014)·
  `lock_timeout`(55P03)·서버 측 취소로 끝나지 못한 쿼리는 새 `DatabaseTimeoutError`(`E0504`,
  HTTP 504)로 반환하고 `KTG_PG_DSN` 힌트를 주지 않는다(이전에는 모든 `OperationalError`가 "DSN을
  확인하라"는 503이었다). 연결 실패·인증/권한 실패·연결 수 한도·서빙 MV 미populate는 `E0500`/503을
  유지하되 각자의 메시지·힌트를 쓴다. VWorld 호환 경로는 `SYSTEM_ERROR` envelope를 유지한다.
  `ktg_api_db_errors_total`의 `error_type` 라벨은 분류 이름(`statement_timeout`, `lock_timeout`,
  `query_canceled`, `connection_failed`, `auth_failed`, `too_many_connections`, `mv_not_populated`)이
  되고, 분류 밖 오류만 예전처럼 예외 클래스 이름이다. 상세: `docs/t309-db-error-classification.md`.
- **`/v1/readyz`에 `components.serving`을 추가했다(T-309).** 서빙 MV가 비었거나 populate 안 됐거나
  없으면 HTTP 200 + `ready=true` + `degraded=true`로 알린다(`count(*)` 없이 카탈로그 + `EXISTS`).
  최초 적재 전 빈 DB는 정상 상태일 수 있어 503으로 올리지 않는다.
- **v2 geocode의 도로 fallback·보조 후보 조회가 도로 테이블 전체 스캔을 하지 않는다(T-311).**
  지번·미존재 주소처럼 `NOT_FOUND`로 끝나는 요청과 보조 도로 후보를 붙이는 요청이 매번
  `tl_sprd_manage` 87.5만 행을 훑어 운영에서 2.7~3.6초(cold 16초, 5초 statement timeout 초과)
  걸리던 것을, 새 trigram GIN 인덱스(`idx_sprd_manage_rn_nrm_trgm`, Alembic
  `0027_t311_road_rn_trgm`)로 후보만 읽게 바꿨다(운영 데이터 사본 로컬 실측 중앙값 2.5초 → 22ms).
  결과는 전체 스캔과 같다. district 후보 검색은 JIT를 끈다(운영 warm 0.53초 → 약 0.2~0.3초).
- **PostgreSQL 기본 접속을 은퇴한 전용 instance `127.0.0.1:12500` → 공용 제어 평면 instance
  `127.0.0.1:11000`으로 맞췄다(T-313).** T-308(manager ADR-45)로 geo DB가 공용 instance로 이관되고
  `12500`은 2026-09-28 은퇴했다. `Settings.pg_dsn` 기본값, `alembic.ini`,
  `scripts/docker_app.sh`·`scripts/fullload_test.sh`의 `KTG_DB_PORT`/DSN 기본값, `.env.dev.example`·
  `.env.prod.example`, `docs/ports.md`·아키텍처/복구 문서·staging 런북(psql `-p 11000`)을 갱신했다.
  기본 role은 `kor_travel_geo_app`이고 비밀번호는 placeholder(`change-me`)라 실제 접속에는 항상
  `KTG_PG_DSN`을 명시한다. 명시적으로 `KTG_PG_DSN`을 주는 배포(manager compose·prod env)는 동작
  변화가 없다. 앱 role은 NOCREATEDB라 `KTG_TEST_PG_DSN` 통합 테스트 예시는 CREATEDB 권한이 있는
  로컬/dev PostGIS를 가리키도록 바꿨다. `scripts/benchmark_query_performance.py`의 오류 메시지
  DSN 마스킹은 특정 계정명(`addr:addr@`) 대신 임의의 `user:password@`를 가린다.
- **Prometheus 계측 metric name prefix를 `kor_travel_geo_`에서 `ktg_`로 변경했다(T-305).**
  API 계측(`src/kortravelgeo/infra/metrics.py`, 44개 metric)과 admin UI 자체 계측
  (`kor-travel-geo-ui/lib/metrics.ts`, `kor_travel_geo_ui_*` → `ktg_ui_*` 5개)를 모두
  포함한다. DB 이름(`kor_travel_geo`, `kor_travel_geo_dagster` 등)·백업 파일명 prefix·
  벤치마크 job 이름 등 같은 문자열을 공유하는 다른 식별자는 그대로 두었다 — 실제
  Prometheus metric 식별자만 대상. 기존 `kor_travel_geo_*` 시계열은 이 배포 이후 더 이상
  갱신되지 않고(Prometheus에서 stale 처리), 같은 데이터가 `ktg_*` 이름으로 새로 시작된다 —
  기존 Grafana 패널/알림 규칙이 metric 이름을 하드코딩했다면 갱신이 필요하다(이 저장소
  기준 kor-travel-docker-manager repo에는 metric 이름을 하드코딩한 대시보드/알림 파일이
  없음을 확인했다).
- **SQLAlchemy 허용 범위를 `>=2.0.35,<2.1` → `>=2.0.35,<2.2`로 넓혔다(T-316).** 2.1의
  TypeVarTuple 기반 `Row` 타입 때문에 `text()` 결과의 `scalar_one()`/`scalars().all()`이
  mypy에서 `Never`로 추론되던 9곳에 변수 타입 주석만 달았다(런타임 동작 변화 없음). 2.1은
  `postgresql://` URL의 기본 DBAPI를 psycopg2 → psycopg 3으로 바꾸므로, Dagster instance
  storage(`KTG_DAGSTER_PG_URL`)가 드라이버를 조용히 바꾸지 않도록 `kor-travel-geo-dagster`는
  `sqlalchemy<2.1`로 묶어 두었다(API 이미지는 2.1, Dagster 이미지는 2.0 유지). 본 라이브러리는
  DSN을 항상 `postgresql+psycopg://`로 정규화하므로 이 기본 드라이버 변경의 영향을 받지 않는다.

### Added
- **Dagster 백업 보존 janitor job + 일일 스케줄(`backup_retention_janitor_daily`, 06:00 KST)을 추가했다.**
  T-230 janitor leaf(`client.run_backup_retention_janitor`)를 verify/copy/restore-drill과 같은 모양의
  `@op`/`@job`으로 감싸고 `STOPPED` 기본 스케줄을 붙였다. T-239 스케줄 백업을 켜면 매일 4.4 GB짜리
  archive가 쌓이는데 지금까지 만료 archive를 지우는 주기 실행이 없었다(on-demand API/CLI뿐) — 스케줄
  백업과 함께 켜서 TTL로 디스크 사용을 유계로 만든다 — 상한은 약
  `ceil(KTG_BACKUP_ARTIFACT_TTL_DAYS × 24 / KTG_BACKUP_SCHEDULE_INTERVAL_HOURS)`본(`keep_min`은
  하한이지 상한이 아니다; 기본 TTL 30일·24h면 ~30본 × 4.7 GB ≈ 140 GB라 배포마다 TTL을 정해야 한다,
  prod는 7일 → ~8본 ≈ 38 GB). `failed_count > 0`이면 `Failure`로 실패 sensor가 울리고,
  `skipped_locked`는 경고 로그 + no-op 성공, 음수 `keep_min_count`는 leaf 호출 전 `Failure`다.
- **Dagster 관측 API를 추가했다.** `GET /v1/ops/dagster/summary`와
  `GET /v1/ops/dagster/runs/{run_id}`가 Dagster webserver GraphQL을 읽어 admin UI용
  summary/run detail DTO로 반환한다. Dagster가 내려가도 HTTP 200 `status="unavailable"`로
  장애 상태를 표현하며, backend SSRF 방어를 위해 scheme/host/path allowlist를 적용한다.
- **Dagster 관리자 관측 화면(`/admin/dagster`)을 추가했다.** OpenAPI 생성 타입 기반
  React Query hook으로 Dagster summary/run detail API를 읽고, repository·asset·job·최근 run·
  schedule/sensor tick을 표시하며 Dagster webserver를 sandbox iframe으로 임베드한다.
- **파일 관리 화면(`/admin/files`)과 통합 파일 인벤토리 API를 추가했다.**
  `GET /v1/admin/storage/files`는 원천 파일 그룹·백업/산출물(artifact)·DB에 등록되지 않은
  저장소 객체를 한 목록으로 반환하며, 각 항목의 lifecycle(서빙 사용 중/구성 대기/미사용/
  진행 중/미등록/격리 등), 사용 여부(활성 매칭 세트 포함), 임시 여부, 받은 시각·등록·검증·
  마지막 적재 시각과 연결 정보(업로드 세션·매칭 세트·작업)를 제공한다.
  `GET /v1/admin/storage/files/source-groups/{id}`는 파일·업로드 이력·매칭 세트 사용처·
  미해결 저장소 이슈까지 연결 체인을 추적한다. 마지막 적재 시각은 기존
  `match_set_items → match_sets.last_load_job_id → load_jobs` 체인에서 도출하므로
  DB 스키마 변경 없이 동작한다.

### Changed
- **Prometheus pull 계측과 관리자 UI 제품명을 정리했다.** UI의 정확한 aggregate scrape 경로
  `/api/metrics`는 `no-store` 응답으로 Prometheus가 인증 없이 pull할 수 있게 했고,
  Web Vitals 수집(`/api/metrics/web-vitals`)과 나머지 API는 기존 세션 게이트를 유지했다.
  API에서 매칭되지 않은 404 요청은 원시 URL을 metric label로 사용하지 않고 안정적인
  `/<unmatched>` route label로 집계해 임의 URL에 의한 time-series cardinality 증가를 막는다.
  HTTP method label은 표준 method allowlist 밖의 값을 `other`로 접고, Web Vitals name/rating/route와
  값은 유한한 allowlist·known page route·non-negative finite 검증을 거친다.
  브라우저 제목·로그인·모바일 상단·사이드바 브랜드 표기는 `Geocoder Admin UI`로 통일했으며
  내부 패키지명·인증 audience·metric prefix는 호환성을 위해 유지했다.
- **최신 `kor-travel-map` 기준으로 admin 메인 콘텐츠의 전체 look and feel을 보정했다.**
  제목·본문·설명 타이포그래피, 패널/카드 내부 여백과 계층, 표 본문 밀도, 상태 요약과 반응형
  콘텐츠 여백을 맞췄으며 기존 blue 색상톤은 유지했다. 공용 컨트롤·배지·메뉴·focus 상태와
  모바일 drawer overlay까지 함께 정렬했다.
- **최신 `kor-travel-map` admin workbench의 look and feel을 geo admin에 동기화했다.**
  접힘 가능한 좌측 Rail-Workbench, header band, 조밀한 운영 상태 strip, 경계 중심
  Panel/Card/Badge 표면과 개요·데이터 관리·수집 파이프라인·모니터링·시스템 메뉴 그룹을
  적용했다. 기존 geo 라우트·API·인증·폼 흐름과 현재 제품의 blue 색상 토큰은 유지하고,
  map의 녹색 팔레트는 가져오지 않았다.
- **PostgreSQL 기본 접속을 `localhost:5432` → `127.0.0.1:12500`(geo 전용 인스턴스)으로 맞췄다.**
  `kor-travel-docker-manager` ADR-37 / PR #176(2026-08-17)이 prod PostgreSQL을 프로젝트별 전용
  인스턴스로 나누고 포트를 `12x00` 대역으로 정렬했다(geo `12500`; `5432`를 듣는 것은 이제 없다).
  이 저장소는 manager를 포트 source of truth로 삼으므로 `Settings.pg_dsn` 기본값, `alembic.ini`,
  `scripts/docker_app.sh`·`scripts/fullload_test.sh`의 `KTG_DB_PORT`/DSN 기본값, `.env*.example`,
  `CLAUDE.md`·`docs/ports.md`·개발환경/아키텍처 문서·staging 런북(psql `-p 12500`)을 갱신했다. 명시적으로 `KTG_PG_DSN`을 주는
  배포(manager compose·prod env)는 동작 변화가 없다. 컨테이너 안 `psql`도 `-p 12500`이 필요하다.
- **관리 UI를 Hallmark Workbench 디자인 시스템으로 전면 개편했다.** 청록 기반 OKLCH 토큰,
  고정 작업 레일과 작은 화면 drawer, 경계 중심 panel, 조밀한 관리 홈을 모든 운영 화면에
  적용했다. 라우트·인증·API·폼 흐름은 유지하며, 320px부터 데스크톱까지 같은 정보 구조로
  사용할 수 있다.
- **관리 UI를 shadcn(radix-nova) 기반으로 전면 개편했다.** 수제 CSS 위젯(버튼·폼·탭·모달·
  배지·진행 바)을 공용 컴포넌트 체계로 통합하고, 네비게이션을 워크플로우 그룹(데이터 관리/
  백업·운영/시스템/설정)으로 재편했으며 중복 별칭 그룹은 제거했다. `/admin`은 리다이렉트
  대신 운영 상태 요약이 있는 관리 홈을 렌더한다.
- 파괴적 액션(백업본 삭제, 작업 취소, 공개 API 키 폐기, 전체 재검증, 원천 그룹 정리)에
  확인 다이얼로그를 표준화했고, 유지보수 윈도우의 confirmation 기본값을 제거해 운영자가
  직접 입력해야 실행되도록 했다. typed confirmation 입력은 실시간 일치 피드백을 보여 준다.
- 데이터 형태별 입력 검증·보조를 강화했다: 기준년월(YYYYMM 월 범위 + 최근 개월 선택),
  PostgreSQL 식별자·URL·S3 버킷·정수 범위 zod 검증(한국어 메시지), 복원 대상 DB 자동완성,
  백업 프로파일/유지보수 kind 한국어 설명.
- 화면 문구를 간결화했다: 페이지 제목 한국어 통일(`lib/admin-pages.ts` 단일 소스),
  `라벨 (api_field)` 병기와 장황한 상시 설명을 도움말 아이콘(HelpTip)으로 이동, 작업
  결과는 toast + '최근 결과' 패널로 일원화.
- mock Playwright 스펙은 admin 로그인(fail-closed) 뒤에 있으므로 `PLAYWRIGHT_MOCK_LOGIN=1`
  글로벌 로그인(storageState)으로 실행한다 (`docs/live-e2e.md` 참고).

### Fixed
- **"…로N가" 법정동 지번 주소와 v2 자유 텍스트 지번 query가 geocode되지 않던 문제를 고쳤다(T-317).**
  `parse_address`가 `태평로1가`·`종로1가`·`을지로2가`처럼 숫자+`가`로 끝나는 법정동 토큰을
  도로명(`태평로`)+건물번호(`1`)로 읽어 `서울특별시 중구 태평로1가 31`이 도로명 주소로 파싱됐다.
  이제 이 토큰은 번호 탐색에서 빼서 법정동+지번(`emd=태평로1가`, 31-0)으로 읽고, 동 뒤에 도로명
  주소가 이어지면(`… 태평로1가 세종대로 110`) 그 도로명 주소를 읽는다. 동 이름만 있으면
  (`태평로1가`) 번호 없음(`InvalidAddressError`)이다. 운영 MV 기준 "…로N가"·"…로" 법정동의 고유
  지번 입력 13,744건 정답 파싱이 0%→98.4%가 됐고(나머지는 `세종로`·`남성로`·`시장북로`처럼 `가`
  없이 `로`로 끝나 도로명과 구별되지 않는 동), 0.5% 표본 도로명 주소 파싱 결과는 한 건도 바뀌지 않았다. `POST /v2/geocode`의 `query`는 시도·시군구·읍면동(리)을 모두
  갖춘 지번 주소이고 번지가 읍면동(리) 바로 다음 토큰이면 지번 lookup으로 보낸다(이전에는 항상
  도로명 lookup이라 `{"query": "경기도 성남시 분당구 삼평동 681"}`이 NOT_FOUND). `parse_address`는
  마지막 숫자를 번지로 잡으므로 뒤따르는 호수·층·출구 번호(`상계동 1234 주공아파트 101동 1203호`
  → 1203, `역삼동 737 2층`, `삼평동 판교역 1번출구`)나 동·리 이름 속 숫자(`관악구 신림1동`,
  `애월읍 하귀1리`)가 번지가 되는 query, 그리고 행정구역이 빠진 지번 파싱(`코엑스 123`,
  `삼평동 681`)은 엉뚱한 번지 OK와 전국 지번 index 스캔(운영 cold 수~수십 초 → statement_timeout
  503)을 피하려고 이전처럼 도로명 lookup·fallback 경로에 둔다. 세종특별자치시는 시군구가 없어
  (MV `sgg_nm` NULL) `세종특별자치시 조치원읍 신흥리 123` 같은 query도 이 경로에 남는다(지번
  lookup은 `jibun_address`로 요청). 명시 필드(`road_address`/`jibun_address`)와 v1 `type` 의미,
  v1 `type=parcel`·`jibun_address`의 번지 파싱 규칙은 그대로이며, 지번 lookup 결과에는 도로
  geometry 보조 후보 조회를 붙이지 않는다. **동작 변경**: 번호 없이 "…로N가" 동 이름만 있는
  입력(`서울특별시 중구 태평로1가`)은 이제 `InvalidAddressError`라, v1 `GET /v1/address/geocode`는
  이전의 NOT_FOUND 또는 `태평로 1`·`태평로1가 1`로 읽은 엉뚱한 OK 대신 400 `INVALID_TYPE`을
  돌려주고 `GET /v1/address/zipcode`(주소 조회)·`POST /v1/admin/normalize`도 400이 된다(`테헤란로`처럼 번호 없는
  도로명과 같은 취급). v2 `query`는 이 경우 도로/행정구역 후보 fallback으로 간다.
- **라이브 e2e에서 나온 경미 결함 6건을 정리했다(이슈 #515).** 로그인 페이지가 인증이 필요한
  `/api/runtime-config`·web-vitals를 호출해 매번 401 콘솔 오류를 남기던 것을 호출하지 않도록 했고,
  닫힌 모바일 드로어가 화면 밖에서 여전히 Tab 포커스를 받던 것을 `visibility`로 탭 순서에서
  제외했다(데스크톱 사이드바는 영향 없음). `/admin/tables`가 복원·hot-swap 직후 모든 테이블을
  0행으로 표시하던 것은 `n_live_tup`이 0으로 초기화되기 때문이라, 플래너가 쓰는
  `pg_class.reltuples`로 폴백한다. 제목이 없던 관리 페이지 8개에 `metadata`를 추가하고,
  `/admin/ops`가 아무 작업 전에도 가짜 `{"status":"READY"}`를 보여주던 것을 빈 상태 안내로,
  공개 API 키를 폐기해도 화면에 남아 있던 평문을 지우도록 고쳤다.
- **320/375px에서 관리 표와 원천 파일 카드가 화면 밖으로 잘려 접근할 수 없던 문제를 고쳤다(이슈 #514).**
  grid/flex 자식의 기본 `min-width: auto`와 카드 그리드의 `minmax(260px, …)` 하한 때문에 좁은 화면에서
  내용이 컨테이너를 넘었고, 전역 `overflow-x: clip`이 그것을 스크롤 대신 숨겼다. 이제 표는 전용 가로
  스크롤 영역(`role="region"`, 키보드 포커스 가능 — 정렬 헤더가 버튼이라 브라우저가 스크롤러에 자동
  포커스를 주지 않는다)을 갖고, 카드 그리드는 좁은 화면에서 가용 폭까지 수축한다.
- **로그아웃한 세션 쿠키로 관리 화면과 런타임 설정에 계속 접근되던 문제를 고쳤다(이슈 #513).**
  세션 폐기 목록이 모듈 스코프 `Map`이었는데 번들러가 `lib/auth.ts`를 레이어(라우트 핸들러 /
  페이지 SSR / Edge middleware)마다 **별도 인스턴스로** 내보내, 로그아웃 라우트가 채운 목록을
  페이지 쪽에서는 볼 수 없었다. 그래서 복사해 둔 쿠키로 `/admin`이 그대로 렌더되고
  `/api/runtime-config`가 VWorld API 키를 돌려줬다. 이제 폐기 목록을 `globalThis`에 고정해 같은
  프로세스의 모든 레이어가 공유하고, 페이지(`/admin/*`·`/debug/*`)와 키를 반환하는 라우트가
  요청 게이트를 Next 16의 **`proxy.ts`(Node 런타임)**로 옮겨 pre-render 단계에서 authoritative하게
  막는다 — 레이아웃 `redirect()`는 인가 경계가 될 수 없다(RSC 요청에는 렌더 payload가 함께 스트리밍되고,
  클라이언트 내비게이션은 레이아웃을 아예 건너뛴다). 게이트가 건너뛰던 `*.js` 동적 라우트와
  `/api/metrics`도 함께 막히고, 재로그인 시 원래 가려던 경로(`?next=`)가 보존되며, 인가 401 응답은
  `cache-control: no-store`다.
- **관리 콘솔이 라이브 SSE 스트림으로 브라우저 연결을 고갈시키던 문제를 고쳤다(이슈 #512).**
  원천 파일 업로드 탭은 "재개 가능한 업로드" 행마다, 백업 화면은 진행 중 job마다 `EventSource`를
  열었다. `EventSource`는 수명 내내 연결 하나를 점유하고 브라우저는 origin당 6개(HTTP/1.1)가
  한도라, 행이 그만큼 쌓이면 내비게이션·데이터 로드·로그아웃까지 수 분간 멈췄다. 이제 두 화면 모두
  공유 상한(`MAX_LIVE_SSE_STREAMS`)만큼만 최근 항목을 실시간 구독하고, 나머지는 목록 폴링으로
  갱신한다(업로드 세션 목록은 진행 중일 때만 10초 주기 폴링). 진행 중이지만 이벤트가 오지 않는
  `failed_*` 세션은 슬롯을 차지하지 않는다.
- **표 셀이 불필요하게 remount되던 문제를 고쳤다.** `VirtualTable`이 컬럼 정의를 바꿀 때마다 셀
  렌더러를 새 클로저로 감싸 React가 이를 새 element type으로 보고 셀 subtree를 통째로 재생성했다.
  상태를 가진 셀(위 SSE 진행률 등)이 무관한 리렌더마다 끊겼다 다시 연결되던 원인이다.
- **로그인/세션 검증 SSR이 Next 16 `ReadonlyHeaders`에서 `?.get is not a function`으로 500나던 버그를
  고쳤다.** `lib/auth.ts`의 `headersFrom`이 `"headers" in source`로 Request/Headers를 구분했는데, Next 16의
  `headers()`가 돌려주는 `ReadonlyHeaders`가 자체 `headers` 속성을 노출해 그 heuristic이 HeaderReader가 아닌
  내부 객체로 파고들었다. 이제 호출 가능한 `get`으로 HeaderReader를 판별한다. 세션 쿠키를 가진 사용자가
  `/login`(및 `headers()`를 넘기는 서버 컴포넌트)을 렌더할 때 발현했다. 회귀 테스트 추가.
- 브라우저가 내부 전용 Dagster URL 또는 loopback 주소를 iframe으로 요청하지 않도록 공개
  Dagster URL만 허용했고, iframe sandbox의 `allow-same-origin` 권한을 제거했다.
- Admin Settings에서 생성한 공개 API key와 VWorld 키의 브라우저 보관을 `localStorage`에서
  현재 탭 메모리로 바꿨다. 새로고침·새 탭 뒤에는 다시 입력해야 하며, XSS 뒤 장기 보관 위험을
  줄인다.
- mock Playwright 로그인 상태를 각 브라우저의 user-agent fingerprint에 맞춰 만들고,
  업로드 목록 갱신·virtual table 키보드 조작·동적 목록의 안정 key를 보강했다.
- `kor-travel-map` 같은 서버 클라이언트가 공개 API key를 URL query에 남기지 않도록
  `X-KTG-API-Key` header 인증을 추가했다. 이 header는 v1/v2 public endpoint에만 적용되고
  Admin API 역할을 부여하지 않는다. query/header 충돌, 같은 위치의 중복 key, shape 오류는
  trusted proxy 여부와 무관하게 거부하며 non-ASCII 입력도 500 없이 인증 실패로 처리한다.
  9개 public operation의 OpenAPI에 header 길이 제약과 실제 401 envelope를 명시하고 frontend
  생성 타입과 API reference를 함께 갱신했다.
- Admin UI 로그인 CSRF origin 검사에 `KTG_UI_PUBLIC_ORIGINS` 신뢰 목록을 추가했다. TLS 종단
  프록시가 `X-Forwarded-Proto=https`를 주입하지 못해 내부 origin이 `http`로 재구성되는 운영
  환경에서도, 명시한 공개 HTTPS origin의 로그인 요청은 허용하고 나머지 외부 origin은 계속 거부한다.
- Admin 로그인·공개 API key 보안 후속을 보강했다. 잘못된 username에서도 PBKDF2를 수행해
  username timing 차이를 줄이고, 로그아웃 감사 기록은 유효 세션 폐기 때만 남긴다.
  공개 API key 검증의 process-local TTL 캐시를 제거해 key 폐기가 모든 API worker에 즉시
  반영되도록 했다.
- Admin UI React Doctor 경고 34건을 모두 제거했다. role 기반 모달은 native `dialog`로 바꾸고,
  대형 admin 컴포넌트는 reducer와 하위 패널로 분리했으며, virtual table 접근성 role 흉내와
  web storage 오탐을 정리해 React Doctor `ok=true`, warning 0 상태로 맞췄다.
- T-278 Admin UI에서 Firefox를 포함한 브라우저가 Next 기본 전역 오류 화면
  `This page couldn’t load`로 떨어질 수 있던 방어 공백을 보강했다. 앱 segment/global error
  boundary가 한국어 복구 패널을 보여 주고, chunk/RSC/network 계열 오류는 같은 경로에서 1회
  hard reload를 시도하며, `/admin/ops`의 남은 상세 이동은 `DocumentNavLink`로 전환했다.
- T-219 v1 VWorld geocode/reverse에서 Starlette 404/405가 기본 `{detail}` 응답으로 새던
  계약 drift를 operation이 명확한 경로의 VWorld error envelope로 감쌌다. coordinate bounds
  메시지는 한글 범위 문구로 통일하고, legacy non-vworld validation OpenAPI는 런타임과 같은
  `400 LegacyErrorEnvelope`로 맞췄다.
- T-197 public address API의 client disconnect cancellation 오탐을 수정했다. disconnect/app
  task 동시 완료 race에서는 정상 취소를 ASGI error로 흘리지 않고, 응답 완료 뒤 들어온
  `http.disconnect`는 이미 완료된 정상 응답을 취소하지 않는다.

### Changed
- Admin 로그인 rate limit은 backend `ops.audit_events` 기반 durable 판정을 우선 사용하고,
  audit 조회가 불가능할 때 기존 process-local limiter로 fallback한다.
- Admin UI 보안 모델을 ADR-064 기준으로 바꿨다. 단일 admin 로그인, httpOnly session cookie,
  user-agent fingerprint, logout revocation, 로그인 실패 rate limit, Next.js admin proxy shared
  secret, backend trusted proxy role gate를 추가하고 ADR-013을 superseded로 표시했다.
  `/v1/address/*`와 `/v2/*` 공개 REST API는 외부/비신뢰 클라이언트에 query parameter `key`를
  요구하며, trusted proxy identity가 확인된 요청은 key 검증을 우회한다. 활성 DB 공개 API key가
  없을 때만 `KTG_VWORLD_API_KEY`를 기본 key로 쓴다.
- `scripts/docker_app.sh`의 dev/prod 환경 구분을 문서와 맞췄다. dev 기본은 host
  network + `127.0.0.1` + API/UI `12501`/`12505`이며, `KTG_ENV_FILE=.env.dev`
  같은 상대 env-file 경로는 repo root 기준으로 해석한다.
- `kor-travel-geo-ui`를 Tailwind CSS v3에서 v4로 전환했다. 기존
  `tailwind.config.ts` 토큰은 `@config "../tailwind.config.ts"`로 유지하고,
  PostCSS 플러그인은 `@tailwindcss/postcss`를 사용한다.
- T-190 `rebuild-db` 요청을 비동기 control job 흐름으로 바꿨다. Admin API는 RustFS
  materialize를 HTTP 요청 안에서 끝내지 않고 `source_rebuild_db` job id를 즉시 반환하며,
  해당 job이 integrity gate와 materialize 후 `full_load_batch`를 큐잉하고 `load_batch_id`로
  연결한다. session advisory lock은 lock/unlock 직후 commit해 장시간 작업 중
  idle-in-transaction 연결을 남기지 않는다.

### Added
- Admin Settings의 1회성 공개 API key 표시 영역에 `지우기` 버튼을 추가하고, live e2e에서
  생성 키 표시 제거까지 검증한다.
- Admin UI `/admin/settings`에 공개 REST API key 랜덤 생성·목록 조회·폐기 기능을 추가했다.
  key는 `ops.public_api_keys`에 hash로만 저장되고 생성 응답에서 한 번만 plaintext로 반환된다.
- Admin UI 로그인 시도·성공·실패·로그아웃 이벤트를 `ops.audit_events`에 저장하고
  `/admin/settings`에서 최근 로그인 기록을 볼 수 있게 했다. client IP와 user-agent는 원문 대신
  hash로만 저장된다.
- Admin 로그인/session/public API key 보안 live e2e를 추가했다. 로컬 production Docker API/UI 기준
  Chromium/Firefox에서 각 230건 중 222 passed/8 skipped를 확인했으며, 신규 auth/public-key spec은
  각 browser 7/7 통과했다. 운영 배포 후에는 prod DB key row 생성을 피하려고 mutation 케이스를 꺼서
  Chromium/Firefox 각 230건 중 221 passed/9 skipped를 확인했다.
- T-177H 벤치마크 수용 보고서를 추가했다. T-177G 전국 DB를 대상으로 리베이스와
  prod/dev 문서 재확인 뒤 dev 프로파일에서 SQL 18,000 measurement/error 0, REST 21,600
  measurement/error 0을 확인하고 산출물 경로와 p95/p99 판정을 문서화했다.
- T-183 live UI full-load e2e를 추가하고 실제 `rebuild-db` 적재 흐름을 검증했다. Admin UI는
  `source_rebuild_db` control job과 downstream `full_load_batch` 상태를 이어 보여 주며, live
  spec은 완료된 job을 채택해 post-load serving release/snapshot evidence와 forced promotion
  근거(`source_set.rebuild_metadata`, `consistency_gate`)를 확인할 수 있다.
- T-184 opt-in live e2e admin role proxy를 추가했다. Next.js `/api/proxy`가 `KTG_LIVE_E2E_ADMIN_PROXY=1`과 유효한 actor/role env를 받을 때만 `X-KTG-Actor`/`X-KTG-Roles`를 주입해 source-files/match-set live admin read를 403 없이 검증할 수 있다.
- T-277 디버그 UI 지도를 GitHub `digitie/maplibre-vworld-react` 기반으로 전환했다. `maplibre-vworld-js`/`maplibre-vworld` 의존성을 제거하고, tarball SHA `a7cb0f8f41ec00b44b1d106664506730b87033bd`를 소비하며 Next.js 16 Turbopack, webpack, Vitest, TypeScript alias를 추가했다.
- T-177G 전국 long-run full-load e2e를 추가하고 실제 전국 원천 전체 적재를 통과시켰다. `KTG_TEST_FULL_LOAD_E2E_LONGRUN=1` opt-in으로 fresh scratch DB를 생성하고 phase별 duration, row count, DB size, source month summary, smoke/consistency/ops release evidence를 artifact로 남긴다.
- T-188 T-177G smoke sample query timeout을 해소했다. 전국 `mv_geocode_target` smoke sample 선택에서 전체 후보 `ORDER BY CASE WHEN EXISTS (...)` 정렬을 제거하고, locsum-linked entrance row 1건을 `LIMIT 1`로 고르는 쿼리로 줄였다.
- T-186 T-177G post-load ops ledger 기록을 추가했다. 전국 file-driven long-run DB에서 serving MV swap 뒤 기존 `ops.dataset_snapshots`/`ops.serving_releases` hook을 호출해 live Admin UI가 active release를 읽을 수 있게 했고, T-183/T-184 착수 전 live UI e2e 20건 통과를 확인했다.
- T-185 T-177G link evidence 집계 timeout 재발을 해소했다. `collect_t177f_link_evidence()`에 호출 단위 `statement_timeout_ms` 옵션을 추가하고, 전국 long-run post-load에서만 timeout을 해제한다.
- T-182 T-177G long-run 디스크 여유 preflight를 추가했다. 전국 e2e가 7z/전자지도 materialize와 대형 DB 적재를 시작하기 전에 artifact filesystem free space를 검사하며, 기본 120GiB 요구량은 `KTG_TEST_FULL_LOAD_E2E_LONGRUN_MIN_FREE_GB`로 조정할 수 있다.
- T-181 전국 long-run 후처리 링크 증거 집계 timeout을 해소했다. T-177G 실제 전국 DB에서 `collect_t177f_link_evidence()`의 `EXISTS` 기반 전체 count가 `statement_timeout`에 걸린 문제를 닫기 위해, 위치정보요약DB `bd_mgt_sn` distinct key를 materialized CTE로 만든 뒤 `mv_geocode_target`과 조인해 같은 링크 증거를 수집한다.
- T-177F post-load serving/smoke/consistency fast-sample e2e를 추가했다. opt-in 상태에서 실제 텍스트 snapshot, 위치정보요약DB, 전자지도 SHP, 도로명주소 출입구 정보, `TL_SPPN_MAKAREA`를 scratch DB에 적재한 뒤 `resolve_text_geometry_links()`와 `rebuild_mv()`로 serving MV를 구축하고, geocode/reverse/search/zipcode smoke, serving object/index row count, C1~C10 consistency report 생성과 `t177f-postload-serving-smoke.json` artifact를 검증한다. fast-sample C1~C10 severity는 acceptance gate가 아니라 SQL 실행과 sample 산출 smoke로 기록한다.
- T-177E 선택 보강 원천 fast-sample e2e를 추가했다. opt-in 상태에서 실제 도로명주소 출입구 정보와 `TL_SPPN_MAKAREA` 원천에서 세종 ZIP을 선택해 scratch DB에 적재하고, `load_manifest`, row-level `source_yyyymm`, SRID 5179, geometry validity, SPPN geocode/reverse repository smoke, C10 기준월 혼합 warning과 `t177e-supplemental-fast-sample-load.json` artifact를 검증한다. SPPN discovery는 실제 보존 경로인 `구역의도형`과 기존 문서 경로 `구역의 도형`을 모두 지원한다.
- T-177D 전자지도 SHP/PostGIS geometry fast-sample e2e를 추가했다. opt-in 상태에서 실제 도로명주소 전자지도 월 폴더에서 selected 시도 ZIP 또는 dataset을 고르고, ZIP 원천은 artifact 작업 디렉터리에 materialize한 뒤 공개 `load_shp_polygons(mode="full")` API로 serving 9개 SHP 레이어를 scratch DB에 적재한다. GDAL Python binding이 없으면 skip하고, 적재 layer 수, 주요 table row count, SRID 5179, geometry validity, `source_file`/`source_yyyymm`, `refresh_region_radius_parts()` 결과와 `t177d-shp-geometry-fast-sample-load.json` artifact를 검증한다.
- T-180 SHP loader invalid geometry repair를 추가했다. 실제 T-177D 세종 전자지도 적재에서 발견한 invalid geometry를 닫기 위해 SHP geometry target 적재 직후 `ST_MakeValid`/`ST_CollectionExtract` 후처리를 실행하고, target DDL의 geometry type/SRID 5179로 되돌린다.
- T-177C 텍스트 정본/daily delta fast-sample e2e를 추가했다. opt-in 상태에서 실제 도로명주소 한글, 지번 연결, daily MST/LNBR, 위치정보요약DB, 내비게이션용DB 파일을 loader Python API로 직접 읽어 scratch DB에 적재하고, `load_manifest`, table row count, `resolve_text_geometry_links()` 전후 링크 수치와 `t177c-text-delta-fast-sample-load.json` artifact를 검증한다. 기본 sample 크기는 `KTG_TEST_FULL_LOAD_E2E_SAMPLE_LIMIT`로 조정한다.
- T-177B opt-in full-load e2e 하니스를 추가했다. `KTG_TEST_FULL_LOAD_E2E=1`, `KTG_TEST_PG_DSN`, `KTG_TEST_FULL_LOAD_E2E_CONFIRM="RUN-T177-E2E <database>"`를 요구하고, scratch DB 이름 allowlist, non-empty DB guard(`KTG_TEST_FULL_LOAD_E2E_ALLOW_NONEMPTY=1` 별도 요구), 실제 Juso data-root discovery artifact, `SCHEMA_SQL`/`INDEX_SQL` smoke를 검증한다.
- T-179 CI backend GDAL 설치 hardening을 추가했다. backend job과 GDAL apt 설치 단계에 timeout을 두고, `apt-get update` retry와 `Dpkg::Lock::Timeout`/`--no-install-recommends`를 적용해 apt mirror/network/lock 문제가 PR을 장시간 붙잡지 않게 했다.
- T-177 파일 기반 full-load e2e 테스트 계획을 추가했다. T-073 shell script에 맞춘 재실행 대신, pytest opt-in 통합/e2e가 실제 Juso 원천 파일을 읽어 scratch PostgreSQL/PostGIS DB를 구축하는 방향으로 `docs/t177-file-driven-full-load-e2e-plan.md`에 환경 gate, 파일 discovery, 산출물, T-177B~T-177H Task 분해를 고정했다.
- T-119/T-139를 열린 backlog에서 닫았다. T-119는 T-137/T-153 근거로 C11 active serving promotion no-go 종료, T-139는 T-153 기준 구조적 성능 blocker 부재로 별도 변경 DB 실험 no-action 종료로 정리했다. 향후 재논의는 기존 task 재개가 아니라 신규 task/ADR과 사용자 명시 승인 기준으로만 진행한다.
- T-153 최종 안정화 acceptance 문서를 추가했다. Agent A 성능·정확도 트랙과 Agent B Admin UI·백업/복원 트랙의 golden corpus, C1~C17, SQL/REST c64 budget, Admin UI Playwright, 백업/복원 round-trip·fault injection·hot-swap, React Doctor, OpenAPI/typegen drift를 한 gate로 묶고, 새 release blocker 없음과 별도 잔여(T-063, T-219 M4, T-105 audit 이후 ADR-060 반영 backlog)를 구분했다. 함께 React Doctor hard error 3건을 정리했다.
- T-127 optional source 구조 validator를 보강했다. `detail_address_db_full`, `national_point_grid_shape`, `national_point_grid_center`, `civil_service_institution_map`, `address_db_full`, `building_db_full`의 single-file archive member naming, 필수 TXT/SHP layer, sidecar, 기준월 혼재 warning을 category별 profile로 검증한다. legacy ZIP의 CP949 member name도 복원해 한글 파일명 원천을 검증한다.
- T-158 slow-query·overload sampled observability를 추가했다. `ops.slow_observability_samples`가 느린 API 요청, admission overload, 느린 DB query 표본을 endpoint context, query fingerprint, literal 마스킹 preview, 선택적 `EXPLAIN (FORMAT JSON)` plan과 함께 저장한다. 기본은 `KTG_OPS_SLOW_SAMPLES_ENABLED=false`이고 raw SQL·파라미터·주소 문자열은 저장하지 않는다.
- T-247 백업/복원 벤치마크 실행기를 추가했다. `scripts/benchmark_backup_restore.py`가 `profile(serving-ready/lean-serving/forensic) × jobs(1/2/4) × zstd compression(3/9/19)` 조합의 백업/복원 소요시간, dump/archive bytes, 압축률을 `benchmark-report.json`/`summary.md`로 남긴다. 기본은 계획 전용이고, 실제 실행은 `--execute --confirmation "RUN-T247-BENCHMARK <current_database>"`와 `pg_dump`/`pg_restore`/`tar`/`zstd`를 요구한다. T-055 N150/Odroid runbook도 새 실행기 기준으로 갱신했다.
- T-245 복원 장애 주입 live 통합 테스트를 추가했다. `tests/integration/test_backup_restore_fault_injection.py`가 T-244 round-trip fixture로 만든 실제 백업 artifact에 archive-level sha256 flip, truncated tar, 내부 `checksums.sha256` 위조, checksum 누락을 주입하고, 각 복원 실패 뒤 job-owned target DB가 `restore_failed_target_cleanup="drop"` 정책으로 남지 않음을 검증한다. 백업 cancel은 failed artifact와 최종 archive/`.part`/work dir 삭제를 확인하고, `replace_current`는 `target_dsn` 금지·typed confirmation·maintenance window confirmation matching guard를 고정한다. 기본 CI는 `KTG_TEST_PG_DSN` 또는 `pg_dump`/`pg_restore`/`zstd` 부재 시 skip된다.
- T-238 백업 manifest↔DB↔RustFS 3자 reconcile을 추가했다. `ktgctl backup reconcile-source`가 백업 artifact 또는 `manifest.json`의 `source_match_set` per-file을 DB `ops.source_files`와 RustFS `HEAD` 결과에 대조해 `present`/`missing`/`head_error`/`etag_mismatch`/`size_mismatch`/DB 불일치를 JSON report로 낸다. RustFS 비활성 또는 legacy manifest는 `skipped=true`로 graceful 처리하고, live DB/RustFS 검증은 `KTG_TEST_RUSTFS_SOURCE_RECONCILE=1` opt-in integration test로만 실행한다.
- T-144 성능 우선 v2/API 계약 후보 검증을 추가했다. 현재 v2 계약의 `include_geometry=false`, `response_model_exclude_none=True`, geocode/search 상한 100을 성능 기준 profile로 고정하고, geometry endpoint 분리·field slim mode·detail expansion·pre-shaped response table은 T-105 후속 또는 새 구조 실험 근거가 생길 때 분리하기로 ADR-059에 기록했다. `scripts/evaluate_t144_api_contract.py`는 REST benchmark `api-report.json`의 p99/평균 응답 크기 budget을 판정한다.
- T-162 런타임 캐시/버퍼 예열 자동화를 추가했다. `loaders.runtime_warm`이 `pg_prewarm` 확장 존재 여부와 서빙 relation 존재 여부를 확인한 뒤, 선택형 `pg_prewarm`과 geocode exact/search text/reverse nearest/region radius 읽기 전용 probe를 상한 있는 쿼리로 실행한다. API lifespan에는 기본 비활성 `KTG_RUNTIME_WARM_ON_STARTUP`/`KTG_RUNTIME_WARM_INTERVAL_MINUTES` 스케줄러를 붙였고, worker 중복 실행은 `RUNTIME_WARM` advisory lock으로 막는다. `scripts/run_t162_runtime_warm.py`는 plan/execute/report/artifact 등록을, `scripts/evaluate_t162_cold_warm_ratio.py`는 재기동 직후 REST p99와 예열 후 REST p99 비율 gate를 제공한다.
- T-146 post-load read-optimized maintenance report를 추가했다. `loaders.postload_maintenance`가 적재 후 표준 순서(`VACUUM (ANALYZE)` opt-in, link resolve, MV refresh/swap, table stats capture, bloat/index budget check)를 plan/report로 만들고, `scripts/run_t146_postload_maintenance.py`가 기본 read-only plan과 `execute-safe` 실행, T-265 benchmark artifact 등록을 지원한다. `REINDEX CONCURRENTLY`, `CLUSTER`, `pg_prewarm`은 자동 실행하지 않고 수동 runbook/T-162 경계로 남긴다.
- T-156 geocode/reverse hot-key 결과 캐시를 추가했다. 기존 `geo_cache` 테이블을 v1/v2 geocode·reverse local OK 응답 경로에 연결하고, cache hit는 v1 `source="cache"`로 표시하되 v2 공개 source는 기존 결정대로 `local`로 유지한다. MV refresh concurrent/swap 성공 뒤 `geo_cache`를 비워 적재 후 stale 응답을 막는다.
- T-155 psycopg prepared statement·plan cache 튜닝을 추가했다. `KTG_PG_PREPARE_THRESHOLD` / `Settings.pg_prepare_threshold`로 server-side prepared statement threshold를 명시하고, SQL benchmark는 `--prepare-threshold`/`--disable-prepared-statements`와 `prepared-statements-before/after.json` artifact를 제공한다. WSL smoke에서 기본 threshold `5`는 prepared count를 `0 -> 13`으로 늘리고 hot-query 전체 p95를 5.585ms에서 5.383ms로 낮췄다.
- T-142 reverse-geocoder 공간 조회 최적화를 추가했다. Reverse nearest runtime은 `knn_candidates` CTE로 `pt_5179` KNN 후보를 먼저 추출한 뒤 `distance_m <= radius_m`으로 경계 포함 반경을 적용하고, Q6 reverse radius benchmark는 별도 `_RADIUS_SQL`로 `ST_DWithin` prefilter plan을 측정한다. 우편번호 point lookup은 `ST_Contains`에서 `ST_Covers`로 바꿔 polygon 경계 좌표를 포함한다.
- T-265 perf benchmark artifact 등록·노출 백엔드를 추가했다(T-222 선행). `POST /v1/admin/ops/benchmark-artifacts`가 T-138/T-141/T-146 benchmark run을 `artifact_type="benchmark"` ops artifact로 등록하고, headline metrics(p50/p95/p99/max/error_rate/qps/samples)와 run_id·kind·workload·phase·baseline_artifact_id를 manifest에 보존한다. 무거운 run 데이터는 `storage_uri`로 참조만 한다. 기존 `GET /v1/admin/ops/artifacts?artifact_type=benchmark`로 조회한다. Admin UI(T-222)가 latest-vs-baseline p95/p99를 read-only로 노출할 데이터 소스다.
- T-143 geocode/search query plan 안정화를 추가했다. `/v2/search` exact preflight가 `rn_nrm`/`buld_nm_nrm`/`sigungu_buld_nm_nrm` branch를 `UNION ALL`로 분리해 OR 기반 planner 변동을 줄이고, 중복 후보는 `DISTINCT ON (bd_mgt_sn)`과 match priority로 결정 정렬한다. Broad fallback은 repository와 benchmark가 같은 `query_nrm` 정규화 bind를 쓰도록 맞췄다.
- T-165 주소 정규화/파싱 견고성을 보강했다. `core.normalize`가 NFKC 정규화, 전각 숫자·대시 접기, 쉼표류 구분자 공백화, 숫자 사이 하이픈 공백 제거, 시도 약어·구/신 표기, 도로명-건물번호 무공백, `번`/`번지` 접미, 괄호·영문 혼용 prefix를 exact lookup key 손실 없이 처리한다. T-140 normalization corpus case는 `서울시 동대문구 왕산로１８９－４ (청량리동)` 입력이 `왕산로 189-4`/`sig_cd=11230` road 후보를 반환해야 한다.
- T-176 reverse 경계·근접 정확도 정합을 추가했다. Reverse nearest SQL은 KNN 뒤 `distance_m`, `pt_source='entrance'`, `bd_mgt_sn`, `rncode_full`, `bjd_cd`로 동률을 결정하고, `radius_m` 경계 포함, `type="both"` fan-out, 주소 없음+국가지점번호 context-only `OK` 의미를 테스트와 corpus로 고정한다.
- T-175 region hint 정확도·교차검증을 추가했다. `RegionHint`가 `sig_cd`/`bjd_cd` prefix 일관성을 검증해 모순 hint를 DB 조회 전 입력 오류로 거절하고, v2 geocode/reverse/search 입력 모델도 같은 검증을 생성 시점에 실행한다. T-140 corpus는 정상 BJD hint와 모순 hint negative를 추가해 25개가 됐다.
- T-173 negative/악성/경계 입력 안전성 하니스를 추가했다. Geocode text 입력은 ASCII control character를 DTO 단계에서 거절하고, v2 reverse 좌표는 finite 값과 한국 lon/lat bounds를 먼저 검증한다. API 하니스는 v1/v2 geocode/reverse/SPPN 악성·경계 입력이 구조화 4xx 또는 core `NOT_FOUND`로 끝나며 500/crash가 없음을 고정한다.
- T-172 confidence 산정 중앙 모델을 추가했다. `kortravelgeo.core.confidence`가 centroid cap, 국가지점번호 grid cell, external fallback, reverse distance, search/geometry score confidence를 한곳에서 산정하며, SPPN reverse 후보 confidence는 exact 주소와 구분해 `0.72`로 낮춘다. T-140 SPPN corpus case는 `confidence=0.72`를 golden으로 고정한다.
- T-171 fuzzy ranking 결정성·품질을 보강했다. `mv_geocode_text_search` helper MV에 `buld_slno`/`buld_se_cd`를 포함하고, 도로명 fuzzy fallback이 본번·부번·지하구분을 모두 맞춘 후보를 `similarity DESC → entrance 우선 → bd_mgt_sn`으로 결정 정렬한다. T-140 fuzzy corpus case는 `왕산길 189-4` 입력이 `왕산로 189-4`를 1순위로 반환하고 `confidence >= 0.42`를 만족해야 한다.
- T-164 p99 regression guard를 추가했다. `scripts/evaluate_t164_p99_regression.py`가 T-141 `matrix-report.json` baseline/current의 같은 `profile_id`를 비교해 p99 회귀 임계, error 0, T-163 soak guard 통과 여부를 판정하고, 실패 시 `p99-guard.json`/`summary.md`를 남긴 뒤 exit code `2`로 종료한다.
- T-163 60분 soak resource guard를 추가했다. `scripts/run_t141_load_matrix.py` schema v2가 soak profile 실행 중 runner process RSS/CPU/`/proc/self/io` sample을 남기고, RSS 증가 budget, leak 판정식, CPU/read/write budget, error 0 기준을 `soak-guard.json`과 `matrix-report.json`에 기록한다. `--soak-guard-mode enforce`는 guard 실패 시 artifact를 쓴 뒤 exit code `2`로 종료한다.
- T-159 DB 장애 주입과 안정 저하 검증을 추가했다. SQLAlchemy `DBAPIError` 계열 DB 드라이버/연결 오류를 HTTP 503 + `E0500`으로 구조화하고, VWorld 호환 경로는 기존 `SYSTEM_ERROR` envelope를 유지한다. `/metrics`는 `kor_travel_geo_api_db_errors_total{method,route,error_type}`를 노출하며, `scripts/run_t159_db_fault_injection.py`는 실제 DB/RustFS를 제어하지 않는 ASGI 하니스로 단절·느린 probe·복구 시나리오를 검증한다.
- T-161 client disconnect/query cancellation 관측을 추가했다. 공개 주소 API(`/v1/address/*`, `/v2/*`)에서 ASGI `http.disconnect`를 감지하면 진행 중인 요청 task를 cancel하고, 요청 취소는 `499` request metric과 `kor_travel_geo_api_request_cancellations_total{method,route}`로 기록한다. DB query 취소는 `status="cancelled"`와 `kor_travel_geo_db_query_cancellations_total{operation,query_fingerprint}`로 노출하며, 선택형 PostGIS 통합 테스트가 취소 후 orphan query/connection leak이 없는지 검증한다.
- T-145 운영 backpressure/fail-fast를 보강했다. `KTG_API_GEOCODE_MAX_CONCURRENCY` 등 endpoint scope별 admission cap을 추가하고, overload는 HTTP 429 + `E0200` 또는 VWorld `OVER_REQUEST_LIMIT`와 `Retry-After: 1`로 fail-fast한다. `/metrics`는 admission wait/rejection/in-progress 지표를, `/v1/readyz`는 `components.admission` degradation 신호를 노출한다.
- T-154 DB pool checkout timeout/fail-fast를 추가했다. `KTG_PG_POOL_TIMEOUT_MS` 기본 1000ms를 engine `pool_timeout`에 연결하고, SQLAlchemy pool checkout timeout을 HTTP 503 + `E0500` 구조화 응답으로 변환한다. `/metrics`는 `kor_travel_geo_pg_pool_checkout_timeouts_total{method,route}`를 노출하고, `/v1/readyz` pool detail에는 `timeout_ms`가 포함된다.
- T-174 좌표계 왕복 정밀도 검증과 변환 helper 단일 경로를 추가했다. `infra.coordinates`가 EPSG:5179↔4326 point projection을 담당하고, geocode/reverse repository의 명시적 projection method가 shared helper를 사용한다. Opt-in PostGIS integration test가 왕복 오차 1mm 이하를 검증한다.
- T-160 DB readiness/degradation 신호를 추가했다. `/v1/healthz`는 DB를 건드리지 않는 liveness로 유지하고, 새 `/v1/readyz`가 DB probe와 SQLAlchemy pool 상태를 `ready`/`degraded`/component 구조로 반환한다. DB 단절·timeout·API client 미시작은 HTTP 503, pool 포화는 DB checkout 없이 503 fail-fast, pool utilization 0.8 이상은 HTTP 200 + `degraded=true`로 노출한다.
- T-157 pg_stat_statements 상시 수집·노출을 추가했다. `ops.pg_stat_statements_snapshots`에 top-N query snapshot을 저장하고, `GET/POST /v1/admin/ops/pg-stat-statements`, `/admin/ops` panel, `/metrics` gauge로 확인할 수 있다. Prometheus label은 `rank`/`operation`/`query_fingerprint`만 사용하고 query 원문은 노출하지 않는다.
- T-170 v2 geocode producer가 1:N 후보를 방출할 수 있게 했다. Public wire schema는 기존 `candidates` tuple을 유지하며, local v1 primary 후보와 보조 road geometry 후보를 병합하고 dedup 후 `limit`을 적용한다.
- T-169 v2 후보 enum을 정직화했다. `V2MatchKind`는 `road`/`parcel`/`keyword`/`region`/`sppn`/`detail`/`poi`, `V2PointPrecision`은 기존 값에 `grid_cell`을 추가하고, `V2Source`는 `local`/`vworld`/`juso`로 좁힌다. 장소 검색 결과는 `poi`, 국가지점번호 후보는 `point_precision="grid_cell"`로 노출한다.
- T-166~T-168 국가지점번호 계산 좌표를 first-class로 노출했다. Forward geocode는 `TL_SPPN_MAKAREA` 포함 여부와 무관하게 유효한 국가지점번호 문자열의 10m cell 중심을 계산해 좌표를 반환하고, reverse geocode는 입력 좌표에서 계산한 `national_point_number`를 `x_extension`과 v2 `match_kind="sppn"` 후보 metadata에 담는다. 한국 SPPN 지원 envelope 밖 grid code는 거절한다.
- T-140~T-153 안정화·고성능·Admin UI 보강 Task를 추가했다. geocoder/reverse-geocoder golden corpus, 고부하 benchmark matrix, reverse 공간조회 최적화, query plan 안정화, 성능 우선 API 계약 재설계, backpressure/fail-fast, post-load read-optimized maintenance, Admin UI artifact 노출, source-files Playwright e2e matrix, 적재 UX, fixture harness, 운영 편의·접근성·회복성 e2e, 최종 acceptance gate를 Agent A/B 병렬 작업으로 정리했다.
- T-138/T-139 read-heavy 성능 최적화 Task를 추가했다. 적재 후 write가 거의 없고 read가 대부분인 운영 전제를 바탕으로 현재 구조의 index/MV/statistics/query plan/API 계약 튜닝을 먼저 수행하고, 충분히 빠르지 않으면 별도 변경 DB를 만들어 현 DB와 구조 변경안을 같은 corpus로 비교한 뒤 최적안을 문서화한다.
- T-125 후속 Action을 T-129~T-137로 세분화했다. C11 outlier/회귀 원인 분석, guarded policy simulation, shadow 성능·rollback, v1/v2 노출 계약, 실제 활용 파일과 Admin UI 정합성 감사, T-125 적재·승격 보류 상태 Admin UI 반영, 최종 gate/ADR-051 재판정을 별도 Task로 등록했다.
- optional 원천 사용·미사용 최종 판정 문서를 추가했다. `docs/optional-source-usage-decision.md`와 ADR-054는 PR #193/#194의 clean-slate v2 분석과 T-125 no-go를 합쳐 국가지점번호 좌표 활용, C11 출입구 blanket 승격 보류, 상세주소 typed feature 후보, 주소DB/건물DB/민원행정기관/grid·center 검증 전용 원칙을 확정한다.
- T-126 phase ② 수용 후속 runner와 REST benchmark 관측 옵션을 추가했다. `scripts/run_t126_acceptance_followup.py`는 C11~C17 optional 검증 원천을 RustFS/source registry에 등록하고 별도 `custom` source match set으로 run-validation을 실행할 수 있게 하며, `scripts/benchmark_api_latency.py`는 `--server-profile KEY=VALUE`와 `--capture-prometheus`로 REST c64 artifact에 서버 실행 조건과 `/metrics` 전후 snapshot을 남긴다. 상세: `docs/t126-phase2-acceptance-followup.md`.
- T-213 기준 DB 접속 경로를 문서화했다. `docs/t213-data-preservation.md`에 현재 baseline의 PostgreSQL host/port, DB 이름, `KTG_PG_DSN` template, RustFS endpoint/prefix, 원천·artifact 경로, WSL/PowerShell 환경변수 예시를 추가해 다른 에이전트가 기본 개발 DB와 혼동하지 않게 했다.
- T-125 C11 serving 편입 승인 전 사전 검증 체크리스트를 추가했다. `docs/t125-c11-serving-preflight.md`는 기존 `mv_geocode_target` 대표점 대비 impact, C3/C4/C6/C7 회귀, T-047/T-214 계열 성능 회귀, feature flag rollback, v1/v2 노출 정책을 필수 산출물로 고정하고, 하나라도 빠지면 ADR-051 accepted 전환과 T-119 착수를 금지한다.
- T-207 epost 수동 server-fetch를 추가했다. `POST /v1/admin/source-files/epost-fetch`가 epost ZIP을 서버에서 내려받아 사서함/다량배달처 텍스트 파일을 T-120 검증 모듈로 검증하고, RustFS source registry `single_file`로 등록한 뒤 `pobox_load`/`bulk_load` job을 enqueue한다. `/admin/source-files` 업로드 탭의 `epost 받기` 버튼도 실제 endpoint에 연결했다. 상세: `docs/t207-epost-server-fetch.md`.
- T-213 phase ② 전국 라이브데이터 로딩 runner를 추가했다. `scripts/run_t213_live_pipeline.py`가 전국 실 원천 6종을 RustFS source registry에 등록하고, source match set validate/activate 후 rebuild-db source load와 serving MV swap을 실행한다. 실제 실행은 `--execute`와 `RUN-T213-LIVE <database>` typed confirmation을 요구한다. WSL 테스트 미러 live run에서 active serving release `96e60a10-695c-4a45-ad26-91422eb2f855`, `mv_geocode_target=6,419,795`, `mv_geocode_text_search=6,419,795`, `tl_sppn_makarea=24,204`를 확인했다. 상세: `docs/t213-phase2-live-loading.md`.
- T-123 phase ① 튜닝·최종 검증 acceptance를 추가했다. `augment_harness`의 staging key index/`ANALYZE` helper를 C11/C12/C16 prototype에 적용하고, WSL 테스트 미러 `artifacts/perf/t123-phase1-tuned-live/`에서 warm-cache 전국 재측정을 완료했다(총 3090.891초, 실패 0건). C11은 bundle ↔ 전자지도 full key 거리 p95/max 0.0m로 조건부 serving 후보를 유지하지만, 기존 대표점 impact, C3/C4/C6/C7 회귀, T-047/T-214 계열 성능 회귀, feature flag rollback, v1/v2 노출 정책 검증이 아직 없어 ADR-051은 proposed로 유지하고 T-119는 보류한다. 상세: `docs/t123-phase1-acceptance.md`.
- T-122 phase ① 보강 성능평가·벤치 script를 추가했다. `scripts/benchmark_phase1_augment_performance.py`가 T-121 runner를 재사용하면서 materialization 준비 단계와 C11~C17 case 실행 단계를 분리해 wall-time, runner process RSS, `/proc/self/io` I/O delta를 JSON/Markdown artifact로 기록한다. 실제 full run artifact는 WSL 테스트 미러 `artifacts/perf/t122-phase1-live/`에 남겼고, 총 3961.937초, preparation 848.988초/16.0GiB local write, C11 1284.931초, C12 peak RSS 2.2GiB를 확인했다.
- T-121 phase ① 전국 라이브데이터 보강 실행 runner를 추가했다. `scripts/run_phase1_augment_reports.py`가 C11~C17 prototype을 실제 `data/juso` 전국 원천으로 실행하고, case별 `AugmentReport`, `source_yyyymm`, summary JSON/Markdown을 산출한다. 실제 full run artifact는 WSL 테스트 미러 `artifacts/augment/t121-live/`에 남겼고, C11 bundle ↔ 전자지도 full key 거리 p95/max 0.0m를 확인했다.
- T-120 epost 우편번호 수동 적재 검증을 추가했다. `ktgctl load pobox`, `ktgctl load bulk`, `ktgctl load epost`는 COPY 전 행수·필수 컬럼·우편번호 형식·사서함 종류·정수 필드·중복 key sanity 요약을 출력하고, 같은 검증 모듈을 API job `pobox_load`/`bulk_load`와 T-207 server-fetch 흐름에서 재사용할 수 있다.
- T-201 source file category catalog API를 추가했다. `GET /v1/admin/source-file-categories`가 `core.source_categories.CATEGORY_CATALOG`(6 build + optional/enrichment + epost 카테고리)를 반환하고, `AsyncAddressClient.list_source_file_categories()`로 조회한다. category별 group_kind/default_role/expected member/optional을 노출한다.
- T-108 운영 배포 자동화를 추가했다. `pinvi`의 T-108 원문을 기준으로 등록하되 사용자 추가 지시에 따라 streaming replication은 제외했고, `scripts/deploy_app.py`로 API/UI `linux/amd64`·`linux/arm64` buildx 빌드/push 계획, N150/Odroid SSH 배포, 원격 `--env-file` 기반 설정 주입, API/UI smoke check를 제공한다. 이 저장소는 계속 PostgreSQL/RustFS 생명주기를 직접 관리하지 않는다.
- Prometheus 성능 모니터링을 보강했다. API `/metrics`는 기존 요청 duration histogram에 더해 API request total, slow request total, in-progress request gauge, SQLAlchemy DB pool size/checked-in/checked-out/overflow gauge, DB query operation/fingerprint/status별 duration, load job 전체/stage별 duration을 노출한다. `kor-travel-geo-ui`는 `/api/metrics`에서 Next.js route handler, backend proxy upstream, Web Vitals metric을 노출한다. `kor-travel-docker-manager` scrape 대상은 `kor-travel-geo-api:12501/metrics`, `kor-travel-geo-ui:12505/api/metrics`다.
- API 요청 성능 측정을 추가했다. `/metrics`는 `kor_travel_geo_api_request_duration_seconds` histogram을 노출하고, `KTG_API_PERFORMANCE_LOGGING_ENABLED=true`일 때 route template, method, status, elapsed_ms 기반 성능 로그를 남긴다. query string과 주소 입력값은 로그 메시지에 기록하지 않는다.
- RustFS(S3 호환) 업로드 저장소 옵션을 추가했다. `/v1/admin/uploads`는 `storage_kind="local" | "rustfs"`를 받을 수 있고, RustFS upload set은 `rustfs://<bucket>/<prefix>/...` URI와 materialized cache를 통해 기존 source set 탐지/계획 경로를 재사용한다.
- `/v1/admin/storage/rustfs/config`, `/check`, `/import-prefix`, `/sync-local` API를 추가했다. admin UI `/admin/settings`에서 RustFS 사용 여부, endpoint, bucket, prefix, region, access/secret key, retention을 설정하고, `/admin/load`에서 업로드 저장소 선택, RustFS prefix import, 로컬 기존 파일 RustFS 동기화를 실행할 수 있다.
- RustFS 접속 설정과 다중 프로젝트(`kor-travel-geo`, `python-krtour-map`, `tripmate`) 공유 prefix 정책을 `docs/t076-rustfs-upload-storage.md`와 ADR-044/ADR-045에 문서화했다.
- `/v2/regions/within-radius` 가속용 `region_radius_parts` serving table과 Alembic migration을 추가했다. 시도·시군구·읍면동 polygon을 `ST_Subdivide`로 쪼개 GiST 인덱스를 걸고, 실제 조회는 단일 SQL/단일 좌표 변환으로 수행한다.
- `scripts/docker_app.sh`와 `docker/api.Dockerfile`을 추가했다. API 이미지는 Debian trixie의 `gdal-config` 버전에 맞춰 Python GDAL binding을 설치하고, UI/API 컨테이너 실행 시 `.env`/`.env.local`의 VWorld 키를 런타임 환경변수로 주입한다. 같은 스크립트로 `ktgctl` CLI 적재 명령도 Docker loader runner에서 실행할 수 있다.
- `POST /v2/regions/within-radius`와 `AsyncAddressClient.regions_within_radius()`를 추가했다. POI `(lon, lat)` 기준 반경 `radius_km` 안에 들어오는 `sido`/`sigungu`/`emd`를 반환하며, `relation="contains"`와 `relation="overlaps"`로 중심점 포함 행정구역과 반경 인접 행정구역을 구분한다.
- `/debug/geocode`에 반경 행정구역 디버거를 추가했다. React Hook Form, Zod, TanStack Query, Zustand, shadcn/ui 컴포넌트 기반으로 `/v2/regions/within-radius` 요청 body와 응답을 확인한다.
- Windows Playwright e2e에 실제 Python API `.env` VWorld 키로 MapLibre canvas와 VWorld WMTS 타일 응답을 확인하는 지도 로딩 테스트를 추가했다.

### Changed
- 프로젝트 라이선스를 MIT에서 `GPL-3.0-only`로 변경하고, `LICENSE`, 패키지 메타데이터, README 고지를 갱신했다.
- **(BREAKING)** T-106 v1 geocode/reverse HTTP 응답을 VWorld envelope에 맞췄다. `/v1/address/geocode`와 `/v1/address/reverse` 정상 응답은 최상위 `response`로 감싸며, `service.name=address`, `service.operation=getCoord|getAddress`, 응답 `type=ROAD|PARCEL|BOTH` 대문자 직렬화, geocode `simple`/`refine` 생략 규칙, reverse `simple` 파라미터, VWorld식 `response.error.level/code/text` 에러 객체를 반영한다. 자체 보강 필드는 ADR-003/ADR-053에 따라 `response.x_extension`에 유지한다. OpenAPI와 UI 생성 타입을 함께 갱신했다.
- **(BREAKING)** T-200 후속: `ops` 스키마의 짧은 PK/FK 컬럼을 full-prefix 이름으로 일괄 rename했다(지연된 breaking change). 매핑은 `ops.audit_events.event_id→audit_event_id`, `ops.dataset_snapshots.snapshot_id→dataset_snapshot_id`(PK)·`parent_snapshot_id→parent_dataset_snapshot_id`, `ops.serving_releases.release_id→serving_release_id`(PK)·`snapshot_id→dataset_snapshot_id`(FK)·`previous_release_id→previous_serving_release_id`·`rollback_target_release_id→rollback_target_serving_release_id`, `ops.maintenance_windows.window_id→maintenance_window_id`, `ops.table_stats_snapshots.stats_id→table_stats_snapshot_id`·`snapshot_id→dataset_snapshot_id`(FK), `ops.artifacts.snapshot_id→dataset_snapshot_id`·`release_id→serving_release_id`(FK)다. 이에 따라 admin API 응답 필드(`AuditEvent`, `DatasetSnapshot`, `ServingRelease`, `RollbackPlan`, `OpsArtifact`, `MaintenanceWindow`, `TableStatsSnapshot`, `ServingReleaseRollbackResponse`)와 route path param(`/v1/admin/ops/releases/{serving_release_id}/rollback-plan`, `.../rollback`, `/v1/admin/ops/maintenance-windows/{maintenance_window_id}/end`), `/ops/table-stats` 의 `dataset_snapshot_id` query param이 바뀐다. fresh init-db DDL(`infra/sql.py` `SCHEMA_SQL`/`INDEX_SQL`, `sql/ddl/001_schema.sql`)과 기존 DB upgrade용 Alembic `0018_t200_ops_id_rename`을 함께 갱신했고(constraint/index는 컬럼을 따라 자동 유지), OpenAPI(`openapi.json`)·TypeScript 타입(`types/api.gen.ts`, `lib/schemas.gen.ts`, `lib/api.ts`)·admin UI 컴포넌트를 재생성/갱신했다. 전체 old→new 매핑표는 `docs/t049-ops-metadata-schema.md`의 "T-200 full-prefix ID rename" 절에 있다. 이미 full-prefix이거나 공개 계약인 `artifact_id`, `job_id`/`created_by_job_id`/`activated_by_job_id`, `report_id`/`consistency_report_id`, `sample_id`/`source_match_set_id` 등은 rename 대상이 아니다.
- **(BREAKING)** 프로젝트 식별자를 `kor-travel-geo` 계열로 통일했다. Python 배포명은 `kor-travel-geo`, import root는 `kortravelgeo`, 권장 alias는 `import kortravelgeo as ktg`, CLI는 `ktgctl`, 환경변수 prefix는 `KTG_*`, PostgreSQL 기본 DB 이름은 `kor_travel_geo`, RustFS bucket/prefix 기본값은 `kor-travel-geo`, UI package는 `kor-travel-geo-ui`다. 이전 이름 계열의 package, env, CLI alias는 제공하지 않는다.
- 공식 로컬 접속 포트를 PostgreSQL `5432`, RustFS API `12101`, API `12201`, UI `12205`로 재고정했다. Docker 실행 기본값, UI proxy, Playwright 기본 URL, `.env.example`, README와 현재 운영 문서를 새 포트 기준으로 맞췄다.
- PostgreSQL/PostGIS와 RustFS 구동 생명주기를 이 저장소에서 제거했다. `docker-compose.yml`을 삭제했고, `scripts/docker_app.sh`는 API/UI 컨테이너 실행과 `KTG_PG_DSN`, `KTG_RUSTFS_*` 접속 설정 주입만 담당한다.
- Playwright e2e 기본 project를 Chrome 기준 `chromium`과 Firefox 기준 `firefox` 모두로 확장했다. PR 완료 전 두 브라우저를 모두 실행하는 정책을 문서화하고, Firefox에서 긴 메뉴 반복 회귀 테스트가 기본 30초 제한에 걸리지 않도록 테스트 timeout을 조정했다.
- `GeometryRepository.regions_within_radius()`는 레벨별 3회 쿼리 대신 `region_radius_parts` 기반 단일 쿼리를 사용한다. `contains` 판정은 원본 `tl_scco_*` polygon의 `ST_Covers`로 유지하고, 시도 → 시군구 → 읍면동 parent code 필터로 후보 폭을 줄인다.
- `load shp`, `load shp-all`, `load all-sidos`, `refresh mv` 경로가 행정구역 반경조회 accelerator를 다시 채우도록 했다.
- Docker 실행 기본값을 host network 대신 bridge network + host port mapping으로 정리했다. 현재 공식 로컬 포트는 API `12201`, UI `12205`이며, `scripts/docker_app.sh up` 계열은 해당 host 포트를 점유한 기존 컨테이너나 listen 프로세스를 종료한 뒤 새 컨테이너를 올린다.
- VWorld 지도 타일 오류 UX를 조정했다. fallback 타일로 복구 가능한 일시 오류나 이미 로드된 지도에서 발생한 일부 타일 오류는 즉시 실패 overlay로 고정하지 않고, 인증키/도메인 오류만 명확한 메시지로 표시한다.
- `kor-travel-geo-ui`의 VWorld runtime config는 Python API `.env` 또는 프로세스 환경의 `KTG_VWORLD_API_KEY`를 우선 사용하고, 없을 때만 `NEXT_PUBLIC_VWORLD_API_KEY`를 사용한다.
- 프론트엔드 실행·lint·type-check·unit·build·React Doctor는 WSL ext4 미러에서 Linux Node/npm으로 수행하고, e2e 검증을 위한 Playwright 실행과 브라우저만 Windows에서 수행하도록 문서화했다.
- 반복되는 에이전트 실행 실수를 줄이기 위해 `gh --repo` 사용, npm script 인자 `--` 전달, WSL Linux Node 초기화, WSL UI 서버 + Windows Playwright 실행, server PID 종료, CodeGraph sync/status 순서, generated `next-env.d.ts` 복구, 같은 실패 명령 반복 금지 규칙을 문서화했다.
- 프론트엔드 작업 후 React Doctor 실행, 경고 수정, 재실행을 필수 문서 절차로 추가했다.
- `/admin/` 기본 진입 시 404 대신 `/debug/geocode`로 이동하도록 했다.
- PC/WSL 개발 정책을 NTFS main repo + 에이전트별 `kor-travel-geo-*` worktree + WSL ext4 테스트 미러 방식으로 전환했다. `.claude/`는 로컬 secret 설정으로 ignore한다.
- `/admin/consistency`의 C1~C10 case 선택을 세로 rail에서 가로 스크롤 탭으로 바꿨다. 탭은 `tablist/tab` 접근성 구조를 갖고, 표본 분석 영역 위에서 같은 흐름으로 case를 전환한다.
- PC/WSL 개발 환경의 공식 로컬 포트를 DB `15434`, 백엔드 `8888`, UI `13088`로 고정하고 문서와 예시 설정을 갱신했다. Playwright e2e는 Windows Node/브라우저에서만 실행하도록 문서화했다.
- 반복되는 에이전트 실패 패턴(Git metadata 포인터, `exec_command` 런처, NTFS inline edit escape 손상)을 `docs/agent-failure-patterns.md`로 분리 문서화하고, `docs/agent-guide.md`/`docs/dev-environment.md`/`SKILL.md`에서 바로 참조하도록 연결했다.
- `/v2/geocode`에 `include_geometry` 옵션을 추가했다. 옵션을 켜면 기존 후보 `point`는 유지하고 행정구역 polygon, 도로 line, 건물 polygon을 `geometry`/`bbox`로 함께 반환한다. 디버그 UI는 기본으로 이 옵션을 켜고, 응답 JSON을 입력 아래에 두며 지도를 더 크게 표시한다.
- **(BREAKING)** Python 라이브러리 주소 조회 표면을 v2 candidate schema로 단일화했다. `AsyncAddressClient.geocode()`, `reverse()`, `search()`가 각각 `GeocodeV2Response`, `ReverseV2Response`, `SearchV2Response`를 반환하며, 공개 API에서 `geocode_v2()`, `reverse_v2()`, `search_v2()`, `reverse_geocode()`를 제거했다. REST `/v1/*`의 vworld 호환 응답은 내부 adapter로 유지한다.
- 디버그 UI의 geocode/reverse 화면을 `/v2/geocode`, `/v2/reverse` POST 기반으로 전환했다. proxy는 `/v1/*`와 `/v2/*`를 모두 허용하며, Windows Playwright e2e 6개로 v2 요청 body와 입력 검증을 고정한다.
- 디버그 UI가 `.env`의 `NEXT_PUBLIC_VWORLD_API_KEY`를 런타임 config로 읽고, `/admin/settings`에서 브라우저 저장값으로 수정·복원할 수 있게 했다.

### Removed
- **(BREAKING)** 자동 탐지 중심 upload-set 표면을 제거했다(충돌#1, T-201). `guess_source_kind()` 자동 source 종류 추정, `/v1/admin/uploads*`·`/v1/admin/load-sources*` admin 엔드포인트, `AsyncAddressClient.discover_load_sources()`/`build_full_load_source_set_plan()`/`submit_full_load_source_set()`/`cleanup_upload_sets()`, `ktgctl load full-set`·`ktgctl uploads cleanup` CLI를 삭제했다. 명시 category 기반 업로드(T-203~)와 `rebuild-db`(T-205)가 대체한다. `UploadSetStatus` DTO와 full-load 로더는 유지한다. UI `/admin/load` 콘솔은 T-209 재구성 전까지 stub이다.

### Fixed
- T-189 `rebuild-db`가 RustFS registry 객체를 로컬 staging으로 materialize하지 않아 loader가
  `rebuild_staging/...` 상대 경로를 찾지 못하던 문제를 수정했다. Integrity gate 뒤 source
  객체를 다운로드·검증·추출해 attempt-scoped loader 입력 형태로 만들고,
  `roadname_hangul_full`은 `juso_text_load`와 `juso_parcel_link_load` 순서로 fan-out한다.
- T-178f Claude Code 리뷰 후속으로 RustFS HEAD 오류와 size 판정을 보정했다. `HEAD 404`만 missing으로 처리하고, 비-404 HEAD 오류와 `content-length` 부재/비정수/음수는 missing 또는 size `0`으로 뭉개지지 않는다. Backup inventory와 manifest reconcile은 비-404 HEAD 오류를 `head_error`로 분리한다.
- T-178e Claude Code 리뷰 후속으로 `ops.pg_stat_statements_snapshots` retention/prune 정책을 추가했다. 기본 7일보다 오래된 snapshot은 capture transaction 안에서 정리해 운영 스냅샷 테이블이 무한 증가하지 않게 한다.
- T-178d Claude Code 리뷰 후속으로 `DBAPIError` handler 오류 분류를 보정했다. 연결/운영 장애는 503을 유지하고, `ProgrammingError`/`IntegrityError` 같은 SQL/schema/constraint 오류는 500 `database statement failed`로 반환한다.
- T-178c Claude Code 리뷰 후속으로 번호형 가지도로 파싱을 보정했다. `테헤란로1길 10`, `올림픽로35길 123-4`는 `테헤란로1길`/`올림픽로35길`을 도로명으로 보존하고, 건물번호 없는 `올림픽로35길`은 `35`를 건물번호로 오인하지 않는다.
- T-178b Claude Code 리뷰 후속으로 geocode/reverse cache write 실패를 best-effort로 처리한다. `geo_cache` 저장 실패가 이미 계산된 OK 응답을 500으로 바꾸지 않고 warning log만 남긴다.
- T-178a Claude Code 리뷰 후속으로 v2 geocode 보조 road 후보 조회를 best-effort로 바꿨다. Primary geocode OK 응답을 얻은 뒤 supplemental `GeometryRepository.road_geometries()`가 실패해도 이미 계산된 primary 후보 응답을 반환하고 warning log만 남긴다.
- PR #210~#217 사후 리뷰 후속으로 restore dry-run/restore version guard와 실패 cleanup을 보강했다. `target_dsn`이 외부 클러스터를 가리키는 경우에도 실제 target PostgreSQL/PostGIS 버전을 조회하고, target DB 접속·존재 확인 실패는 dry-run warning이 아니라 blocker가 된다. restore 실패 cleanup은 검증된 DB identifier만 quote하며, quarantine 이름은 PostgreSQL 63자 제한 안에 들어오도록 생성한다.
- Windows에서 `TL_SPPN_MAKAREA` ZIP source를 발견할 때 ZIP 내부 prefix가 `\`로 기록되어 member lookup/test가 깨질 수 있던 문제를 수정했다. ZIP member path는 `PurePosixPath`로 처리한다.
- PR #142/#145/#149 리뷰 후속으로 source registry 운영 경로를 보강했다. register 시점은 slot coverage만 검증하고 full archive member 검증은 별도 validate 경로에 남기며, `revalidate_group`은 child state를 먼저 정리한 뒤 aggregate를 재계산한다. janitor multipart abort는 실제 upload object key를 사용하고, reconcile은 RustFS object scan limit을 적용하며, 실제 등록 없는 `import_object` resolve와 RustFS client 없는 `delete_object` DB hard-delete를 차단한다.
- PR #187 리뷰 후속으로 source member scan의 공급자 파일명 layer token 추출을 보강했다. dot 구분뿐 아니라 underscore/hyphen/space 같은 token boundary에서도 canonical SHP layer명을 찾고, 구분자 없는 결합 파일명은 구조 검증 실패로 드러나도록 full-stem fallback을 유지한다.
- T-216/T-126 live acceptance에서 드러난 source member scan 문제를 수정했다. 공급자 원본 SHP 파일명 `Total.JUSURB.20260501.TL_...11000.shp`처럼 layer명 앞뒤에 배포 prefix/date/sig code가 붙어도 canonical layer명으로 인식한다. C11~C17 optional source 등록과 REST c64 live benchmark도 완료했으며, 상세 결과는 `docs/t216-live-acceptance.md`에 기록했다.
- T-126 run-validation 후속 보정을 반영했다. C17은 `navi_full.match_jibun`을 독립 source category로 요구하지 않고 `navi_full` archive의 member flag로 다루며, `tl_juso_parcel_link`는 active serving table 조건으로만 문서화한다. 또한 run-validation 정상 입력도 `validation_inputs.*.source_file_group_id`를 응답에 보존한다.
- T-213 live runner hardening을 보강했다. 기본 DSN fallback을 제거하고 `--allow-destructive`를 추가했으며, 실행 전 active source match set을 기록해 기본적으로 복구한다. 새 match set을 운영 active로 유지하려면 `--promote-active-match-set`을 명시해야 한다.
- T-213 live run에서 드러난 post-load 회귀를 보강했다. 전국 consistency case는 case별 트랜잭션에서 `SET LOCAL statement_timeout = 0`을 적용하고, fresh rebuild DB에서 `mv_geocode_target`이 아직 없으면 consistency sample point 보강을 건너뛴다. batch consistency `ERROR`는 `load_batch_id`가 있을 때 handler가 즉시 실패시키지 않고 forced-promotion gate로 넘긴다.
- source registry 재실행 안정성을 보강했다. upload session `registered` 상태를 terminal state로 취급해 같은 `(category, user_yyyymm)`의 새 세션을 허용하고, rebuild staging의 `electronic_map_full` parent directory 아래 여러 시도 directory를 SHP loader가 탐색할 수 있게 했다.
- epost 다운로드가 직접 ZIP 본문뿐 아니라 `fileLocplc` XML 응답도 처리하도록 보강했다. 공공데이터포털 `15000302` 응답에서 ZIP URL을 받은 뒤 같은 수동 적재 경로로 저장한다.
- admin UI 좌측 메뉴 이동 중 Chrome/Firefox에서 Next 기본 전역 오류 화면(`This page couldn’t load`, `Reload to try again, or go back.`)으로 떨어질 수 있던 문제를 수정했다. 좌측 메뉴와 Consistency report 목록은 `next/link` prefetch를 끄고 document navigation으로 이동해 client routing/RSC fetch 실패 화면을 피한다.
- VWorld 타일 요청이 페이지 이동 중 정상 취소될 때(`ERR_ABORTED`, `NS_BINDING_ABORTED`) 지도 타일 불안정 overlay와 warning 카운트에 반영하지 않도록 했다.
- Firefox에서 VWorld 지도가 빈 캔버스로 보이던 문제를 수정했다. `maplibre-vworld`의 `unsupportedTileFallback`이 타일 URL을 `vworld://...` custom protocol로 바꾸면 Firefox가 CORS `not http`로 차단하므로, 이 저장소 wrapper에서는 fallback prop을 전달하지 않고 HTTPS WMTS를 직접 사용한다.
- React Doctor 정리 완료: `VWorldKeyProvider`를 TanStack Query 기반 runtime config 로딩으로 바꾸고, `/admin/settings`의 derived state, `/admin/consistency`의 effect 기반 선택 보정, `/admin/load`의 업로드 workflow state, `/admin/ops`/`/admin/backups`의 분산 state, proxy route의 cache 미지정을 정리했다. 이어서 `LoadConsole`/`BackupsPanel`/`ConsistencyPanel`, `CoordinateMap`, `GeocodeDebugger`, debug page metadata, `sido`/schema helper, `gen-types` script까지 다듬었고, fresh ext4 mirror 검증(`lint`, `type-check`, `test`, `build`)과 `react-doctor` 재실행 결과 score는 100, warning은 0이 됐다.
- T-027/T-047 국가지점번호 포함 재적재·튜닝 재측정: 새 Docker DB에서 전체 적재와 20260401~20260506 daily 전체 적용을 재실행했고, 최종 `mv_geocode_target=6,418,735`, `tl_sppn_makarea=24,204`, T-047 SQL benchmark 2,000 case/18,000 measurement/error 0을 기록했다. benchmark는 `sppn_geocode`와 `sppn_reverse`를 모두 측정하며, `/v2/reverse`는 `x_extension.sppn_makarea`를 `match_kind="sppn"` 후보로 승격한다. `scripts/fullload_test.sh` smoke도 최신 v2 client 계약으로 고쳤다.
- Consistency 탭 진입 프리즈 완화: `/admin/consistency`가 sample 선택 전부터 첫 point 샘플로 MapLibre/VWorld 지도를 자동 로드하던 동작을 중지했다. 이제 sample을 명시적으로 선택하기 전에는 가벼운 placeholder만 렌더하고, 지도 컴포넌트는 선택 후에만 동적으로 로드한다.
- T-065 내비게이션용DB `시군구용건물명` 검색 반영: `match_build_*.txt` 20번째 컬럼을 `sigungu_buld_nm`으로 적재하고 `sigungu_buld_nm_nrm`을 `mv_geocode_target`/`mv_geocode_text_search`에 포함했다. `/v2/search` exact preflight와 broad trigram fallback이 이 값을 함께 점수화하며, 실제 DB에서 `엄마집`, `P-101동` + `sig_cd=26110` 검색이 `NOT_FOUND`에서 후보 반환으로 개선됐다. shadow swap 후 `ANALYZE` transaction과 MV refresh release metadata 기록도 대형 DB statement timeout에 걸리지 않도록 보강했다.
- 상위 주소 geocode 후보: `/v2/geocode`에서 상세번호가 없는 행정구역 입력은 별도 endpoint 없이 `district` 검색 후보로 승격한다. `tl_scco_*` polygon의 `ST_PointOnSurface` 대표점을 반환하며, `수지구` 입력은 `용인시 수지구` 후보를 우선 반환한다.
- 외부 API fallback 오류 명시화: `fallback="api"`인데 백엔드 provider 키가 없으면 `E0503` 설정 오류로 `KTG_VWORLD_API_KEY`/`KTG_JUSO_API_KEY` 필요성을 반환한다. VWorld `INVALID_KEY`와 Juso KEY 오류는 `E0501` 외부 API 인증 오류로 반환해 단순 `NOT_FOUND`와 구분한다.
- 단독 구 이름 도로명주소 조회 보정: `수지구 성복1로 35`처럼 DB에는 `용인시 수지구`로 저장되어 있지만 사용자가 `구` 이름만 입력한 경우에도 exact 도로명 조회 실패 뒤 제한적인 suffix retry로 후보를 찾는다. 기본 lookup은 `sgg_nm = :sgg`를 유지하고, fallback은 선행 와일드카드 `LIKE` 없이 도로명/건물번호 exact 후보 안에서만 `right(sgg_nm, ...)`를 적용한다.
- PR #69~#86 post-merge 리뷰 audit/fixup: PR #69부터 최신 PR #86까지 formal review와 review thread를 재확인했고 thread 0건을 기록했다. PR #84 리뷰 후속으로 GeoIP gate가 admission control보다 먼저 실행되도록 middleware 설치 순서를 바꾸고, `testclient` 호스트명 특별 허용을 제거했으며, `X-Forwarded-For`의 `host:port`/`[IPv6]:port` 표기를 파싱하도록 보강했다.
- T-027 최종 클린 재적재 검증: 새 Docker compose project와 빈 pgdata에서 실제 전국 `data/juso`와 `20260401_dailyjusukrdata.zip`을 처음부터 적재했다. 전체 3,963초, `mv_geocode_target=6,416,642`, `mv_geocode_text_search=6,416,642`, `tl_sppn_makarea=24,204`, smoke `OK`, active serving release `faa1f42b-f5b9-4ef0-af0b-1a422d938ed3`를 확인했다. `scripts/fullload_test.sh`는 선택 `DAILY_JUSO_ZIP`/`DAILY_YYYYMM` phase를 지원하며, C2/C4/C6/C7 data-quality CSV와 DB size snapshot을 문서화했다.
- T-055 N150/Odroid 운영 환경 비교 준비: 장비 도착 전 수행 가능한 runbook과 산출물 구조를 확정하고, `scripts/capture_deployment_envelope.py`를 추가해 OS/CPU/메모리/NVMe/Docker/GDAL/PostgreSQL/fio/sysbench/zstd envelope를 `system-envelope.json/md`로 캡처한다. `fio`/`sysbench` probe는 `--run-probes`를 명시할 때만 실행하며, 실제 하드웨어 실측은 T-063으로 보류한다.
- T-054 한국 IP GeoIP gate: FastAPI middleware를 추가해 내부/loopback은 허용하고 외부 공용 IP는 GeoIP country `KR`만 통과시키도록 했다. 기본 `strict` 모드에서는 GeoIP DB가 없으면 공용 IP를 `E0403/403`으로 차단하며, allow/deny CIDR, trusted proxy `X-Forwarded-For`, `geoip.denied` audit, `ktgctl geoip check`를 지원한다.
- PR #69~#82 post-merge 리뷰 audit/fixup: PR #69부터 #82까지 formal review와 review thread를 재확인했고 unresolved thread 0건을 기록했다. `replace_current` restore의 `maintenance_window.authorize` audit event가 실제 PostgreSQL `ops.audit_events.actor_type` CHECK를 위반하지 않도록 `actor_type="system"`으로 수정하고, table stats scheduler의 `skip_if_locked=True` 의도를 호출부에 명시했다.
- T-059 CLI/Job 동시 실행 보호 표준화: `infra.concurrency`의 PostgreSQL session advisory lock helper를 추가하고, 주요 CLI 운영 명령과 FastAPI `JobQueue` handler가 같은 lock key를 공유하도록 했다. 중복 실행은 `E0409/HTTP 409` 또는 CLI exit code 2로 fail-fast한다.
- PR #69~#80 post-merge 리뷰 audit/fixup: PR #69부터 #80까지 formal review와 review thread를 재확인했고 unresolved thread 0건을 기록했다. 수동 table stats capture는 scheduler lock 충돌 시 빈 성공 응답 대신 `409 E0409`를 반환하며, `replace_current` restore의 maintenance window 인가 통과는 `maintenance_window.authorize` audit event로 남긴다.
- PR #80 리뷰 후속: restore hot-swap plan의 자동 `previous_alias` 생성에 단일 UTC timestamp를 고정해 DB 존재 확인과 반환 plan이 같은 alias를 보도록 했다. 빈 DB inventory를 "미확인"과 구분하고, 긴 현재 DB 이름은 PostgreSQL 63자 제한에 맞게 prefix를 자르며, managed/hardened cluster를 위해 `maintenance_database`를 API/CLI에서 지정할 수 있게 했다.
- T-050 운영 hardening 7차: `KTG_TEST_PG_DSN` 기반 선택형 실제 PostgreSQL 제약 통합 테스트를 추가했다. `ops.audit_events.job_id` FK, append-only trigger, `ops.serving_releases` active partial unique index, `ops.table_stats_snapshots.snapshot_id` FK를 실제 Docker PostgreSQL 별도 DB에서 확인한다. 운영 DB 오지정을 줄이기 위해 disposable DB 이름 guard와 필수 extension package 사전 skip을 둔다.
- T-050 운영 hardening 6차: `db_restore`의 `replace_current` 위험 경로를 active `restore` maintenance window와 typed confirmation에 연결했다. `target_dsn`은 허용하지 않고 target DB 이름은 현재 DB 이름과 같아야 하며, 확인 문구는 `RESTORE <현재 DB 이름>`이어야 한다.
- T-050 운영 hardening 5차: `ops.table_stats_snapshots` opt-in 주기 capture를 추가했다. 기본 interval은 0으로 비활성화하며, `snapshot_id`를 생략한 수동/주기 capture는 현재 active serving release snapshot에 자동 연결하고 연결 방식은 `stats.snapshot_link`에 기록한다. capture transaction은 advisory lock으로 동시 실행 중복을 줄인다.
- PR #69~#75 post-merge 리뷰 audit/fixup: `maplibre-vworld` lockfile URL을 `git+https`로 맞추고, consistency sample 목록의 불필요한 report 조회를 줄였으며, backup/restore byte progress sampler에 캐시를 추가했다. T-050 release hook은 load-batch ERROR gate를 MV swap 전에 확인하고 `mv_geocode_target` count를 `mv_hash` 계산에 재사용한다. T-053 표본/전수 범위, T-061 helper MV raw refresh 금지, callback retry 멱등성, T-055 helper sizing도 문서화했다.
- T-050 운영 hardening 4차: `mv_refresh` 성공 시 `ops.dataset_snapshots`와 active `ops.serving_releases`를 자동 생성하고, 기존 active release는 `superseded`로 전환한다. restore 성공 시에는 hot-swap 전 단계로 `validated` snapshot과 `pending` restore release 후보를 기록하고 restore artifact에 snapshot/release id를 연결한다.
- T-050 운영 hardening 3차: backup/restore의 `dump`, `dump checksum`, `archive`, `checksum`, `extract`, `restore` 구간에 file/archive size 기반 sub-progress를 추가했다. DB schema/API DTO 변경 없이 기존 `load_jobs.progress`, `current_stage`, `log_tail`에 dump 디렉터리 크기, archive 입력/출력 byte, checksum 처리 byte, extract 디렉터리 성장량을 기록한다.
- T-050 운영 hardening 2차: backup/restore callback을 HMAC-SHA256 서명 payload와 retry/backoff 기반 delivery로 보강했다. callback은 `callback_id`, `timestamp`, `attempt`, `max_attempts`를 포함하고, `x-kor-travel-geo-signature` header로 서명한다. 최종 delivery 상태와 attempt ID 목록은 `ops.artifacts.callback_state` 및 `manifest.callback_delivery`에 기록한다.
- T-050 운영 hardening 1차: upload set cleanup TTL과 실행 중 job 참조 보호를 추가했다. `ktgctl uploads cleanup`은 queued/running `load_jobs` payload에 남은 `upload_set_id` 또는 upload set 경로를 보호하고, TTL·active grace가 지난 stale/orphan upload set만 삭제한다. 기본값은 `KTG_UPLOAD_SET_TTL_DAYS=30`, `KTG_UPLOAD_SET_ACTIVE_GRACE_MINUTES=360`이다.
- T-056 `python-legacy-address-base` Address 코드 helper 정리: 실제 `~/dev/python-legacy-address-base`는 Git checkout이 아니고 license가 `GPL-3.0-or-later`라 원본 코드를 복사하지 않았다. 대신 `core/address/codes.py`에 시군구/법정동/도로명관리번호/도로명주소관리번호 helper를 공개 주소 코드 규칙 기반 독립 구현으로 두고, Juso fallback 좌표 API의 `admCd`/`rnMgtSn`/`udrtYn`/`buldMnnm`/`buldSlno` 파라미터 정규화에 연결했다. 사용자 최신 지시에 따라 다음 실행 순서는 T-052/T-053 선행 정리 → T-052 → T-053으로 조정했다.
- T-052/T-053 선행 정리: PR #67 리뷰 후속으로 T-056의 `clean-room` 표현을 공개 주소 코드 규칙 기반 독립 구현으로 바로잡고, 사용자 확인에 따라 "조합/분리"가 코드 식별자 조합·분해·정규화 의도였음을 문서화했다. Juso 검색 결과에 좌표 API 필수 코드가 없으면 coord API를 호출하지 않는 회귀 테스트도 추가했다.
- T-044 `maplibre-vworld-js` 0.1.0 기준 문서-only 재확인: GitHub tag `v0.1.0` commit `8559bf4f8d5a32011a51669552bb7e1aedd42cfb`의 package manifest와 public API를 확인했다. npm registry에는 아직 `maplibre-vworld@0.1.0`이 없어 dependency는 바꾸지 않았고, upstream 코드는 직접 수정하지 않았다. `VWorldMap`, marker/layer primitive, tile error helper 기준의 후속 wrapper 구현 메모를 문서에 남겼다.
- T-062 PR #53~#64 post-merge 리뷰 코멘트 audit/fixup: PR #53부터 #64까지 conversation/review/inline/thread와 GraphQL `reviewThreads`를 재확인했고 unresolved thread 0건을 기록했다. 직접 반영 항목은 search exact preflight 정규화 문서화와 `search_fuzzy` benchmark case, `pg_stat_statements` schema prefix, reverse 좌표 validation의 structured error mapping, REST admission repeat 설명, backup archive checksum과 `tar.zst` 해석 보강이다.
- T-057 행정구역 hint 기반 검색 가속 1차 구현: `RegionHint(sig_cd,bjd_cd)`를 추가하고 `AsyncAddressClient.geocode/search/reverse_geocode`, `/v1/address/geocode`, `/v1/address/search`, `/v1/address/reverse`에 선택 hint를 연결했다. SQL은 현재 MV에 물리 `sig_cd`가 없어 `bjd_cd` prefix filter로 적용하고, 응답 구조는 vworld 호환 그대로 유지한다. SQL standard run은 900 case/8,100 measurement/error 0이었고 Q3 fuzzy c64 p95는 307.45ms → 267.99ms로 개선됐다. REST smoke는 320 case/1,920 measurement/error 0이었고 Q1/Q3/Q4/Q6은 개선, Q2/Q5는 악화 구간이 있어 반복 측정 후보로 남겼다. Q3 전용 slim text-search 구조는 T-061로 분리한다.
- T-047 backup archive 압축 측정: `apt download zstd`로 로컬 `zstd v1.5.5`를 확보한 뒤 T-047 operational impact의 `pg_dump -Fd` directory를 실제 `tar.zst`로 포장했다. archive wall time은 33.31초, RSS max는 112,768KiB, archive 크기는 4,308,457,630 bytes였고 SHA256은 `94f404bdf9a4a3956009f961f966e7bca3b90f42eecfc083e83add7b1ea87883`였다. dump 내부 `.dat.gz`가 이미 압축되어 있어 크기 감소는 작지만, 단일 artifact 포장 비용은 짧다는 결론을 남겼다.
- T-047 REST admission candidate 반복 측정: 기본 profile, `w2/p8/a8`, `w4/p4/a4`를 같은 REST corpus로 `iterations=3` 재측정했다. 세 run 모두 16,000 measurement/error 0이었다. `w2/p8/a8`은 Q1/Q4 p95와 Q1~Q4 p99가 더 안정적이었고, `w4/p4/a4`는 Q7/Q8/Q11에서 강했다. Q3 fuzzy는 p95 기준 기본 profile이 가장 낮아 worker/pool/admission만으로 확정 개선했다고 보지 않고, T-057 region hint 또는 text-search slim MV 후속으로 넘긴다.
- T-047 REST worker/pool/admission grid: `/v1/address/*` 전용 optional admission control(`KTG_API_MAX_CONCURRENCY`, `KTG_API_ADMISSION_TIMEOUT_MS`)을 추가하고 같은 REST corpus로 `w1/p16/a16`, `w2/p8/a8`, `w4/p4/a4`를 측정했다. 세 run 모두 error 0이었다. `w4/p4/a4`는 Q4 search c64 p95를 753.25ms → 435.63ms, Q3 fuzzy를 810.53ms → 550.35ms로 낮췄지만 Q5 reverse/Q8 no-result는 악화됐다. 기본값은 admission 비활성으로 유지하고, 권장 profile은 `w4/p4/a4`와 `w2/p8/a8`의 `iterations=3` 재측정 후 확정한다.
- T-047 REST API pool64 비교: 같은 1,000 REST case/8,000 measurement corpus를 uvicorn 단일 process에서 DB pool 64(`max_overflow=0`)로 재측정했다. error 0이었고 Q3 fuzzy c64 p95는 810.53ms → 557.25ms로 개선됐지만, Q1/Q2/Q4/Q5/Q7/Q8은 대부분 악화되어 운영 기본 pool을 단순히 64로 올리지 않기로 했다. 다음 실험은 `workers × pool size × admission limit` grid와 T-057 region hint 비교로 좁혔다.
- T-047 REST API e2e latency: 저장 corpus를 `/v1/address/*` 요청으로 변환하는 `scripts/benchmark_api_latency.py`를 추가하고, 1,000 REST case/8,000 measurement를 `c1/c4/c16/c64`로 측정했다. error 0이었고 c1 p95는 6.95~16.18ms, c16 p95는 43.79~97.13ms, c64 p95는 479.65~810.53ms였다. 한국 밖 reverse 좌표가 내부 `pydantic.ValidationError`로 HTTP 500을 내던 문제도 400 `E0102`로 변환되도록 보강했다.
- T-047 stress corpus benchmark: 11,000건 corpus SHA `2123e09...`와 88,000 measurement로 기본 pool `c1/c4/c16/c64`를 재측정했다. error 0이었고 c16까지는 모든 query군 p95가 34ms 이하였으며, c64 tail은 대부분 pool checkout 대기였다(Q3 fuzzy p95 335.01ms 중 checkout 304.91ms/execute 32.07ms, Q4 search p95 302.21ms 중 checkout 280.41ms/execute 27.77ms). 다음 튜닝은 REST e2e latency, pool/admission control, Q3 fuzzy 후보 축소로 좁혔다.
- T-047 인덱스 운영 영향 측정: exact btree index 3개 포함 상태에서 MV refresh/swap, 디스크, 백업 envelope를 실측했다. `CONCURRENTLY` refresh는 111.64초 기준선 대비 133.28초, shadow `swap`은 137.15초 기준선 대비 352.85초였고, exact index 3개 build phase 합계는 180.35초였다. DB 전체는 31.90GiB, MV total은 4.78GiB, exact index 3개 합계는 1.43GiB였으며, `pg_dump -Fd --jobs=4` dump directory는 2분 21.60초/4.02GiB로 생성됐다. 최종 `tar.zst` archive 측정은 이후 T-047 backup archive 압축 측정 항목에서 완료했다.
- T-047 active observability run: Docker DB를 `pg_stat_statements` preload 상태로 재시작하고 extension을 활성화한 뒤, 1,100건 corpus SHA `ef460f8...`로 `standard --iterations 3`를 실행했다. 기본 pool c64 tail은 대부분 checkout 대기였고(Q4 p95 330.80ms 중 checkout p95 307.88ms), pool 64 c64에서는 checkout p95가 28.12ms로 줄고 Q4 p95가 162.50ms로 낮아졌다. Alembic 기본 version table 한계에 걸리던 33자 revision ID도 32자 이하로 정정하고 회귀 테스트를 추가했다.
- T-047 관측성 benchmark 보강: `scripts/benchmark_query_performance.py` artifact schema를 2로 올리고 measurement별 `checkout_ms`/`execute_ms`, summary별 `p95_checkout_ms`/`p95_execute_ms`를 기록해 pool 대기와 SQL 실행 시간을 분리했다. `pg_stat_statements` 전후 snapshot/delta artifact와 reset 옵션을 추가했고, Docker/PostgreSQL fresh 환경은 `shared_preload_libraries=pg_stat_statements`와 schema extension을 포함하도록 보강했다. 기존 T-027 DB smoke에서는 extension 미설치 상태가 artifact에 명시됐고, 11개 smoke query는 모두 성공했다.
- PR #51/#52 post-merge 리뷰 코멘트 audit/fixup: 두 PR의 conversation/review/inline/thread 표면을 재확인하고 unresolved thread 0건을 기록했다. Q4 search split은 PR #53에서 exact preflight로 반영됐고, 남은 `pg_stat_statements`, T-047 index 운영 영향, stress corpus, pool wait/DB execution 분리, SQL 상수 public module, Q3 fuzzy/T-057 region hint는 후속 액션으로 문서화했다.
- T-047 Q4 search exact preflight 튜닝: `rn_nrm`/`buld_nm_nrm` exact btree index와 저장소 2단계 search 경로를 추가했다. Q4 100건 standard corpus는 모두 exact preflight로 처리됐고, `Q4-search-038` plan execution은 broad trigram 42.39ms에서 exact 0.56ms로 감소했다. Q4 p95는 default pool c1/c4/c16에서 62.12/70.62/116.06ms → 12.23/22.39/52.27ms, pool64 c64에서 481.22ms → 295.85ms로 개선됐다.
- T-047 standard benchmark 후속: 1,100건 corpus(`cases_per_group=100`)로 동시성 1/4/16/64 DB client latency를 측정하고, `--pool-size`/`--max-overflow` benchmark 옵션을 추가해 동시성 64 tail에서 pool 대기와 DB contention을 분리해 기록했다. 기본 pool에서 동시성 16까지는 모든 query군이 ADR-031 1차 목표 안에 들어왔고, 동시성 64에서는 Q3/Q4 search/fuzzy가 다음 튜닝 후보로 남았다.
- T-047 1차 query benchmark와 지번 exact 튜닝: `scripts/benchmark_query_performance.py`와 corpus/report artifact 형식을 추가하고, 전국 T-027 클린 DB에서 smoke 및 small concurrency benchmark를 실행했다. `idx_mv_jibun_name_exact`를 추가해 지번 exact(Q2) 단일 샘플 client latency를 2830.59ms에서 5.58ms로 줄였으며, index build time 56.03초와 size 761MiB를 문서화했다.
- 사용자 RFC 반영 — T-052부터 T-059까지 신규 task 8건과 ADR-035~ADR-038을 문서화했다. 운영 안전성(T-056 `python-legacy-address-base` Address 흡수 + 외부 라이브러리 삭제, T-058 restore hot-swap, T-059 cross-process advisory lock 표준화, T-054 한국 IP gate)을 먼저, 기능 보강(T-057 행정구역 hint 검색 가속, T-053 admin UI 통계/유지보수/관리/튜닝 + C1~C10 분석 UI/CSV, T-052 v1/v2 API 분리 + AI-friendly 문서) 다음, 운영 환경 비교(T-055 N150/Odroid)는 하드웨어 도착 후 진행한다. 자세한 design은 `docs/t052-api-providers-v1-v2.md`, `docs/t053-admin-ui-ops-statistics.md`, `docs/t054-korea-only-geoip.md`, `docs/t055-deployment-n150-odroid.md`, `docs/t056-legacy-address-base-address-merge.md`, `docs/t057-region-hint-search.md`, `docs/t058-restore-hot-swap.md`, `docs/t059-concurrent-job-protection.md`를 본다.
- T-051 에이전트별 고정 worktree와 CodeGraph 운용 문서화: 초기 `geo-*` worktree 정책을 ADR-034로 기록했다. 이 정책은 이후 ADR-041에서 NTFS `kor-travel-geo-*` worktree 정책으로 대체됐다.
- PR #34~#47 리뷰 코멘트 audit/fixup: PR #35의 `source_set` typed schema를 nested JSON 보존형으로 보강하고 OpenAPI/프론트엔드 타입을 갱신했다. PR #43의 `ops.audit_events.job_id` FK는 `ON DELETE NO ACTION`으로 변경해 감사 이벤트와 job 연결이 조용히 끊기지 않게 했다. PR #38/#42 후속으로 `maplibre-vworld-js` 최신 `7947b2e` 동기화와 WSL Linux Node frontend 검증 helper를 추가했다.
- T-027 direct 출입구 same-month 보강: 기준월이 다른 `tl_roadaddr_entrc=202605`를 serving 1순위로 쓰면 C4/C6/C7이 증가해, MV와 정합성 serving CTE를 `tl_locsum_entrc` 우선 + same-month direct fallback으로 보정했다. C10은 row-level `source_yyyymm` 집계를 우선해 `distinct_months=3` WARN을 보고한다.
- T-042 `TL_SPPN_MAKAREA` 국가지점번호 보조 데이터 적재/조회 구현: `tl_sppn_makarea` DDL/Alembic, GDAL Python binding loader, `ktgctl load sppn-makarea`, API job kind `sppn_makarea_load`, source set optional child, 국가지점번호 parser/formatter, geocode/reverse `x_extension.sppn_makarea`를 추가한다. Docker PostGIS에서 세종 `구역의 도형` 실제 ZIP 146행을 적재했고, `금이산` polygon 내부 점을 `다바 7363 4856`으로 formatter → geocode/reverse 조회까지 검증했다.
- T-046 적재 완료 DB 백업/복원 및 UI 구현: `pg_dump -Fd --jobs` directory dump를 `.part` `tar.zst` archive로 묶은 뒤 checksum 후 최종 경로로 rename하고, `ops.artifacts`에 `db_backup` metadata를 저장한다. `/v1/admin/backups`, `/v1/admin/restores`, `/v1/admin/jobs/{job_id}/events`, `ktgctl backup/restore`, `/admin/backups` UI, HMAC download token, allowlist path/symlink/callback host 검증, checksum/manifest 검증, `PGPASSWORD` 기반 command secret 분리를 추가한다. Docker PostGIS에서 대구광역시 부분 DB 실제 적재 후 83MiB archive 백업, 새 DB 복원, row count 일치, geocode/reverse smoke `OK`를 확인했다.
- T-045 원천 자료 기준월 선택과 대용량 업로드/적재 UX 구현: source set 탐지/계획 DTO와 helper, JSON manifest 기반 upload set 저장소, `/v1/admin/uploads/*`, `/v1/admin/load-sources/*`, `AsyncAddressClient` 메서드, `ktgctl load full-set`, `/admin/load` 다중 파일/DND 업로드·기준월 mismatch modal·업로드/적재 진행률·취소 UX를 추가한다. 혼합 기준월은 정확한 확인 문구 없이는 plan 생성이 실패하고, batch payload는 명시 child job과 source set 감사 필드를 남긴다.
- T-043 PR #23~#41 리뷰 코멘트 audit/fixup: GitHub conversation/review/inline/thread 표면을 재확인하고, VWorld alias/test, daily delta 운영 문서와 `--limit-per-file` 경고, `TL_SPBD_BULD` staging advisory lock/skip metric, ADR-027 남은 위험을 보강한다.
- 문서 정합성 재검토: 현재형 문서의 `master` 표현을 `main`으로 바로잡고, README/SKILL의 `load all-sidos` 예시를 실제 CLI 옵션 형태로 갱신했다. `kor-travel-geo-ui`가 같은 저장소의 별도 Node.js 패키지라는 설명, README ADR-032 누락, T-046 백업 artifact의 `ops.artifacts` 수렴 원칙, 후속 task 순서도 함께 정리했다.
- README 법적 고지 보강: 이 프로젝트가 AI 활용 방식과 개발 워크플로를 학습·검증하기 위한 기술 연구 프로젝트이며, 외부 원천 데이터/API는 제공 기관의 이용약관·저작권·재배포 조건·호출 한도를 준수하는 것을 전제로 사용한다고 명시한다.
- T-049 운영 메타데이터 구현: `ops` 스키마와 `ops.audit_events`, `ops.dataset_snapshots`, `ops.serving_releases`, `ops.artifacts`, `ops.maintenance_windows`, `ops.table_stats_snapshots` DDL/Alembic migration을 추가한다. active serving release partial unique index, append-only audit trigger, redacted audit payload/hash helper, `/v1/admin/ops/*` API, `/admin/ops` UI, table stats snapshot capture, typed maintenance confirmation hash를 함께 구현한다.
- T-048 `maplibre-vworld-js` 최신 동기화와 책임 경계 재정의: `kor-travel-geo-ui`의 `maplibre-vworld` dependency를 upstream `main` 최신 commit `7947b2e170ddb36ab28a7a9034dd4dbf8f18370b`로 갱신한다. ADR-032를 추가해 VWorld layer/style, marker primitive, tile error redaction, 패키징/타입처럼 범용 기능은 `digitie/maplibre-vworld-js`에서 보강하고, geocode/reverse 입력 연결, API 응답 overlay, 정합성·성능·적재 상태 표시, 이 프로젝트 fallback UX는 `kor-travel-geo-ui` domain wrapper에서 구현하도록 명시한다.
- T-047 문서/계획 추가: 전국 full-load 후 지오코딩/역지오코딩/검색 쿼리를 다수 반복 측정해 p50/p95/p99, `EXPLAIN ANALYZE`, buffer, 동시성 결과로 튜닝하는 ADR-031을 정리한다. 속도를 최우선 gate로 두고, 필요하면 인덱스와 SQL 재작성뿐 아니라 read-only 보조 view/materialized view도 적극 도입하는 방향을 문서화한다. 코드는 아직 작성하지 않는다.
- T-046 문서/계획 추가: 적재 완료 PostgreSQL/PostGIS DB를 `pg_dump -Fd --jobs` directory dump와 `tar.zst` 압축 아카이브로 백업하고, 새 빈 DB에 `pg_restore -Fd --jobs`로 복원하는 설계를 ADR-030으로 정리했다. 백그라운드 진행률, 취소, 완료 callback, UI 다운로드 링크, 대구광역시 부분 적재 기반 검증 시나리오를 문서화했다.
- T-045 문서/계획 추가: 원천별 업데이트 시점이 달라 같은 기준월이 아닐 수 있음을 ADR-029로 정리하고, `source_set` 기반 기준월 선택, CLI mismatch 확인 UX, API/라이브러리 발견/계획 함수 분리, UI 다중 파일/DND 업로드와 업로드/적재 진행률·취소 설계를 문서화한다.
- VWorld 문서/계획 보강: 디버그 UI를 `maplibre-vworld-js`의 `VWorldMap` 또는 동등한 Hook/component 기반 domain wrapper로 경계화하는 T-044를 추가하고, ADR-028을 통해 부족한 범용 기능은 `kor-travel-geo`에서 우회하지 않고 `digitie/maplibre-vworld-js`를 적극 수정한 뒤 검증된 SHA로 소비하도록 정리한다.
- T-041 문서 보강: `TL_SPPN_MAKAREA`를 단순 overlay 후보가 아니라 국가지점번호 표기 의무지역 polygon으로 정리하고, ADR-027을 추가해 `tl_sppn_makarea` 별도 테이블, reverse geocode `sppn_area` 보조 후보, 국가지점번호 geocode 검증/문맥 보강 설계를 문서화한다. 코드는 아직 구현하지 않는다.
- T-037 SHP geometry 포함 대형 레이어 튜닝: `TL_SPBD_BULD`를 운영 테이블 직접 GDAL append 대신 projection staging table + 운영 테이블 insert-select 경로로 적재한다. 세종 단일 레이어는 기존 38.36초에서 18.59초로 줄었고, 경기도 1,649,975행은 40분 17.15초에 성공했다. raw staging이 원본 DBF 전체 속성 COPY로 22분 이상 지연된 중간 실패도 문서화해 projection staging 필요성을 명시한다.
- PR #20~#22 post-merge 리뷰 반영: T-035 benchmark JSON에 `schema_version=2`와 metadata를 추가하고, MV index rename public helper/좁은 예외 처리/ANALYZE lock timeout을 보강한다. T-034 `TL_SPRD_INTRVL` DBF COPY 로더는 row dataclass, CP949/truncated 오류 문맥, deleted record 테스트를 추가한다. T-033 full-load 스크립트는 자료별 timer와 C10/SHP 시간 설명을 보강한다.
- T-036 VWorld dependency 동기화: `kor-travel-geo-ui`의 `maplibre-vworld`를 `digitie/maplibre-vworld-js` upstream main commit `c91c9f304669ce3f5fc4915f21186b23731d5816`로 갱신한다. 최신 helper 이름 `redactVWorldUrl()`는 내부 alias `redactVWorldTileUrl`로 재수출해 디버그 UI 컴포넌트 계약을 유지하고, redaction 표기 `***`를 테스트로 고정한다.
- T-035 MV refresh/swap 벤치마크: `scripts/benchmark_mv_refresh.py`를 추가해 `CONCURRENTLY`와 shadow swap을 phase별로 계측한다. 전국 DB 기준 `CONCURRENTLY`는 1분 49.64초, shadow swap은 2분 16.28초였고, swap rename/index rename 구간은 약 0.016초로 측정됐다. `shadow_swap_mv()`는 rename transaction과 `ANALYZE` transaction을 분리해 lock window를 줄인다.
- T-034 SHP append 병목 튜닝: geometry 없는 `TL_SPRD_INTRVL` 레이어를 GDAL append 대신 DBF 직접 scan + `psycopg COPY`로 적재한다. 세종 100,009행 단일 레이어는 36.12초에서 1.59초로 줄었고, 경기도 2,677,715행은 새 경로에서 15.88초에 적재됐다.
- T-033 전국 full-load 재검증: 빈 Docker DB `kor_travel_geo_t033`에 실제 전국 데이터를 다시 적재하고, 4시간 8분 2초 기준선, row count, C1~C10 정합성, smoke test, C2/C4/C6/C7 data-quality export 결과를 문서화한다.
- PR #19 리뷰 반영: T-032 data-quality export의 temp table 준비와 조회를 명시적 transaction으로 고정하고, SQL statement splitter를 공용 함수로 통합해 quoted semicolon을 보존한다. postload timeout/docstring, SHP `ANALYZE` transaction 범위, T-033~T-035 후속 추적도 함께 보강한다.
- T-032 성능 튜닝 초안: C4/C6/C7 data-quality export의 중복 공간 스캔을 임시 테이블 재사용으로 줄이고, C4/C6/C7 정합성 CTE를 `MATERIALIZED`로 고정한다. 여러 시도 SHP 적재 시 `ANALYZE`는 마지막 시도 뒤 1회만 수행한다. 실제 실행 검증은 사용자 지시에 따라 세종특별시·경상남도 축소 데이터 1회로 제한한다.
- PR #17 보강: SHP 보조 로더가 GDAL append 경로에서도 `source_file`과 `source_yyyymm`을 SQL projection에 넣어 C2/C4/C6/C7 후속 분석에서 polygon 원천 파일을 추적할 수 있게 한다.
- 후속 VWorld sync: `maplibre-vworld`를 upstream PR #9 commit `11321fe`로 동기화하고, 디버그 UI의 VWorld tile error 분류와 URL redaction을 `maplibre-vworld-js` helper와 공유한다.
- PR #15 rebase 반영: PR #14 merge 이후 `codex/maplibre-vworld-ui`를 최신 `main` 위로 올리고, `maplibre-vworld`를 upstream main commit `a5b3c65` GitHub SHA로 고정해 실제 helper/CSS package를 소비한다. zod v4 peer dependency도 `kor-travel-geo-ui`에서 직접 맞춘다.
- PR #15 리뷰 반영: VWorld MapLibre 지도는 `next/dynamic(..., { ssr: false })` wrapper로 지연 로딩하고 skeleton을 제공해 SSR/WebGL 충돌과 초기 번들 비대를 줄인다.
- PR #15 리뷰 반영: VWorld tile fetch 오류를 transient로 분리해 즉시 fatal overlay로 고정하지 않고, redacted warning과 누적 임계치로 처리한다. `Hybrid`/`Satellite`는 z18 maxZoom을 적용한다.
- PR #14 추가 리뷰 반영: `tl_sprd_rw`에 기존 `MULTILINESTRING` row가 있는 DB에서도 `0002_t027_shp_schema_fixups`가 중단되지 않도록 non-polygon row 감지 시 `tl_sprd_rw`를 비운 뒤 `MULTIPOLYGON` 타입으로 전환한다.
- PR #14 Low 항목 보강: MV shadow swap 인덱스 rename을 live catalog 기반으로 유도하고, locsum staging 중복 선택 순서를 `ctid` 대신 `staging_seq`로 안정화한다. Navi loader는 EPSG:5179 좌표가 `0`인 sentinel row를 skip하며, GDAL PostgreSQL conninfo에는 기본 `connect_timeout=10`을 넣는다.
- PR #14 C2/C4/C6/C7 재검토: C2 리포트 metric에 `missing_resolve_key`와 `missing_text`를 분리해 남은 오류 원인 분석이 가능하게 하고, C4 `error_count`는 500m 초과 건수로 명시한다. C6/C7은 polygon 경계 위 점을 오탐하지 않도록 `ST_Contains` 대신 `ST_Covers`를 사용한다.
- PR #14 리뷰 반영: SHP 보조 테이블 스키마 변경을 기존 DB에도 적용할 수 있도록 Alembic `0002_t027_shp_schema_fixups` migration을 추가한다. `tl_spbd_buld_polygon` natural key 컬럼, `tl_sprd_manage.geom`, `tl_sprd_rw.geom` 타입 변경을 포함한다.
- PR #14 리뷰 반영: `tl_spbd_buld_polygon.bjd_cd` generated column은 SHP `LI_CD=''`를 법정동 리 코드 `00`으로 보정하고, `rncode_full`은 빈 문자열을 NULL로 취급한다.
- PR #14 리뷰 반영: T-027 Docker 포트 환경변수를 저장소 prefix 규칙에 맞춰 `KTG_DB_PORT`에서 `KTG_DB_PORT`로 변경한다.
- PR #14 리뷰 반영: 반복 MV swap 복구 경로에서 stale 운영 인덱스가 있어 새 `idx_mv_next_*`를 drop할 때 경고를 남긴다. SHP full reset은 TRUNCATE 전 대상 테이블 row count snapshot을 출력한다.
- 실제 smoke test에서 확인한 PostgreSQL/psycopg optional filter 파라미터 타입 추론 오류를 수정한다. `geocode`, `zipcode`, `pobox` raw SQL의 `:param IS NULL` 필터는 `CAST(:param AS text/integer/boolean)`로 명시한다.
- T-027 실제 consistency 재검증에서 발견한 C4/C5 다대다 거리 오염을 수정한다. 같은 natural key에 SHP 건물 polygon이 여러 개인 경우 모든 후보와 조인하지 않고, 출입구 또는 내비 centroid에 가장 가까운 polygon 1개만 평가한다.
- T-027 실제 SHP 적재 검증 중 발견한 GDAL/PostGIS 로더 문제를 보정한다. GDAL 3.8 호환을 위해 CP949는 `SHAPE_ENCODING` config option으로 지정하고, full SHP 적재는 운영 테이블을 한 번 `TRUNCATE`한 뒤 기존 DDL 스키마에 `append`한다. `shp-all --mode full`은 첫 시도만 full, 이후 시도는 append로 전환해 전국 적재분이 시도별 overwrite로 사라지지 않게 한다.
- T-027 실제 SHP 헤더 기준으로 `TL_SPRD_RW`를 `MULTIPOLYGON 5179` 도로면 polygon으로 바로잡는다. 기존 `MULTILINESTRING` 정의는 2026년 전자지도 실제 파일과 맞지 않아 적재 실패를 유발할 수 있었다.
- `ktgctl init-db`가 이미 대량 데이터가 들어간 DB에서 MV 생성 timeout을 만나도 앞선 schema DDL을 롤백하지 않도록 schema/index/MV statement를 별도 트랜잭션으로 실행하고, 경고 개수를 명시한다.
- T-027 후처리 재개성을 보강한다. `refresh mv --swap`은 기존 `mv_geocode_target`이 없는 복구 상황에서도 `mv_geocode_target_next`를 바로 승격할 수 있고, full-load 스크립트는 기본 statement timeout을 30분으로 높여 링크 해소/MV 빌드가 5초 기본값에 막히지 않게 한다.
- T-027 실제 MV 검증에서 발견한 내비 centroid fallback 누락을 수정한다. 내비게이션용DB 건물 중심점의 `bd_mgt_sn`은 실제 파일 기준 25자리이고 정본 `tl_juso_text.bd_mgt_sn`은 26자리라 직접 조인되지 않는다. MV는 `rncode_full + 건물구분 + 본번/부번 + left(bjd_cd, 8)` 기준 대표 centroid를 선택한다.
- T-027 반복 MV swap을 보강한다. shadow MV의 `idx_mv_next_*` 인덱스명이 운영 MV에 남으면 다음 rebuild에서 PostgreSQL 전역 인덱스 이름 충돌이 나므로, swap 전후에 운영 인덱스명(`idx_mv_*`)으로 정규화한다. 기존 MV가 있는 swap에서는 old MV를 먼저 drop한 뒤 next 인덱스를 rename해 새 운영 MV 인덱스가 사라지지 않게 한다.
- T-027 실제 정합성 검증에서 발견한 SHP 건물 polygon 직접 조인 오류를 수정한다. `TL_SPBD_BULD.BD_MGT_SN`도 실제 파일 기준 25자리라 정본 26자리 `bd_mgt_sn`과 직접 조인하지 않고, polygon 테이블에 최소 natural key를 함께 적재해 C1/C2/C4/C5를 `rncode_full + 건물번호 + bjd_cd` 기준으로 검증한다. C8은 `rds_man_no`가 없는 `TL_SPRD_RW` 대신 `TL_SPRD_MANAGE` LineString geometry를 사용한다.
- T-027 실제 데이터로드 실행 중 발견한 로컬 PostgreSQL 포트 충돌 위험을 줄인다. `scripts/fullload_test.sh`는 `KTG_PG_DSN`이 없을 때 `KTG_DB_PORT`를 반영해 DSN을 만든다.
- PR #12 리뷰 반영: `/v1/admin/upload/sido-zip`의 `sido` path traversal 가능성을 제거하고, `KTG_API_MAX_UPLOAD_BYTES` 초과 시 partial file을 삭제한 뒤 `InvalidInputError(E0100)`로 거절한다.
- PR #12 리뷰 반영: `kor-travel-geo-ui` 프록시는 `/v1/` 하위 경로만 허용하고 `authorization`/`cookie` 등 불필요한 헤더 전달을 차단한다. 업로드 본문은 `arrayBuffer()`로 전체 버퍼링하지 않고 `ReadableStream` + `duplex: "half"`로 백엔드에 전달한다.
- PR #12 리뷰 반영: `requestJson()`은 `ApiError.status`를 보존하고 React Query retry는 4xx를 재시도하지 않는다.
- PR #12 리뷰 반영: `/v1/admin/explain` 실행 전 `SET LOCAL` 성격의 `set_config('statement_timeout', ..., true)`를 적용한다. 기본값은 `KTG_API_EXPLAIN_TIMEOUT_MS=3000`.
- PR #12 리뷰 반영: `LoadConsole`, `ExplainDebugger`, `ReverseDebugger`, `ConsistencyPanel`의 에러 처리와 입력 검증을 보강한다.
- PR #12 리뷰 반영: `kor_travel_geo_cache_hits_total` gauge를 Prometheus 관례에 맞게 `kor_travel_geo_cache_hits`로 변경한다.
- GitHub Actions backend 실패 수정: `tests/unit/test_openapi_export.py`가 CI에서도 `scripts.export_openapi`를 import할 수 있도록 `scripts/__init__.py`를 추가하고 pytest `pythonpath`에 repository root를 명시한다.
- PR #11 리뷰 반영: `AsyncAddressClient.submit_load("full_load_batch", ...)`이 root 행만 만들던 라이브러리/REST 비대칭을 해소한다. 라이브러리도 `AdminRepository.insert_load_batch`로 라우팅되어 root + 5종 child가 동시에 적재된다. `BATCH_SOURCE_KINDS`와 `batch_children()`은 `kortravelgeo.infra.batch` 모듈로 이동해 client / api 양쪽에서 공유한다.
- PR #11 후속 보강: `full_load_batch` payload를 enqueue 전에 검증한다. 기본 `payloads` 경로는 source child 5종 모두에 `path` 또는 `source_path`가 있어야 하며, 잘못된 `children`/`child_jobs` entry는 조용히 무시하지 않고 `InvalidInputError(E0100)`로 거절한다.

### Changed
- **(BREAKING)** `kortravelgeo` 패키지의 저장 엔진을 SQLite + SpatiaLite에서 PostgreSQL + PostGIS로 전환한다. 패키지 이름은 그대로지만 내부 구현은 완전히 새로 작성한다. 이전 구현은 `v1` 브랜치에 보존되어 있다.
- GitHub 저장소 이름을 `kor-travel-geo`로 명시하고, CLI 명령은 `ktgctl`, 환경변수 prefix는 `KTG_`, PostgreSQL DB 이름은 `kor_travel_geo`로 통일한다.
- 개발 정책: 현재 PC 개발은 NTFS main repo/worktree를 Git source of truth로 두고, 테스트와 장기 실행은 WSL ext4 테스트 미러에서 수행한다. 데이터(`data/`)는 NTFS 프로젝트 디렉토리 아래에 두고 테스트도 이를 참조한다.
- 기본 설정값을 백엔드 사양과 맞춘다: statement timeout 5초, reverse 기본 반경 200m, CORS 기본값 빈 목록, epost 우편번호 다운로드 OpenAPI endpoint.
- 설정 싱글톤 테스트 helper를 `reset_settings()`와 `set_settings(settings)`로 분리한다.
- base 예외명을 `KorTravelGeoError`로 확정하고, `kortravel` parent package는 PEP 420 implicit namespace로 둔다.
- **(BREAKING)** 라이브러리 진입점을 동기 `SpatialiteAddressStore`에서 비동기 `AsyncAddressClient`로 교체한다. 동기 호출이 필요하면 호출자가 `asyncio.run`으로 감싼다.
- 응답 구조를 vworld와 호환되도록 정렬하고 자체 필드는 `x_extension` 네임스페이스로 격리한다.
- 디버그/관리 UI를 monorepo 내부의 `debug-ui/` 대신 별도 Node.js 패키지 `kor-travel-geo-ui`(Next.js 16 + Tailwind + MapLibre GL JS + VWorld WMTS)로 분리한다.
- 디버그/관리 UI는 내부망 전용으로 운영하며 애플리케이션 인증을 두지 않는다(ADR-013).
- 디버그/관리 UI 지도는 Kakao Maps SDK에서 MapLibre GL JS + VWorld WMTS로 전환한다. `digitie/maplibre-vworld-js`의 패키징·타입·Next.js 호환 문제가 발견되면 이 저장소 전용 workaround에 묻지 않고 upstream도 적극 수정한다.

### Added
- T-058 restore hot-swap plan/preflight를 추가한다. `/v1/admin/restores/hot-swap-plan`, `ktgctl serving hot-swap-plan`, `RestoreHotSwapPlan` DTO가 같은 cluster 안 `ALTER DATABASE ... RENAME` 패턴의 current DB, restore DB, previous alias, typed confirmation, rollback confirmation, blockers, SQL/steps를 산출한다. 실제 rename 실행은 metadata 위치와 worker별 engine refresh를 더 검증한 뒤 후속 실행 표면으로 분리한다.
- T-061 Q3 fuzzy slim text-search 구조를 추가한다. `mv_geocode_text_search` helper MV와 Alembic 0013을 추가하고, Q3 fuzzy geocode와 Q4 broad search fallback 후보 추출을 helper MV로 분리했다. Q4 exact preflight는 기존 `mv_geocode_target` exact index를 유지한다. T-057 corpus 기준 Q3 fuzzy c64 p95는 359.25ms → 227.57ms, `sig_cd` hint는 193.36ms → 182.27ms, wide는 255.36ms → 200.69ms로 개선됐다. helper는 6,416,637행/2,426MiB이며 helper 포함 shadow swap은 497.54초로 측정됐다.
- T-053 Admin UI C1~C10 상세 분석/수동 판정 콘솔을 추가한다. `ops.consistency_case_samples`에 정합성 sample을 row 단위로 저장하고, `/v1/admin/consistency/*`에 case definitions, sample list/summary, 단건·bulk 승인/거절/보류, lightweight recheck, CSV export를 추가한다. `/admin/consistency/[report_id]`는 TanStack Query, TanStack Table, Zustand, `maplibre-vworld-js` 기반 지도 preview를 사용해 기준 설명, table 비교, 지도, source snapshot, 판정 액션을 한 화면에 제공한다.
- T-052 API v1/v2 분리와 AI-friendly API reference를 추가한다. v2는 Kakao/Naver/Google/VWorld 직접 wrapper가 아니라 각 API 스타일의 장점을 참고한 자체 candidate schema이며, `/v2/geocode`, `/v2/reverse`, `/v2/search`, `AsyncAddressClient.geocode_v2/reverse_v2/search_v2`, `CandidateV2.distance_m`/`point_precision`, `docs/api-reference/`, OpenAPI와 frontend 생성 타입을 포함한다.
- T-041 상세주소 동 도형/구역 추가 레이어 비교 helper를 추가한다. 실제 세종/경남 `건물군 내 상세주소 동 도형`은 전자지도 `TL_SPBD_BULD`의 부분집합으로 확인했고, `구역의 도형` 기존 행정/기초구역 5개 레이어는 전자지도와 key 기준 완전 중복이었다. `TL_SCCO_GEMD`는 별도 overlay/분석 후보로 보류하고, `TL_SPPN_MAKAREA`는 ADR-027에서 국가지점번호 보조 데이터 후보로 승격한다.
- T-040 `도로명주소 건물 도형` bundle 비교 helper를 추가한다. 실제 세종/경남 `TL_SGCO_RNADR_MST`, `TL_SPBD_ENTRC`, `TL_SPOT_CNTC`를 전자지도 `TL_SPBD_BULD`/`TL_SPBD_ENTRC`와 natural key로 비교했고, 단순 중복이 아니므로 현행 serving table에는 섞지 않기로 ADR-025에서 결정했다.
- T-039 `도로명주소 출입구 정보` direct entrance loader를 추가한다. `RNENTDATA_2605_*.txt`를 `tl_roadaddr_entrc`에 적재한다. (대표 좌표 우선순위는 이후 T-027 재검증에서 `tl_locsum_entrc` 우선 + same-month `tl_roadaddr_entrc` fallback으로 보정됨 — 상단 "T-027 direct 출입구 same-month 보강" 항목 참조.) 실제 전국 17개 ZIP 6,418,169행 구조와 세종 Docker DB 샘플 적재를 검증했으며, 202605 기준월 특성상 기본 full-load child에는 자동 포함하지 않는다.
- T-038 `tl_juso_parcel_link` DDL/로더를 추가한다. `jibun_rnaddrkor_*` full snapshot과 daily `TH_SGCO_RNADR_LNBR.TXT` delta를 건물↔지번 1:N 테이블에 적재하고, CLI `load parcel-links`/`load daily-parcel-links`, API job kind `juso_parcel_link_load`/`juso_parcel_link_delta`, full-load batch 기본 child, 관리 UI 기본 payload를 연결했다.
- T-030 별도 도형/출입구 자료 검토를 추가한다. 세종 실제 ZIP 기준으로 상세주소 동 도형, 구역의 도형, 도로명주소 건물 도형, 도로명주소 출입구 정보의 layer/geometry/text 구조를 확인하고, 기본 full-load에는 즉시 섞지 않고 T-039~T-041로 분리하기로 ADR-023에서 확정했다.
- T-029 `jibun_rnaddrkor_*` 활용 결정을 추가한다. 실제 파일 계측 결과를 근거로 대표 PNU를 덮어쓰지 않고 후속 `tl_juso_parcel_link` 1:N 테이블로 분리하기로 ADR-022에서 확정했으며, 실제 `jibun_rnaddrkor_seoul.txt`와 daily `LNBR` member 구조 테스트를 추가했다.
- T-028 일변동 ZIP 로더를 추가한다. `ktgctl load daily-juso`와 API job kind `daily_juso_delta`는 `TH_SGCO_RNADR_MST.TXT`를 `tl_juso_text`에 UPSERT/DELETE로 적용하고, `TH_SGCO_RNADR_LNBR.TXT`는 T-038 전까지 manifest에 미지원 행 수로 기록한다. 실제 `20260401_dailyjusukrdata.zip` MST 422행과 `20260404` `No Data` member를 검증했다.
- PR #17 보강: `ktgctl validate data-quality-samples` CLI와 `loaders/data_quality.py`를 추가한다. C2/C4/C6/C7 후속 분석용 sample, 거리 bucket, region summary CSV를 재현 가능한 SQL로 export한다.
- PR #14 close 이후 이어갈 T-027 데이터 품질 후속 분석 문서를 추가한다. C2/C4/C6/C7 잔여 `ERROR`를 sample, 지도 확인, 원천 파일 역추적으로 분류하는 절차와 산출물 기준을 `docs/t027-data-quality-followup.md`에 정리한다.
- Windows 재설치·새 Codex 세션 복구 문서를 추가한다. `docs/windows-reinstall-recovery.md`는 Git/PR handoff, `data/`·`.env` 백업, WSL/GDAL 복구, Codex `resume`/`fork`/로컬 백업 명령, PR #13의 실행 금지선을 정리한다. `CLAUDE.md`와 `docs/dev-environment-recovery.md`도 실제 전체 적재는 사용자 명시 후에만 실행하도록 맞춘다.
- PR #13/T-027 계획 보강: Docker PostGIS 기반 실제 `data/juso` 전체 적재 검증 계획서를 실행 전 리뷰 가능한 수준으로 확장하고, `PLAN_ONLY=1` preflight를 지원하는 `scripts/fullload_test.sh`를 정리한다. 실제 전체 적재 실행은 아직 수행하지 않는다.
- T-021~T-026 구현: `kor-travel-geo-ui` Next.js 16 패키지, 디버그 페이지(`/debug/geocode`, `/debug/reverse`, `/debug/normalize`, `/debug/explain`), 관리 페이지(`/admin/load`, `/admin/tables`, `/admin/cache`, `/admin/logs`, `/admin/consistency`)를 추가한다.
- `kor-travel-geo-ui`는 `openapi.json`에서 `types/api.gen.ts`와 `lib/schemas.gen.ts`를 생성하는 `npm run gen:types`를 제공한다. CI는 생성 결과 drift가 있으면 실패한다.
- MapLibre GL JS + VWorld WMTS 기반 좌표 지도 컴포넌트를 추가한다. `NEXT_PUBLIC_VWORLD_API_KEY`가 없거나 지도 로딩에 실패하면 좌표 프리뷰로 대체되어 내부망/CI 환경에서도 화면이 깨지지 않는다.
- FastAPI admin 표면을 확장한다. `/v1/admin/tables`, `/v1/admin/explain`, `/v1/admin/cache/metrics`, `/v1/admin/logs`, `/v1/admin/upload/sido-zip`, `/v1/admin/maintenance/refresh-mv`를 추가하고 `AsyncAddressClient`에도 같은 조회 메서드를 연결한다.
- `/metrics` Prometheus endpoint를 추가한다. 외부 API 호출 결과, `geo_cache` entries/hits/expired, `load_jobs` kind/state 분포를 노출하며, `prometheus-client`가 없는 library-only 환경에서는 no-op fallback으로 동작한다.
- 루트 `.pre-commit-config.yaml`과 `.github/workflows/ci.yml`을 추가한다. 백엔드는 `ruff check`, `mypy`, `lint-imports`, `pytest`; 프론트엔드는 `npm ci`, `gen:types`, `lint`, `type-check`, `test`, `build`를 수행한다.
- ADR-019 추가: `kor-travel-geo-ui`의 런타임 보안 하한선을 Next.js 16으로 둔다. Next.js 14 계열 production high advisory를 신규 도입 시점부터 피한다.
- PR #10 리뷰 반영: `load_jobs.load_batch_id`/`parent_job_id`와 `full_load_batch` DAG를 추가한다. source load 5종이 모두 성공하면 `consistency_check`를 자동 등록하고, 정합성 리포트가 `ERROR`가 아닐 때만 `mv_refresh`를 `strategy='swap'`으로 등록한다(ADR-017).
- PR #10 리뷰 반영: 정합성 검증을 C1~C10 전체로 확장하고, 각 케이스에 `count`, `ratio`, `threshold`, `metric`, `sample`을 채운다. batch DAG는 `source_set.load_batch_id`가 있는 리포트를 게이트로 사용한다.
- PR #10 리뷰 반영: `JobQueue` handler 시그니처에 진행률 콜백을 추가하고, `load_jobs.log_tail`을 실제로 갱신한다. FastAPI lifespan은 기본 적재/정합성/MV refresh handler를 등록한다.
- ADR-018 추가: PostGIS, `pg_trgm`, `unaccent` extension은 `x_extension` 스키마에 설치하고 모든 연결에서 `search_path=public,x_extension`를 사용한다.
- T-018 CLI 운영 명령을 추가한다. `load all-sidos`, `load shp`, `load shp-all`, `load pobox`, `load bulk`, `load epost --kind=full`, `refresh mv --swap`, `validate consistency --cases/--scope`를 지원한다.
- T-019 외부 API 폴백 어댑터를 추가한다. `fallback="api"`는 로컬 `NOT_FOUND` 이후 vworld 주소 좌표 API와 juso 검색+좌표 API를 순서대로 호출하며, 공급자 출처는 `x_extension.source`에만 기록한다.
- T-020 OpenAPI export와 drift 검사를 추가한다. `scripts/export_openapi.py`, committed `openapi.json`, `.github/workflows/openapi.yml`을 통해 API 스키마 변경 누락을 CI에서 잡는다.
- T-005~T-017 1차 구현: async engine factory, PostGIS/Alembic schema, `mv_geocode_target`, raw SQL repositories, core geocode/reverse/search/zipcode/pobox flows, `AsyncAddressClient`, FastAPI routers, persistent `load_jobs` queue, text/SHP/postal loaders를 추가한다.
- 실제 `data/juso` 기반 검증 테스트를 추가한다. 도로명주소 한글 서울 파일, 위치정보요약DB ZIP member, 내비게이션용DB 서울 파일, 강원 SHP load plan을 직접 읽어 컬럼 인덱스·좌표·PNU 매핑을 검증한다.
- 선택형 실제 PostgreSQL 적재 테스트를 추가한다. `KTG_TEST_PG_DSN`이 설정되면 DDL 적용 → 실제 파일 샘플 COPY 적재 → 위치정보↔텍스트 링크 해소 → `mv_geocode_target` 생성까지 실행한다.
- 문서 구조에 `SKILL.md`, `docs/architecture.md`, `docs/decisions.md`, `docs/data-model.md`, `docs/tasks.md`, `docs/resume.md`, `docs/journal.md`를 도입한다.
- 외부 REST API와 프론트엔드 지도(vworld, juso, epost)의 발급 절차와 호출 정책을 `docs/external-apis.md`로 정리한다.
- 시도별 ZIP 업로드와 작업 큐 기반 직렬 적재 워크플로(`/v1/admin/upload/sido-zip`, `/v1/admin/loads`)를 사양으로 명시한다.
- `pyproject.toml`, `.env.example`, `Settings`, 기본 패키지 스캐폴드, 공통/주소 DTO와 단위 테스트를 추가한다.
- `docs/dev-environment.md`를 추가하고 시스템 GDAL(`libgdal-dev`) 설치 + `pip install "gdal==$(gdal-config --version)"` 절차를 ADR-008로 명시한다.
- 우편번호 적재 정책을 ADR-009로 확정: epost OpenAPI 데이터셋 `15000302`의 `downloadKnd=1`(전체) ZIP을 분기 1회 받아 `postal_pobox`/`postal_bulk_delivery`를 TRUNCATE 후 INSERT 한다. 실시간 lookup API(`15056971`)는 도입하지 않는다.
- geocode/reverse/search/zipcode/pobox/admin DTO와 단위 테스트를 추가하고, `data/juso/도로명주소 전자지도` 실제 SHP/DBF 파일을 여는 레이어 검사 테스트를 추가한다.
- ADR-010 추가: PNU 토지구분 매핑(`mntn_yn 0→1, 1→2`)과 조립 위치(`infra/` 또는 generated stored column). `core/`는 의미론적 `mntn_yn`만 보관.
- ADR-011 추가: 적재 작업 상태를 `load_jobs` 테이블로 영속화. lifespan startup에서 잔존 `running→failed`, `queued`는 payload 존재 여부에 따라 재큐잉/`failed`. 다중 워커 안전성은 `pg_try_advisory_lock` + `FOR UPDATE SKIP LOCKED`.
- 공간 쿼리 가이드: 반경/nearest는 `pt_5179`(meter, GiST `idx_mv_geom5179`) 기준, `pt_4326`은 응답 전용. 입력 좌표는 CTE/파라미터에서 한 번만 `ST_Transform`(SKILL.md §4-11).
- MV 갱신 모드 두 가지 정의: 평시 `REFRESH CONCURRENTLY`, 분기 풀로드는 shadow MV(`mv_geocode_target_next`) 빌드 후 트랜잭션 RENAME swap.
- engine factory(`infra/engine.py`) 단순화: DSN 보정은 `Settings.normalize_pg_dsn` 단일 책임. 중복 검사 제거.
- 적재 ↔ 서빙 단일 스키마 정책 명시: 별도 `*_serving_*` 스키마 도입 금지, 평면화는 MV로만 표현(ADR-007 후속).
- **(BREAKING in spec)** ADR-012 추가: 적재를 행안부 텍스트 정본 1차(도로명주소 한글_전체분/위치정보요약DB_전체분/내비게이션용DB_전체분, `loaders/text/`, stdlib csv + `psycopg.copy()`) + SHP polygon 보조(`loaders/shp/`, GDAL Python binding 한정) 하이브리드로 전환. ADR-005는 polygon 적재로 partial supersede.
- 마스터 테이블을 텍스트 4(`tl_juso_text`, `tl_locsum_entrc`, `tl_navi_buld_centroid`, `tl_navi_entrc`) + SHP polygon/폴리라인 9 + 보조 우편번호 2 + 메타 5(`load_jobs`, `load_consistency_reports` 신규 포함)로 재구성한다. 이후 T-039에서 선택 direct 출입구 테이블 `tl_roadaddr_entrc`를 추가했다.
- ADR-007 복원·재정의: 대표 출입구 선택을 위치정보요약DB의 `ent_se_cd` 기반으로 명시. MV에 `pt_source ∈ {entrance, centroid}` 컬럼 추가 — 출입구 0개 건물은 내비게이션용DB centroid를 fallback 좌표로 사용.
- ADR-016 추가: 적재 진행도(`AsyncAddressClient.load_status/list_load_jobs/submit_load/cancel_load`, `/v1/admin/loads/*` REST)와 정합성 리포트(`run_consistency_check`/`consistency_report`, `/v1/admin/consistency/*` REST, 케이스 C1~C10, `load_consistency_reports` JSONB)를 라이브러리·REST·디버그 UI에 일급 노출.
- `tl_juso_text.pnu` generated stored column으로 ADR-010 매핑(`mntn_yn 0→1, 1→2`) 박음. PNU 19자리 정합성을 정합성 케이스 C9로 검증.
- MV `mv_geocode_target` 컬럼명 변경: `ent_pt_5179`/`ent_pt_4326` → `pt_5179`/`pt_4326`. `pt_source` 신규.
- 위치정보요약DB 적재 사양을 실제 파일 기준으로 보정한다. `entrc_*.txt`에는 `bd_mgt_sn`이 직접 없으므로 원본 natural key를 적재한 뒤 `tl_juso_text`와 후처리 조인으로 `bd_mgt_sn`을 해소한다.
- SHP 보조 적재 대상 표기를 polygon 7종에서 polygon/폴리라인 9종으로 명확화한다(`tl_sprd_manage`, `tl_sprd_intrvl`, `tl_sprd_rw` 포함).
- reverse geocoding의 `type="both"`가 같은 최근접 후보를 도로명/지번 결과로 각각 반환하도록 보정한다.
- 텍스트 로더 인코딩 감지를 `utf-8-sig` BOM → `cp949` 검증 → `utf-8` 검증 순서로 보강한다.
- `tl_juso_text.pnu` generated column은 `mntn_yn IS NULL`을 명시적으로 가드한다. `bd_mgt_sn` 길이 체크는 사양 25자리와 실제 2026-03 서울 파일 26자리를 모두 수용하도록 `BETWEEN 25 AND 26`으로 좁힌다.

### Removed
- 동기 라이브러리 API, monorepo 내부 디버그 UI, `ogr2ogr` subprocess 호출 경로를 사양에서 제거한다.

## 사양 기준일
2026-05-22
