## 2026-12-17 — 공용 설정 구역·관리자 메뉴·기준 역할 채택(Common UI 1.5.0·Python 1.7.0)

- 설정 화면을 공용 `@kor-travel/ui/settings`로 옮겼다. 공개 API 키는 `PublicApiKeyPanel`(라벨 80자, 생성·폐기 필요 역할 안내, 관리 역할이 없는 세션은 생성·폐기 비활성), 로그인 기록은 로그인·로그아웃 감사 기록을 합쳐 `AuthEventTable`로 정규화(거부·실패 → `실패`), RustFS 비밀 키는 `SecretField`와 `SettingsSection` 저장 막대(zod 검증·연결 테스트 유지)로 바꿨다. VWorld 키는 현재 탭 전용이라 Geo 폼을 구역 안에 그대로 둔다.
- 원문이 떠 있는 키를 폐기하면(issue #515) 어댑터가 패널을 다시 만들어 원문을 지우고 결과 안내로 포커스를 옮긴다. 공용 패널에는 원문을 밖에서 지우는 수단이 없다.
- 메뉴를 `buildAdminMenu`로 만든다: 홈 → 데이터 관리(정합성 검증) → 수집 파이프라인 → 모니터링(+테이블 통계) → 앱 확장 칸 → 시스템(파일 관리·백업·설정, 끝에 조회·진단 점검 화면). 메뉴 라벨은 한국어(`백업`, `지오코딩 점검` 등)이고 화면 제목은 유지했다. rail은 `railTone="brand"`이며 하단에 `AdminIdentity`(사용자 이름·역할 라벨)를 로그아웃 위에 둔다.
- 역할: Geo 역할을 공통 기준 역할에 대응시켰다(`ROLE_IMPLIES`). `X-KTG-Roles`와 `KTG_ADMIN_SESSION_ROLES`에 `viewer`·`operator`·`admin`을 쓸 수 있고 대응 Geo 역할로 펼쳐 기존 가드를 그대로 통과한다. Geo 역할만 쓰는 세션의 역할 집합과 기본 세션 역할(destructive_admin 없음)은 바뀌지 않는다.
- 보안: `_admin_proxy_secret_matches`가 secret 미설정 시 항상 통과하던 것을 `KTG_ENVIRONMENT=production`에서는 거부하도록 바꿨다(AC-15). 기본은 `development`라 배포 env에 값을 넣기 전까지 운영 동작은 같다.
- RustFS 비밀 키 힌트는 `kortravelcommon.settings.SecretStatus`를 써서 12자 미만이면 만들지 않는다.
- 소유자 승인 예외(2026-12-17, kor-travel-common 기준과 다름): (1) RustFS 설정 저장과 공개 API 키 생성·폐기는 AC-12(설정·키 쓰기 = `admin`)와 달리 현재 Geo 역할 요구(`source_file_manager` 또는 `destructive_admin`, 즉 operator 상당)를 유지한다. (2) `KTG_ADMIN_SESSION_ROLES`가 없을 때의 기본 세션 역할은 AC-13(없으면 `admin`)과 달리 기존 Geo 기본값(`source_file_viewer,source_file_manager,rebuild_operator`, `destructive_admin` 없음)을 유지한다.
- 릴리스 자산(Common 제작 커밋 `ddee2322`, 카탈로그 `36d305bf`)으로 vendor tgz·lock·`common-artifacts.json`·CI common-ref를 갱신 도구로 교체하고 Python 핀을 `py-v1.7.0` 커밋으로 바꿨다.
- Python 1.7.0이 운영 동작 원장(`ops.ops_action`)에 운영자 확정 열·제약·대상 색인을 더해 `0039_ops_action_operator_resolution`(store_patch_sql 출력, 멱등)을 추가하고 현재 DDL을 다시 생성했다. 1.7.0의 새 Dagster 동작(`job.launch`·`*.reset`·`location.reload`)은 Geo 허용 목록에 넣지 않았다. 1.7.0 가림 규칙이 `*_key` 이름도 가려 시험 기대값을 바꿨다.
- 다음: Manager compose에 `KTG_ENVIRONMENT=production` 전달을 더해야 운영에서 proxy secret fail-closed가 켜진다(별도 저장소).
