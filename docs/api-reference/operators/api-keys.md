# API Keys

## 환경변수

| Provider | 환경변수 | 사용 위치 |
|----------|----------|-----------|
| vworld | `KTG_VWORLD_API_KEY` | v1/v2 geocode fallback |
| juso 검색 | `KTG_JUSO_API_KEY` | v1/v2 geocode fallback |
| juso 좌표 | `KTG_JUSO_COORD_API_KEY` | juso 검색 결과 좌표 변환 |
| epost | `KTG_EPOST_API_KEY` | 우편번호 ZIP 다운로드 |

## Provider 문서

- vworld OpenAPI: `https://www.vworld.kr/dev/v4api.do`
- juso API: `https://business.juso.go.kr`

## 운영 원칙

- 키는 관리 화면(`/admin/settings`)에서 암호화해 저장하거나 `.env`, systemd `EnvironmentFile`, vault 등 런타임 설정으로 주입한다.
  저장한 키가 먼저다. 규칙과 암호화 키 관리는 [런북](../../runbooks/stored-credentials.md)에 있다.
- Git에 평문 키를 커밋하지 않는다.
- 외부 API fallback은 로컬 DB가 `NOT_FOUND`일 때만 호출하므로, 운영 트래픽의 기본 경로는 계속 local DB다.

## 공개 REST API key

v1/v2 public endpoint는 Admin 역할과 분리된 공개 API key를 요구한다. 브라우저/VWorld 호환
클라이언트는 `key` query를, 서버 간 클라이언트는 `X-KTG-API-Key` header를 사용한다. 두 위치에
함께 보내면 값이 같아야 하고, 같은 위치에 반복한 key는 값이 같더라도 거부된다. key는 1~128자다.
header는 public endpoint 인증만 수행하며 Admin/ops 권한을 부여하지 않는다.

공개 key는 관리 화면의 설정 또는 `/v1/admin/public-api-keys`에서 발급하고 바꾸고 폐기한다. 원문은 발급 응답에서
한 번만 반환되고 DB에는 SHA-256과 끝 6자만 남는다. 폐기하지 않은 DB key가 없을 때만 `KTG_VWORLD_API_KEY`가
기본 공개 key로 동작한다. 만료된 key도 폐기하기 전에는 기본 key를 막는다.

| 항목 | 뜻 |
|---|---|
| `label` | 이름. 꼭 적는다 |
| `per_minute`, `per_day` | 분·하루(KST 자정부터) 호출 한도. 꼭 적고, 제한이 없으면 `null`이다 |
| `sites` | 브라우저에서 쓸 사이트(`https://map.example.kr`). 넣으면 그 사이트의 요청만 받고 `key` query로 보낼 수 있다. 비우면 서버용이라 header로만 받는다 |
| `expires_at` | 만료 시각. 없으면 만료하지 않는다 |

한도, 사이트, 만료가 없던 때 발급한 key는 그대로 통하고 `key` query로도 받는다.

| 응답 | 뜻 |
|---|---|
| 401 | 없는 key, 폐기했거나 만료된 key |
| 403 | 서버용 key를 `key` query로 보냄, 허용하지 않은 사이트 |
| 429 | 호출 한도를 넘음. `Retry-After` 초 뒤에 다시 보낸다 |
| 503 | key 목록을 1분 넘게 읽지 못해 확인할 수 없음 |

발급·변경·폐기는 다른 API 프로세스에도 약 5초 안에 적용된다. DB를 읽지 못하면 마지막 목록을 1분까지 쓴다. key마다 날짜와 경로별 호출 수를
`GET /v1/admin/public-api-keys/{id}/usage`로 본다. 최근 30일을 보이고 90일 동안 보관한다.

## v2 설계 참고 API

v2 schema는 Kakao Local, Naver Geocoding/Reverse, Google Geocoding/Places, VWorld OpenAPI의 표현 방식을 참고하지만, 이들을 직접 호출하지 않는다. live provider를 추가하려면 별도 task/ADR에서 키, quota, 약관, cache TTL, source 표기 정책을 먼저 정한다.
