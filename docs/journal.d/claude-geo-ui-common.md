## 2026-12-17 — 관리 UI 섹션 카드·지표 띠·바이트 표기를 Common으로 (claude)

- `Panel`의 표면·제목·동작 배치를 Common `AdminSectionCard`로 바꿨다. 바깥 `section.panel[data-ui="panel"]` 훅은 e2e 계약이라 남기고, 옛 `.panel*` 표면 CSS를 지웠다. 배지는 제목 접근명 밖(설명 줄)에 둔다.
- `MetricTile`을 지우고 캐시·파일 요약을 Common `StatStrip`(`components/admin/shared/StatStrip.tsx`)으로 옮겼다. 값이 없으면 가짜 0 대신 `—`를 보인다.
- 바이트 표기는 Common `formatBytes`(10진)로 통일했다. `formatTimestamp`는 PostgreSQL 텍스트 표기(`+00`)를 받고 시각대를 바꾸지 않아 Common `formatKst`와 같지 않으므로 남겼다. Toast는 이미 `@kor-travel/toast`(Radix 원본)를 쓴다.
- `/admin/ops/x/load-logs`(LogsPanel)는 `load_jobs.log_tail`을 보여 주는 유일한 화면이라 지우지 않았다. 운영 로그 콘솔은 WARNING 이상 API 로그만 담는다.
- WSL에서 type-check·lint·vitest 419건·build와 mock e2e 132건(chromium)을 확인했다. `settings-vworld`·`vworld-map` 실패 3건은 main에서도 같은 원인(옛 문구·키 없음)이다.
