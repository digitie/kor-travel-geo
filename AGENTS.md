# AGENTS.md

<!-- kor-travel-common AGENTS 공통 절 시작 · 판 2026-09 · 정본 templates/AGENTS.common.md · 규약 docs/standards/agent-conventions.md §2 -->
<!-- 이 마커와 "공통 절 끝" 마커 사이는 common이 배포하는 문구이며 저장소는 바꾸지 않는다. 저장소 고유 규칙(목표·식별자·환경·도메인 DO NOT·포트·검증 명령)은 끝 마커 뒤 로컬 절에 둔다. -->

## A. 작업 원칙

### Think Before Coding

- 요청이 모호할 때는 해석을 조용히 정하지 말 것
- 중요한 가정은 숨기지 말고 드러낼 것
- 해석에 따라 구현 방향이 크게 달라지면 그 차이를 먼저 표면화할 것
- 안전하게 진행하기 어려울 정도로 혼란스러우면 추측하지 말고 확인할 것

### Simplicity First

- 요청을 완전히 해결하는 최소한의 코드만 작성할 것
- 요청되지 않은 기능을 추가하지 말 것
- 일회성 용도를 위해 추상화를 만들지 말 것
- 구체적인 필요 없이 설정 가능성이나 유연성을 늘리지 말 것
- 구현이 문제에 비해 커졌다고 느껴지면 줄일 것

### Surgical Changes

- 요청을 처리하는 데 필요한 코드만 변경할 것
- 작업이 요구하지 않으면 주변 로직까지 다시 쓰지 말 것
- 관련 없는 코드의 포맷, 이름, 스타일을 건드리지 말 것
- 사용자가 더 넓은 변경을 원한 것이 아니라면 기존 패턴을 맞출 것
- 관련 없는 문제를 발견하면 패치에 섞지 말고 따로 언급할 것

### Goal-Driven Execution

- 모호한 요청을 구체적이고 검증 가능한 결과로 바꿀 것
- 버그 수정은 재현 없이 바로 신뢰하지 말 것
- 리팩터링은 동작 보존을 전제로 전후 기대를 확인할 것
- 넓고 막연한 점검보다 목적이 분명한 검증을 선호할 것
- 완전한 검증이 불가능하면 무엇이 아직 미검증인지 밝힐 것

### Practical Bias

- 비단순 작업에서는 성급함보다 신중함을 우선할 것
- 변경 내역은 리뷰 가능한 범위와 요청 범위에 가깝게 유지할 것
- 아주 단순하고 명백한 한 줄 작업은 과하게 무겁게 다루지 말 것

## B. Ruthless Review

- 코드가 동작한다는 이유만으로 검증이 끝났다고 여기지 말 것
- 적대적 리뷰어로 세워 숨겨진 취약점과 부작용을 집요하게 찾아낼 것
- 당연하다고 믿은 가정을 의심하고 코드가 실패하는 시나리오를 찾을 것
- 숨겨진 부작용과 취약점이 소명되기 전까지는 완료로 보지 말 것

## C. 문서 언어 정책

모든 Markdown 문서, 코드 주석, docstring, 사용자에게 보이는 문자열은 한국어로 쓴다. 공식 API 필드명, 코드 식별자, 명령어, URL, 패키지명, 라이브러리·제공자 원문, 환경변수, 표준 키워드(ADR·CHANGELOG 절 제목·SemVer 라벨)처럼 그대로 보존해야 하는 값만 영어를 유지한다. 커밋 제목은 Conventional Commits 영어 type 뒤에 한국어 문장을 쓴다.

예외는 세 가지뿐이다.

1. `.claude/`, `.agents/`, `.codex/`, `.opencode/` 아래의 벤더링된 upstream agent/skill 원문(동기화 충실성을 위해 원문 유지).
2. 원 프로젝트에서 가져온 원칙 소제목(Think Before Coding 등).
3. 인용한 reference 원문 — 원문을 유지할 때는 한국어 적용 메모를 반드시 함께 둔다. `design.md`/`DESIGN.md` 본문은 한국어다.

## D. 문서 정본과 우선순위

지시가 충돌하면 다음 순서를 따른다.

1. 사용자 요청
2. 이 `AGENTS.md`(공통 절 + 로컬 절)
3. accepted ADR
4. `SKILL.md`와 `docs/architecture/` 정본
5. 선택한 상세 task(`docs/tasks/T-NNN-*.md`)
6. 그 밖의 `docs/` 문서(공통 규칙은 kor-travel-common `docs/standards/`, 환경은 `docs/dev-environment.md`)
7. 코드와 테스트
8. review·journal 등 역사 기록
9. 최소한의 되돌릴 수 있는 가정

구조적 결정은 ADR, 현재 설계는 architecture, 저장소 간 공통 규칙은 kor-travel-common의 standards, 실행 범위와 수용 기준은 task, 반복 절차는 runbook에 둔다. 같은 규범을 두 문서에 복제하지 않는다. `SKILL.md`는 작업별 문서 라우터이며 도메인 DO NOT 목록만 추가로 가질 수 있다. `CLAUDE.md`는 이 파일을 가리키는 포인터이며 이 파일과 상충하면 `CLAUDE.md`를 고친다.

## E. 문서 읽기 정책

`AGENTS.md`는 모든 작업에 적용되는 짧은 규칙의 정본이고 `docs/README.md`는 상세 문서 라우터다. 문서 전체를 선제적으로 읽지 말고 아래 단계만 따른다.

### 반드시 참조

1. 이 `AGENTS.md`
2. `docs/README.md` — 문서 분류와 정본 위치
3. `docs/resume.md` — 현재 상태, 다음 작업, 차단 조건
4. 구현 task가 정해졌다면 해당 상세 task 한 파일

task를 고르는 작업일 때만 `docs/tasks.md`를 읽는다. 이미 task가 지정됐다면 전체 backlog를 다시 읽지 않는다.

### 필요할 때만 참조

| 상황 | 먼저 읽을 문서 | 다음 문서 |
|---|---|---|
| 구조·책임·데이터 흐름 변경 | `docs/architecture/README.md` | 그 문서가 가리키는 상세 설계 한두 개 |
| branch·검증·PR·merge | `docs/runbooks/agent-workflow.md` | 실패했을 때만 `agent-failure-patterns.md` |
| 개발 환경·worktree·빌드 | `docs/dev-environment.md` | 해당 패키지의 README |
| 공통 토큰·UI·OpenAPI·버전 규칙 | kor-travel-common `docs/standards/README.md` | 해당 규칙 문서 하나 |
| 기존 결정을 변경 | `docs/adr/README.md` | 관련 ADR 본문만 |
| 문서·task·journal 유지 | `docs/runbooks/documentation-maintenance.md` | 필요한 기록 문서만 |

### 특수한 경우에만 참조

- `docs/reviews/`: 적대적 리뷰를 수행하거나 과거 finding을 추적할 때만 읽는다.
- `docs/journal.md`·`docs/archive/`: 과거 작업의 원인·명령·결과를 추적할 때만 `rg`로 검색한다.
- `docs/adr/` 전체: 구조적 결정의 이력을 감사할 때만 읽는다. 보통은 색인에서 관련 ADR 하나만 고른다.
- `docs/tasks/` 전체와 `docs/tasks-done.md`: backlog 감사나 의존성 재설계 때만 읽는다.
- 형제 저장소 원본과 kor-travel-common `docs/survey/`: 계약·근거를 검증할 때만 연다.

### 토큰 절약 규칙

- 인덱스 → 관련 상세 문서 → 필요한 절의 순서로 점진적으로 읽는다.
- `rg`로 제목·식별자·링크를 먼저 찾고, 관련 없는 긴 문서나 과거 로그를 통째로 읽지 않는다.
- 한 문서에서 답이 확인되면 단순 배경 링크를 연쇄적으로 따라가지 않는다.
- review·journal·ADR는 역사 기록이다. 현재 요구사항은 accepted ADR, architecture 정본과 열린 task에서 확인한다.
- 문서가 충돌하면 조용히 선택하지 말고 정본 우선순위와 충돌 위치를 밝힌다.

## F. 절대 하지 말 것 (공통)

1. `main`(trunk)에 직접 push하지 않는다. 모든 변경은 branch와 PR을 거친다.
2. 비밀·자격증명·`.env`·`*.local.md`·운영 호스트 주소·내부 접속정보를 커밋하지 않는다.
3. `git add -A`와 `git add .`을 사용하지 않는다. 파일을 경로별로 명시해 stage한다.
4. 실행하지 못한 gate를 통과로 표시하지 않는다. 0 test·skip을 pass로 집계하지 않으며, 명령을 적었다는 사실은 실행·성공의 증거가 아니다. 미실행은 `NOT_RUN(사유)`로 남긴다.
5. 한 사실을 두 곳에서 독립적으로 선언하지 않는다. 정본 하나를 정하고 나머지는 링크한다.

kor-travel-common 소비자 권고(SHOULD): `@main`·branch 참조로 패키지·워크플로를 설치하지 않는다(태그 또는 SHA). 패키지에서 온 `tokens.css`·컴포넌트 사본을 앱에서 고치지 않고 오버라이드 파일 또는 common PR로 해결한다. 도메인 DO NOT은 `SKILL.md` §4 로컬 목록에 둔다.

## G. 완료와 push

1. 변경 범위에 맞는 검증 계층(문서 검증 → 단위 → 빌드·타입 → e2e → 배포 스모크)만 실행하고 결과·명령·exit code를 남긴다.
2. 비단순 변경은 전문 영역이 다른 리뷰어 서브에이전트 2인의 독립 적대적 리뷰(full 또는 light)를 거치고 finding을 `FIXED`/`REJECTED_WITH_EVIDENCE`/`DEFERRED`로 disposition한 뒤 영향받은 검증을 다시 실행한다.
3. H의 기록 갱신 규칙에 따라 직접 관련된 기록만 갱신한다.
4. push 전 보안 감사: `git status`로 사용자·로컬 파일 혼입 확인 → `git diff --staged` 전체를 직접 읽기 → `api[_-]?key|secret|password|passwd|token|pbkdf2_sha256|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY` grep → `.env.example`은 placeholder만인지 확인 → 신규 파일이 비밀 운반체가 아닌지 점검 → 인증·세션·권한을 바꿨다면 보안 리뷰를 추가로 요청.
5. PR 본문에는 task와 목적 / 통과한 gate와 정확한 명령 / 리뷰어 2인의 영역·report·disposition / 실패·미실행 검증과 남은 위험 / evidence 위치와 digest / rollback 방법을 적는다.
6. 필수 check가 있는 저장소는 CI green, 리뷰 gate, 미해결 `P0`/`P1` 없음이 확인되기 전 merge하지 않는다. CI가 없는 저장소는 로컬 gate 결과를 PR 본문에 기록하고 `docs/runbooks/branch-protection.md`에 required check가 등록될 때까지 "미적용"을 명시한다.

## H. 기록 갱신

변경과 직접 관련된 기록만 갱신한다.

- 구조적 결정이 생기면 새 ADR과 `docs/adr/README.md` 색인(다음 후보 번호 갱신).
- 현재 상태나 다음 한 작업이 바뀌면 `docs/resume.md`.
- 작업 재현 정보(명령·결과·도구 fallback·미실행 검증·소비 저장소 상태)가 필요하면 `docs/journal.md` 최상단. 기존 항목은 사실 오류 correction 외에 고치지 않는다.
- task 상태·acceptance·evidence가 바뀌면 `docs/tasks.md`와 상세 task, 완료는 `docs/tasks-done.md`.
- 사용자 가시 변경이면 `CHANGELOG.md`.

journal·resume가 220 KiB에 근접하면 `docs/archive/` 분리 규약(kor-travel-common `docs/standards/agent-conventions.md` §9)을 따른다.

## I. 개발 환경·worktree·CodeGraph 진입점

- 정본 OS·셸·경로·worktree 프로필(고정 또는 임시)은 이 저장소의 `docs/dev-environment.md`와 ADR이 선언한다. 이 절은 OS를 규정하지 않는다.
- 불변 조건: 같은 branch를 두 worktree에서 checkout하지 않는다 · trunk는 사람 전용이며 branch 이름은 `agent/<agent>-<task>`(저장소가 다른 접두를 쓰면 로컬 절이 정본) · worktree마다 CodeGraph 수명주기를 따른다(최초 `codegraph init -i`, 전환·pull·merge 뒤 `sync`, 분석 전후 `status`; 없으면 `rg`·compiler·test로 대체하고 한계를 기록) · 임시 worktree는 merge 또는 abandon 뒤 활성 프로세스·미커밋 변경을 확인하고 `git worktree remove`·`git worktree prune`으로 제거한다.
- 리뷰 기준선은 이동 가능한 branch가 아니라 commit object-only(`git show`/`git diff`) 또는 `git worktree add --detach`로 만든다.

<!-- kor-travel-common AGENTS 공통 절 끝 · 아래부터 로컬 절 -->

## 프로젝트별 적용 범위

연동 경계와 검증 위치는 [연동 문서](docs/integration-map.md)에 둔다. 작업 이력과 재개 정보는 아래 저장소별 파일과 갱신 절차를 따른다.

## 목표

`kor-travel-geo`는 대한민국 영토를 대상으로 하는 지오코딩·리버스 지오코딩 라이브러리이자 REST API다.

- **원천 데이터**: 행정안전부 "주소기반산업지원서비스"([business.juso.go.kr](https://business.juso.go.kr/))가 제공하는 원천 데이터를 가공·적재해 사용한다.
- **REST API (외부 활용)**: 두 가지 API 표면을 제공한다.
  - **v1** — vworld.kr의 지오코딩·리버스 지오코딩 API와 **100% 호환**을 목표로 한다.
  - **v2** — 자체 설계 API로, v1보다 폭넓은 기능을 제공한다.
- **운용**: 지도정보 원천 데이터 관리·DB 생성·백업·복원·기능 테스트를 비전문가도 다룰 수 있도록 **admin UI와 CLI** 인터페이스로 제공한다.

## Goal-Driven Execution

- 모호한 요청을 구체적이고 검증 가능한 결과로 바꿀 것
- 버그 수정은 재현 없이 바로 신뢰하지 말 것
- 리팩터링은 동작 보존을 전제로 전후 기대를 확인할 것
- 넓고 막연한 점검보다 목적이 분명한 검증을 선호할 것
- 완전한 검증이 불가능하면 무엇이 아직 미검증인지 밝힐 것
- **테스트를 작성했으면 그 테스트가 실제로 판별하는지 증명할 것.** 수정 전 코드(또는 고의로
  되돌린 버전)에 대해 그 테스트를 돌려서 **실패하는 것**을 직접 본 뒤에야 통과를 신뢰한다.
  green 테스트 자체는 증거가 아니다 — 단언이 의도한 것과 다른 것을 보고 있을 수 있고(이름 vs
  실제 호출, 부분 문자열 vs 온전한 식별자, 주석 vs 실행되는 코드), 그 경우 오구현도 정확히
  같은 이유로 통과한다. 오구현을 몇 가지 변형으로 실제로 넣어보고 각각 다른 단언에서 실패하는지
  확인하는 쪽이, 테스트 코드를 읽고 "맞아 보인다"고 판단하는 것보다 훨씬 더 잘 잡아낸다.
- **안전장치(가드·거부·잠금)를 추가하기 전에 그것이 실제로 막을 대상과 실제로 통과시켜야 할
  대상을 먼저 조사할 것.** "이름이 이 패턴에 맞으면 위험하다/안전하다"처럼 이름이나 표면적
  패턴만으로 근사하면, 보호하려던 대상 자체가 그 패턴에 우연히 들어맞아 반대로 뚫리거나
  (예: 임시라는 뜻의 접미사가 실제로는 "보존해야 할 기준 데이터"의 명명 규칙과 겹치는 경우),
  런타임에 이름이 생성되는 정당한 대상이 걸러져 조용히 동작을 멈추는 일이 생긴다(예: 이름을
  실행 중에 만드는 하네스는 사전에 어떤 이름 규칙으로도 허용 목록에 넣을 수 없다). 두 방향 모두
  실측 없이는 알 수 없다 — 실제로 쓰이는 이름·값을 문서·이력에서 모으고, 새 가드를 넣은 뒤
  기존에 정상 동작하던 경로가 여전히 도는지 실행해서 확인한다. 가드 자체가 옳아도, 어떤 대상에
  적용했는지 확인하지 않으면 커버리지를 조용히 삭제할 수 있다 — 그리고 그 삭제는 green 테스트
  스위트 뒤에 숨어 티가 나지 않는다.

## 문서 언어 정책

이 저장소의 모든 Markdown/RST 문서는 한글로 작성한다. 공식 API 필드명, 코드 식별자, 명령어, URL, 제공자 원문처럼 그대로 보존해야 하는 값만 영어를 유지한다. 새 문서나 기존 문서를 수정할 때도 이 규칙을 우선한다.

## 역할

이 저장소(GitHub 이름 `kor-travel-geo`, Python 패키지 `kortravelgeo`)는 도로명주소 전자지도(PDF 사양)를 PostgreSQL + PostGIS로 적재해 제공하는 **한국 주소 지오코딩 라이브러리·REST API**다. 사용자 대상 UI가 아닌 디버깅/관리 UI는 별도 Node.js 패키지 `kor-travel-geo-ui`(Next.js 16 + Tailwind + MapLibre GL JS + VWorld WMTS)로 운영한다.

이전(v1) SpatiaLite + SQLite 기반 구현은 동일한 `kortravelgeo` 패키지였지만 `v1` 브랜치에 보존되어 있다. `main`은 PostgreSQL + PostGIS 기반 새 사양으로 처음부터 다시 구현한다(ADR-001).

## 식별자 (혼동 방지)

| 항목 | 값 |
|------|----|
| GitHub 저장소 이름 | `kor-travel-geo` |
| Python import | `from kortravelgeo import ...` |
| CLI 명령 | `ktgctl ...` |
| 환경변수 prefix | `KTG_*` |
| PostgreSQL DB 이름 | `kor_travel_geo` (dot 불가) |
| 프론트엔드 패키지 | `kor-travel-geo-ui` (Node.js) |
| 운영 호스트 | **odroid `192.168.1.13`**(2026-10-15 이전 완료, ADR-070 accepted — n150 dump 복원, 소비자는 n150에서 REST) — 포트·컨테이너명·DSN 문자열 불변, 호스트만 바뀜. 옛 n150 `192.168.1.14` geo-api는 정지 대기(T-326c) |

## 개발 환경 정책 (Linux-only, WSL 포함)

모든 개발 명령은 Linux 환경에서만 실행한다(ADR-065). WSL은 허용되는 Linux 환경이며, Windows native `git.exe`/Node/npm/Python/CodeGraph는 표준 개발 경로가 아니다. 물리 파일이 NTFS mount(`/mnt/f/...`)에 있을 수는 있지만, Git metadata와 실행 명령은 Linux 경로(`/mnt/f/...` 또는 ext4 경로)를 기준으로 맞춘다.

- **메인 repo**: Linux에서 읽히는 `/mnt/f/dev/kor-travel-geo/` 계열 checkout 또는 ext4 clone. Windows 드라이브 표기(`F:\...`, `F:/...`)를 Git/CodeGraph 정본 경로로 쓰지 않는다.
- **에이전트 worktree**: `/mnt/f/dev/kor-travel-geo-codex`, `/mnt/f/dev/kor-travel-geo-claude`, `/mnt/f/dev/kor-travel-geo-antigravity`를 유지하되, branch/commit/push/PR 준비는 Linux `git`으로 수행한다.
- **테스트 미러**: WSL ext4 `~/dev/kor-travel-geo-<agent>-test/` 같은 임시 복사본. `rsync --delete`로 갱신하고 여기서는 commit/push하지 않는다.
- **데이터(`data/`)**: 대용량 Juso 원천은 공용 루트 `/mnt/f/dev/geodata/juso`를 기준으로 둔다. ext4 테스트 미러에서는 `data -> /mnt/f/dev/geodata` 심볼릭 링크를 두면 기존 `data/juso` 상대경로가 같은 원천을 본다. 현재 쓰지 않는 원천은 `/mnt/f/dev/geodata/juso/unused/`에 보존한다.
- **카피 정책**: 작업 시작/검증 전 고정 worktree → ext4 테스트 미러로 복사한다. 작업 완료 후 별도 ext4 → worktree 역카피를 source-of-truth 절차로 쓰지 않는다.
- **Git 실행 기준**: Git은 Linux `git`만 사용한다. 기존 worktree의 `.git`/`gitdir`이 `F:/...` 같은 Windows 경로를 가리키면 작업 전에 Linux 환경에서 `git worktree repair <worktree>`를 실행하거나 worktree를 재생성해 `/mnt/f/...` 경로로 고친다. Windows Git 포인터를 유지하라는 과거 문서는 ADR-065로 대체됐다.
- **CodeGraph 실행 기준**: CodeGraph는 Linux standalone 또는 Linux Node/npm 기반 실행만 사용한다. branch 전환·pull·merge 뒤에는 `codegraph sync` 후 `codegraph status`를 순서대로 실행한다.
- **PostgreSQL/RustFS 접속**: 이 저장소는 PostgreSQL/PostGIS와 RustFS를 직접 구동·정지·재시작하지 않는다. 이미 동작 중인 DB와 bucket에 `KTG_PG_DSN`, `KTG_RUSTFS_*` 설정으로 접속해 사용한다.
- **로컬 키**: `.env`, `kor-travel-geo-ui/.env.local`, `.claude/settings.local.json` 등은 각 worktree에 복사하되 Git에 커밋하지 않는다.
- **프론트엔드 실행**: `kor-travel-geo-ui`의 의존성 설치, `next dev`/`next start`, lint, type-check, unit test, build, React Doctor는 WSL ext4 테스트 미러의 Linux Node/npm에서 실행한다.
- **Playwright**: e2e 실행과 브라우저 검증은 n150 Linux 환경에서 먼저 수행한다. n150에서 실행이 불가능한 경우에만 Windows Playwright를 fallback으로 쓰고, PR 설명이나 일지 조각에 fallback 사유와 실행 명령을 남긴다.

## 에이전트 공용 runbook (필독)

`docs/runbooks/` — Claude/Codex/Antigravity가 공유하는 운영 runbook. 작업 전 두 개는 훑는다:

- [`docs/runbooks/agent-workflow.md`](docs/runbooks/agent-workflow.md) — 표준 1-PR 흐름(Linux worktree → 브랜치 → WSL/ext4 게이트(`pytest`/`ruff`/`mypy`/`lint-imports`) → PR → CI green → 머지 → 동기화) + 갱신 필수 문서.
- [`docs/runbooks/agent-failure-patterns.md`](docs/runbooks/agent-failure-patterns.md) — 본 repo 반복 실패 패턴(CI/로컬 괴리, 자연키 `::` 캐스팅, 스키마 한정, upstream drift, 테스트 격리 등)과 회피·복구. 게이트가 깨지면 여기부터.

인덱스: [`docs/runbooks/README.md`](docs/runbooks/README.md). 환경 1차 문서는 `docs/dev-environment.md` / `docs/codegraph-worktree.md` / `docs/agent-guide.md`.

> **로컬 필독 (커밋 안 됨)**: `docs/deploy-runbook.local.md` — 배포·검증·머지에서 **반복되는 실수**(특히 #399 이후
> 로그인 깨짐)를 상세 기록하고 표준 배포 절차·체크리스트·push 전 프로젝트 민감값 스캔을 둔다. `docs/prod-access.local.md`
> — prod 접속 정보와 필수 `.env` 키. git이 추적하지 않으므로(`.gitignore`의 `*.local.md` + `.git/info/exclude`)
> **워크트리마다 수동 복사**한다(claude/codex/antigravity/opencode + main repo). 새 사고는 런북 "사고 로그"에 추가.
> 비민감 반복 실패 패턴의 정본은 커밋된 `docs/runbooks/agent-failure-patterns.md`.

## 에이전트별 고정 worktree와 CodeGraph

AI 에이전트는 같은 checkout을 번갈아 쓰지 않고, Linux에서 읽히는 `/mnt/f/dev` 아래 고정 worktree를 유지한다(ADR-065). `geo-*` 접두사는 더 이상 쓰지 않고 `kor-travel-geo-*` 접두사로 통일한다.

| 에이전트 | 고정 worktree | idle branch |
|----------|---------------|-------------|
| ChatGPT Codex | `/mnt/f/dev/kor-travel-geo-codex` | `agent/codex-idle` |
| Claude Code | `/mnt/f/dev/kor-travel-geo-claude` | `agent/claude-idle` |
| Google Antigravity 2.0 | `/mnt/f/dev/kor-travel-geo-antigravity` | `agent/antigravity-idle` |

- worktree는 에이전트별로 1회만 생성하고, 작업마다 해당 worktree 안에서 새 branch만 만든다.
- 예: `git fetch origin main && git switch -c agent/codex-next origin/main`
- 같은 branch를 여러 worktree에서 checkout하지 않는다. branch 이름에는 `agent/<agent>-<task>`처럼 소유자를 넣는다.
- Git worktree 생성·repair·status·commit·push는 Linux `git`으로 실행한다. `.git`/`gitdir`에 Windows 드라이브 경로가 남아 있으면 먼저 Linux 경로로 repair한다.
- CodeGraph는 worktree마다 1회 `codegraph init -i`로 초기화하고, 이후 branch 전환·pull·merge 뒤에는 재초기화하지 않고 `codegraph sync`로 유지한다. NTFS `/mnt` worktree에서는 live watch가 비활성화될 수 있으므로 수동 `sync`를 더 엄격히 지킨다.
- 동기화 상태는 `codegraph status`로 확인한다. `codegraph init -i`는 최초 1회 인덱싱용이고, 평상시 상태 확인용 명령은 아니다.
- 프로젝트 루트의 `.codex/config.toml`은 CodeGraph MCP stdio 서버를 등록한다. Codex Desktop 재시작 전에는 현재 세션 도구로 노출되지 않을 수 있으나, 설정 파일은 유지한다.
- `kor-travel-geo-ui` 컴포넌트 또는 공용 UI primitive를 수정하기 전에는 CodeGraph MCP의 `codegraph_explore` 도구로 영향 범위(호출자, 참조 파일, 테스트 표면)를 먼저 확인한다. MCP가 아직 노출되지 않은 과도기 세션에서는 그 사실을 작업 로그에 남기고 `codegraph sync`, `codegraph status`, `codegraph context`/`codegraph impact` CLI로 임시 확인한다.
- `.codegraph/`와 `.claude/`는 로컬 상태/secret이므로 Git에 커밋하지 않는다. `.gitignore`에 포함되어 있어야 한다.

작업 전에 반드시 다음을 읽는다:

1. `README.md` — 프로젝트 개요와 빠른 시작
2. `SKILL.md` — DO NOT 룰, 자주 묻는 작업, 도메인 어휘
3. `docs/architecture/architecture.md` — 두 패키지의 관계, 의존 방향
4. 최신 일지 조각과 `docs/resume.md` — 현재 진척도와 "다음 한 작업"
5. `docs/adr/README.md` — 관련 ADR 인덱스

Windows 재설치, WSL 초기화, 새 세션에서 이어받는 상황이면 `docs/windows-reinstall-recovery.md`도 함께 읽는다. T-027 실 데이터 전체 적재는 이미 완료됐으므로 별도 금지선이 없다. 빈 DB가 필요하면 백업 복원(ADR-030/ADR-036) 또는 `scripts/fullload_test.sh` 재실행으로 처리한다. T-213/T-214 기준 원천과 산출물 경로는 `docs/t213-data-preservation.md`를 우선 참고하고, 과거 T-027 기준월 분리와 산출물 경로는 `docs/t027-fullload-plan.md`를 참고한다.

## 지시 우선순위

공통 절 D를 따른다.  이 저장소의 관련 문서는 `docs/architecture/architecture.md`, `docs/adr/README.md`, `docs/architecture/data-model.md`, `docs/architecture/backend-package.md`, `docs/architecture/frontend-package.md`, `docs/agent-guide.md`, `docs/architecture/external-apis.md`, `docs/`이다.

## 절대 하지 말 것 (DO NOT)

`SKILL.md` §4와 동일하지만 핵심만 다시 적는다:

1. **의존 방향 역행 금지** — `dto → core → infra → client → api/cli` 한 방향. `import-linter`가 강제.
2. **동기 인터페이스 추가 금지** — `AsyncAddressClient`만 둔다 (ADR-002).
3. **`pg_trgm.similarity_threshold` 전역 변경 금지** — 트랜잭션 단위로만 `SET LOCAL`.
4. **ORM에 비즈니스 로직 금지** — `infra/models.py`는 매핑만. 쿼리는 raw SQL (ADR-004).
5. **좌표 순서 혼동 금지** — 외부 인터페이스는 모두 `(lon, lat)`.
6. **`MVM_RES_CD` 매핑 하드코드 금지** — `load_codes` 테이블 또는 settings.
7. **응답에 `x_extension` 외 자체 필드 추가 금지** — vworld 호환성을 깬다 (ADR-003).
8. **외부 API 키 평문 커밋 금지** — 모두 `SecretStr`. `.env`는 권한 600 또는 systemd `EnvironmentFile`/vault.
9. **`ogr2ogr` subprocess 호출 금지** — GDAL Python binding 사용. CP949 디코딩 명시 (ADR-005).
10. **프론트엔드 패키지에 DB 드라이버 추가 금지** — `kor-travel-geo-ui`는 REST API만 호출.
11. **PostgreSQL/RustFS 직접 구동 금지** — 이 저장소에 DB/RustFS Docker 구동·정지·재시작 절차나 스크립트를 추가하지 않는다. 필요한 것은 접속 설정뿐이다.

## 제공자 API 사용 원칙

- 외부 API 관련 작업은 단순 전달용 래퍼/어댑터/게이트웨이 지양 원칙을 먼저 확인하고 문서/코드에 반영한 뒤 진행한다.
- 하위 사용자에게는 안정된 공개 클라이언트(`AsyncAddressClient`), 타입 모델(`kortravelgeo.dto`), 열거형(`ZipSource` 등), 보조 함수를 제공한다.
- 단순 전달용 래퍼, 장기 호환 별칭, 임시 facade를 만들지 않는다.
- vworld·juso·epost의 발급/호출 절차는 `docs/architecture/external-apis.md`에 모아 둔다. 외부 API 호출은 `httpx.AsyncClient` + Common `backoff_seconds` 재시도, 회로차단, 쿼터 보호를 갖춘다. 프론트엔드 VWorld/MapLibre 연동 문제가 발생하면 `digitie/maplibre-vworld-js`도 적극 수정 대상에 포함한다.
- 응답 구조는 vworld와 1:1로 호환되도록 유지하고 자체 확장은 `x_extension` 키에만 둔다.

## 작업 후 체크리스트

`SKILL.md` §7과 동일:

- [ ] `pytest -q` 통과
- [ ] `ruff check .` / `mypy --strict` / `lint-imports` 통과
- [ ] 프론트엔드 작업이면 `kor-travel-geo-ui`에서 `npm run doctor` 실행 후 경고를 수정하고 재실행
- [ ] `docs/journal.d/<브랜치>.md` 새 조각 추가
- [ ] 후속 작업은 조각의 `- 다음:` 줄에 기록
- [ ] 의사결정이 있었다면 `docs/adr/`에 ADR 추가 + `docs/adr/README.md` 색인 갱신
- [ ] 사용자 가시 변경이면 `CHANGELOG.md` 갱신
- [ ] DTO/스키마 변경이면 `scripts/export_openapi.py` 재실행 → 프론트엔드 `gen:types`

## Remote push 전 보안 감사 절차 (필수)

원격(`git push`)에 올리기 전 **항상** 아래를 수행한다. 민감한 grep 타깃·prod 접속 정보 등 구체값은
gitignored `docs/deploy-runbook.local.md`(§0·§6) · `docs/prod-access.local.md`(워크트리별 로컬 복사본)에 있다.

1. **스테이징 diff 직접 확인** — `git diff --staged` 로 무엇이 올라가는지 눈으로 본다.
2. **비밀 패턴 스캔** — diff에서 secret/API 키/패스워드 해시(`pbkdf2_sha256$…`)/DB DSN(`…://user:pass@…`)/
   private key/실 IP(prod 호스트)를 grep으로 점검한다(프로젝트별 구체 패턴은 `docs/deploy-runbook.local.md` §6).
3. **로컬 비밀 파일 확인** — `.env`·`.env.local`·`app.env`·`*.local.md`·`settings.local.json`이
   스테이징/추적되지 않았는지 `git status`로 확인한다. `.env*.example`은 `<placeholder>`만.
4. **`git add -A` / `git add .` 금지** — 변경 파일을 **명시적으로** add 한다(untracked 민감 파일 동반 커밋 방지).
5. **보안 민감 변경**(인증·세션·키·프록시·권한·암호화)이면 push 전 `/security-review` 스킬을 브랜치 diff에 돌려
   결과를 반영한다.
6. 의심되면 push하지 말고 사용자에게 확인한다.

배포·검증·머지에서 반복되는 실수와 회피책은 gitignored `docs/deploy-runbook.local.md`(상세·민감)와 커밋된
`docs/runbooks/agent-failure-patterns.md`(비민감)에 기록한다.

## 검증

```bash
# 백엔드 (구현 시점에 활성화)
python -m pytest -q
python -m ruff check .
python -m mypy src/kortravelgeo
lint-imports

# 프론트엔드 (kor-travel-geo-ui 부트스트랩 후)
cd kor-travel-geo-ui && npm run lint && npm run type-check && npm run test && npm run build
cd kor-travel-geo-ui && npm run doctor
```

## 작업 기록과 인계

[작업 기록 규칙](docs/journal-guide.md)에 따라 먼저 `python3 scripts/assemble_fragments.py --print journal`과
`docs/resume.md`를 함께 읽는다. 일반 PR은 `docs/journal.d/<브랜치>.md`에 새 조각을 추가한다.
브랜치의 `/`는 `-`로 바꾸고 후속 작업은 `- 다음:`에 쓴다. `docs/journal.md`는 접기 PR에서만,
`docs/resume.md`는 접기 또는 소유자 우선순위 변경 때만 갱신한다.
