## 2026-12-18 — #705 후속: 역할 형식 오류 지표와 감사 경고 줄 상한

- 역할 형식 오류(`useAdminRoles`의 `onIssue`, AC-17)를 콘솔 경고만이 아니라 UI 지표로 센다. 기존 UI 지표 경로
  (`/api/metrics` scrape, Web Vitals beacon과 같은 계층)를 그대로 쓰고, 세션 gate 뒤의
  `POST /api/metrics/admin-roles-issues`가 `ktg_ui_admin_roles_issues_total{issue}`를 올린다. 라벨은 공용
  `AdminRolesIssue` 닫힌 목록(`missing`·`not-array`·`invalid-entry`·`unknown-role`·`too-many`) 하나뿐이고
  본문의 다른 키(역할 값·사용자·토큰)는 읽어도 버린다. 프로세스 전체에서 60초 창마다 보고 30건까지만 받고 넘친
  보고는 `ktg_ui_admin_roles_issue_reports_dropped_total`로만 센다. 다른 사이트 요청은 로그인·로그아웃과 같은
  Origin 판정으로 403이다. 브라우저는 문서 하나에서 같은 오류 묶음을 한 번만 보낸다. 서버가 환경변수를 거절한
  경우(`sessionRoles: null`)는 공용 안내와 같은 이유로 세지 않는다.
- 로그인 감사 기록 확인 실패 경고(#705)에 상한을 뒀다. 60초 창마다 처음 보는 사건·원인 조합은 3개까지 바로 남기고,
  나머지는 창이 끝날 때 `N more suppressed in the last 60s` 한 줄로 남긴다(창당 최대 4줄, 요약 타이머는 `unref`).
- 검증: UI type-check·lint·vitest, 백엔드 전체(ruff·mypy·lint-imports·PostGIS 통합 포함 pytest)를 최종 head에서
  CI와 같게 돌렸다(결과는 PR 본문).
