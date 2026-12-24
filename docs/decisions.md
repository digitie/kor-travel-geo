# decisions.md — 이전됨 → `docs/adr/`

ADR는 파일당 1개로 [`docs/adr/`](adr/) 아래에 있다 (`NNN-<slug>.md`).
최근 추가한 [ADR-076](adr/076-admin-accounts.md)은 관리 화면의 여러 계정과 관리자·운영자 권한을 정한다.
최근 추가한 [ADR-075](adr/075-bounded-memory-result-cache.md)는 릴리스별 제한 용량 메모리 결과 캐시와 요청 간 응답 격리·취소·관측 방침을 다룬다.
최근 추가한 [ADR-074](adr/074-consistency-stage-resume.md)는 완료 원천의 검증·재사용과 정합성 단계 재개를 다룬다. 전자지도만 복구한 경우에도 원래 완료 원천과 실제 복구 작업의 구성을 검증해 재사용한다.
정본 색인·분류(핵심 구조 / → 이관 / → 개발 규칙 / 삭제됨)·작성 규약은
[`docs/adr/README.md`](adr/README.md).

- 순수 개발 규칙(금지·컨벤션)이던 ADR-002/008/014/015는 [`SKILL.md` §4](../SKILL.md)로 이관됐다(옛 ADR 파일은 stub).
- 고유 근거 없이 완전 대체된 ADR-040/042/046(로컬 포트)은 삭제했다(현행 포트는 ADR-048).
- 분리 이전의 단일 파일 본문은 git history에 보존된다.
