# 로컬 접속 설정

이 저장소는 PostgreSQL/PostGIS와 RustFS를 직접 구동·정지·재시작하지 않는다. 애플리케이션은 어딘가에서 이미 잘 동작하는 DB와 bucket에 접속해 사용하며, 이 프로젝트에는 그 접속 설정만 저장한다.

| 설정 | 예시 | 비고 |
|------|------|------|
| `KTG_PG_DSN` | `postgresql+psycopg://kor_travel_geo_app:<secret>@127.0.0.1:11000/kor_travel_geo` | 이미 동작 중인 PostgreSQL/PostGIS — **공용 제어 평면 instance `11000`**(manager ADR-45, T-308 2026-09-20). 앱 role `kor_travel_geo_app`은 NOSUPERUSER/NOCREATEDB. 옛 전용 instance `12500`(ADR-37)은 2026-09-28 은퇴, 그전 통합 `5432`도 없다 |
| `KTG_RUSTFS_ENABLED` | `true` | RustFS bucket을 사용할 때만 활성화 |
| `KTG_RUSTFS_ENDPOINT_URL` | `http://127.0.0.1:12101` | 이미 동작 중인 S3 호환 endpoint. RustFS console은 manager 기준 `12105` |
| `KTG_RUSTFS_BUCKET` | `kor-travel-geo` | 이 프로젝트가 사용할 bucket |
| `KTG_RUSTFS_PREFIX` | `kor-travel-geo` | bucket 내부 project prefix |
| `KTG_RUSTFS_ACCESS_KEY` / `KTG_RUSTFS_SECRET_KEY` | `.env`에 저장 | Git에 커밋하지 않음 |

로컬 FastAPI와 UI는 이 저장소의 애플리케이션 프로세스이므로 다음 포트를 고정값으로 사용한다.

| 표면 | host 포트 | 비고 |
|------|-----------|------|
| FastAPI 백엔드 | `12501` | `uvicorn kortravelgeo.api.app:app --host 127.0.0.1 --port 12501` |
| `kor-travel-geo-ui` | `12505` | `npm run dev -- --port 12505`, Playwright 기본 `PLAYWRIGHT_BASE_URL` |

로컬 단독 실행과 Docker 실행 모두 API/UI를 `12501`/`12505`로 맞춘다. `kor-travel-docker-manager`의 Grafana는 host `12205`를 사용하므로 같은 PC에서 동시에 띄워도 UI 포트와 충돌하지 않는다.

`kor-travel-docker-manager`가 띄우는 공용 인프라와 관측 스택은 별도 애플리케이션이므로 이 저장소에서 직접 구동하지 않는다. 현재 포트 기준은 `kor-travel-docker-manager`의 `docs/ports.md`, `AGENTS.md`, `docker-compose.yml`을 source of truth로 삼는다. 이 저장소에서 해당 서비스를 참조할 때는 다음 host 포트를 사용한다.

| 표면 | host 포트 | compose 내부 대상 | 비고 |
|------|-----------|-------------------|------|
| PostgreSQL/PostGIS | `11000` | `kor-travel-shared-postgres` (host network, `postgres -p 11000`) | **공용 제어 평면 instance**(manager ADR-45, T-308): 이 저장소가 쓰는 DB는 `kor_travel_geo`·`kor_travel_geo_dagster`, 둘 다 `kor_travel_geo_app` 소유. concierge·PinVi·weather·transport도 같은 instance의 자기 DB를 쓴다(role별 CONNECT 격리). 확장(postgis/pg_trgm/unaccent/pg_stat_statements, 스키마 `x_extension`)은 cluster admin이 만들고 앱 role은 `x_extension` USAGE만 가진다. `127.0.0.1` 바인드·loopback scram-sha-256, host network라 `-p`가 곧 host 포트다 — 컨테이너 안 `psql`도 `-p 11000`. 옛 `kor-travel-geo-postgres`(`12500`)는 2026-09-28 은퇴했고 PGDATA만 호스트에 남아 있다. **계획**(ADR-070 D1 proposed, 미구현): odroid 이전 뒤에는 같은 이름·포트(`kor-travel-shared-postgres` 11000)의 **odroid 전용** 인스턴스(arm64 imresamu, Manager ADR-58 결정 (3)) — DSN 문자열 불변 |
| RustFS S3 API | `12101` | `rustfs:9000` | `KTG_RUSTFS_ENDPOINT_URL`의 host 기준값 |
| RustFS console | `12105` | `rustfs:9001` | object 확인·수동 삭제 등 운영 콘솔 |
| Grafana | `12205` | `grafana:3000` | Prometheus datasource 자동 등록 |
| cAdvisor | `12301` | `cadvisor:8080` | Docker 컨테이너 리소스 exporter |
| Prometheus | `12401` | `prometheus:9090` | `http://127.0.0.1:12401` |
| `kor-travel-geo` API | `12501` | `kor-travel-geo-api:12501` | 로컬 단독 실행과 Docker 실행 동일 |
| `kor-travel-geo` Dagster webserver | `12502` | `kor-travel-geo-dagster:12502` | **운영에서는 쓰지 않는다(2026-10-15 정정)** — T-324 이후 geo는 호스트의 **공용 Dagster plane**에 code location으로 붙고, `KTG_DAGSTER_URL`은 Manager compose가 그 plane webserver loopback(2026-10-15 odroid `127.0.0.1:11002`, 정본 Manager)으로 주입한다; 공개 host도 plane 것(지금 odroid `dagster-sub.`; n150 `dagster.`는 geo가 n150 plane을 떠난 2026-10-15 02:42Z 이전의 역사). `12502`는 앱 기본값·standalone 스택 값으로만 남는다. 아래는 T-290 독립 plane 시절 서술(역사): T-290 독립 Dagster 관측/API. 공개 도메인 `https://geo-dagster.digitie.mywire.org/`(라우터 리버스 프록시 TLS 종단 → `127.0.0.1:12502`, 관리자 `/admin/dagster` 화면에 iframe 임베드(`KTG_DAGSTER_PUBLIC_URL` → UI 컨테이너 env; 백엔드 GraphQL은 내부 `12502` 유지). worker/aux 슬롯(map `12702`·concierge `12602`과 동일 패턴) |
| `kor-travel-geo` Dagster code-server | `12503` | `kor-travel-geo-dagster-code-server:12503` | T-307: `dagster code-server start`로 code 로드·op 실행을 전담하는 별도 프로세스(kor-travel-weather의 동일 분리 패턴 참조). webserver/daemon은 이 포트로 `workspace.yaml`을 통해 원격 접속하며 더 이상 code를 직접 import하지 않는다. 외부 노출 없음(loopback 전용) |
| `kor-travel-geo-ui` | `12505` | `kor-travel-geo-ui:12505` | 로컬 단독 실행과 Docker 실행 동일 |
| `kor-travel-concierge` API | `12601` | manager compose 기준 | 다른 서비스 연동 시 참조 |
| `kor-travel-concierge` worker/보조 API | `12602` | manager compose 기준 | 다른 서비스 연동 시 참조 |
| `kor-travel-concierge` Web UI | `12605` | manager compose 기준 | 다른 서비스 연동 시 참조 |
| `kor-travel-map` API | `12701` | manager compose 기준 | 다른 서비스 연동 시 참조 |
| `kor-travel-map` worker/보조 API | `12702` | manager compose 기준 | 다른 서비스 연동 시 참조 |
| `kor-travel-map` Web UI | `12705` | manager compose 기준 | 다른 서비스 연동 시 참조 |
| Pinvi API | `12801` | manager compose 기준 | Pinvi 연동 시 참조 |
| Pinvi Web UI | `12805` | manager compose 기준 | Pinvi 연동 시 참조 |
| `kor-travel-docker-manager` API | `12901` | manager backend | 관리 대시보드 backend |
| `kor-travel-docker-manager` Web UI | `12905` | manager frontend | 관리 대시보드 |

Prometheus scrape 대상은 이 저장소의 API `/metrics`와 `kor-travel-geo-ui`의 `/api/metrics`다.

| 표면 | host 포트 | compose 내부 대상 | 비고 |
|------|-----------|-------------------|------|
| `kor-travel-geo` API metrics | `12501` | `kor-travel-geo-api:12501/metrics` | Docker manager compose 기준 scrape target. `Authorization: Bearer`로 `KTG_METRICS_TOKEN`을 보낸다 |
| `kor-travel-geo-ui` metrics | `12505` | `kor-travel-geo-ui:12505/api/metrics` | Docker manager compose 기준 scrape target |

```bash
KTG_PG_DSN=postgresql+psycopg://kor_travel_geo_app:<secret>@127.0.0.1:11000/kor_travel_geo \
KTG_RUSTFS_ENABLED=true \
KTG_RUSTFS_ENDPOINT_URL=http://127.0.0.1:12101 \
  uvicorn kortravelgeo.api.app:app --host 127.0.0.1 --port 12501

# API + UI Docker. DB/RustFS는 이미 동작 중인 접속 대상이어야 한다.
scripts/docker_app.sh build
scripts/docker_app.sh up

# UI local dev
cd kor-travel-geo-ui
KTG_API_INTERNAL_URL=http://localhost:12501 npm run dev -- --port 12505
```

## dev / prod 환경 프로파일

**별도 지시가 없으면 dev 환경을 의미한다.**

| 구분 | dev (이 저장소에서 직접 실행 / `docker_app.sh`) | prod (`kor-travel-docker-manager`) |
|------|--------------------------------------------------|------------------------------------|
| 주소 | 루프백 `127.0.0.1` | 공식 도메인 (`geo` / `geo-api` / `s3` / `s3-api` 등) |
| 앱 포트 | 12xxx — API `12501`, UI `12505` | 같은 컨테이너 포트, 공개 도메인은 리버스 프록시가 매핑 |
| UI→API URL | `http://127.0.0.1:12501` | 내부 docker 네트워크 또는 공식 API 도메인 |
| RustFS S3 API | `http://127.0.0.1:12101` | `https://<s3-api 도메인>` |
| 환경 파일 | `.env.dev` (예: `.env.dev.example`) / 직접 실행 시 `.env` | `.env.prod` (예: `.env.prod.example`) / 노드 `app.env` |
| 기동 | `docker_app.sh`(기본 host 네트워크 모드) 또는 uvicorn/npm 직접 | `kor-travel-docker-manager` |

- dev에서 `docker_app.sh`는 **host 네트워크 모드가 기본**이라 API/UI/DB/RustFS가 모두 `127.0.0.1`로 일관 동작한다. Docker Desktop의 host 모드 제약이 있으면 `KTG_DOCKER_NETWORK_MODE=bridge`로 바꾼다.
  **bridge 주의**: geo DB가 있는 공용 instance가 `listen_addresses=127.0.0.1`이라 bridge의
  `host.docker.internal:11000`(host-gateway)은 Linux 엔진에서 DB에 닿지 않을 수 있다 — bridge면 `KTG_DOCKER_PG_DSN`을
  bridge 네트워크에서 닿는 주소로 명시한다(Docker Desktop은 host.docker.internal이 loopback으로 포워딩돼 보통 동작).
  `Settings.pg_dsn`·`alembic.ini`·`docker_app.sh`의 기본값은 공용 instance(`kor_travel_geo_app@127.0.0.1:11000`)를
  가리키지만 비밀번호가 placeholder(`change-me`)이므로(T-313) `KTG_PG_DSN`은 항상 명시한다.
- dev 스크립트는 같은 컨테이너/포트가 **이미 떠 있으면 새 포트로 우회하지 않는다.** 강제종료 여부를 묻고, 거부하면 작업을 중지한다(`KTG_FORCE_KILL=1`이면 묻지 않고 교체, 비대화형은 안전 중지).
- prod 공식 도메인 실제 값은 추적 파일에 두지 않고 gitignored `.env.prod`(또는 배포 노드 `app.env`)에만 둔다(서버사이드 `KTG_*` 변수, `NEXT_PUBLIC_*` 아님).
