## 2026-12-18 — 설정 화면 e2e를 공용 설정 구역에 맞춤 (by claude)

- `settings-vworld.spec.ts` 4건(chromium·firefox 각 2건)이 CI 밖에서 깨져 있었다. VWorld 키를 localStorage에 두던 #402 이전 동작과 "브라우저 저장값" 문구(#510에서 "현재 탭 입력값")를 단정했기 때문이며 제품 결함은 아니다.
- 현재 탭 전용 키(웹 저장소에 쓰지도 읽지도 않음)·적용 상태 표시·새로 고침 복귀·키 없음 상태·RustFS 비밀값 상태·공개 API 키 역할 안내를 단정하도록 고치고, mock만 쓰므로 `ci_admin_shell.sh`에 넣었다.
- `live/dataset-version-live.spec.ts`도 옛 공개 키 패널 문구로 깨져 있어 공용 패널 선택자로 바꿨다. 라이브 공개 키 spec 두 개는 목록이 뜬 뒤 라벨을 입력한다.
