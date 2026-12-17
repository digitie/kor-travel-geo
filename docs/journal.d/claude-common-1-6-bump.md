## 2026-12-17 — Common Python 1.6.0·UI 1.4.0 고정 (claude)

- Python 고정을 Common main `51a7a81`(1.6.0)로, 관리 UI의 ui·tokens·toast를 1.4.0 릴리스 자산으로 올렸다. tgz 무결성은 Common `frontend-artifacts.json`과 일치한다.
- 프런트 정책·Python 버전 정책 검사 기준도 같은 커밋으로 옮겼다. 쓰지 않던 옛 vendor tgz(ui 0.2.1·tokens 0.1.2·toast 0.1.1)를 지웠다.
- 1.3.0→1.6.0 사이 Python 변경은 `ai_search`뿐이라 Geo 동작은 같다. 운영 배포는 별도(Codex)다.
