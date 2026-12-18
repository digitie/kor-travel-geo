## 2026-12-18 — [향후] 컨테이너 베이스 이미지 common T-510 권장안 통일 계획(T-330)

- common #271이 컨테이너 베이스 이미지 권장안(강제 아님)과 조사 task T-510을 추가했다. geo 몫을 백로그 T-330으로 기록했다.
- 범위: API full `python:3.12-trixie` → `slim-trixie` builder→runtime·non-root·런타임 패키지 축소, 미사용 `[loaders]` 넷 제거 확인, dagster digest 정렬, UI alpine → trixie-slim + `$BUILDPLATFORM` 빌드.
- 이번 PR은 문서만 바꾼다. Dockerfile은 바꾸지 않았다.
- 다음: 착수 시 T-330에 따라 API부터 slim 판정 V-1~V-6를 실행한다.
