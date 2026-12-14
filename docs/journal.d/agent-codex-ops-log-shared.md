## 2026-12-14 — 운영 로그 공용 조회와 세션 검증

- Common #166의 조회 엔진과 어댑터, 범위 안내, 세션 재검증을 도입했다. API와 Dagster는 Python dev15 제작 커밋, UI는 Common #168 검증본을 사용한다.
- 세션 복귀와 조회 권한 거절 시 이전 목록·상세를 비운다. 두 리뷰어의 모바일 방문 기록, 타임라인 접근 거절과 시각 검증 지적을 반영했다.
- Common UI 482건, Geo UI 357건, PostgreSQL 연동 29건과 두 브라우저의 로그 회귀 16건을 확인했다. 배포 검증은 [Geo #691](https://github.com/digitie/kor-travel-geo/pull/691)에서 추적한다.
