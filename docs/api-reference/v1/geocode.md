# v1 Geocode

## 요약

`GET /v1/address/geocode`는 vworld `getCoord`와 같은 HTTP envelope를 유지하는 주소 → 좌표 API다.

## 입력

| 필드 | 타입 | 기본값 | 설명 |
|------|------|--------|------|
| `address` | string | 필수 | 검색할 도로명 또는 지번 주소 |
| `type` | `road` 또는 `parcel` | `road` | 주소 유형. 입력은 대소문자를 구분하지 않는다. |
| `crs` | string | `EPSG:4326` | 출력 좌표계 |
| `refine` | boolean | `true` | 정규화 주소 반환 여부 |
| `simple` | boolean | `false` | 간소 응답 후보 |
| `fallback` | `off`, `local_only`, `api` | `local_only` | 외부 API fallback 사용 여부 |
| `sig_cd` | string | 없음 | 2자리 시도 또는 5자리 시군구 hint |
| `bjd_cd` | string | 없음 | 8자리 또는 10자리 법정동 hint |

공개 API 인증은 `key` query 또는 `X-KTG-API-Key` header 중 하나가 필수다. 서버 간 호출은
URL·로그에 key가 남지 않는 header 방식을 사용한다.

## 출력

HTTP 응답 최상위는 항상 `response`다.

- `response.service.name`: `address`
- `response.service.operation`: `getCoord`
- `response.status`: `OK`, `NOT_FOUND`, `ERROR`
- `response.input.type`: `ROAD` 또는 `PARCEL`. 입력 `type`은 대소문자를 구분하지 않아 응답값(`ROAD`/`PARCEL`)을 그대로 다시 보낼 수 있다. `road`로 물은 주소를 이름이 "로"로 끝나는 법정동의 지번으로 찾았으면 `PARCEL`이다.
- `response.refined`: vworld 호환 정제 주소 구조. `refine=false` 또는 `simple=true`이면 생략된다.
- `response.result.point`: `x=lon`, `y=lat`
- `response.x_extension.source`: `local`, `api_vworld`, `api_juso`, `cache`
- `response.x_extension.bd_mgt_sn`, `rncode_full`, `bjd_cd`, `zip_no`: 로컬 또는 provider에서 얻은 보강 필드
- `response.x_extension.region_match`: 행정구역을 맞춘 방법. 지번 조회(`type=parcel`)는 `exact`, `eup_myeon_changed`(그 시군구에 없는 읍·면이라 이름이 바뀐 것으로 추정함, `confidence` 0.7 이하), `ambiguous`(같은 이름의 법정동이 둘 이상이라 정할 수 없음). 도로명 주소나 가장 비슷한 도로명의 주소가 둘 이상의 시군구에 있거나, 도로명 주소와 지번이 모두 있어도(`중구 남성로 108`) `ambiguous`다. 도로명 조회와 외부 답에는 `ambiguous`일 때만 있다.
- `response.x_extension.alternatives`: `ambiguous`일 때의 나머지 후보. 첫 답과 합쳐 10개까지이며, 10개면 더 있을 수 있다. 외부 답이 모호하면 나머지를 확인하지 않아 없다(`type`·`refined`·`point`·`confidence`·`bd_mgt_sn`·`bjd_cd` 등)

지번의 읍·면 비교와 옛 시도 이름 해석은 [v2 geocode](../v2/geocode.md#지번의-읍면)와 같다. v1의 `fallback`에는 `auto`가 없다.

`simple=true`이면 vworld와 같이 `response.input`과 `response.refined`를 생략한다. `x_extension`은 vworld 원응답에는 없는 자체 확장이므로 ADR-003/ADR-053에 따라 한 키 아래에만 유지한다.

에러는 `response.status="ERROR"`와 `response.error.level/code/text`로 반환한다. 요청 검증 에러의 대표 code는 `PARAM_REQUIRED`, `INVALID_TYPE`, `INVALID_RANGE`다.

## 예시

```bash
curl -G "http://localhost:12501/v1/address/geocode" \
  -H "X-KTG-API-Key: ${KTG_PUBLIC_API_KEY}" \
  --data-urlencode "address=서울특별시 강남구 테헤란로 152" \
  --data-urlencode "type=road" \
  --data-urlencode "fallback=api"
```

Python 라이브러리 공개 표면은 후보 목록 응답만 제공한다. vworld 호환 v1 응답이 필요하면 REST `/v1/address/geocode`를 직접 호출한다.

## Provider fallback

`fallback=api`이면 local DB가 `NOT_FOUND`일 때만 외부 provider를 호출한다. 호출 순서는 기존 ADR-019와 같이 `vworld` → `juso`다. region hint가 들어간 요청은 외부 fallback을 호출하지 않는다.
