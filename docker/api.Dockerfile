FROM python:3.14-slim-trixie@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS builder
ARG TARGETARCH

ENV PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libgdal-dev git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# 프로젝트 파일보다 앞에 설치하여 의존성 pin 변경에도 GDAL 컴파일 레이어를 재사용한다.
# 같은 BuildKit builder의 두 역할은 GDAL wheel cache를 공유한다.
# pip는 off 값도 cache를 끄므로 cache를 연결한 빌드 명령에서만 NO_CACHE 변수를 제거한다.
# GDAL의 host CPU 기반 병렬 C++ 컴파일이 CPU2·2GiB에서 OOM을 일으켜
# 이 pip 빌드에만 setuptools parallel=1을 적용하고 임시 설정을 같은 layer에서 제거한다.
RUN --mount=type=cache,id=geo-gdal-py314-6d1ef73b35eb-${TARGETARCH},target=/root/.cache/pip,sharing=locked \
    python -m pip install --upgrade pip==26.3.1 \
    && GDAL_VERSION="$(gdal-config --version)" \
    && mkdir /tmp/ktg-gdal-build-home \
    && printf '[build_ext]\nparallel=1\n' > /tmp/ktg-gdal-build-home/.pydistutils.cfg \
    && env -u PIP_NO_CACHE_DIR HOME=/tmp/ktg-gdal-build-home PIP_CACHE_DIR=/root/.cache/pip \
         python -m pip install "gdal==${GDAL_VERSION}" \
    && rm /tmp/ktg-gdal-build-home/.pydistutils.cfg \
    && rmdir /tmp/ktg-gdal-build-home

COPY pyproject.toml README.md alembic.ini openapi.json ./
COPY alembic ./alembic
COPY sql ./sql
COPY src ./src
COPY docker/constraints-shared-python.txt ./docker/constraints-shared-python.txt

# 소스 변경 뒤에도 앱 wheel을 재사용하되 native ABI·libc·libgdal별로 분리한다.
RUN --mount=type=cache,id=geo-gdal-py314-6d1ef73b35eb-${TARGETARCH},target=/root/.cache/pip,sharing=locked \
    GDAL_VERSION="$(gdal-config --version)" \
    && WHEEL_CACHE_ABI="$(python -I -c 'import os, sysconfig; abi=sysconfig.get_config_var("SOABI"); libc=os.confstr("CS_GNU_LIBC_VERSION"); assert abi and libc; print(abi+"-"+libc.replace(" ", "-"))')" \
    && env -u PIP_NO_CACHE_DIR \
         PIP_CACHE_DIR="/root/.cache/pip/${WHEEL_CACHE_ABI}-gdal-${GDAL_VERSION}" \
         python -m pip install ".[api,loaders]" -c ./docker/constraints-shared-python.txt pip==26.3.1 \
    && python -m pip check \
    && python - <<'PY'
import subprocess
from osgeo import gdal

lib_version = subprocess.check_output(["gdal-config", "--version"], text=True).strip()
python_version = gdal.VersionInfo("--version")
print(f"libgdal={lib_version}")
print(f"python_gdal={python_version}")
if lib_version not in python_version:
    raise SystemExit(f"GDAL version mismatch: lib={lib_version}, python={python_version}")
PY

FROM python:3.14-slim-trixie@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS runtime
ARG TARGETARCH

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    KTG_API_HOST=0.0.0.0 \
    PORT=12501 \
    PGAPPNAME=geo-api

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl libgdal36 7zip \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc \
         -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt $(. /etc/os-release && echo "$VERSION_CODENAME")-pgdg main" \
         > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-18 zstd \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /usr/local /usr/local
COPY alembic.ini openapi.json ./
COPY alembic ./alembic
COPY sql ./sql
RUN groupadd --system --gid 10001 appuser \
    && useradd --system --uid 10001 --gid 10001 --create-home appuser \
    && install -d -o appuser -g appuser /app/data

# 최종 runtime interpreter/root로 stdlib cache를 준비한다. 런타임 health에서는 컴파일하지 않는다.
RUN python -I -m kortravelcommon.build_bytecode --stdlib

# 소스 커밋. `/version`과 백업·릴리스 기록이 읽는다. 앞 layer의 cache를 지키려고 맨 뒤에서 받는다.
ARG GIT_COMMIT=
RUN printf '%s' "$GIT_COMMIT" > /app/GIT_COMMIT

USER 10001:10001
RUN test "$(id -u)" = 10001 && test -w /app/data \
    && pg_dump --version | grep -F ' 18.' \
    && (command -v 7z || command -v 7zz) && command -v zstd \
    && python -I - <<'PYTHON'
import subprocess
from osgeo import _gdal, _ogr

for module in (_gdal, _ogr):
    libs = subprocess.check_output(["ldd", module.__file__], text=True)
    if "not found" in libs:
        raise SystemExit(libs)
PYTHON

# public liveness는 2xx만 통과한다(3xx는 --max-redirs 0으로 exit 47). DB 준비는 /v1/readyz와 별개다.
# 점검마다 Python interpreter를 띄우지 않도록 apt로 설치한 curl을 쓴다. CMD와 같은 PORT를 따르기 위해
# sh(dash)가 변수만 펼치고 exec로 curl에 넘긴다 — 점검 중 셸 프로세스는 남지 않는다.
HEALTHCHECK --interval=30s --timeout=5s --retries=12 --start-period=30s CMD ["sh", "-c", "exec curl -q --silent --fail --location --max-redirs 0 --max-time 4 --max-filesize 1048576 --noproxy '*' --output /dev/null \"http://127.0.0.1:${PORT:-12501}/v1/healthz\""]

EXPOSE 12501

# 운영 콘솔 WS(/v1/ops/live, T-329): 20초 ping·20초 timeout으로 죽은 TCP·중간 proxy idle 끊김을 막고,
# 클라이언트 프레임은 16 KiB에서 1009로 닫는다(common ops-console §5.8).
CMD ["sh", "-c", "exec uvicorn kortravelgeo.api.app:app --host ${KTG_API_HOST:-0.0.0.0} --port ${PORT:-12501} --ws-ping-interval 20 --ws-ping-timeout 20 --ws-max-size 16384"]
