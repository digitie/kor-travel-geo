## 2026-12-17 — 같은 PR의 이전 CI 취소

- CI 비용의 대부분은 계정 전체 runner 대기였다. 대기열의 상당수는 같은 PR에 새 push가 올라와 이미 의미가 없어진 run이었다.
- `CI` workflow에 `concurrency`를 넣었다. PR run은 workflow와 PR 번호로 묶고, 새 run이 오면 진행 중인 이전 run을 취소한다.
- main push와 수동 run은 `run_id`로 묶는다. 대기 중인 run이 새 run에 밀려 취소되는 일도 없다.
- 이 저장소의 workflow는 #702 뒤 `ci.yml` 하나뿐이다. 경로 필터를 걸 가벼운 workflow가 따로 없다.
