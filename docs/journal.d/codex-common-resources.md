## 2026-12-13 — 공용 자원 화면 계약 채택

- Common #151의 Python dev14 소스와 #150의 UI 0.2.15를 적용한다.
- 관리자 지표 권한으로 공용 ResourceBoard를 제공한다. 공용 read_resources로 Prometheus, 공유 Dagster 대기열과 동시 실행 풀, DB 잠금 대기 세션을 조회한다.
- Odroid는 커널 PSI를 제공하지 않아 압력 표본만 제외한다. 나머지 지표 누락은 계속 부분 수집으로 표시한다.
