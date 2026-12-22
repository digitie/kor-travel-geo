## 2026-12-23 — 관리 웹 이미지에 실행에 필요한 파일만 담기

- `next.config.mjs`를 `output: "standalone"`으로 바꾸고 이미지에는 standalone, `public`, `.next/static`만 복사한다. 시작 명령은 `node server.js`이고 포트와 주소는 전과 같이 `PORT`와 `HOSTNAME`으로 받는다.
- 배포 도구의 비밀번호 명령이 이미지 안에서 부르는 `@kor-travel/ui`의 파일 세 개를 standalone에 넣는다.
- `next/image`를 쓰지 않아 이미지 최적화 주소와 CPU별 sharp를 뺐다. 그래서 대상 CPU용 의존성 단계를 없앴다.
- CI의 관리 화면 시험은 저장소 밖 임시 폴더에 배포 이미지와 같은 파일을 놓고 띄운다. 개발 도구가 들어 있으면 실패한다.
- 의존성 버전은 바꾸지 않았다. 공용 UI 1.9.0 채택 PR에서 한 번에 올린다.
- 다음: 공용 UI 1.9.0을 채택하면 공용 이미지 검사기를 CI에 넣는다.
