## 2026-12-30 — 운영 동작의 계정 확인과 API 생존 점검

- 서버에서 확인한 관리자와 표시 이름을 구분한다. 이미지와 배포 스크립트의 생존 점검을 /health로 옮기고 기존 /v1/healthz 별칭을 유지한다.
- [Common #382](https://github.com/digitie/kor-travel-common/pull/382)의 Python 1.19.1 제작 커밋 `dc906a64f1c22832e2639c882a563a2e117faf6c`과 UI·tokens·toast 1.18.1 중 이 앱이 사용하는 패키지를 반영한다. 정책 기준은 [Common #383](https://github.com/digitie/kor-travel-common/pull/383)의 병합본 `7835473e45c9df50eedd7a1fabc6caa1a7c7735d`이다.
- CI는 PR에서 의존성 캐시를 읽고 main 푸시에서만 새 항목을 저장한다.
- 공개 키의 길이는 별도로 검사해 잘못된 값을 요청 검증 오류에 남기지 않는다.
