## 2026-12-18 — 역할 형식 오류 지표 경보(`GeoUiAdminRolesIssue`)

- #707의 `ktg_ui_admin_roles_issues_total{issue}`에 경보를 붙였다(소유자 승인 식
  `increase(ktg_ui_admin_roles_issues_total[1h]) > 0`). geo에는 경보 규칙 파일이 없었으므로 weather와 같은 자리
  `deploy/prometheus/alerts.yml`을 정본으로 새로 두었다: `sum by (issue) (increase(...{job="kor-travel-geo-ui"}[1h])) > 0`,
  `for:` 없음(하나라도 계약 결함), `severity: warning`(Manager 수집 경보 → 매일 요약), 한국어 summary·description(무엇을 볼지).
  dropped 카운터는 issues가 이미 늘었을 때만 생기므로 따로 경보하지 않는다.
- 동작 시험 `tests/prometheus/alerts_test.yml`(0 유지 무경보·첫 보고 즉시·1시간 뒤 해소·issue별 분리·다른 job 무시·UI 재시작
  무경보)과 CI `prometheus-rules` job(운영과 같은 `prom/prometheus:v2.53.1` promtool `check rules`·`test rules`).
- 평가 위치는 odroid가 아니라 n150 중앙 Prometheus다(Manager ADR-70 — odroid에는 Prometheus가 없다). 운영 반영은 geo 배포 뒤
  Manager 저장소에 사본 `config/prometheus/rules/kor-travel-geo.yml`(머리 `# source: kor-travel-geo@<배포 sha>`)을 더하고 n150에서
  `prometheus`를 force-recreate한다 — `docs/architecture/frontend-package.md` A7.
- 검증: promtool check/test rules(v2.53.1) 통과. 그 밖의 무거운 로컬 실행은 생략(규칙·문서만 바뀜).
