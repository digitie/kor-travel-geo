/**
 * 서버가 보내는 상태·종류 코드의 한국어 이름. 화면은 여기 한곳만 쓴다(UX-G5.2).
 * 모르는 코드는 숨기지 않고 그대로 보인다.
 */
const STATUS_LABELS: Readonly<Record<string, string>> = {
  // 작업·실행
  queued: "대기",
  pending: "대기",
  scheduled: "예정",
  started: "시작",
  running: "진행 중",
  ending: "끝내는 중",
  done: "완료",
  completed: "완료",
  succeeded: "성공",
  failed: "실패",
  cancelled: "취소됨",
  denied: "거부됨",
  ended: "끝남",
  // 데이터셋·릴리스
  building: "만드는 중",
  validated: "검증 완료",
  rejected: "거절됨",
  released: "배포됨",
  active: "활성",
  superseded: "교체됨",
  rolled_back: "되돌림",
  retired: "은퇴",
  // 파일·업로드
  creating: "만드는 중",
  created: "생성됨",
  uploading: "올리는 중",
  uploaded_to_temp: "임시 저장됨",
  storing_to_rustfs: "저장소에 넣는 중",
  verifying_rustfs_object: "저장소 확인 중",
  extracting: "압축 푸는 중",
  validating_structure: "구조 확인 중",
  hashing: "해시 계산 중",
  duplicate_check: "중복 확인 중",
  awaiting_registration: "등록 대기",
  not_registered: "등록 전",
  registered: "등록됨",
  quarantined: "격리됨",
  available: "사용 가능",
  deleted: "삭제됨",
  soft_deleted: "삭제 표시됨",
  hard_deleted: "영구 삭제됨",
  delete_failed: "삭제 실패",
  missing: "저장소에 없음",
  validating: "확인 중",
  // 검증 결과
  unknown: "알 수 없음",
  not_started: "시작 전",
  passed: "통과",
  skipped: "건너뜀",
  expired: "만료됨",
  registration_expired: "등록 기한 지남",
  failed_upload: "올리기 실패",
  failed_extract: "압축 풀기 실패",
  failed_structure: "구조 확인 실패",
  failed_hash: "해시 계산 실패",
  failed_rustfs_put: "저장소에 넣기 실패",
  failed_rustfs_verify: "저장소 확인 실패",
  failed_storage_state: "저장 상태 확인 실패",
  failed_register: "등록 실패",
  // 대조 결과
  open: "미해결",
  resolved: "해결됨",
  ignored: "넘김",
  // 심각도(대소문자를 가리지 않는다)
  ok: "정상",
  info: "참고",
  warn: "주의",
  warning: "주의",
  error: "오류"
};

const KIND_LABELS: Readonly<Record<string, string>> = {
  // 작업
  full_load_batch: "전체 적재",
  db_backup: "DB 백업",
  db_restore: "DB 복원",
  juso_text_load: "도로명주소 적재",
  daily_juso_delta: "주소 일일 변경분",
  juso_parcel_link_load: "관련 지번 적재",
  juso_parcel_link_delta: "관련 지번 변경분",
  roadaddr_entrance_load: "도로명주소 출입구 적재",
  sppn_makarea_load: "국가지점번호 구역 적재",
  locsum_load: "위치정보요약 적재",
  navi_load: "내비게이션용 자료 적재",
  shp_polygons_load: "구역 도형 적재",
  shp_polygons_delta: "구역 도형 변경분",
  pobox_load: "사서함 적재",
  bulk_load: "다량배달처 적재",
  mv_refresh: "조회용 표 갱신",
  consistency_check: "정합성 검증",
  source_rebuild_db: "원천으로 DB 재구성",
  // 릴리스
  full_load: "전체 적재",
  daily_delta: "일일 변경분",
  restore: "복원",
  manual_rebuild: "수동 재구성",
  rollback: "되돌리기",
  full: "전체",
  delta: "변경분",
  // 유지보수
  schema_migration: "DB 구조 변경",
  read_only: "읽기 전용",
  exclusive: "단독 사용",
  // DB 객체
  table: "표",
  materialized_view: "구체화 뷰",
  index: "인덱스",
  toast: "TOAST 표",
  // 파일 묶음
  single_file: "단일 파일",
  multi_part: "여러 파일",
  // 그 밖
  other: "기타"
};

function lookup(labels: Readonly<Record<string, string>>, value: string): string | undefined {
  const key = value.toLowerCase();
  return Object.hasOwn(labels, key) ? labels[key] : undefined;
}

/** 상태·결과·심각도 코드의 이름. */
export function statusLabel(value: string): string {
  return lookup(STATUS_LABELS, value) ?? value;
}

/** 작업·릴리스·객체 종류 코드의 이름. */
export function kindLabel(value: string): string {
  return lookup(KIND_LABELS, value) ?? value;
}
