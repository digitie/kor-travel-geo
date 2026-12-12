# 임시(TEMPORARY) — 운영 콘솔 채택 브랜치 전용, 머지 전에 반드시 교체

T-329 운영 콘솔 화면(`@kor-travel/ui/ops`)은 아직 릴리스되지 않은 common main에만 있다. 이 브랜치는 그 main을
그대로 빌드한 **임시 tarball**을 쓴다. common 통합 릴리스(ui ~0.2.11·py dev9)가 카탈로그로 동결되면 그 정본 ZIP의
tgz·`frontend-artifacts.json`으로 바꾼 뒤에만 머지한다. 그때까지 `common-policy`(프런트엔드 소비자 검사)는 실패하는 것이
정상이다 — `../common-artifacts.json`은 일부러 고치지 않았다(아래 이전 정본 기록 그대로).

- 원천: kor-travel-common `origin/main` 커밋 `1f1326a543f21d783a42506eae9739abbb6b01be`(#122 운영 콘솔 파이프라인 화면 머지)
- 만든 방법: `git archive origin/main`을 빈 디렉터리에 풀고 `node:26.13.1-bookworm-slim` + npm 12.0.1에서 `npm ci --engine-strict` →
  `npm run build --workspace packages/tokens` → `npm run build --workspace packages/ui` → 각 패키지 `npm pack`
  (ui는 방금 빌드한 `dist`를 그대로 담도록 `--ignore-scripts`).
- 파일 이름에 `-main.1f1326a`를 붙여 같은 버전 번호의 정본 산출물과 섞이지 않게 했다. 패키지 안의 `version`은 main 값 그대로다.

| 패키지 | main의 version | 파일 | SHA256 | SHA512(SRI) |
| --- | --- | --- | --- | --- |
| @kor-travel/ui | 0.2.10 | `kor-travel-ui-0.2.10-main.1f1326a.tgz` | `9e0faba41981732fc041735dea6da46d35f36f67c51e15e80ca9cc07c5a8a427` | `sha512-bQbacUifc4paDaBn7cxUlOR8u0sedprZptUhSQv5NeRYw0I5odF4PL40whLeXtEjIYGe9VII6iBezz27ugGPow==` |
| @kor-travel/tokens | 0.1.11 | `kor-travel-tokens-0.1.11-main.1f1326a.tgz` | `4413f1962b50f75c50442289daba490befbcde9a488031a13355f5a0785bcf56` | `sha512-1y0xTy9vDgFXAZWGHjVayDypGw4A6pd01a+R/f7FeocK9whSVuyMbnBTu4lrI9wl5JKEAurnWmO0yHxSrcED4Q==` |
| @kor-travel/toast | 0.1.10 | `kor-travel-toast-0.1.10-main.1f1326a.tgz` | `1dd9b52fb63b6f3e822df81d10283503163635572b1c05dadb6c1fa01b54b70c` | `sha512-YqiLHCsgR+Z9M7EZcGLyvcY/PLbwf/yhdpJtyXXgMIwVADHdSZBkXKyJULCM3FTTnH7nNYwAmPd7W0QrkjQ7yg==` |

릴리스가 나오면 할 일: 세 tgz를 정본 ZIP의 것으로 바꾸고 `package.json` 경로·`package-lock.json`을 다시 잡는다,
`../common-artifacts.json`을 새 카탈로그의 byte 사본으로 바꾼다, 이 절을 지우고 아래 "정본 산출물 채택"을 새 값으로 고친다.

---

# Common 정본 산출물 채택

- 제작 커밋 `6aacddb4c5622a87a7c6be0761166491e2358084`
- 카탈로그와 프론트엔드 CI 정책 커밋 `b1367d7d74b01aa0a2748b558ca5ee974f1dc0e5`. [카탈로그 동결 PR](https://github.com/digitie/kor-travel-common/pull/106)
- 산출물 번호 `15787600427`. [Common main 제작 워크플로](https://github.com/digitie/kor-travel-common/actions/runs/47231857361)
- ZIP SHA256 `88f319ea16d8a8c86e80edfe9f508c892cf9492c79d4066a6fff6269138e83df`

정본 ZIP에서 `@kor-travel/ui` 0.2.9, `@kor-travel/tokens` 0.1.10, `@kor-travel/toast` 0.1.9를 가져왔다.
`common-artifacts.json`의 무결성 값과 잠금 파일을 의존성 검사에서 대조한다.
