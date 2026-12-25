# 아키텍처

본 문서는 `kor-travel-geo` 백엔드와 `kor-travel-geo-ui` 프론트엔드가 함께 구성하는 한 시스템의 큰 구조를 다룬다. 결정의 역사는 `docs/adr/`(ADR, 색인 `docs/adr/README.md`)에서 별도로 관리한다.

## 두 패키지, 한 시스템

```
┌──────────────────────────┐      HTTP (내부망)      ┌──────────────────────────┐
│  kor-travel-geo-ui              │ ──────────────────────▶ │  kor-travel-geo (FastAPI)       │
│  Next.js 16 + Tailwind   │                         │  /v1/* + /v2/*           │
│  - /debug/*              │                         │  ─────────────────────── │
│  - /admin/*              │ ◀────────────────────── │  AsyncAddressClient      │
└──────────────────────────┘   OpenAPI → TS 타입     └──────────────────────────┘
                                                                 │
                                                                 ▼
                                                     ┌──────────────────────────┐
                                                     │  PostgreSQL + PostGIS    │
                                                     │  pg_trgm · master tables │
                                                     │  + mv_geocode_target     │
                                                     └──────────────────────────┘
```

- 한 코어(`core/`) 위에 두 인터페이스(Python 라이브러리, REST API)를 노출한다. 두 인터페이스는 같은 함수를 호출하므로 동작이 갈리지 않는다.
- 프론트엔드는 자체 DB 연결을 갖지 않는다. 모든 DB 접근은 `AsyncAddressClient.engine` 하나의 SQLAlchemy 2 async engine을 통과한다 — 디버거에서 본 EXPLAIN 결과가 운영 쿼리와 같은 환경에서 평가된다.
- REST v1/v2 공개 주소 API는 외부/비신뢰 클라이언트에 브라우저/VWorld 호환 query parameter
  `key` 또는 서버 간 호출용 `X-KTG-API-Key` header를 필수로 요구한다. 이 header는 public
  endpoint 인증에만 쓰이며 Admin API 역할을 부여하지 않는다.
  Admin UI에서 생성한 공개 API key가 DB에 있으면 그 key만 유효하고, 아직 생성된 DB key가 없으면
  `KTG_VWORLD_API_KEY`가 기본 key다. trusted proxy identity가 확인된 UI 요청은 Admin API와
  같은 기준으로 key 검증을 우회한다.
- Admin UI는 계정마다 권한(관리자·운영자)을 두고 로그인으로 보호하며(ADR-076), `/v1/admin/*`는 Next.js admin proxy가 trusted
  peer와 shared secret으로 주입한 admin role header만 신뢰한다(ADR-064).

## 백엔드 계층 (`kor-travel-geo`)

| 계층 | 위치 | 의존 대상 | 의존하지 않는 것 |
|------|------|-----------|------------------|
| dto | `src/kortravelgeo/dto/` | pydantic v2 | DB, FastAPI, 파일시스템 |
| core | `src/kortravelgeo/core/` | dto, 표준 라이브러리, Protocol | SQLAlchemy, FastAPI, 파일시스템 |
| infra | `src/kortravelgeo/infra/` | core/Protocol, SQLAlchemy 2 async, GeoAlchemy 2, psycopg async | FastAPI |
| loaders | `src/kortravelgeo/loaders/` | infra(엔진만), GeoPandas, GDAL Python binding | core, api |
| client | `src/kortravelgeo/client.py` | core, infra, dto | api, cli, loaders |
| api | `src/kortravelgeo/api/` | client, dto, FastAPI | loaders (admin 라우터만 예외) |
| cli | `src/kortravelgeo/cli/` | client, loaders, typer | api |

의존 방향은 **dto → core → infra → client → api/cli** 한 방향이다. `import-linter`가 `pyproject.toml`의 `[tool.importlinter]` 계약으로 강제한다. 단 하나의 예외(`api.routers.admin → loaders`)는 적재 트리거를 admin 라우터가 직접 호출하기 때문이며 ADR에 명시한다.

T-056 이후 `core/address/`는 시군구/법정동/도로명관리번호/도로명주소관리번호 같은 순수 주소 코드 helper만 맡는다. 도로명/지번 문자열 parser는 `core/normalize.py`에 남기고, 외부 Juso fallback adapter는 `infra`에서 이 helper를 호출해 provider 파라미터를 정규화한다.

## 프론트엔드 계층 (`kor-travel-geo-ui`)

| 영역 | 선택 | 이유 |
|------|------|------|
| 프레임워크 | Next.js 16 (App Router) + TypeScript strict | RSC, 디렉토리=URL, 서버측 프록시 단순 |
| UI | Tailwind 기반 자체 primitives | 운영 콘솔에 필요한 작은 컴포넌트부터 소스 코드로 관리 |
| 폼 | controlled form + Zod helper | 초기 UI는 작은 폼 위주, Zod 스키마는 백엔드 pydantic v2와 미러 |
| 지도 | MapLibre GL JS + VWorld WMTS + GitHub `maplibre-vworld-react` | vworld 호환 검증 표면과 같은 공급자의 지도 타일 사용, 범용 VWorld/MapLibre React 기능은 `digitie/maplibre-vworld-react` 보강 가능 |
| 테이블 | TanStack React Table v8 + TanStack React Virtual | 공용 `VirtualTable`이 필터·정렬·컬럼 정의를 맡고, 대량 목록은 row windowing을 쓴다 |
| 데이터 패칭 | TanStack Query v5 | 폴링·optimistic update |
| 타입 동기 | openapi-typescript + 수동 Zod mirror | 백엔드 `openapi.json`에서 TypeScript 타입 생성, 폼 스키마는 리뷰 가능한 수동 mirror |

자세한 디렉토리 구조, 컴포넌트 설계, 페이지별 화면은 `docs/architecture/frontend-package.md`를 본다.

VWorld 지도 연동은 `kor-travel-geo-ui` 로컬 코드만의 책임으로 보지 않는다. 현재 `kor-travel-geo-ui`는 GitHub `digitie/maplibre-vworld-react` tarball commit `a7cb0f8f41ec00b44b1d106664506730b87033bd`를 사용하며, npm registry에는 아직 공개 package가 없어 HTTPS tarball SHA를 유지한다. MapLibre/VWorld 공통 컴포넌트나 패키징 문제가 발견되면 별도 upstream task/PR로 분리한다. 반대로 geocode/reverse 디버그 입력, 정합성/성능/적재 overlay, key 미설정 안내처럼 이 프로젝트에만 의미가 있는 기능은 `kor-travel-geo-ui` domain wrapper에서 구현한다. MapLibre를 대체하는 별도 지도 fallback 구현은 두지 않는다.

`kor-travel-geo-ui/components/vworld/CoordinateMap.tsx`는 upstream `VWorldMapView`/`Marker`/hook을 감싸는 domain wrapper다. click callback, marker 제어, tile error redaction, SSR-safe 사용법 같은 범용 기능은 upstream source package를 소비한다. key 미설정 안내와 layout, API 응답 overlay, 운영 콘솔 상태 연결은 이 저장소에 남긴다.

관리 UI의 표 표면은 native table 직접 구현이 아니라 `kor-travel-geo-ui/components/ui/VirtualTable.tsx` 공용 컴포넌트로 통일한다. 이 컴포넌트는 `@tanstack/react-table`로 컬럼 정의, 전역 필터, 정렬을 처리하고, `as="grid"` 모드에서는 `@tanstack/react-virtual`로 row windowing을 적용한다. 작은 목록이나 접근성상 실제 표 구조가 더 적합한 화면은 같은 컴포넌트의 `as="table"` semantic table 모드를 사용한다.

## 데이터 흐름 — 지오코딩

```
HTTP GET /v1/address/geocode?address=...&key=...
   │
   ▼
api.routers.geocode      ←  Pydantic 입력 검증
   │
   ▼
AsyncAddressClient._geocode_v1(...)
   │
   ▼
core.geocoder.geocode(repo, inp)
   │  ├ core.normalize.parse_address(...)         (순수 함수)
   │  ├ repo.lookup_by_road(...)                  (Protocol)
   │  └ (실패 시) repo.fuzzy_roads(...) → 재시도
   ▼
infra.geocode_repo.GeocodeRepository
   │  └ SQLAlchemy 2 async + raw SQL (mv_geocode_target)
   ▼
PostgreSQL + PostGIS (pg_trgm)
```

Python 공개 API의 `AsyncAddressClient.geocode()`는 위 내부 v1 호환 경로를 실행한 뒤 후보 목록 응답으로 투영한다. REST `/v1/address/geocode`만 vworld 호환 DTO를 그대로 반환한다.

## 데이터 흐름 — 쿼리 성능 벤치마크와 튜닝 (ADR-031, T-047)

```
전국 full-load 완료 DB
  ├─ row count/source_set/DB 설정 snapshot
  ├─ benchmark corpus 실행
  │   ├─ 도로명 exact / 지번 exact
  │   ├─ fuzzy geocode / 통합 search
  │   ├─ reverse nearest / reverse radius
  │   └─ zipcode / no-result / invalid
  ├─ EXPLAIN ANALYZE BUFFERS + pg_stat_statements 저장
  └─ p50/p95/p99/timeout/error/buffer report
        │
        ▼
  목표 초과 query군 분석
        │
        ├─ query rewrite / index / partial index 실험
        ├─ KNN·5179 공간 index·UNION ALL 분기 실험
        └─ 필요 시 read-only 보조 view/MV 도입
             ├─ mv_geocode_exact_key
             ├─ mv_geocode_text_search
             ├─ mv_reverse_point_5179
             └─ mv_zipcode_lookup
```

T-047의 보조 view/MV는 별도 source of truth가 아니다. master table 또는 `mv_geocode_target`에서 재생성 가능한 serving accelerator이며, API 응답 구조와 vworld 호환 계약은 그대로 유지한다. 새 보조 객체를 도입하면 refresh/swap 순서, index build time, disk size, `ANALYZE`, T-046 backup/restore 영향까지 함께 측정한다.

T-061에서 `mv_geocode_text_search`가 실제 read-only helper MV로 추가됐다. Q3 fuzzy geocode와 Q4 broad search fallback은 이 helper에서 `bd_mgt_sn` 후보를 먼저 추출한 뒤 `mv_geocode_target`에 join한다. Q4 exact preflight는 기존 target exact index를 유지하되, T-143 이후 `rn_nrm`/`buld_nm_nrm`/`sigungu_buld_nm_nrm` branch를 `UNION ALL`로 분리해 broad fallback과 독립된 plan을 탄다. T-065 이후 helper에는 내비게이션용DB `시군구용건물명` 정규화 컬럼(`sigungu_buld_nm_nrm`)도 포함되어, 지역 문맥의 건물 별칭·동명 검색 후보 recall을 보강한다. T-171 이후 fuzzy geocode 후보 추출은 helper의 `buld_mnnm`/`buld_slno`/`buld_se_cd`로 exact 조회와 같은 건물번호 계약을 유지한다.

T-142 이후 reverse nearest runtime은 `mv_geocode_target.pt_5179` KNN 후보 CTE를 먼저 타고 `distance_m <= radius_m`으로 반경을 적용한다. Reverse radius benchmark는 별도 `_RADIUS_SQL`로 `ST_DWithin` prefilter plan을 유지해 nearest와 radius-heavy surface를 분리 측정한다.

T-155 이후 psycopg server-side prepared statement threshold는 `pg_prepare_threshold` 설정으로 명시한다. 기본값은 psycopg 기본과 같은 `5`이며, SQL benchmark artifact는 run별 threshold와 `pg_prepared_statements` session-local snapshot을 남긴다. Session-local 검증은 `pool_size=1/max_overflow=0`에서 비교한다.

T-156 이후 geocode/reverse hot-key 결과 캐시는 기존 `geo_cache` 테이블을 사용한다. 대상은 local OK geocode/reverse 결과이며, external fallback, search/keyword, geometry enrich 경로는 캐시하지 않는다. Cache hit는 v1 내부 응답에서 `source="cache"`로 표시하지만 v2 공개 source는 `local`로 접는다. `refresh_mv()`가 concurrent refresh와 shadow swap 성공 후 `geo_cache`를 삭제해 적재·MV swap 뒤 stale 결과가 남지 않게 한다.

T-146 이후 적재 직후 read-mostly maintenance는 새 API 계약이 아니라 report/runbook으로 표준화한다. `loaders.postload_maintenance`는 source relation `VACUUM (ANALYZE)` opt-in, `resolve_text_geometry_links()`, `refresh_mv(strategy=...)`, `ops.table_stats_snapshots` capture, index budget/bloat warning을 같은 JSON report에 남긴다. `REINDEX CONCURRENTLY`, `CLUSTER`/물리 정렬, `pg_prewarm`은 자동 실행하지 않고 운영자 판단 또는 T-162 runtime warm 범위로 분리한다.

T-162 이후 런타임 예열은 API lifespan의 opt-in 백그라운드 작업과 수동 script로 분리한다. `loaders.runtime_warm`은 `pg_prewarm` extension과 서빙 relation 존재 여부를 먼저 확인하고, 선택적 `pg_prewarm`과 geocode exact/search text/reverse nearest/region radius 읽기 전용 probe를 상한 있는 쿼리로 실행한다. 기본값은 비활성이며, 여러 API worker가 동시에 예열을 실행하지 않도록 `RUNTIME_WARM` advisory lock을 사용한다. 재기동 직후 cold REST benchmark와 예열 후 REST benchmark는 `scripts/evaluate_t162_cold_warm_ratio.py`로 p99 비율 gate를 남긴다.

T-144 이후 v2/API 계약은 현재 성능 기준 profile을 유지한다. Geometry는 `include_geometry=false` 기본값으로 제외하고, v2 라우터는 `response_model_exclude_none=True`로 null field를 제거하며, geocode/search 후보 상한은 100으로 둔다. 새 field slim mode, geometry 분리 endpoint, detail expansion, pre-shaped response table은 즉시 도입하지 않고 T-105/T-139에서 근거가 생길 때 별도 breaking change로 다룬다. REST benchmark payload/p99 예산은 `scripts/evaluate_t144_api_contract.py`로 판정한다.

T-141부터 단발 benchmark 위에 SQL/REST workload matrix를 둔다. `steady`/`burst`/
`recovery`/`soak` phase와 workload별 concurrency를 같은 corpus로 반복 실행하고, T-163은
soak phase의 runner process RSS/CPU/`/proc/self/io` budget과 누수 판정식을
`soak_guard` artifact로 고정한다. T-164는 baseline/current `matrix-report.json`의 같은
`profile_id` p99를 비교해 입력분포 변화 회귀 gate를 만든다. PostgreSQL server 자원과
외부 REST worker 자원은 runner process guard 범위 밖이므로 운영 관측과 함께 해석한다.

## 데이터 흐름 — 적재 (full-load batch)

```
Next.js /admin/load
  ├─ 다중 파일 선택/DND
  ├─ upload set 생성 ──POST /v1/admin/uploads──────────────────────▶ local uploads/<id>/ 또는 rustfs://bucket/prefix/
  ├─ 파일 저장 ───────PUT /v1/admin/uploads/{id}/files────────────▶ local atomic rename 또는 RustFS object put
  ├─ 기존 파일 sync ──POST /v1/admin/storage/rustfs/sync-local────▶ allowlist local path → RustFS object
  ├─ prefix import ───POST /v1/admin/storage/rustfs/import-prefix──▶ RustFS object list → upload set manifest
  ├─ source set 분석 ─POST /v1/admin/load-sources/discover────────▶ SourceSetDiscovery
  ├─ 기준월 mismatch 확인 ──POST /v1/admin/load-sources/plan──────▶ SourceSetPlan
  └─ batch 등록 ─────POST /v1/admin/loads kind=full_load_batch────▶ load_jobs root
                                                                    │
                                                                    ▼
                                                     필수 source child 5종 + 선택 child 직렬 실행
                               juso_text · juso_parcel_link · locsum · navi · shp_polygons
                               (+ roadaddr_entrance · pobox · bulk)
                                                                    │
                                                                    ▼
                                                     consistency_check (C1~C10)
                                                                    │
                                                                    ▼
                                            severity_max != ERROR 이면 mv_refresh swap enqueue
```

REST 큐와 `AsyncAddressClient.submit_load("full_load_batch", ...)`는 같은 `infra.batch.batch_children()` 검증 helper를 사용한다. 잘못된 payload는 root job을 만들기 전에 `InvalidInputError(E0100)`로 거절한다.

ADR-029/T-045부터 full-load 입력은 단일 `yyyymm`이 아니라 원천별 기준월을 가진 `source_set`으로 다룬다. CLI는 기준월이 서로 다른 source set을 발견하면 사용자에게 의도한 혼합 적재인지 확인하고, API/라이브러리는 prompt 없이 `discover_load_sources()`와 `build_full_load_source_set_plan()`을 분리 제공한다. UI는 모든 파일 저장이 끝난 뒤 source set을 분석하고, 기준월이 맞지 않으면 확인 modal을 거쳐 적재를 시작한다. 새 plan은 `payloads` mapping 대신 명시 `children` 배열을 만들어 선택 원천만 batch DAG에 포함한다.

ADR-044/T-076부터 upload set 저장소는 `local` 또는 `rustfs`를 선택할 수 있다. RustFS upload set은 manifest에 `storage_uri`, object key, etag를 기록하고, source set 분석/계획 직전 `materialized` cache로 내려받아 기존 로더 경로와 같은 파일 시스템 입력처럼 다룬다. 이미 저장된 RustFS object 목록은 prefix import로 upload set manifest를 만들고, 이미 로컬에 있는 원천 파일은 allowlist 검증 뒤 RustFS로 sync할 수 있다. 보존기간 기본값은 무기한(`retention_days=0`)이며, multi-project 공유는 bucket 내부 prefix로 분리한다.

`roadaddr_entrance_load`는 T-039부터 등록된 선택 child다. direct `bd_mgt_sn + EPSG:5179` 출입구를 `tl_roadaddr_entrc`에 적재한다. T-027 최종 클린 적재 재검증 이후 MV/정합성 serving CTE는 `tl_locsum_entrc`를 먼저 쓰고, direct 출입구는 `tl_roadaddr_entrc.source_yyyymm`이 `tl_juso_text.source_yyyymm`와 같은 기준월일 때만 fallback 후보로 사용한다. 현재 로컬 자료 기준월은 direct 출입구가 `202605`, 텍스트 정본이 `202603`이라 기본 full-load 6종에는 자동 포함하지 않고, 명시 child로 적재하더라도 serving 좌표에는 승격하지 않는다.

## 데이터 흐름 — DB 백업/복원 (ADR-030, T-046)

```
Next.js /admin/backups
  ├─ 백업 설정 입력
  │   ├─ 저장 위치: 서버 allowlist 하위 경로
  │   ├─ profile: serving-ready | lean-serving | forensic
  │   └─ callback URL: allowlist host만 허용
  ├─ 백업 등록 ─────POST /v1/admin/backups───────────────────────▶ load_jobs(kind=db_backup)
  │                                                                 │
  │                                                                 ▼
  │                                                  preflight → pg_dump -Fd --jobs
  │                                                                 │
  │                                                                 ▼
  │                                             manifest/checksum/log + tar.zst archive
  │                                                                 │
  │                                                                 ▼
  │                                            ops.artifacts metadata + callback
  │                                                                 │
  └─ 진행률 조회 ───GET /v1/admin/jobs/{id}/events 또는 polling────┘
      완료 후 ─────GET /v1/admin/backups/{artifact_id}/download────▶ streaming download
```

복원 흐름:

```
Next.js /admin/backups
  ├─ artifact와 target DB 선택
  ├─ 복원 등록 ─────POST /v1/admin/restores──────────────────────▶ load_jobs(kind=db_restore)
  │                                                                 │
  │                                                                 ▼
  │                                           archive 검증 → 새 빈 DB 확인 → extract
  │                                                                 │
  │                                                                 ▼
  │                                                pg_restore -Fd --jobs → ANALYZE
  │                                                                 │
  │                                                                 ▼
  │                                          row count/smoke 검증 → callback/finalize
  └─ 진행률 조회 ───GET /v1/admin/jobs/{id}/events 또는 polling────┘
```

plain SQL/DDL dump는 대용량 운영 기본값으로 사용하지 않는다. `pg_dump -Fd`와 `pg_restore -Fd`가 병렬성을 제공하고, `tar.zst` 단일 artifact는 UI 다운로드와 외부 보관에 적합하기 때문이다. 복원은 기본적으로 새 빈 DB에만 수행하고, 현재 운영 DB를 직접 덮어쓰는 경로는 maintenance mode와 명시 확인을 요구하는 별도 위험 경로로 둔다.

T-046 구현 검증은 전국 full-load를 다시 실행하지 않고 대구광역시 부분 적재 DB로 수행한다. 백업 원본 DB는 `kor_travel_geo_t046_daegu`, 복원 target은 `kor_travel_geo_t046_daegu_restore`로 분리하고, `mv_geocode_target` row count와 대구 geocode/reverse smoke test가 복원 후에도 유지되는지 확인한다.

## 데이터 흐름 — 운영 메타데이터와 릴리스 추적 (ADR-033, T-049)

```
full-load / daily / restore / mv_refresh / benchmark
  │
  ├─ load_jobs 상태 전환
  │      └─ ops.audit_events append-only 기록
  │
  ├─ source_set + row count + schema/code version capture
  │      └─ ops.dataset_snapshots
  │
  ├─ consistency / performance / backup / export 산출물
  │      └─ ops.artifacts(checksum, retention, callback, download token hash)
  │
  ├─ table/MV/index size와 통계 capture
  │      └─ ops.table_stats_snapshots
  │
  └─ MV shadow swap 성공
         └─ ops.serving_releases(active 1건, rollback lineage)
```

`ops` 스키마는 주소 원천 데이터가 아니라 운영 제어면이다. `public`의 master table과 serving MV는 조회 source of truth이고, `ops.dataset_snapshots`와 `ops.serving_releases`는 "어떤 source of truth 상태가 운영에 노출됐는가"를 설명한다. destructive restore, schema migration, full reset은 `ops.maintenance_windows`의 active window와 typed confirmation 없이는 실행하지 않는다.

T-046의 백업 artifact, T-047의 성능 리포트, C2/C4/C6/C7 data-quality export는 모두 `ops.artifacts`로 수렴한다. 이 공통 registry를 쓰면 checksum, 보존 기간, callback, download link, 관련 job/snapshot/release를 같은 방식으로 추적할 수 있다.

T-050 5차부터 `ops.table_stats_snapshots`는 수동 capture API뿐 아니라 API lifespan의 opt-in scheduler로도 쌓을 수 있다. 기본값은 비활성이라 개발 서버가 예기치 않은 write를 만들지 않고, interval을 켜면 주기 결과가 현재 active serving release snapshot에 자동 연결된다. 여러 API worker가 동시에 깨어나도 capture transaction은 advisory lock으로 한 번만 통과한다.

## 데이터 흐름 — 일변동 적용

```
운영자/스케줄러
  ├─ CLI: ktgctl load daily-juso data/juso/daily/20260401_dailyjusukrdata.zip
  └─ API: POST /v1/admin/loads kind=daily_juso_delta
                                                                    │
                                                                    ▼
                                                     daily_juso_loader.py
                                      TH_SGCO_RNADR_MST.TXT → tl_juso_text
                                      TH_SGCO_RNADR_LNBR.TXT → tl_juso_parcel_link
                                                                    │
                                                                    ▼
                                                     load_manifest daily watermark
                                                                    │
                                                                    ▼
                                            필요 시 resolve_text_geometry_links + mv_refresh
```

일변동은 full-load batch의 기본 child가 아니다. full-load가 끝난 운영 DB에 후속으로 적용하는 별도 작업이며, 적용 후 조회 표면에 반영하려면 운영자가 `refresh mv` 또는 `mv_refresh` job을 실행한다. `MST`는 `daily_juso_delta`, `LNBR`는 `juso_parcel_link_delta`로 분리 적용한다. 이 분리는 도로명주소 정본 변경과 보조 지번 1:N 변경의 실패/재시도 단위를 분리하기 위한 것이다.

## 개발 환경 (Linux-only, WSL 포함)

모든 개발 명령은 Linux 환경에서만 실행한다(ADR-065). WSL은 허용되는 Linux 환경이며, 코드 편집, branch, commit, PR, Git, CodeGraph는 Linux shell 기준으로 수행한다. 물리 파일은 NTFS mount(`/mnt/f/...`)에 있을 수 있지만, 과거 Windows Git 포인터나 Windows native Node/npm/Python/CodeGraph 실행은 표준 경로가 아니다. 테스트와 장기 실행은 WSL ext4 테스트 미러로 복사한 뒤 수행한다.

```
/mnt/f/dev/kor-travel-geo/                         ← NTFS main repo, main 동기화와 worktree 관리
/mnt/f/dev/kor-travel-geo-codex/                   ← ChatGPT Codex worktree
/mnt/f/dev/kor-travel-geo-claude/                  ← Claude Code worktree
/mnt/f/dev/kor-travel-geo-antigravity/             ← Google Antigravity 2.0 worktree
~/dev/kor-travel-geo-<agent>-test/                 ← WSL ext4 테스트 미러, commit/push 금지
/mnt/f/dev/geodata/juso/                           ← 도로명주소 ZIP/SHP 공용 원천 (NTFS, unused/ 보존 포함)
```

- 테스트 전에는 Linux shell에서 worktree를 `rsync --delete`로 ext4 테스트 미러에 복사한다.
- ext4 테스트 미러는 실행 산출물 전용이며 Git source of truth가 아니다.
- **데이터(`data/`)는 NTFS main repo 아래에 둔다**. ext4 테스트 미러에는 심볼릭 링크 또는 절대경로로만 참조한다.
- Playwright e2e와 실제 브라우저 검증은 n150 Linux 환경에서 먼저 실행한다. n150에서 실행할 수 없을 때만 Windows Playwright를 fallback으로 사용하고 사유와 명령을 기록한다.

## 적재 ↔ 서빙은 단일 스키마 + MV로 분리한다

본 사양은 별도의 "서빙 어댑터 스키마"를 두지 않는다. 적재(`tl_spbd_*`, `tl_scco_*` 등 11개 마스터)와 서빙(`mv_geocode_target` 머티리얼라이즈드 뷰)이 **같은 DB·같은 search_path** 위에 있고, 라이브러리/REST API/디버거가 모두 `AsyncAddressClient.engine` 하나로 접근한다. 별도 `*_serving_*` 테이블을 만드는 패턴은 도입하지 않는다 — 동일 PK·동일 컬럼명에서 두 스키마가 갈라지면 회귀 시 침묵하기 쉽다. 평면화·denormalization이 필요하면 MV 또는 view로 표현하고, 컬럼명은 마스터 테이블과 일치시킨다(ADR-007 후속).

## 운영 환경

- DB: PostgreSQL 16 + PostGIS 3.4 (또는 호환 마이너 버전). `pg_trgm`, `unaccent` 확장 사용.
- 백엔드 런타임: Python 3.14, `uvicorn --workers 2 --proxy-headers` 권장. ARM 8GB 환경에서는 워커 수를 보수적으로.
- 프론트엔드: Node.js 20 LTS, Next.js 16. 사내망 또는 VPN 뒤에서만 접근 (별도 애플리케이션 인증 없음).
- 외부 노출이 필요하면 nginx/traefik의 basic auth, IP allowlist 또는 사내 SSO 게이트웨이 뒤에 둔다. 애플리케이션 코드에 인증 로직을 침투시키지 않는다(ADR-013).

## 관찰가능성

- 구조화 로그: `structlog` JSON. PR #12의 `/admin/logs`는 우선 `load_jobs.log_tail` 최근 라인을 조회하며, WebSocket tail은 후속 후보로 둔다. T-158 이후 느린 API 요청, admission overload, 느린 DB query는 기본 비활성 sampled 표본으로 `ops.slow_observability_samples`에 저장할 수 있고, 원문 SQL·파라미터·주소 문자열은 저장하지 않는다.
- 메트릭: `prometheus-client`. API `/metrics`에서 외부 API 호출 카운터, cache entries/hits/expired, 적재 작업 kind/state gauge, 적재 job/stage duration histogram, v1/v2 API 요청 total/duration/slow/in-flight/cancel, API admission wait/rejection/in-flight, SQLAlchemy DB pool gauge와 checkout timeout counter, API 레벨 DB 드라이버 오류 counter, SQL query operation/fingerprint/status별 duration histogram과 query cancel counter, persisted `pg_stat_statements` top-N gauge, 마지막 사용 가능한 백업의 시각과 백업 간격(`ktg_backup_*`, T-337)을 노출한다. scrape 자체는 DB를 조회하지 않는다(T-310): cache·적재 작업·source registry·백업·`pg_stat_statements` snapshot 같은 DB 기반 gauge는 API lifespan refresher가 `KTG_METRICS_DB_REFRESH_INTERVAL_SECONDS`(기본 60초)마다 source별 5초 상한으로 갱신하고, 실패한 source는 last-good 값을 유지한 채 `ktg_metrics_db_refresh_errors_total{source,error_type}`로만 센다(마지막 성공 시각은 `ktg_metrics_db_refresh_last_success_timestamp_seconds{source}`). cache gauge는 `geo_cache` 전수 scan 없는 통계 기반 추정치다. query fingerprint는 원문 주소와 literal을 label로 노출하지 않기 위한 저카디널리티 식별자이며, `pg_stat_statements` metric도 query 원문 대신 `rank`/`operation`/`query_fingerprint`만 label로 사용한다.
- 헬스: 규약의 경로는 `/health`, `/readyz`, `/version`이고 `/v1/healthz`와 `/v1/readyz`는 같은 답을 주는 별칭이다. `/v1/healthz`는 DB를 건드리지 않는 liveness, `/v1/readyz`는 DB probe와 SQLAlchemy pool 상태를 반영하는 readiness다. DB 불가·client 미시작·pool 포화는 `ready=false`와 503으로, pool 고부하와 서빙 MV(`mv_geocode_target`/`mv_geocode_text_search`)가 비었거나 populate되지 않은 상태(`components.serving`, T-309)는 `ready=true`/`degraded=true` + HTTP 200으로 노출한다. DB 드라이버/연결 오류는 공개 API에서 HTTP 503 + `E0500`으로 구조화하되, 연결은 됐지만 `statement_timeout`·`lock_timeout`으로 쿼리가 취소된 경우는 HTTP 504 + `E0504`로 분리하고 `KTG_PG_DSN` 힌트는 연결·인증 실패에만 준다(T-309). VWorld 호환 경로는 `SYSTEM_ERROR` envelope를 유지한다. Admission control이 활성화된 경우 `/v1/readyz`는 `components.admission`으로 scope별 utilization과 포화 상태를 노출하며, admission 포화는 HTTP 200 + `degraded=true`로 처리해 DB 장애와 구분한다.
- `kor-travel-geo-ui`는 `/api/metrics`에서 Next.js route handler duration, backend proxy upstream duration, Web Vitals를 노출한다.
- Prometheus는 애플리케이션이 직접 연결하지 않고 외부 scraper가 가져가는 pull 구조다. `kor-travel-docker-manager` 기준 관측 host 포트는 Grafana `12205`, cAdvisor `12301`, Prometheus `12401`이며 scrape target은 compose 내부 `kor-travel-geo-api:12501/metrics`, `kor-travel-geo-ui:12505/api/metrics`다. 같은 manager 기준으로 PostgreSQL은 공용 제어 평면 instance `11000`(manager ADR-45, T-308 — 옛 geo 전용 `12500`은 2026-09-28 은퇴), RustFS API/console은 `12101`/`12105`를 사용한다.
- 트레이싱: (선택) OpenTelemetry. 도입은 ADR로 별도 결정.

## 공용 운영 콘솔 채택 (kor-travel-common ops console, 2026-12-12)

> 정본은 kor-travel-common이다 — 설계 [`docs/architecture/ops-console.md`](https://github.com/digitie/kor-travel-common/blob/main/docs/architecture/ops-console.md)(accepted 2026-12-12, common PR #112),
> 결정 [ADR-022](https://github.com/digitie/kor-travel-common/blob/main/docs/adr/022-ops-live-websocket-protocol-and-fanout.md)(WS 실시간 채널·이벤트 원장·fan-out)·
> [ADR-023](https://github.com/digitie/kor-travel-common/blob/main/docs/adr/023-ops-telemetry-commonization-reopens-adr-020.md)(요청 ID·로그·호출 로그 공통화, common ADR-020 일부 대체).
> 이 절은 geo에 무엇을 뜻하는지만 요약하고 계약을 복사하지 않는다. 채택 작업은 `docs/tasks.md`의 **T-329**.

- **단계**: common P0(공용 프리미티브)가 먼저, Map·PinVi가 P1, **geo도 P1(2026-12-12 상향) — Codex 진행**, 인계 안내는 [`docs/ops-console-adoption-guide.md`](../ops-console-adoption-guide.md). 호스트 지표는 P3(Manager 외부 선행).
- **채택 화면**: 운영 개요·Dagster 카탈로그·job 상세·실행 상세·실패 알림·스케줄·센서·데이터셋 신선도·자원·실시간 지표·API 호출·로그
  (공용 관리자 셸 "운영" 묶음). geo 고유 화면(적재·백업·복원·정합성 등)은 확장 칸 `/ops/x/<section>`에 남는다.
- **대체되는 geo 자산**: `/v1/ops/dagster/{summary, runs/{id}, run-failures, runs/{id}/ack, runs/{id}/action}` → 공용 `{ops}/dagster/*`·
  `{ops}/failures`·`POST {ops}/actions`. `allowed_actions`의 문자열 목록(`force-cancel`·`reexecute`)은 객체 목록(tier·`disabled_reason`)으로,
  run 단위 실패 원장 `ops.run_failure_alerts`와 시각만 남는 ack(actor 없음)는 **서명 단위** 실패 묶음·`failure.ack`/`failure.mute` 동작으로
  바뀐다. 실패 sensor(`@run_failure_sensor` → `failure_notifier`)·옛 `/v1/ops/legacy-dagster/*` 라우터·`ops.run_failure_alerts`는 Dagster 브리지 채택 뒤 지웠다(같은 사실 두 곳 금지, alembic `0035_drop_run_failure_alerts`). 서버 `uuid5` 고정
  멱등 키는 클라이언트 `Idempotency-Key`/`action_id`로 바뀐다. `/admin/dagster` 화면(`DagsterPanel`·`DagsterEmbed`)은 공용 화면으로
  바뀐다. `CANCELLED → warn` tone은 채택 PR이 도메인 의미를 판정할 때까지 레지스트리 앱 덮어쓰기로 유지한다. 작업·업로드 진행 **SSE는 옮기지
  않는다**(설계 Q12).
- **백엔드 계약**: `{ops}` = `/v1/ops`. 공용 접미사·envelope·서명 keyset cursor, 쓰기는 `POST {ops}/actions` 하나(결과
  `accepted·unchanged·blocked·unknown·rejected`, 서버가 `allowed_actions`·확인 단계 판정).
- **WS `{ops}/live`**: 브라우저가 geo **API origin에 직접** 붙는다(Next BFF 중계 없음). 서버 `Origin` 허용 목록(관리자 화면 origin만) +
  30초 1회용 ticket(`Sec-WebSocket-Protocol`로 전달, 서버는 `kt-ops-live.v1`만 되돌림), lease 15분 뒤 `since` 재개.
- **이벤트 원장**: geo DB에 `ops_event`(transactional outbox). 도메인 쓰기와 같은 transaction에서 `emit_event`, commit 순서 `seq`,
  두 번 미루는 deferred trigger로 원장 잠금이 transaction의 마지막 잠금이다. runtime 역할은 `emit_event` EXECUTE만, 보존 24시간.
- **Dagster 브리지**: API 프로세스 중 leader 하나(전용 세션 advisory lock + epoch fencing)가 공용 Dagster webserver를 geo code location으로
  한정해 2~5초 적응형 polling하고 run·step·schedule·sensor 변화를 원장에 낸다.
- **DB 연결 예산(API 프로세스 하나, 2026-12-12)**: 서빙 pool `KTG_PG_POOL_SIZE + KTG_PG_MAX_OVERFLOW`(기본 10+5=15, 대기 1초) +
  운영 콘솔 **조회 pool** `KTG_OPS_PG_POOL_SIZE + KTG_OPS_PG_MAX_OVERFLOW`(기본 3+2=5, 대기 `KTG_OPS_PG_POOL_TIMEOUT_MS` 3초 — 넘으면
  `{ops}` 조회는 503 `OPS_DB_BUSY`; 합은 3 이상) + **기록 pool** 2+1=3(고정, 대기 1초 — 막히면 기록은 버린다) + 브리지 leader 전용 세션 1
  (NullPool, advisory lock 보유) = **평시 최대 24**(운영 몫 9). 조회 pool은 `{ops}` REST·동작과 실시간 채널(tailer·재전송 동시 2·ticket)이
  나눠 쓰고, 기록 pool은 telemetry writer(요청·호출·로그)·보존 정리·Dagster 브리지가 쓴다 — 관리 화면 폭주가 브리지·기록을 굶기지
  않게 둘을 나눴다(처음엔 엔진 셋 2+1·3+2·4+2 + leader = 15였다). 연결은 처음 쓸 때만 열고, 평소 상주는 leader 1 + 쉬는 pool 연결이다.
  **일시 추가**: hot-swap·blue-green·복원 같은 관리 작업 중에는 짧게 쓰는 엔진이 연결 1~3개를 더 연다(교체·복원 중에만).
  geo API는 uvicorn 단일 프로세스다 — 프로세스를 늘리면 위 합이 프로세스 수만큼 곱해지므로 공용 instance의 `max_connections` 예산
  (Manager 정본)과 함께 늘린다. 단위 시험 `test_ops_console_db_pools_stay_inside_the_budget`이 배선을 고정한다.
- **DB 접속 이름**: `pg_stat_activity.application_name`으로 어느 쪽 접속인지 구분한다. API `geo-api`(브리지 leader는
  `kor-travel-geo-ops-bridge`), 실행 중인 Dagster 작업 `dagster-run:<run_id 앞 8자>`, 그 밖의 Dagster 접속 `geo-dagster`,
  수집 화면의 일정 읽기와 부하 기록 `geo-collection-screen`, 백업·복원 명령 `geo-backup`. 기본 이름은 이미지의 `PGAPPNAME`이다.
- **수집 화면의 접속**: code server가 코드를 읽을 때와, 작업이 도는 동안 부하를 적을 때(15초마다) 하나를 열고 바로 닫는다.
- **지표**: 호스트·컨테이너는 Prometheus — geo는 odroid라 Manager가 마련할 n150 Prometheus 질의 경로가 선행이다. DB 활동은 Manager가 geo DB에 만든
  `ops_monitor` `SECURITY DEFINER` 함수(앱 역할에 `pg_read_all_stats` 없음).
- **경보**: 다섯 앱 공용 Telegram 운영 bot·그룹 하나(메시지에 앱 이름, 비밀은 Manager 주입).
- **가림·보존**: 가림 규칙 정본은 common `kortravelcommon/ops/redaction.json`(앱은 더할 수만 있다), 저장 전·외부 전송 전·응답 직렬화 전 적용,
  원장에 자유 텍스트 없음. 보존: 원장 24시간·`ops_log` 14일·요청 로그 7일·호출 로그 30일·`ops_action` 400일.

## 참고

- 백엔드 사양서: `docs/architecture/backend-package.md`
- 프론트엔드 사양서: `docs/architecture/frontend-package.md`
- 데이터 모델: `docs/architecture/data-model.md`, `docs/architecture/address-db-schema.md`
- 결정 기록: `docs/adr/` (색인 `docs/adr/README.md`)
- 외부 API: `docs/architecture/external-apis.md`
