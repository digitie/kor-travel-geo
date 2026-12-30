## 2026-12-30 — Common UI·tokens·toast 1.18.0 이관 안내

[Common #372](https://github.com/digitie/kor-travel-common/pull/372)의 발행 예정일은 2026년 12월 30일(한국 시각)입니다. 패키지와 소비 앱 검증을 통과한 뒤 발행합니다.

Common UI·tokens·toast 내장 정책 분리판을 발행할 예정입니다. `kor-travel-geo-ui`의 toast 검사 명령과 `--artifacts common-artifacts.json`은 유지하세요. 기존 CI는 고정한 Common 정책을 읽으므로 공지 당일에 강제 교체할 필요가 없습니다. 채택 시 동결 커밋에 맞춰 CI 핀, 사용 중인 세 파일과 원장·lock을 함께 갱신하고 의존성 검사와 중앙 정책 검사를 확인해 주세요.

- 이 PR에서 적용과 검증을 함께 진행합니다. 제작 커밋은 [87faca44](https://github.com/digitie/kor-travel-common/commit/87faca4454f0f3561c6d56c869acbaf27477e60c)입니다. 중앙 정책은 별도 카탈로그 병합본으로 고정합니다.
