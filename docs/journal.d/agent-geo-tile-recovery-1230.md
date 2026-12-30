## 2026-12-30 — 좌표 지도 타일 복구와 경고 중복 수정

- [Common T-226](https://github.com/digitie/kor-travel-common/blob/87faca4454f0f3561c6d56c869acbaf27477e60c/docs/tasks/T-226-map-basemap-outage-notice.md)에 맞춰 장애와 복구 기록은 SDK에 맡긴다. [좌표 지도](architecture/frontend-package.md)는 401·403을 받은 소스의 정상 타일이 도착하면 인증 안내를 지운다. 앱 도형과 교체 전 스타일의 오류는 안내에서 제외한다.
- WSL Ubuntu 26.04의 격리된 Next 서버에서 수정 전 401·403 이후 정상 타일을 받아도 안내가 남던 두 경우를 재현했다. 첫 화면에서 인증 거절 뒤 정상 타일이 도착한 경우와 전부 거절된 경우를 구분하고, 레이어 교체와 지도 해제 때 구독을 정리한다.
- Next 빌드·타입·ESLint·React Doctor·의존성 검사와 Vitest 584건이 통과했다. Chromium·Firefox 정합성·디버그·지도 반복 진입 E2E는 53건 통과, Chromium 전용 터치 1건은 Firefox에서 생략했다. 첫 타일만 401·403일 때 이동 없이 복구하고 전량 403일 때 안내가 남는 것을 두 브라우저에서 확인했다. WMTS와 API는 모의 응답을 사용했다.
