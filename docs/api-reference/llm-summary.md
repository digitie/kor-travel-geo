# LLM Summary

## 핵심 규칙

- 모든 좌표 입력과 출력은 외부 표면에서 `(lon, lat)` 순서다. v2 후보 좌표는 `CandidateV2.point = PointV2{lon, lat}`다(ADR-060 §6). v1 vworld는 별도 호환 표면이라 내부 `Point{x, y}`(x=lon, y=lat)를 그대로 쓴다(ADR-038).
- v1은 vworld 호환 표면이다. 응답 최상위에는 자체 필드를 추가하지 않고, provider 출처와 보강 정보는 `x_extension`에 둔다.
- v2는 후보 목록 표면이다. `candidates[]`의 `address`, `point`, `bbox`, `region`, `place`, `source`, `metadata`를 보고 자체 로컬 데이터를 풍부하게 해석한다.
- Python 라이브러리의 `AsyncAddressClient.geocode()`, `reverse()`, `search()`는 후보 목록 응답만 반환한다. vworld 호환 응답은 REST `/v1/*`에서만 공개한다.
- `CandidateV2.distance_m`은 거리 기반 후보에서 정식 필드다. `metadata.distance_m`가 있더라도 클라이언트는 `distance_m`을 우선 사용한다.
- `CandidateV2.confidence`는 endpoint-local 점수다. geocode는 주소 매칭 신뢰도, reverse는 `1 - distance_m / radius_m`, search는 검색 score를 의미하므로 endpoint 사이에서 단순 비교하지 않는다.
- `CandidateV2.match_kind`의 published 값은 `road`·`parcel`·`keyword`·`region`·`sppn`·`poi`, `point_precision`은 `centroid`·`grid_cell`이다(emit되는 값만; `detail`/`exact`/`interpolated`/`approximate`는 예약 — ADR-060 §2). 국가지점번호 후보는 10m cell 좌표라 `grid_cell`이다. 값이 없는 선택 필드는 REST 응답에서 생략된다(`null` 아님).
- `/v2/geocode`의 `include_geometry=true`는 기존 `CandidateV2.point`를 도형으로 대체하지 않는다. 응답은 `point + geometry` 구조이며, `geometry.kind`는 `building`, `region`, `road` 중 하나다.
- `sig_cd`는 2자리 시도 또는 5자리 시군구, `bjd_cd`는 8자리 prefix 또는 10자리 법정동 코드다.
- `/v2/geocode`의 `fallback` 기본값은 `auto`다. 옛 시도 이름(강원도·전라북도·전라남도·광주광역시 등) 주소를 로컬에서 찾지 못했을 때만 VWorld에 묻는다. `external_lookup.status="unavailable"`이면 `NOT_FOUND`를 확정으로 저장하지 않는다. 외부 호출을 막으려면 `none`, 항상 쓰려면 `api`다.
- `/v2/geocode`의 `ambiguous=true`는 지번의 법정동, 도로명 주소의 시군구, 행정구역 이름의 위치를 하나로 정하지 못했거나, 외부 답의 지역이 여러 곳 가운데 하나일 수 있다는 뜻이다. 후보가 하나여도 `true`일 수 있다. 후보가 10개면 더 있을 수 있다. 첫 후보를 정답으로 쓰지 말고 시도와 시군구를 더해 다시 묻는다.
- `/v2/dataset/version`·`/v2/dataset/history`의 소비자 데이터 비교는 `data_token` 동등성으로만 한다.
  지문이 없으면 판정 불가이며 `version_token`은 관측용이다. 불투명 토큰을 파싱·정렬하지 않는다.
  저장된 토큰이 없던 소비자가 처음 받은 `data_token`은 기준선으로 저장만 한다(재해석은 저장값과 새 값이 둘 다 있고 다를 때만, 2026-10-15).
  이 두 endpoint는 REST 전용이고, 네 후보 조회 응답의 선택 `dataset`도 같은 지문을 제공한다.

## 엔드포인트

| API | 메서드/경로 | 입력 핵심 | 출력 핵심 |
|-----|-------------|-----------|-----------|
| v1 geocode | `GET /v1/address/geocode` | `address`, `type`, `fallback`, `sig_cd`, `bjd_cd` | `status`, `refined`, `result.point`, `x_extension` |
| v1 reverse | `GET /v1/address/reverse` | `x`, `y`, `type`, `radius_m`, `sig_cd`, `bjd_cd` | `result[]` |
| v1 search | `GET /v1/address/search` | `query`, `type`, `page`, `size`, `sig_cd`, `bjd_cd` | `result[]`, `total` |
| v2 geocode | `POST /v2/geocode` | `query` 또는 `road_address`/`jibun_address`/`keyword`, `bbox`, `fallback`, `include_geometry` | `candidates[]`, 선택 `geometry`·`dataset` |
| v2 reverse | `POST /v2/reverse` | `lon`, `lat`, `radius_m`, `include_zipcode` | `candidates[]`, 선택 `dataset` |
| v2 search | `POST /v2/search` | `query`, `type`, `category_group_code`, `bbox` | `candidates[]`, `total`, 선택 `dataset` |
| v2 dataset version | `POST /v2/dataset/version` | `known_version`(선택) | `available`, `changed`, `known_version_found`, `current`(`version_token`/선택 `data_token`/`activated_at`/`change_type`/`reference_months`) |
| v2 dataset history | `POST /v2/dataset/history` | `since_version`, `limit`, `cursor`(모두 선택) | `since_found`, `entries[]`(선택 `data_token`), `next_cursor` |
| v2 regions within radius | `POST /v2/regions/within-radius` | `lon`, `lat`, `radius_km`, `levels` | `center`, `sido[]`/`sigungu[]`/`emd[]`, 선택 `dataset` |

## Source 출처

- `local`: PostGIS 로컬 DB.
- `vworld`: `fallback="api"` 또는 `"auto"`의 답이 vworld에서 온 경우.
- `juso`: 기존 v1 `fallback="api"`가 juso에서 온 경우.
- v1 내부 캐시 결과는 v2에서 별도 source로 공개하지 않고 `local`로 접는다.

Kakao/Naver/Google은 live provider로 호출하지 않는다. v2는 이들 API의 좋은 schema 스타일을 참고한 `kor-travel-geo` 자체 API다. 향후 live adapter를 추가하면 source enum 확장은 별도 task/ADR에서 약관, 캐시, quota, 출처 표기 정책과 함께 결정한다.

## 선택 기준

- 기존 vworld 호환 소비자와 과거 HTTP 스크립트는 REST v1을 사용한다.
- Python 라이브러리 사용자, 신규 애플리케이션, provider 비교, C1~C10 분석 UI처럼 후보별 출처와 metadata가 중요한 화면은 후보 목록 표면을 사용한다.
- 외부 provider live 비교가 꼭 필요하면 별도 task/ADR에서 약관, 캐시, quota, 출처 표기 정책을 먼저 정해야 한다.


## v2 데이터셋 지문

`/v2/dataset/version`의 `current`와 `/v2/dataset/history`의 `entries[]`는 선택 `data_token`을 제공합니다.
`/v2/geocode`, `/v2/reverse`, `/v2/search`, `/v2/regions/within-radius`의 최상위 선택 `dataset`도
`version_token`과 `data_token`을 제공합니다. 소비자 비교는 `data_token` 동등성으로만 하며 없으면 판정 불가입니다.
처음 받은 토큰(저장값 없음)은 기준선으로 저장만 하고 재해석하지 않습니다(2026-10-15 소유자 결정).
`version_token`은 관측용입니다. 운영 배포·backfill 확인은 별도입니다.
