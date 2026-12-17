## 2026-12-17 — Common 2단계 이관(임시 통합 pin, draft) (claude)

- Python·npm을 Common 임시 통합 브랜치 `claude/commonize-integration` `8b0797fe`(#228·#229·#231·#232·#235·#236·#239·#243·#249 합본)에 고정했다. 릴리스가 나오면 릴리스 커밋·자산으로 다시 고정하고 ready로 바꾼다. npm tgz는 버전 문자열이 1.4.0 그대로이고 무결성으로 구분한다.
- 가림: `api/log_redaction.py`를 `Redactor(extra_query_suffixes=["key"], extra_value_patterns=[조작 UUID])` 하나로 줄였다. 값 안 탭 뒤 꼬리는 Common이 가리지 않는다(access log에는 나올 수 없음) — strict xfail로 남기고 common 후속으로 넘긴다.
- 웹 계층: 입장 제한은 Common `AdmissionMiddleware`(VWorld 봉투·지표·과부하 표본은 콜백, route 라벨은 `route_for`)로, GeoIP 게이트는 Common `GeoIpGateMiddleware` 하나(HTTP·WebSocket)로, 결과 캐시는 Common `ResultCache`로, 느린 요청 표본은 Common `ServerTimingMiddleware(on_complete=…)`로 옮겼다(`Server-Timing` 헤더는 끔). 캐시 적재는 빈 문맥에서 돌므로 첫 요청의 관측 문맥만 loader 안에서 다시 건다.
- advisory lock: 배타 잠금은 Common `pg_advisory.exclusive`로. 키 정수는 같다(`namespaced_lock_key`와 대조 시험). 공유 잠금은 Common에 없어 남겼다.
- 관리 UI: 세션·로그인 제한·Origin·IP·BFF 부품, RefreshButton·WizardSteps·IssueList·TypedConfirmField, 지표·Web Vitals, VWorld 키·지도 상태를 Common으로.
- 남긴 것: 백업·복원(`infra/backup*.py`·`restore_drill.py`·`hotswap.py` — directory 형식·`ops.artifacts` 카탈로그·기존 artifact 복원 호환, Common 설계가 Geo 채택을 선택으로 둠), `/admin/logs`(Common에 적재 작업 로그 화면 없음), 공유 advisory lock.
- 다음: Common 릴리스 뒤 재고정·ready, common-policy 검사는 중앙 원장이 통합 tgz를 모를 때까지 실패가 예상된다. 운영 배포는 Codex(odroid).
