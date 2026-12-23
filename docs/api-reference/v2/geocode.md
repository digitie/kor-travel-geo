# v2 Geocode

## 요약

`POST /v2/geocode`는 외부 API 스타일의 장점을 참고한 자체 candidate 목록을 반환하는 신규 주소 → 좌표 API다. Kakao/Naver/Google/VWorld API를 직접 wrapping하지 않는다.

## 입력

| 필드 | 타입 | 기본값 | 설명 |
|------|------|--------|------|
| `query` | string | 없음 | 통합 주소 질의. 시도·시군구·읍면동(리)을 모두 갖춘 지번 주소이고 번지가 읍면동(리) 바로 다음에 오면(예: `경기도 성남시 분당구 삼평동 681`, `서울 중구 태평로1가 31`, `서울특별시 강남구 삼성동 159 코엑스`, `서울특별시 노원구 상계동 1234 주공아파트 101동 1203호`) 그 번지로 지번 lookup하고 뒤따르는 호수·층 번호는 무시한다. 세종특별자치시는 시군구가 없으므로 시도+읍면동(리)이면 된다(`세종특별자치시 조치원읍 신흥리 123`). 그 밖에는 도로명 lookup과 도로/행정구역 후보 fallback으로 보낸다. 행정구역이 빠진 `삼평동 681`·`코엑스 123`, 읍면동 바로 다음에 번지가 없는 `… 역삼동 스타벅스 2층`·`… 상계동 1203호`, 번지 없이 동·리 이름 속 숫자만 있는 `서울특별시 관악구 신림1동`이 후자다 |
| `road_address` | string | 없음 | 도로명 주소로 강제할 때 사용 |
| `jibun_address` | string | 없음 | 지번 주소로 강제할 때 사용 |
| `keyword` | string | 없음 | 장소/키워드 후보 검색 |
| `sig_cd` | string | 없음 | 2자리 시도 또는 5자리 시군구 hint |
| `bjd_cd` | string | 없음 | 8자리 또는 10자리 법정동 hint |
| `bbox` | object | 없음 | `min_lon`, `min_lat`, `max_lon`, `max_lat`로 표현하는 EPSG:4326 비교 범위. 1차 구현은 입력과 응답 schema를 보존하고, 엄격한 공간 필터는 후속으로 확장한다. |
| `limit` | integer | `10` | 최대 후보 수 |
| `fallback` | `none`, `auto`, `api` | `auto` | 외부 조회 방법. 아래 「외부 조회」 참고 |
| `include_geometry` | boolean | `false` | 기존 `point`를 유지하면서 후보 도형을 `geometry`/`bbox`로 함께 반환할지 여부 |

`query`, `road_address`, `jibun_address`, `keyword` 중 하나는 반드시 필요하다.

## 응답 데이터셋 지문

최상위 선택 필드 `dataset`은 이 응답을 만든 로컬 데이터셋의 `version_token`과 `data_token`을 제공합니다.
활성 릴리스가 없거나 스탬프를 읽지 못하면 `dataset`이 생략되며 지문이 없으면 `data_token`이 생략됩니다.
외부 출처 후보가 섞여도 로컬 데이터셋 기준입니다. 소비자는 `data_token` 동등성으로만 비교하고,
없으면 판정 불가로 처리합니다. `version_token`은 관측용이며 다른 릴리스라도 데이터는 같을 수 있습니다.
운영 반영과 기존 활성 릴리스 backfill 여부는 별도 확인합니다.

```json
{"dataset":{"version_token":"dv1-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","data_token":"dd1-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}}
```

## 출력

`candidates`는 0개 이상이다. local primary 후보가 있고 입력이 정규화된 exact 주소와 다르면 보조 road geometry 후보가 같은 tuple 뒤쪽에 병합될 수 있다(지번 lookup 결과에는 붙이지 않는다). 중복 후보는 먼저 나온 후보를 유지하는 방식으로 제거한 뒤 `limit`을 적용한다.

```json
{
  "status": "OK",
  "query_id": "...",
  "input": {"query": "테헤란로 152"},
  "candidates": [
    {
      "confidence": 0.97,
      "match_kind": "road",
      "source": "local",
      "point": {"lon": 127.036, "lat": 37.501},
      "address": {
        "type": "road",
        "full": "서울특별시 강남구 테헤란로 152",
        "road_name_code": "116803122001",
        "postal_code": "06236"
      },
      "region": {"sig_cd": "11680", "bjd_cd": "1168010100"}
    }
  ]
}
```

## 후보 해석

- `match_kind`: `road`, `parcel`, `keyword`, `region`, `sppn`, `poi` (published enum = emit되는 값만; `detail`은 예약값 — `conventions.md` §2).
- `source`: `local`, `vworld`, `juso`. `vworld`는 `fallback="auto"`(옛 시도 이름 주소)와 `"api"`, `juso`는 `"api"`에서만 나온다.
- `metadata.region_match`: 행정구역을 맞춘 방법. 지번 조회는 `exact`, `eup_myeon_changed`, `ambiguous` 가운데 하나다(아래 「지번의 읍·면」). 도로명 조회와 외부 답에는 정할 수 없을 때(`ambiguous`)만 있다.
- `point`: 후보 좌표 `{lon, lat}`(`PointV2`). v1 vworld의 `{x, y}`와 분리(ADR-060 §6).
- 선택 필드(`distance_m`/`point_precision`/`bbox`/`geometry`)는 값이 없으면 **REST 응답에서 생략**된다(`response_model_exclude_none=True` — `null` 아님). `distance_m`은 거리 기준점이 있을 때만, geocode 단일 변환에선 보통 생략된다.
- `point_precision`: 좌표 정밀도. published 값은 `centroid`·`grid_cell`(emit되는 값만; `exact`/`interpolated`/`approximate`는 예약 — §2). 현재 local geocode는 국가지점번호 10m cell 좌표에 `grid_cell`을 채운다.
- `confidence`: endpoint-local 점수다. geocode는 v1 매칭 신뢰도, reverse는 검색 반경 대비 거리 기반 점수, search는 검색 score를 뜻한다. 서로 다른 endpoint의 `confidence`를 그대로 비교하지 않는다.
- `bbox`: Google-style viewport/bounds 표현을 참고한 후보 범위 필드다. `include_geometry=true`일 때 후보 도형의 EPSG:4326 범위를 담는다.
- `geometry`: `include_geometry=true`일 때만 채우는 GeoJSON geometry다. `kind`는 `building`, `region`, `road` 중 하나이고, `source_table`은 `tl_spbd_buld_polygon`, `tl_scco_*`, `tl_sprd_manage` 같은 로컬 도형 원천을 가리킨다.
- `metadata`: 로컬 DB 또는 기존 v1 fallback에서 온 보조 필드다. 안정 공개 필드로 의존하기 전에는 문서화가 필요하다.

상세번호 없이 행정구역까지만 입력한 경우에도 같은 endpoint가 후보를 반환한다. 예를 들어 `road_address="수지구"`는 내부적으로 `district` 검색 후보로 승격되며, `match_kind="region"`인 `용인시 수지구` 후보와 대표점 좌표를 반환한다. 대표점은 행정구역 polygon의 `ST_PointOnSurface`를 사용한다.

행정구역 이름만 적으면 이름이 통째로 맞는 구역을 부분 일치보다 먼저 준다.

| 순서 | 맞는 방법 | `confidence` | 예 |
|---|---|---|---|
| 1 | 전체 이름 | 1.0 | `경기도 광주시` |
| 2 | 그 구역의 이름 | 0.98 | `강남구`, `신흥리` |
| 3 | 낱말 경계에서 시작하는 뒷부분 | 0.95 | `수지구` → `용인시 수지구` |
| 4 | 시도의 줄임말 | 0.85 | `부산`, `충북` |
| 5 | 접미사만 뺀 시군구 | 0.85 | `강남`, `수원` |
| 6 | 접미사만 뺀 읍·면·동·리(`문래동1가`는 `문래동`과 `문래`) | 0.85 | `대관령`, `문래` |
| 7 | 이름의 일부 | 0.85 | `평창군 대관` |

가장 앞선 순서에 구역이 둘 이상이면 최상위 `ambiguous`가 `true`이고 후보의 `confidence`는 0.5를 넘지 않는다(예: `신흥리`, `중구`, `고성`). 이 판정은 찾은 구역 전체로 하므로 `limit`에 따라 바뀌지 않는다. 한 구역과 그 안의 구역이 함께 맞으면 넓은 구역 하나로 본다. 적힌 그대로 하나도 찾지 못하면 맨 앞의 시도 줄임말을 전체 이름으로 바꿔 한 번 더 찾고, 같은 규칙으로 정한다(`서울 중구`, `충북 청주시`). 다음은 순서와 다르게 정한다.

- `광주`는 옛 광주광역시와 경기도 광주시가 모두 가능하므로 모호하다.
- `안동`처럼 동·리의 이름이면서 접미사만 뺀 시군구 이름이기도 하면 모호하고, 시군구가 첫 후보다. `일산동`(원주시 일산동, 고양시 일산동구)처럼 시 아래의 구이면 동이 첫 후보다.
- 일반구가 있는 시(수원·성남·안양·부천·안산·고양·용인·화성·청주·천안·전주·포항·창원)는 시 자체의 구역이 없고 구만 있다. 시 이름만 적으면(`수원`, `수원시`) 언제나 모호하다. 구까지 적는다.

`include_geometry=true`를 주면 `point`가 도형으로 대체되지 않는다. 응답은 항상 `point + geometry` 구조다. 예를 들어 `성복동`은 행정구역 대표점과 행정구역 `MultiPolygon`, `성복1로`는 도로 대표점과 도로 `MultiLineString`, `성복1로 35`는 기존 주소 대표점 또는 출입구점과 건물 `MultiPolygon`을 함께 반환한다.

## 지번의 읍·면

한 시군구에 같은 이름의 리가 둘 이상일 수 있다(2026-12 운영 자료: 94개 시군구, 리 이름 286개, 같은 번지 2,260곳).

- 입력에 읍·면이 있으면 그 읍·면의 번지만 준다. 그 읍·면에 번지가 없으면 다른 읍·면의 답으로 바꾸지 않고 `NOT_FOUND`다.
- 읍·면이 없고 같은 이름의 법정동이 둘 이상이면 최상위 `ambiguous`가 `true`다. 찾은 후보를 모두 주고 `confidence`는 0.5를 넘지 않는다. 번지가 한쪽에만 있어도 어느 쪽인지 알 수 없으므로 모호하다고 본다. 첫 후보를 정답으로 쓰지 말고 읍·면을 더해 다시 묻거나 `bjd_cd`를 함께 준다.
- 지금은 없는 이름이면 먼저 [폐지된 법정동 목록](../../former-legal-dongs.md)에서 지금 법정동을 찾는다. 시군구, 읍·면, 동, 리의 이름이 바뀐 것을 모두 다룬다.
  - 한 곳이면 `region_match`는 `exact`이고 신뢰도를 낮추지 않는다. 예: `충주시 가금면 탑평리` → 중앙탑면, `양산시 웅상읍 용당리` → 용당동, `인천광역시 중구 운서동` → 영종구 운서동.
  - 여러 곳이면 모호하다고 알리고 모두 준다.
  - 목록에 있는 이름인데 그 법정동에 번지가 없으면 `NOT_FOUND`다. 이름만 비슷한 다른 곳으로 바꾸지 않는다.
- 목록에도 없는 읍·면이면 이름만 보고 맞는 법정동을 찾는다. 같은 시군구의 같은 이름 리, 리가 동으로 바뀐 `X동`, 같은 시도의 다른 시군구에 있는 같은 읍·면과 리를 본다.
  - 한 곳뿐이면 읍·면 이름이 바뀐 것으로 추정한다. `metadata.region_match`는 `eup_myeon_changed`, `confidence`는 0.7 이하다. 이름만으로는 잘못 적은 것과 가를 수 없으므로 확정된 위치로 쓰지 않는다. 읍·면을 잘못 적었거나 시도까지 잘못 적은 주소는 다른 곳의 답이 0.7로 나올 수 있다.
  - 면과 읍만 다르고 이름이 같으면 같은 곳으로 본다. `region_match`는 `exact`이고 신뢰도를 낮추지 않는다.
  - 둘 이상이면 모호하다고 알리고 모두 준다. 예: `충주시 삼성면 용대리 120`은 충주시 앙성면 용대리와 음성군 삼성면 용대리다. 이때는 입력과 다른 시군구의 후보가 섞일 수 있다.
  - 입력한 시군구에 맞는 리나 동이 없으면 `NOT_FOUND`다.

## 도로명 주소의 시군구

일반구가 있는 시를 구 없이 적으면(`창원시 월영로 1`) 그 시의 모든 구에서 찾는다. 한 곳이면 그 답을 주고, 여러 구에 같은 주소가 있으면 `ambiguous`가 `true`이고 모두 준다. 구만 적으면(`경기도 분당구 …`) 그 이름의 구만 본다. `부산 진구`는 부산진구로 읽는다.

지금은 없는 시군구로 적은 도로명 주소는 그 땅이 지금 속한 시군구에서 찾는다(예: `충청북도 청원군` → 청주시와 세종시, `인천광역시 중구` → 제물포구와 영종구). 옛 읍·면을 함께 적었으면 그 읍·면이 옮겨 간 곳만 본다. 두 곳 이상에 같은 주소가 있으면 `ambiguous`가 `true`이고 모두 준다. 청주시 상당구처럼 일부 동만 다른 구로 옮겼고 이름은 남은 시군구는 적힌 그대로만 찾는다.

## 외부 조회

| `fallback` | 외부에 묻는 때 |
|---|---|
| `none` | 묻지 않는다. |
| `auto`(기본) | 지금은 없는 시도 이름이 적힌 번호 있는 주소를 로컬에서 찾지 못했을 때만 VWorld에 한 번 묻는다. |
| `api` | 로컬에서 찾지 못하면 VWorld, Juso 순서로 묻는다. |

`sig_cd`나 `bjd_cd`를 함께 주면 어느 값이든 외부에 묻지 않는다.

옛 시도 이름은 강원도, 전라북도, 전라남도(전남), 광주광역시(광주)와 경상북도 군위군이다. 외부에 묻기 전에 로컬에서 새 이름으로 먼저 찾는다. 이 변환은 `fallback="none"`에도 적용한다. `경기도 광주시`와 `광주시 …`는 경기도의 시군구로 읽는다. `광주시` 뒤에 옛 광주광역시의 구(동·서·남·북·광산구)가 올 때만 광주광역시로 읽는다.

`auto`가 VWorld에 물었으면 최상위 `external_lookup`이 있다.

| `status` | 뜻 |
|---|---|
| `found` | VWorld 답을 후보로 썼다. 후보의 `source`는 `vworld`다. |
| `not_found` | VWorld에도 없거나, 답이 입력한 시도·시군구 밖이라 버렸다. |
| `unavailable` | 확인하지 못했다. `reason`은 `not_configured`, `busy`, `quota_exceeded`, `timeout`, `provider_error`다. |

외부에는 입력 원문을 보내지 않는다. 파싱한 시도·시군구·읍면동·리, 도로명과 번호만으로 만든 주소를 보낸다. 동·호수, 주소 뒤에 붙은 이름과 전화번호, 괄호 안의 글은 빠진다. 주소 자리에 온 말은 동 이름과 가를 수 없어 나갈 수 있다. 도로명 주소에는 읍·면만 넣는다. 시군구, 읍·면·동, (읍·면이면) 리 가운데 하나라도 없는 지번과 장소 이름은 `auto`와 `api` 모두 외부에 묻지 않는다. 지금 이름에도 폐지된 법정동 목록에도 없는 행정구역이 적힌 주소도 묻지 않는다. 묻지 않은 `auto` 응답에는 `external_lookup`이 없다.

시도나 시군구를 적지 않아 입력이 가리키는 구역이 여러 곳이면 외부 답은 그중 하나일 뿐이다. 이때 최상위 `ambiguous`가 `true`이고 `confidence`는 0.5를 넘지 않는다. 후보는 하나이고, 나머지 구역은 확인하지 않았다.

VWorld 답의 번호(지번은 산 여부·본번·부번, 도로명은 도로명과 건물번호)가 입력과 다르거나 없으면 `auto`와 `api` 모두 버린다. 입력에 적은 시도·시군구·읍·면·법정동·리도 둘 다 비교한다. Juso 답도 같은 기준으로 비교한다. 입력이나 공급자 자료가 바뀌기 전의 이름을 쓰면(전라남도, 인천 중구 → 영종구, 가금면 → 중앙탑면) 폐지된 법정동 목록으로 같은 곳인지 본다. 이때 후보의 이름과 코드는 공급자가 준 그대로다. 읍·면이 동으로 바뀐 도로명 주소는 답에 읍·면이 없어도 받는다. 목록으로 확인되지 않는 다른 읍·면의 답은 버린다. VWorld는 지하 건물번호를 다른 번호로 답하므로 지하 주소는 `auto`에서 `not_found`가 된다.

`external_lookup.status="unavailable"`이면 `status="NOT_FOUND"`는 주소가 없다는 뜻이 아니다. 소비자는 이 결과를 저장하지 말고, `retryable`이 `true`이면 나중에 다시 묻는다. 서버도 외부에 물은 응답은 결과 cache에 두지 않는다. 같은 주소를 거듭 묻지 않도록 `found`와 `not_found`만 프로세스 메모리에 5분 기억한다.

## 예시

```bash
curl -X POST "http://localhost:12501/v2/geocode" \
  -H "Content-Type: application/json" \
  -H "X-KTG-API-Key: ${KTG_PUBLIC_API_KEY}" \
  -d '{"query":"서울특별시 강남구 테헤란로 152","fallback":"api","sig_cd":"11680"}'
```

```python
async with AsyncAddressClient() as client:
    response = await client.geocode(
        query="서울특별시 강남구 테헤란로 152",
        fallback="api",
        sig_cd="11680",
        bbox={"min_lon": 127.0, "min_lat": 37.45, "max_lon": 127.08, "max_lat": 37.55},
        include_geometry=True,
    )
```
