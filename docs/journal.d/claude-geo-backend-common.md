## 2026-12-17 — 백엔드 중복 코드를 Common으로 (claude)

- API·uvicorn·httpx 로그 가림을 Common `ops.redaction` 규칙으로 바꿨다. Common에 없는 Geo 규칙(이름이 `…key`·`…token`·`…secret`·`…password`로 끝나는 query 값)만 덧붙인다. 가림 표기는 `***`에서 Common의 `[REDACTED]`로 바뀐다.
- HTTP 계측 미들웨어를 Common `prometheus_http.instrument_http`로 옮겼다. 지표 이름·라벨과 클라이언트 종료 499 집계는 그대로다.
- 외부 지오코딩 폴백의 재시도를 tenacity에서 Common `backoff_seconds`로 바꾸고 tenacity 의존성을 뺐다. 문서 계약대로 4xx는 다시 시도하지 않는다.
- 적재 작업 취소의 Dagster 종료를 Common `dagster_ops.execute_run_action`(정상 종료)로 바꿨다. 내부 GraphQL URL의 SSRF 허용 목록 검사는 그대로 두고, 다른 코드 위치의 run은 건드리지 않는다.
- 감사 메타데이터 가림(`core/redaction.py`)은 주소 해시·정규화 해시가 Common에 없고 core가 Common에 의존하지 않으므로 그대로 둔다.
