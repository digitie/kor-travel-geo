# 주소·행정구역·좌표 변환 연동 경로

주소 코드와 버전을 제공한다. 지도와 여행 일정의 원장은 각 소비자가 관리한다.

| 경계 | 확인 위치 | 확인할 동작 |
|---|---|---|
| 소비 범위 | [kor-travel-common.lock.json](../kor-travel-common.lock.json) | 패키지 버전과 잠금 파일 경로를 대조한다. |
| API | [src/kortravelgeo/api/app.py](../src/kortravelgeo/api/app.py) | 잘못된 입력의 응답과 공개 필드, 관리자 권한을 확인한다. |
| 관리 화면 | [kor-travel-geo-ui/app/admin/layout.tsx](../kor-travel-geo-ui/app/admin/layout.tsx) | 세션 변경 후 이전 데이터가 남는지 확인한다. |
| 수집 | [kor-travel-geo-dagster/src/kortravelgeo_dagster/definitions.py](../kor-travel-geo-dagster/src/kortravelgeo_dagster/definitions.py) | 예약 상태와 실행 주체가 둘 이상 생기지 않는지 확인한다. |
| 검사 | [.github/workflows/common-adoption.yml](../.github/workflows/common-adoption.yml) | 공용 검사기의 고정 리비전과 이 저장소의 실제 검사 범위를 확인한다. |

## 공용 패키지를 갱신할 때

Common의 `docs/evidence/releases/frontend-artifact-update.md`에 따라 제작 커밋과 카탈로그 커밋을 구분한다. 산출물의 SHA-256과 npm 잠금 파일의 무결성 값을 각각 대조한다.
`tools/update_frontend_artifacts.py`의 기본 실행으로 변경 계획부터 확인한다. 이 저장소의 대상 인자는 `--frontend kor-travel-geo-ui`이다.

| 대조 대상 | 확인 위치 |
|---|---|
| 프런트 선언 | [kor-travel-geo-ui/package.json](../kor-travel-geo-ui/package.json) |
| npm 잠금 | [kor-travel-geo-ui/package-lock.json](../kor-travel-geo-ui/package-lock.json) |
| 산출물 기록 | [kor-travel-geo-ui/common-artifacts.json](../kor-travel-geo-ui/common-artifacts.json) |
| Python 잠금과 제약 | [docker/constraints-shared-python.txt](../docker/constraints-shared-python.txt) |
| 프런트 정책 호출과 `common-ref` | [ci.yml](../.github/workflows/ci.yml) |
| 본문·보조문과 페이지 배경의 대비 | [kor-travel-geo-ui/app/globals.css (light)](../kor-travel-geo-ui/app/globals.css) |

1. [채택 명세](../kor-travel-common.lock.json)의 종류·경로·범위를 [채택 검사](../.github/workflows/common-adoption.yml)의 `--lock` 순서와 대조한다. 정책 호출 SHA와 해당 `common-ref`를 맞추고 별도 체크아웃에 `tools/consumer_adoption.py`가 있는지 확인한다.
2. Common #286 검사기는 `--palette`에 지정한 색상 두 쌍과 `--ux`의 변경분을 검사한다. Common `docs/standards/ux-guide.md` UX-G9에 따라 실제 화면에서 키보드 이동과 초점 표시도 확인한다.
3. 운영 정보 가림은 [저장소 도구](../.github/workflows/common-adoption.yml)의 docs-check에서 `docs/runbooks` 범위를 확인한다. Common #286은 문서 링크 전체와 변경 문서의 새 가림 대상을 따로 검사한다.
4. 워크플로 버전 정책은 소비자 루트에서 Common의 `tools/check_versions.py`에 `. --manifest kor-travel-common.lock.json`을 넘겨 별도로 확인한다. 루트 경로를 생략하면 엄격 검사 범위가 달라진다.
5. [OpenAPI 검사](../.github/workflows/ci.yml)와 [경보 규칙 검사](../.github/workflows/prometheus-rules.yml)의 [규칙 설정](../prometheus-rules-lint.toml)은 별도로 확인한다. 채택 명세만으로 API 응답이나 경보 규칙을 검증할 수 없다.

### 관리자 설정과 접근성

[설정 화면](../kor-travel-geo-ui/components/admin/SettingsPanel.tsx) · [보안과 점검](../kor-travel-geo-ui/components/admin/SecurityPanel.tsx)

Common #286과 #288은 UI 1.7.3·Python 1.9.2 통합 발행본에 함께 포함된다. 설정 구역은 Common `packages/ui/README.md`의 ‘관리자 설정 구역’을 따른다. `SettingsWorkspace`에는 권한과 표시 조건을 확인한 구역만 전달한다.

| 앱 내 경로 | 구역과 접근 조건 |
|---|---|
| [/admin/settings](../kor-travel-geo-ui/app/admin/settings/page.tsx) | `providers`에 탭 전용 VWorld 키와 상태, `storage`에 RustFS, `credentials`에 공개 키를 둔다. 읽기 세션에서 공개 키 발급·폐기는 `source_file_manager` 또는 `destructive_admin`만 허용한다. |
| [/admin/credentials](../kor-travel-geo-ui/app/admin/credentials/page.tsx) | `credentials` 한 구역에서 비밀번호를 변경한다. 공개 키 목록은 설정에 남는다. |
| [/admin/audit](../kor-travel-geo-ui/app/admin/audit/page.tsx) | `audit`에서 로그인 이력과 관리자 작업을 함께 본다. `logs` 접근과 기록 조회 권한을 확인한다. |
| [/admin/api-test](../kor-travel-geo-ui/app/admin/api-test/page.tsx) | `checks` 한 구역에서 주소 DB를 수동 점검한다. 읽기 권한과 공개 키 편집 권한은 별개다. |

공개 키 목록은 `load`, 로그인 이력과 관리자 작업은 각각의 조회 함수로 다시 읽는다. 이 버튼으로 키 발급·폐기나 RustFS 저장을 반복하지 않는다. `GeoOpsSession`의 `clearOnFocus`로 복귀 시 권한을 다시 확인한다.

[화면 오류 패널](../kor-travel-geo-ui/components/layout/AppErrorPanel.tsx)은 복구 방법을 결정한 뒤 표시용 상세 정보만 가린다. 화면 복구와 설정 조회 재시도는 별개다.

[서버 점검 시험](../tests/unit/test_admin_api_checks.py)에서 허용된 작업과 거부 응답을 대조한다. 역할 없는 요청은 403이다. `source_file_viewer`의 DB 점검에서 미설정 응답은 성공과 구분한다. [파일 관리](../kor-travel-geo-ui/app/admin/files/page.tsx)의 접근 권한은 점검 권한과 별도로 확인한다.

[화면 회귀 시험](../kor-travel-geo-ui/tests/unit/settings-panel.test.tsx) · [VWorld 키의 탭 한정 저장과 초기화](../kor-travel-geo-ui/tests/unit/vworld-key.test.tsx)

같은 화면에서 표시할 구역이 둘 이상이면 이동 버튼으로 초점을 옮긴다. 주소와 입력값은 유지한다. 구역이 사라지면 남은 허용 영역으로 초점을 복구하며 설정 밖의 초점은 가져오지 않는다.

좁은 화면에서는 공개 키 행마다 열 이름과 폐기 대상을 확인한다. 폐기 확인을 취소하면 해당 버튼으로 초점이 돌아와야 한다.

Common `docs/standards/admin-console.md` AC-12·17에 따라 역할 응답이 잘못되면 쓰기를 잠그고 안내한다. 조회 재시도는 저장·삭제·점검을 재실행하지 않는다. 실행 권한은 서버에서 다시 확인한다.
