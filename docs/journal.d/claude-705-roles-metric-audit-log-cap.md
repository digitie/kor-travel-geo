## 2026-12-18 — #705 후속: 역할 형식 오류 지표와 감사 경고 줄 상한

- 역할 형식 오류(`useAdminRoles`의 `onIssue`, AC-17)를 콘솔 경고만이 아니라 UI 지표로 센다. 기존 UI 지표 경로
  (`/api/metrics` scrape, Web Vitals beacon과 같은 계층)를 그대로 쓰고, 세션 gate 뒤의
  `POST /api/metrics/admin-roles-issues`가 `ktg_ui_admin_roles_issues_total{issue}`를 올린다. 라벨은 공용
  `AdminRolesIssue` 닫힌 목록(`missing`·`not-array`·`invalid-entry`·`unknown-role`·`too-many`) 하나뿐이고
  본문의 다른 키(역할 값·사용자·토큰)는 버린다. Origin이 없거나 다르면 403이다. 60초 창마다 세션당 5건·프로세스
  전체 30건·세션 256개까지만 받고, 넘친 보고는 `ktg_ui_admin_roles_issue_reports_dropped_total`로만 센다(세션은
  쿠키 해시 앞부분만 창 동안 메모리에 둔다). 브라우저는 문서 하나에서 같은 오류 묶음을 한 번만 보내므로 카운터는
  "오류를 본 문서 수"다. 서버(`resolveAdminSessionRoles`)가 알려진 역할만 내려 주므로 정상 운영에서는 0이고,
  0이 아니면 UI 서버·client 역할 목록 불일치 결함이다(경보 예: `increase(ktg_ui_admin_roles_issues_total[1h]) > 0`).
  서버가 환경변수를 거절한 경우(`sessionRoles: null`)는 공용 안내와 같은 이유로 세지 않는다.
- 로그인 감사 기록 확인 실패 경고(#705)에 상한을 뒀다. 60초 창마다 처음 보는 사건·원인 조합은 바로 남기고(실패
  시도가 몰려도 성공 로그인의 감사 누락 첫 줄이 가려지지 않는다), 반복은 창이 끝날 때 조합별 건수를 담은
  `N more suppressed in the last 60s (...)` 한 줄로 남긴다(안전판: 창당 조합 16개 + 요약 1줄, 요약 타이머는 `unref`).
- 적대 리뷰(보안·개인정보 / 정확성·운영) 지적 반영: 세션별 몫, Origin 필수, 키 상한 대신 키별 첫 줄 보장과 키별
  생략 건수, 타이머가 창을 닫음, sendBeacon 예외 시 fetch 대체, 공용 `readBoundedJsonObject` 재사용, 시험 보강.
- 검증: UI type-check·lint·vitest, 백엔드 전체(ruff·mypy·lint-imports·OpenAPI drift·pytest, PostGIS 통합 job
  단계 그대로)를 최종 head에서 CI와 같게 돌렸다(결과는 PR 본문).
