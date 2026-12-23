# 외부 REST API 키 발급 및 사용

본 문서는 `kor-travel-geo`이 호출하거나 디버그 UI에서 사용하는 외부 API(vworld, juso, epost)의 발급 절차, 환경변수 매핑, 호출 예시, 정책을 한 자리에 모은다. 첨부 사양서 §13.3을 기준으로 정리했다.

## 한눈에

| 서비스 | 발급처 | 용도 | 환경변수 | 키 노출 위치 |
|--------|--------|------|----------|--------------|
| vworld OpenAPI | vworld.kr | 지오코딩 폴백, 통합 검색 | `KTG_VWORLD_API_KEY` | 서버측 |
| vworld WMTS | vworld.kr | 프론트엔드 디버그 지도(MapLibre) | `KTG_VWORLD_API_KEY`, `NEXT_PUBLIC_VWORLD_API_KEY` | 브라우저 (도메인/IP 제한이 보안) |
| juso 검색 | business.juso.go.kr | 도로명/지번 주소 검색 폴백 | `KTG_JUSO_API_KEY` | 서버측 |
| juso 좌표 | business.juso.go.kr (별도 신청 가능) | 주소 → 좌표 변환 폴백 | `KTG_JUSO_COORD_API_KEY` (없으면 검색 키 재사용) | 서버측 |
| epost 우편번호 다운로드 (데이터셋 `15000302`) | data.go.kr (공공데이터포털) | 사서함·다량배달처 ZIP 분기 1회 적재(ADR-009) | `KTG_EPOST_API_KEY` | 서버측 (로더 cron) |

위 네 서버측 키는 관리 화면에서 저장한 값을 먼저 쓰고 없으면 환경 변수를 쓴다. 저장한 값은 `ops.provider_keys`에 암호문으로
있고, 읽지 못하면 환경 변수로 대신하지 않는다. 외부에 묻기 직전에만 30초마다 한 번 확인한다
(`infra/provider_keys.py`, [런북](../runbooks/stored-credentials.md)). 지도 키와 공개 API 기본 키는 환경 변수만 쓴다.

모든 백엔드 키는 `Settings`에서 `SecretStr`로 저장되어 로그·예외 메시지에 노출되지 않는다. 운영에서는 `.env` 권한 600 또는 systemd `EnvironmentFile`, 그것도 안 되면 vault(HashiCorp Vault / sops / age) 사용. Git에 평문으로 커밋 금지 — `pre-commit`에 `detect-secrets` 또는 `gitleaks` 추가 권장.

## `kor-travel-geo` 공개 REST API key

`/v1/address/*`와 `/v2/*` 공개 REST API는 외부/비신뢰 클라이언트에 공개 API key를 요구한다.
브라우저와 VWorld 호환 클라이언트는 query parameter `key`, 서버 간 호출은
`X-KTG-API-Key` header를 사용한다. 두 위치를 함께 보내면 값이 정확히 같아야 하며, 다르면
요청을 거부한다. 이 header는 public endpoint 인증에만 쓰이고 Admin API 역할을 부여하지 않는다.
관리 화면 `/admin/settings`에서 발급하면 DB에는 SHA-256만 저장되고 원문은 발급 직후 한 번만
반환된다. 폐기하지 않은 DB key가 하나라도 있으면 DB key만 유효하고, 없으면 `KTG_VWORLD_API_KEY`가 기본 key로
쓰인다. API는 key 목록을 메모리에 두고 5초마다 다시 읽으므로 주소 조회마다 DB에 묻지 않는다. 한도, 허용 사이트,
만료는 [API key](../api-reference/operators/api-keys.md#공개-rest-api-key)에 있다. Admin API와 같은 trusted
proxy identity가 확인된 요청은 로컬 운영 UI 호출로 보고 공개 API key 검증을 우회한다.

## vworld OpenAPI

- **발급처**: https://www.vworld.kr/dev/v4api.do
- **절차**: 회원가입 → 마이페이지 → 오픈API 인증키 신청 → 사용 API(주소·검색·WMS 등) 체크 → 사용 URL(Referer/IP) 등록 → 즉시 발급. 인증키 1개에 도메인 최대 5개.
- **분리 권장**: 로컬 개발(`localhost`), 스테이징, 운영을 별도 키로 분리. 한도 침범 시 영향 격리.
- **쿼터**: 일/월 호출 한도. 콘솔에서 확인. 폴백 용도면 충분.
- **주의**: REST 호출은 등록된 Referer/IP만 통과. 서버측 호출 시에도 등록 도메인을 Referer 헤더로 명시하거나 IP 등록 옵션 사용.

### 호출 예 (httpx async)

```python
import httpx
from kortravelgeo.settings import get_settings

settings = get_settings()
async with httpx.AsyncClient(timeout=5.0) as cx:
    r = await cx.get(settings.vworld_url, params={
        "service": "address",
        "request": "getcoord",
        "version": "2.0",
        "crs":     "epsg:4326",
        "address": "서울특별시 강남구 테헤란로 152",
        "type":    "road",
        "format":  "json",
        "errorformat": "json",
        "key":     settings.vworld_api_key.get_secret_value(),
    }, headers={"Referer": "https://kor-travel-geo.your-domain.local"})
    data = r.json()
    # response.status: 'OK' / 'NOT_FOUND' / 'ERROR'
```

## vworld WMTS + MapLibre (프론트엔드)

`kor-travel-geo-ui`의 지도는 Kakao Maps SDK가 아니라 MapLibre GL JS + VWorld WMTS를 사용한다. 지도 타일은 브라우저에서 직접 호출되므로 `/api/runtime-config`가 반환한 키가 브라우저에 노출된다. runtime config는 Python API `.env`의 `KTG_VWORLD_API_KEY`를 우선 사용하고, 이 값이 없을 때 `NEXT_PUBLIC_VWORLD_API_KEY`를 사용한다. 저장소 문서·예시에는 실제 키를 쓰지 않는다. UI는 `/admin/settings`에서 브라우저 localStorage override를 저장·수정할 수 있다.

- **발급처**: 서버측 vworld OpenAPI 키와 동일하게 https://www.vworld.kr/dev/v4api.do
- **키 소스**: 로컬 개발에서는 Python API `.env`의 `KTG_VWORLD_API_KEY`를 UI 지도에도 재사용한다. 운영에서 백엔드 fallback 키와 브라우저 WMTS 키를 분리해야 하면 `KTG_VWORLD_API_KEY`를 서버 프로세스 환경에서 빼고 `NEXT_PUBLIC_VWORLD_API_KEY`만 제공한다. 로컬 개발용 키에는 `localhost:12505`, `127.0.0.1:12505`, WSL e2e에 쓰는 내부 IP와 포트 조합을 등록한다.
- **사용 레이어**: 기본은 `Base`. 필요하면 `gray`, `midnight`, `Hybrid`, `Satellite`를 `CoordinateMap.layerType`으로 선택한다.
- **타일 URL 규칙**: `https://api.vworld.kr/req/wmts/1.0.0/{key}/{layer}/{z}/{y}/{x}.{ext}`. `Base`/`gray`/`midnight`/`Hybrid`는 `png`, `Satellite`는 `jpeg`. UI option 이름 `gray`는 VWorld WMTS 요청에서는 `white` layer로 변환한다.
- **zoom 한계**: `Base`/`gray`/`midnight`는 z19까지, `Hybrid`/`Satellite`는 z18까지만 요청한다. 상한을 넘긴 tile 404는 운영 장애로 보지 않고 MapLibre 컴포넌트에서 transient error로 다룬다.
- **attribution**: MapLibre raster source의 attribution은 `공간정보 오픈플랫폼 브이월드`로 표기한다. 운영자는 VWorld 최신 이용약관에서 요구 표기가 바뀌었는지 배포 전 확인한다.
- **소스 코드 위치**: `kor-travel-geo-ui/lib/vworld.ts`는 `maplibre-vworld-react` web package source를 재수출하고, `components/vworld/LazyCoordinateMap.tsx`가 Next.js dynamic import, `components/vworld/CoordinateMap.tsx`가 click/marker/key-missing 안내/error 처리를 담당한다.
- **CSP 주의**: 현재 UI는 CSP를 강제하지 않지만, 향후 도입하면 `connect-src`와 `img-src`에 `https://api.vworld.kr`를 반드시 포함한다.
- **키 제한·회전**: runtime config가 반환한 VWorld 키는 타일 URL path에 노출된다. 도메인/referrer 제한이 WMTS에 실제 적용되는지 VWorld 콘솔과 운영 환경에서 확인하고, 의심 노출 또는 제한 미적용이 확인되면 키를 회수·재발급한다.

### `digitie/maplibre-vworld-react`와의 관계

디버그 UI는 GitHub `digitie/maplibre-vworld-react`를 실제 package dependency로 사용한다. 현재 `kor-travel-geo-ui`는 `maplibre-vworld-react`를 `https://github.com/digitie/maplibre-vworld-react/archive/a7cb0f8f41ec00b44b1d106664506730b87033bd.tar.gz`로 고정한다. 2026-06-18 기준 npm registry에는 아직 공개 package가 없어 GitHub tarball SHA를 유지한다. root tarball은 monorepo source를 포함하고 `packages/vworld-map-web`이 `packages/vworld-map-core`를 bare import하므로 TypeScript, Vitest, Next.js webpack, Next.js 16 Turbopack alias를 함께 유지한다. 최신 redaction helper 이름은 `redactVWorldUrl()`이며 UI 내부도 upstream 이름을 사용한다.

`CoordinateMap`은 upstream `VWorldMapView`/`Marker`/hook을 감싸는 domain wrapper로 전환했다. 현재 디버그 UI는 지도 표시 외에 click callback, key 미설정 안내, transient tile error redaction/overlay, marker·camera 갱신, SSR-safe dynamic wrapper를 보장해야 한다. 범용 지도 primitive와 helper는 upstream API로 맞추되, geocode/reverse 입력 연결, API 응답 overlay, 정합성/성능/적재 상태 표시, 이 프로젝트 안내 문구와 임계치는 `kor-travel-geo-ui` domain wrapper에 남긴다. MapLibre를 대체하는 별도 지도 fallback 구현은 두지 않는다.

문제 발생 시 원칙:

- `maplibre-vworld-react`의 `exports`, source subpath, type declaration, CSS import 누락으로 생기는 build 실패는 별도 upstream task/PR로 분리한다.
- VWorld layer helper, MapLibre marker/click, CSS import, React/Next.js 타입 호환성처럼 재사용 가능한 문제는 `kor-travel-geo-ui` 전용 workaround에 묻지 않는다.
- 주소 지오코딩 디버그 화면과 운영 콘솔에만 필요한 상태 연결, overlay, 안내 문구, 임계치는 이 저장소에서 구현한다.
- `kor-travel-geo-ui`에서 upstream SHA를 바꿀 때는 `npm ci` 직후 `lint`, `type-check`, `test`, `build`를 모두 확인한다.
- 후속 PR에서는 click callback, marker 제어, tile error hook, key-missing surface, SSR-safe 사용 방식 중 범용화 가능한 부분을 `maplibre-vworld-react`에 맞추고, 프로젝트 특화 부분은 wrapper 경계로 남긴다.

## juso (도로명주소 안내시스템)

- **발급처**: https://business.juso.go.kr (사업자 신청 권장). 일반 무료는 https://www.juso.go.kr/addrlink/devAddrLinkRequestWrite.do
- **절차**: 회원가입 → API 신청서(이용 형태·사용 도메인) → 보통 1영업일 이내 승인 → 마이페이지에서 키. 도메인 추가는 재제출.
- **두 가지 API**:
  - 도로명주소 검색 — 무료 즉시 사용
  - 좌표 제공 — 별도 승인 필요한 경우. `Settings.juso_coord_api_key`를 분리해 둔 이유. 비워두면 검색 키 재사용.
- **쿼터**: 일반 키 약 30,000회/일. 사업자 키는 신청 시 상향 가능. 검색과 좌표 변환 쿼터 분리.

### 호출 예

```python
# 도로명주소 검색
async with httpx.AsyncClient() as cx:
    r = await cx.get(settings.juso_search_url, params={
        "confmKey":     settings.juso_api_key.get_secret_value(),
        "currentPage":  1,
        "countPerPage": 10,
        "keyword":      "테헤란로 152",
        "resultType":   "json",
    })
    items = r.json()["results"]["juso"]
    # items[].roadAddr, items[].jibunAddr, items[].bdMgtSn, items[].admCd, items[].rnMgtSn, ...

# 좌표 변환 (검색에서 받은 admCd, rnMgtSn, udrtYn, buldMnnm, buldSlno 필요)
async with httpx.AsyncClient() as cx:
    r = await cx.get(settings.juso_coord_url, params={
        "confmKey":  (settings.juso_coord_api_key or settings.juso_api_key).get_secret_value(),
        "admCd":     "1168010100",
        "rnMgtSn":   "116803122001",
        "udrtYn":    "0",
        "buldMnnm":  152,
        "buldSlno":  0,
        "resultType": "json",
    })
```

## epost (우편번호 다운로드 OpenAPI)

- **데이터셋**: `15000302` — "과학기술정보통신부 우정사업본부_우편번호 다운로드 서비스" (https://www.data.go.kr/data/15000302/openapi.do)
- **발급처**: https://www.data.go.kr (공공데이터포털) → 활용신청 → 즉시 승인 → "개발계정 상세보기"에서 일반 인증키(Encoding/Decoding 2종).
- **인증키 형식**: Encoding된 키와 URL-Decoded 키가 함께 제공. `httpx`의 `params` 인자로 넘기면 Decoded 키를 쓰는 게 안전(httpx가 URL 인코딩 처리).
- **쿼터**: 개발계정 10,000회/일. 갱신 호출은 분기당 4종 × 1회 정도라 충분.
- **응답**: 우편번호 ZIP 파일의 다운로드 URL을 담은 XML(`fileLocplc` 노드)이 기본 형태다. 일부 환경에서는 직접 ZIP 본문이 올 수 있으므로 로더는 두 형태를 모두 허용한다. 매칭 결과를 직접 주지 않으므로 ZIP을 받아 로컬 DB에 적재한 뒤 매칭한다(ADR-009).

### `downloadKnd` 4종

| 값 | 종류 | 본 프로젝트 적재 대상 |
|----|------|----------------------|
| 1 | 전체 | `postal_pobox`, `postal_bulk_delivery`(전량 갱신 시) |
| 2 | 변경분 | 사용하지 않음 — 분기 1회 전체 갱신만 운영(ADR-009) |
| 3 | 범위주소 | (선택) 보조 우편번호 검증용 |
| 4 | 사서함주소 | `postal_pobox` 정합성 보강 |

본 프로젝트는 **분기당 1회 `downloadKnd=1`(전체)** 호출로 운영한다. 변경분(`2`)을 누적 추적하지 않는 이유는 (a) 우편번호 데이터셋이 분기 단위로도 충분히 안정적이고, (b) 전체 ZIP 적재 후 `postal_*` 테이블을 TRUNCATE → INSERT 하는 편이 변경분 머지보다 단순·안전하기 때문이다(ADR-009 후속).

### 호출 예 (다운로드)

```python
import httpx, xml.etree.ElementTree as ET

# 본 프로젝트 표준: 분기 1회, downloadKnd=1 (전체)
async def fetch_zip_url(division: int = 1) -> str:
    async with httpx.AsyncClient(timeout=15.0) as cx:
        r = await cx.get(settings.epost_download_url, params={
            "serviceKey": settings.epost_api_key.get_secret_value(),
            "downloadKnd": division,
        })
        root = ET.fromstring(r.text)
        return root.findtext(".//fileLocplc") or ""

async def download_zip(url: str, dst: str) -> None:
    async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as cx:
        async with cx.stream("GET", url) as r:
            with open(dst, "wb") as f:
                async for chunk in r.aiter_bytes(1 << 20):
                    f.write(chunk)
```

> 우편번호 ZIP 본문 인코딩은 EUC-KR과 UTF-8(BOM)이 시점에 따라 섞여 있다. 적재 전 `iconv` 또는 `chardet`으로 표준화하는 단계가 로더에 포함된다(T-017 `pobox_loader.py`, `bulk_loader.py`).

### 매칭 흐름

본 API는 실시간 우편번호 조회 API가 아니라 **ZIP 메타 다운로드 서비스**다. 우편번호 매칭은 로컬 DB로 처리한다(ADR-009).

```
[분기 cron / 수동 트리거]
  ↓
GET /downloadAreaCodeService?serviceKey=...&downloadKnd=1
  ↓
XML 응답에서 fileLocplc(ZIP URL) 추출
  ↓
ZIP 스트리밍 다운로드 → 인코딩 표준화(EUC-KR/UTF-8)
  ↓
행수·필수 컬럼·우편번호 형식·중복 sanity 검증
  ↓
postal_pobox / postal_bulk_delivery TRUNCATE → INSERT
  ↓
docs/reverse-geocoding.md §우편번호 lookup 4단계 우선순위에서 사용
```

수동 CLI 경로는 `ktgctl load epost --source <zip-or-dir>`, `ktgctl load pobox <file>`, `ktgctl load bulk <file>`이다. 세 경로 모두 `epost_validation` 검증 요약을 출력하고 실패한 파일은 COPY하지 않는다. 자세한 검증 규칙은 `docs/t120-epost-postal-validation.md`를 참조한다.

### 도입하지 않는 API

- **`15056971` (우정사업본부_우편번호 정보조회, 실시간 lookup)** — 본 프로젝트는 분기 ZIP 적재 + 로컬 DB 매칭으로 충분하다고 결정했다(ADR-009). 실시간 lookup이 필요해지는 시점에 새 ADR로 재검토.

## `.env` 예시

```bash
# .env (백엔드)
KTG_PG_DSN=postgresql+psycopg://kor_travel_geo_app:CHANGEME@127.0.0.1:11000/kor_travel_geo
KTG_LOG_FORMAT=json

# 외부 API (모두 옵션. 없으면 폴백·자동다운로드 비활성화)
KTG_VWORLD_API_KEY=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
KTG_JUSO_API_KEY=devU01TX0FVVEgyMDIxMDExNTAxNTAxMDExMTAzMDM=
KTG_JUSO_COORD_API_KEY=                # 비워두면 위 키 사용
KTG_EPOST_API_KEY=urlDecoded+ServiceKey+Value==
```

```bash
# kor-travel-geo-ui/.env.local
KTG_API_INTERNAL_URL=http://localhost:12501
NEXT_PUBLIC_API_BASE_URL=/api/proxy
# 선택 fallback. 기본은 저장소 루트 .env의 KTG_VWORLD_API_KEY
NEXT_PUBLIC_VWORLD_API_KEY=your_vworld_api_key
```

## 외부 API 호출 정책 (재시도·차단·로깅)

- **구현 위치**: `src/kortravelgeo/infra/external_api.py`. `AsyncAddressClient.geocode(..., fallback="api")`에서 내부 v1 호환 geocode 결과가 로컬 `NOT_FOUND`일 때만 호출하고, 공개 응답은 후보 schema로 투영한다. core 계층은 HTTP와 API key를 전혀 알지 않는다.
- **호출 순서**: vworld 주소 좌표 API를 먼저 시도하고, 키가 없거나 결과가 없으면 juso 검색 API + juso 좌표 API를 시도한다. 두 공급자 모두 실패하거나 키가 없으면 로컬 `NOT_FOUND` 응답을 그대로 반환한다.
- **응답 매핑**: 외부 응답은 내부적으로 `GeocodeResponse`로 변환한 뒤 Python 공개 API에서는 `CandidateV2.source`에 `vworld` 또는 `juso`로 남긴다. REST v1에서는 기존처럼 `x_extension.source`에 `api_vworld` 또는 `api_juso`를 보존한다.
- **보내는 글자**: 입력 원문은 보내지 않는다. `core/normalize.py::provider_address`가 파싱한 행정구역·도로명·번호만으로 만든 주소를 VWorld와 Juso에 보낸다. 상세주소(동·호수, 주소 뒤에 붙은 이름과 전화번호)와 괄호 안의 글은 빠진다. 보내기 전에 `GeocodeRepository.count_named_areas`가 적힌 행정구역이 지금 있거나 있었던 곳인지 본다. 어디에도 없는 이름(사람 이름 등)이면 묻지 않는다. 시군구, 읍·면·동, (읍·면이면) 리 가운데 하나라도 없는 지번과 장소 이름은 묻지 않는다.
- **HTTP client**: 공급자마다 하나를 API 기동 때 만들어 계속 쓰고 `AsyncAddressClient.close()`에서 닫는다. 만들 때 인증서 묶음을 읽느라 이벤트 루프가 80~230ms 멈추므로 호출마다 만들지 않는다.
- **재시도**: 5xx·timeout·전송 오류만 최대 3회 시도한다. 4xx(429 포함)는 즉시 실패(키 오류, 입력 오류 — 대기 상한 2초로는 쿼터 회복을 기다릴 수 없다). 대기는 Common `kortravelcommon.backoff.backoff_seconds`(0.2초부터 두 배, 상한 2초, equal jitter)로 계산한다.
- **옛 시도 이름 주소(`fallback="auto"`)**: `src/kortravelgeo/infra/former_sido_lookup.py`가 VWorld에만 한 번 묻는다. 순서는 로컬(새 시도 이름으로 변환) → VWorld → 비슷한 도로명·행정구역 후보다. 이름만 바꾸면 되는 주소는 외부 호출 없이 로컬에서 끝나고, 로컬에 없는 번지·건물만 VWorld로 간다. 재시도하지 않고 짧은 제한 시간(`KTG_VWORLD_AUTO_TIMEOUT_SECONDS`)에서 끊는다. 동시·분당·하루 호출 수에 상한이 있다(하루 상한은 `KTG_VWORLD_AUTO_DAILY_LIMIT`, 0이면 끔, 한국 시각 자정 기준). **이 상한은 프로세스별이고 메모리에만 있다.** API를 재시작하면 0부터 다시 세고, 프로세스가 둘이면 합쳐서 두 배까지 부를 수 있다. 연속 3회 실패하면(시간 초과·연결 실패·5xx와 HTTP 200으로 오는 `SYSTEM_ERROR`) 60초, 키 오류나 한도 초과 답을 받으면 10분 동안 부르지 않는다. 답의 시도·시군구·읍면·법정동·리·번호(산 여부·부번 포함)가 입력과 다르면 버린다. 옛 이름은 폐지된 법정동 목록(`docs/former-legal-dongs.md`)으로 같은 곳인지 본다. 같은 주소의 `found`·`not_found`는 5분, 1,000개까지 메모리에 기억해 다시 묻지 않는다. 결과와 이유는 `ktg_former_sido_lookups_total{status,cause}`로 센다(`cause`: `asked`·`remembered`·`timeout`·`busy`·`minute_limit`·`daily_limit`·`circuit_open`·`provider_quota`·`provider_blocked`·`provider_error`·`not_configured`). 실패는 오류로 올리지 않고 `external_lookup.status="unavailable"`로 알리며 cache에 두지 않는다. 하루 상한은 키를 함께 쓰는 지도·다른 앱 몫을 남긴 값이다. 실제 한도는 VWorld 콘솔에서 확인한다.
- **`auto`만 끄기**: `KTG_VWORLD_AUTO_DAILY_LIMIT=0`으로 두고 API 컨테이너를 다시 만든다. 로컬 이름 변환과 `fallback="api"`는 그대로 동작하고, `external_lookup.reason`은 `not_configured`가 된다. 값을 지우고 다시 만들면 기본값으로 돌아온다.
- **회로차단(`fallback="api"`, 미구현 설계)**: 같은 외부 서비스에 1분 내 5회 연속 실패하면 60초 동안 폴백 호출 차단(로컬만 응답). `httpx` + 자체 카운터 또는 `purgatory`.
- **쿼터 보호**: 일 한도의 80%에 도달하면 Prometheus 알람. 90% 초과 시 자동으로 polling 인터벌 늘리거나 폴백 비활성화.
- **로그**: 호출 1건당 한 줄 structlog — 서비스명·응답 시간·상태·응답 크기. 키 자체는 절대 로그에 남기지 않음(`SecretStr`은 repr이 `**********`).

### 재시도 패턴

```python
from kortravelcommon.backoff import backoff_seconds

for attempt in range(1, 4):
    try:
        response = await client.get(url, params=params)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        if attempt == 3 or not _retryable(exc):  # 4xx는 바로 실패
            raise
        await asyncio.sleep(backoff_seconds(attempt, base_seconds=0.2, cap_seconds=2.0))
        continue
    return response.json()
```

## 전체 도로명 주소 검색

v1 검색과 v2 /v2/search의 주소 검색은 정확한 도로명·건물명 일치를 먼저 확인한다. 완성된 도로명 주소는 기존 파서의 시도 약칭 정규화 후 행정구역·도로명·건물 본번/부번·지하 주소 구분으로 조회한다. 존재하지 않는 번호를 비슷한 다른 건물로 대체하지 않는다. 번호 없는 도로명·건물명 자동완성은 기존 문자열 검색을 사용한다.

지하 40-2는 지하 건물주소이며 40 지하1층의 지하층은 상세주소다. 올림픽로35가길 10의 도로명 내부 숫자와 서울로7017 같은 정확 건물명은 건물번호로 대체하지 않는다. 주소 검색의 마지막 페이지 이후에도 해당 검색의 전체 건수를 유지한다.
