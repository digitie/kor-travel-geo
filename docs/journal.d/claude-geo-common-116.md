## 2026-12-25 — 공용 규약 맞추기와 화면 색 정리

- API 계약을 규약(M8)과 대조해 맞춘다. 두 인증 검사는 여러 헤더를 묶어 보므로 FastAPI의 `Security`로 옮기지 않고, 완성된 문서에 선언만
  더한다. 시험은 선언이 있는 모든 경로를 키 없이 불러 실제로 거절되는지 본다.
- `/health`, `/readyz`, `/version`을 더했다. `/v1/healthz`와 `/v1/readyz`는 같은 답을 주는 별칭으로 남는다. 확인하는 쪽은 아직 옮기지 않았다.
- `/v1/ops`의 다섯 경로는 422를 `HTTPValidationError`로 적어 두었다. 실제로 보내는 `OpsProblem`으로 고쳤다.
- 공용 채택 검사는 `kor-travel-common.policy.toml`의 `[adoption]`으로 이미 CI에서 돌고 있다. workflow를 더하지 않았다.
- 화면에 직접 적은 색과 글자 크기를 `app/globals.css`의 변수로 옮겼다. 값은 같다. 어디에서도 쓰지 않는 규칙 8개는 지웠다.
- 키보드로 알림 영역에 들어가면 초점 테두리가 보인다.
