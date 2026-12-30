## 2026-12-30 — API와 Dagster의 Common 의존성 정렬

- 루트와 Dagster의 `pyproject.toml`에서 같은 Python 제작 커밋을 참조한다. API 이미지와 Dagster 상태 점검 시험의 기대 커밋도 함께 바꿨다.
- [Common #371](https://github.com/digitie/kor-travel-common/pull/371)과 [#372](https://github.com/digitie/kor-travel-common/pull/372)를 통합한 Python 1.19.0과 UI·tokens·toast 1.18.0을 채택했다. 제작 커밋은 `87faca4454f0f3561c6d56c869acbaf27477e60c`이고 중앙 정책과 카탈로그는 [Common #376](https://github.com/digitie/kor-travel-common/pull/376)의 `27b878aba72911037e67d093e4f17a7f1b2ff7be`에 고정했다.
- 관리 화면의 Tailwind 설정을 `@config`에서 `@theme`으로 옮기고 Chromium에서 기존 색·글꼴·간격을 대조했다.
- WSL Ubuntu 26.04에서 `python3 -B scripts/assemble_fragments.py --check`로 문서 조각을 검사했다(종료 코드 0).
- Ubuntu 26.04 WSL2 ext4에서 프론트엔드 단위 시험 579건과 의존성·타입·lint 검사를 통과했다. Chromium과 Firefox에서 74건이 통과했다. 타입 검사와 프로덕션 빌드도 통과했다.
- 역할 오류 보고 요청에서 허용하지 않은 출처는 세션 조회와 본문 처리 전에 거부한다. 두 진입점에서 출처·세션·지표 변경 여부를 대조했다.
