## 2026-12-14 — 공용 로그·요청 타임라인

- Common #161·#162의 UI 0.2.21을 적용했다. `/admin/ops/logs`에서 `ops:logs` 권한으로 저장된 원장과 요청 기록을 조회한다. 적재 작업 로그와 운영 이력은 기존 경로와 역할을 유지한다.
- 목록과 타임라인에서 민감한 열을 제외했다. API를 교체하기 전에 새 이미지의 `ktgctl ops-runtime-grants`로 비소유자 역할에 조회 열을 추가한다. 별도 스키마 변경은 없다.
- PostGIS 권한·계약·단위 시험 29건, Geo UI 단위 시험 349건, Chromium·Firefox 셸·로그 회귀 22건을 통과했다. CI에도 로그 회귀를 추가했다.
- 운영 이미지와 실제 브라우저 검증 결과는 [Geo #689](https://github.com/digitie/kor-travel-geo/pull/689)에 기록한다.
