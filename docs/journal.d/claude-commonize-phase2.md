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
