## 2026-12-17 — Common 2단계 이관(임시 통합 pin, draft) (claude)

- Python·npm을 Common 임시 통합 브랜치 `claude/commonize-integration` `8b0797fe`(#228·#229·#231·#232·#235·#236·#239·#243·#249 합본)에 고정했다. 릴리스가 나오면 릴리스 커밋·자산으로 다시 고정하고 ready로 바꾼다. npm tgz는 버전 문자열이 1.4.0 그대로이고 무결성으로 구분한다.
- 가림: `api/log_redaction.py`를 `Redactor(extra_query_suffixes=["key"], extra_value_patterns=[조작 UUID])` 하나로 줄였다. 값 안 탭 뒤 꼬리는 Common이 가리지 않는다(access log에는 나올 수 없음) — strict xfail로 남기고 common 후속으로 넘긴다.
- 웹 계층: 입장 제한은 Common `AdmissionMiddleware`(VWorld 봉투·지표·과부하 표본은 콜백, route 라벨은 `route_for`)로, GeoIP 게이트는 Common `GeoIpGateMiddleware` 하나(HTTP·WebSocket)로, 결과 캐시는 Common `ResultCache`로, 느린 요청 표본은 Common `ServerTimingMiddleware(on_complete=…)`로 옮겼다(`Server-Timing` 헤더는 끔). 캐시 적재는 빈 문맥에서 돌므로 첫 요청의 관측 문맥만 loader 안에서 다시 건다.
- advisory lock: 배타 잠금은 Common `pg_advisory.exclusive`로. 키 정수는 같다(`namespaced_lock_key`와 대조 시험). 공유 잠금은 Common에 없어 남겼다.
- 관리 UI: 세션·로그인 제한·Origin·IP·BFF 부품, RefreshButton·WizardSteps·IssueList·TypedConfirmField, 지표·Web Vitals, VWorld 키·지도 상태를 Common으로.
- 남긴 것: 백업·복원(`infra/backup*.py`·`restore_drill.py`·`hotswap.py` — directory 형식·`ops.artifacts` 카탈로그·기존 artifact 복원 호환, Common 설계가 Geo 채택을 선택으로 둠), `/admin/logs`(Common에 적재 작업 로그 화면 없음), 공유 advisory lock.
- 다음: Common 릴리스 뒤 재고정·ready, common-policy 검사는 중앙 원장이 통합 tgz를 모를 때까지 실패가 예상된다. 운영 배포는 Codex(odroid).

## 2026-12-18 — Common 1.8.0·UI 1.6.0 재고정과 후속 채택 (claude)

- origin/main(#704 공용 설정 구역·#706 settings-vworld e2e)을 합쳤다. `SettingsPanel.tsx`는 #704 쪽 공용 설정 구역이 그대로 남는다.
- Python은 Common 1.8.0 릴리스 병합 커밋 `06e972e5`, npm은 UI·tokens·toast 1.6.0, 지도는 `vworld-map-web`·`vworld-map-core` 1.1.0 release asset으로 바꿨다.
- 공유 advisory lock: `cross_process_lock(shared=True)`의 자체 SQL을 Common `pg_advisory.exclusive(shared=True)`로 바꿨다(전용 AUTOCOMMIT 연결·실패 시 연결 폐기, 키 정수 같음).
- 가림: 값 안 TAB 뒤 꼬리 strict xfail을 풀었다. Common 보수 규칙이라 꼬리 바로 뒤에 `&이름=`이 올 때만 가리고 TAB 구분 열은 남긴다.
- BFF: route를 `createBffHandler`로 옮겼다 — 원천 작업 경로만 30분·나머지 295초 상한(504), 원천 작업 undici dispatcher는 `dispatchInit`, 지표는 `onUpstream`, 허용 밖 경로 403(`targetRejectedStatus`). 바뀐 의미: upstream 연결 실패는 예외 전파(500) 대신 502 problem, 내부 API 리디렉션은 서버에서 따라가지 않고 같은 origin이면 `/api/proxy/…`로 전달(다른 origin은 502), 이미 취소된 요청은 upstream을 부르지 않는다, 서버가 새 `x-request-id`를 붙인다.
- 로그인 감사: `createHttpAuthAuditSink({ requestIdIn: "header", idempotencyKey: false })` — Geo DTO(extra=forbid)에 본문 `request_id`를 싣지 않고 서버 발급 ID를 `x-request-id`로 보낸다.
- 지도: `CoordinateMap`이 `errorFallback`(`createMapStatusFallback`, 기록은 코드만)·`loadTimeoutMs` 15초·`MapStatusOverlay` 로딩 판(지연 시 다시 시도)을 쓴다. load 전 지도 자체 오류는 엔진 판이 맡고, load 뒤 실행 중 오류만 겹침 안내로 띄운다.
- 0039 downgrade를 `store_patch_downgrade_sql` 출력으로 연결했다(운영자 확정 행이 있으면 55000으로 거절해 감사 기록을 지킨다).
- 미룬 것: 백업 엔진 directory 형식·manifest v2(소유자 보류), `BackupHistoryTable`(Geo 백업 목록의 토큰·profile·보존·만료·인벤토리 열을 담지 못해 엔진 채택과 함께), `/admin/logs`.
- 적대 리뷰 반영: Common `ServerTimingMiddleware`의 `slow_request` WARNING 줄은 끈다(임계값 무한대) — root WARNING 처리기가 느린 지오코딩마다 운영 로그 원장·stderr에 한 줄씩 남기기 때문이다. 표본·INFO 로그는 Geo `KTG_API_SLOW_REQUEST_MS` 그대로. `KTG_UI_TRUSTED_PROXY_HOPS`는 정수만 받는다(Common은 `true`를 1 hop으로 읽지만 Geo는 0 유지). 로그인 감사 사용자명 120자·next 경로 500자로 잘라 API 422로 감사 행(=DB 실패 제한 집계)이 빠지지 않게 했다. 지도 다시 시도·엔진 실패 판에서 이전 겹침 안내를 지운다. 지워졌던 로그 filter 시험 3개를 되살렸다.
- 알려 둔 동작 변화(후속 후보): 로그인 감사는 공용 기록기가 2초에 끊는다(API가 느리면 그 실패가 DB 실패 제한에 안 셀 수 있음, 메모리 제한은 적용). 신뢰 proxy 0 hop 기본에서는 로그인이 한 버킷을 나눠 동시 로그인은 429(1초 재시도). 결과 캐시 miss의 느린 표본은 SQL 수·시간이 0으로 남는다(Common `ResultCache`가 빈 문맥에서 적재).

## 2026-12-18 — Common 1.8.1·UI 1.6.1 정식 고정과 알려 둔 동작 변화 4건 정리 (claude)

- Python은 `py-v1.8.1`(제작 커밋 `ca529b50`), npm은 UI·tokens·toast 1.6.1 release asset(SHA-256·SRI가 카탈로그 #264와 같음), 정책 검사 기준은 카탈로그 병합 커밋 `16147592`로 옮겼다(Common `tools/update_frontend_artifacts.py`). 지도는 `vworld-map-web`·`vworld-map-core` 1.1.0 그대로.
- 메뉴: 앱 전용 그룹 이름 `원천·적재 도구`(`extensionsLabel`).
- 역할 fail-closed(AC-17): `/admin/*` 실행 값의 세션 역할을 client에서 `useAdminRoles`(Geo 역할을 `appRoles`로)로 다시 읽고, 형식이 틀리면 역할 `null` + `AdminRolesNotice`(다시 시도 = 문서 다시 받기). 환경변수 오류(서버 값 `null`)는 재시도로 고쳐지지 않으므로 공용 안내 없이 필요 역할 안내가 이유를 알린다(리뷰 반영, 이중 alert 해소). `sessionHasAnyRole`은 `hasAdminRole`로 판정한다. 공개 API 키 쓰기는 역할을 모르면 잠근다(예전에는 열어 뒀다). 세션 역할 환경변수가 틀리면 rail 계정 표시는 `권한 확인 불가`. 형식 오류 `onIssue` 앱 지표는 Geo UI에 클라이언트 사건 지표가 없어 두지 않았다(공용 `console.warn`만).
- 백업 artifact 목록을 공용 `BackupHistoryTable`로(consumers §13: 토큰 extra 열, 상태·보존 값 영어 그대로, 크기 1000 단위, 만료 날짜 10자). 파일명 검색·`n / total`은 앱이 그린다.
- 동작 변화 4건 판정:
  - (a) 로그인 감사 2초 상한 — 유지(근거). 실패 시도는 공용 가드가 메모리 제한에 먼저 기록하고, DB 기준 확인이 750ms 상한 fail-open이라 API가 그만큼 느리면 이전에도 메모리 제한만 남았다. 상한은 로그인이 감사 API에 무기한 묶이던 것만 없앤다. 놓친 기록은 분류만 `console.warn`으로 남기게 했다.
  - (b) 0 hop 기본의 동시 로그인 429 — 유지(근거, 시험 추가). 같은 `untrusted` 버킷에서 겹친 시도만 `Retry-After: 1`이고 앞 시도가 끝나면 바로 받는다. 같은 버킷의 실패 5회·10분 잠금이 이미 더 강한 잠금이라 새 잠금 수단이 아니다. 운영(UI 직접 노출)은 0 hop이 맞다.
  - (c) 결과 캐시 적재를 기다린 요청의 SQL 0 — 고침. 적재는 Common이 빈 문맥 task에서 돌려 SQL이 요청 계수에 잡히지 않는다. miss·coalesced 때 공용 `timing.count("result_cache_load")`를 올리고 표본에 `result_cache_load: 1`을 덧붙여 SQL 수·시간·pool 대기가 요청 자체의 몫(적재 SQL 제외)임을 알린다(리뷰: 필드를 빼면 요청 자체 SQL까지 잃는다). `web.timing`은 Starlette를 끌어오므로 지연 import한다(클라이언트 라이브러리 사용처에 숨은 의존이 생기지 않게). 적재 SQL을 첫 요청에 귀속하려면 Common이 적재 task에 요청 계수를 넘기는 공개 수단이 필요하다(후속 후보).
  - (d) GeoIP 게이트의 해석 불가 XFF 거절 — 유지(근거, 시험 추가). 신뢰 proxy 바로 왼쪽 값이 해석 불가일 때만 거절이다. client가 적은 쓰레기 값은 proxy가 붙인 실제 주소 왼쪽이라 닿지 않는다. 예전 파서는 그 값을 건너뛰고 client가 적은 값이나 proxy 자신의 사설 IP(→ `internal_ip` 허용)로 판정해 우회가 가능했다.
