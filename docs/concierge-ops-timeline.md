# Concierge 요청의 Geo 타임라인 연합 조회 계약 제안

이 초안은 두 서비스의 합의와 검증을 위한 문서다. 운영 경로와 인증 설정은 아직 활성화하지 않는다.
기준은 [공용 운영 콘솔 설계](https://github.com/digitie/kor-travel-common/blob/main/docs/architecture/ops-console.md)의 §9.1, §9.3, §10.1이다.

## 현재 증상과 임시 대응

Concierge에서 요청 하나가 Geo를 호출해도 타임라인에는 Concierge의 수신·호출 기록만 나온다.
Geo는 관리자 프록시 외부에서 온 요청 ID를 새로 발급하고, 서비스가 호출할 타임라인 경로도 없다.
호출 로그에 Geo가 있으면 소비자는 로컬 결과를 보존하면서 `meta.sources`에 Geo를
`unavailable`로 표시한다. 관리 프록시 권한이나 지오코딩 키로 로그를 읽지 않는다.

## 요청 ID 전달

- Concierge가 Geo의 `POST /v2/reverse` 또는 `POST /v2/regions/within-radius`를 부를 때만 적용한다.
  기존 공개 API 인증은 그대로 통과해야 한다. 별도 서명은 요청 ID를 채택할지에만 영향을 준다.
- `X-Request-ID`는 Common이 허용하는 UUID v4·v7 또는 ULID다. `X-KTG-Request-Time`은
  10자리 유닉스 시각(초), `X-KTG-Request-Signature`는 HMAC-SHA256의 소문자 16진 문자열이다.
  서명 입력은 UTF-8로 인코딩한 `concierge-v1\nPOST\n{path}\n{timestamp}\n{request_id}`다.
  경로에는 쿼리를 넣지 않으며 마지막 줄바꿈은 없다.
- 서명 키는 양쪽의 `KTG_CONCIERGE_REQUEST_ID_KEY`로 따로 배포한다. Geo는 현재 시각과 차이가
  30초 이내이고 서명이 일치할 때만 해당 ID를 채택한다. 헤더가 중복되거나 검증에 실패하면
  새 ID를 발급한다. 기존 관리자 신뢰 프록시 정책은 유지한다.

## 로컬 타임라인 조회

- Concierge 관리자 요청에서 같은 ID의 `kor-travel-geo` 아웃바운드 기록이 있을 때만
  Manager가 관리하는 고정 HTTPS 원점으로 `GET /v1/ops/timeline/{request_id}?local_only=true`를
  한 번 보낸다. 원점은 `KTC_OPS_GEO_ORIGIN`에 주입한다. 사용자 URL과 리다이렉트는 허용하지 않는다.
  Concierge에서 `local_only=true`로 받은 요청은 연합 조회하지 않는다.
- 전용 `KTG_CONCIERGE_OPS_LOGS_TOKEN`을 `X-KTG-Ops-Token`으로 보내고
  `X-KTG-Ops-Scope`는 `ops:logs`로 한정한다. 이 자격은 로컬 타임라인 GET에만 유효하며
  다른 운영 API·동작·실시간 채널 권한을 부여하지 않는다. 자격 누락·불일치는 401,
  범위 또는 로컬 제한 위반은 403, 잘못된 ID는 422로 처리한다.
- 두 비밀은 각각 독립적으로 생성한 영문·숫자·붙임표·밑줄 32자 이상의 난수다. API 키,
  관리자 인증값, 운영 콘솔 서명 키를 재사용하지 않는다. 로그 조회 자격은 API 서버에만 주입한다.
- Geo는 요청·호출·로그·동작을 시간순으로 합쳐 최대 200건의 `OpsEnvelope[OpsTimelineData]`로
  반환한다. `data.request_id`는 조회한 ID이며 각 항목의 `app`은 `geo`다. 가린 요약만 제공하고
  원문 요청, URL 쿼리, 헤더와 자격은 반환하지 않는다. 응답을 캐시하지 않는다.
- 소비자는 앱당 2초, 연합 전체 4초를 넘기지 않는다. 성공하면 시각을 보정하지 않고 병합한다.
  인증·시간 초과·응답 형식 오류 시에도 로컬 결과와 앱별 상태를 유지하며 원격 오류 본문은 버린다.

## 검증과 활성화 순서

1. 격리 환경에서 유효한 서명과 변조·만료·경로 변경을 비교하고 지오코딩 인증 경계가 유지되는지 확인한다.
2. 전용 자격으로 다른 운영 경로 접근과 재귀 조회가 차단되는지 확인한다.
3. 같은 요청 ID로 두 앱의 기록이 섞이고 다른 ID는 제외되는지 확인한다.
   Geo 응답 지연·장애·식별자 불일치 때의 부분 결과도 확인한다.
4. 별도 보안 검토와 배포 승인 후 Geo 수신부를 먼저 준비한다. 마지막에 Concierge의 조회를 켠다.
   되돌릴 때는 소비자의 조회 설정부터 해제한다.
