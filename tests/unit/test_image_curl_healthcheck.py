"""이미지 HTTP 생존 점검을 interpreter 대신 curl로 수행하는 계약.

API 이미지 HEALTHCHECK는 점검마다 Python을 띄우지 않고 curl을 exec한다. 선언된 argv를
그대로 host curl로 실행해 2xx만 통과하고 redirect·오류·잘린 본문·과대 응답·정지를 실패로
판정하는지, 출력이 비어 있는지 확인한다. UI 이미지는 운영 Compose(Manager)의 curl 점검을 위해
runtime 단계에 curl을 설치한다.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_OPTIONS = "--interval=30s --timeout=5s --retries=12 --start-period=30s"
_CURL_FLAGS = [
    "-q", "--silent", "--fail", "--location", "--max-redirs", "0", "--max-time", "4",
    "--max-filesize", "1048576", "--noproxy", "*", "--output", "/dev/null",
]


def _instructions(path: str) -> list[tuple[str, str]]:
    text = re.sub(r"\\\r?\n", " ", (_ROOT / path).read_text(encoding="utf-8"))
    return [
        (match[1].upper(), match[2].strip())
        for line in text.splitlines()
        if (match := re.match(r"^(FROM|RUN|COPY|USER|HEALTHCHECK|CMD)\s+(.*)", line))
    ]


def _final_stage(path: str) -> list[tuple[str, str]]:
    instructions = _instructions(path)
    stage = max(i for i, (kind, _) in enumerate(instructions) if kind == "FROM")
    return instructions[stage:]


def _api_healthcheck() -> tuple[str, list[str]]:
    instruction = next(
        value for kind, value in _instructions("docker/api.Dockerfile") if kind == "HEALTHCHECK"
    )
    options, command = instruction.split(" CMD ", 1)
    return options, json.loads(command)


def _expanded_argv(port: str | None, tmp_path: Path) -> list[str]:
    """HEALTHCHECK 셸 문자열을 가짜 curl로 실행해 실제로 exec되는 argv를 얻는다."""
    _, argv = _api_healthcheck()
    output = tmp_path / "argv.json"
    fake = tmp_path / "curl"
    fake.write_text(
        "#!" + os.sys.executable + "\nimport json,os,sys; "
        "open(os.environ['ARGV_OUT'],'w').write(json.dumps(sys.argv[1:]))\n",
        encoding="utf-8",
    )
    fake.chmod(0o755)
    env = {key: value for key, value in os.environ.items() if key != "PORT"}
    env.update(PATH=str(tmp_path), ARGV_OUT=str(output))
    if port is not None:
        env["PORT"] = port
    result = subprocess.run(["/bin/sh", "-c", argv[2]], env=env, check=False)
    assert result.returncode == 0
    return json.loads(output.read_text(encoding="utf-8"))


def test_api_healthcheck_keeps_cadence_and_execs_curl_without_lingering_shell() -> None:
    options, argv = _api_healthcheck()
    assert options == _OPTIONS
    assert argv[:2] == ["sh", "-c"]
    words = shlex.split(argv[2])
    # 셸은 PORT만 펼치고 curl로 대체된다. 파이프·리다이렉트·후속 명령이 없다.
    assert words[:2] == ["exec", "curl"]
    assert not set(argv[2]) & set(";|&<>`")
    assert "python" not in argv[2]


@pytest.mark.parametrize(("port", "expected"), [(None, "12501"), ("14321", "14321")])
def test_api_healthcheck_argv_is_strict_curl_on_runtime_port(
    port: str | None, expected: str, tmp_path: Path,
) -> None:
    assert _expanded_argv(port, tmp_path) == [
        *_CURL_FLAGS, f"http://127.0.0.1:{expected}/v1/healthz",
    ]


def test_api_runtime_image_installs_curl_and_keeps_it() -> None:
    stage = _final_stage("docker/api.Dockerfile")
    runs = [value for kind, value in stage if kind == "RUN"]
    assert any(
        "apt-get install" in value and re.search(r"(^|\s)curl(\s|$)", value) for value in runs
    )
    assert not any(
        re.search(r"apt-get (purge|remove)[^&]*\bcurl\b", value) for value in runs
    )


def test_ui_runtime_image_installs_curl_before_dropping_root() -> None:
    stage = _final_stage("kor-travel-geo-ui/Dockerfile")
    assert stage[0][1].endswith(" AS runner")
    # Common frontend guard는 Node Dockerfile RUN에 정적 script만 허용한다.
    copy = stage.index(
        ("COPY", "docker/install-healthcheck-curl.sh /tmp/install-healthcheck-curl.sh"),
    )
    install = stage.index(
        ("RUN", "sh /tmp/install-healthcheck-curl.sh && rm /tmp/install-healthcheck-curl.sh"),
    )
    user = stage.index(("USER", "node"))
    assert copy < install < user
    script = (_ROOT / "kor-travel-geo-ui/docker/install-healthcheck-curl.sh").read_text(
        encoding="utf-8",
    )
    commands = [
        line.strip() for line in script.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    assert commands == [
        "set -eu", "apt-get update", "apt-get install --no-install-recommends -y curl",
        "rm -rf /var/lib/apt/lists/*", "curl --version >/dev/null",
    ]
    # UI 이미지는 HEALTHCHECK를 선언하지 않는다 — 점검 정본은 운영 Compose다.
    ui = _instructions("kor-travel-geo-ui/Dockerfile")
    assert not any(kind == "HEALTHCHECK" for kind, _ in ui)


# --- 선언된 argv를 host curl로 실행하는 행동 시험 -------------------------------------------

_Handler = Callable[[socket.socket], None]


def _respond(status: int, body: bytes = b"", length: int | None = None) -> _Handler:
    def handle(conn: socket.socket) -> None:
        size = len(body) if length is None else length
        conn.sendall(
            f"HTTP/1.1 {status} X\r\nContent-Length: {size}\r\nConnection: close\r\n".encode()
            + (b"Location: http://127.0.0.1:1/elsewhere\r\n" if 300 <= status < 400 else b"")
            + b"\r\n" + body
        )

    return handle


def _stall(conn: socket.socket) -> None:
    time.sleep(6)


@contextmanager
def _server(handler: _Handler) -> Iterator[tuple[int, list[bytes]]]:
    seen: list[bytes] = []
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(4)
    listener.settimeout(8)

    def serve() -> None:
        try:
            conn, _ = listener.accept()
        except OSError:
            return
        with conn:
            conn.settimeout(8)
            request = b""
            while b"\r\n\r\n" not in request:
                part = conn.recv(4096)
                if not part:
                    return
                request += part
            seen.append(request)
            with suppress(OSError):
                handler(conn)

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield listener.getsockname()[1], seen
    finally:
        listener.close()
        thread.join(timeout=8)


def _run_declared(port: int) -> tuple[subprocess.CompletedProcess[str], float]:
    curl = shutil.which("curl")
    if curl is None:
        pytest.skip("host curl이 없다")
    _, argv = _api_healthcheck()
    env = dict(os.environ, PORT=str(port), PATH=str(Path(curl).parent) + ":/usr/bin:/bin")
    # --noproxy '*' 가 프록시 환경을 무시하는지 함께 확인한다.
    env.update(http_proxy="http://127.0.0.1:1", HTTP_PROXY="http://127.0.0.1:1",
               ALL_PROXY="http://127.0.0.1:1")
    started = time.monotonic()
    result = subprocess.run(
        ["/bin/sh", "-c", argv[2]], env=env, capture_output=True, text=True,
        timeout=10, check=False,
    )
    return result, time.monotonic() - started


@pytest.mark.parametrize(("handler", "expected"), [
    pytest.param(_respond(200, b'{"status":"ok"}'), 0, id="200"),
    pytest.param(_respond(204), 0, id="204"),
    pytest.param(_respond(299, b"ok"), 0, id="299"),
    pytest.param(_respond(302), 47, id="302-redirect-is-failure"),
    pytest.param(_respond(503, b"down"), 22, id="503"),
    pytest.param(_respond(200, b"short", length=100), 18, id="truncated-body"),
    pytest.param(_respond(200, b"", length=1_048_577), 63, id="over-1MiB"),
])
def test_declared_argv_with_host_curl(handler: _Handler, expected: int) -> None:
    with _server(handler) as (port, seen):
        result, _ = _run_declared(port)
    assert result.returncode == expected
    assert result.stdout == result.stderr == ""
    assert len(seen) == 1
    assert seen[0].split(b"\r\n", 1)[0] == b"GET /v1/healthz HTTP/1.1"


def test_stalled_server_times_out_within_budget() -> None:
    with _server(_stall) as (port, _):
        result, elapsed = _run_declared(port)
    assert result.returncode == 28
    assert result.stdout == result.stderr == ""
    # curl 예산 4초 < Docker timeout 5초.
    assert elapsed < 5


def test_closed_port_is_quiet_failure() -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    result, _ = _run_declared(port)
    assert result.returncode == 7
    assert result.stdout == result.stderr == ""


def test_web_image_ships_only_the_standalone_server() -> None:
    text = (_ROOT / "kor-travel-geo-ui/Dockerfile").read_text()
    node = (
        "node:26.13.1-trixie-slim@sha256:"
        "abe7e5a82b61a8ef67b315b85497c9e65173387ccf2f4a029248184b8e020be5"
    )
    build, runner = text.split(f"FROM {node} AS runner")
    assert build.count(f"FROM --platform=$BUILDPLATFORM {node} AS ") == 2
    assert "npm run build" in build
    copies = re.findall(r"^COPY --from=\S+ (?:--\S+ )*(\S+) (\S+)$", runner, re.M)
    assert copies == [
        ("/app/.next/standalone", "./"),
        ("/app/public", "./public"),
        ("/app/.next/static", "./.next/static"),
    ]
    assert "\nENV HOSTNAME=0.0.0.0\n" in runner
    assert '\nUSER node\n' in runner
    assert runner.rstrip().endswith('CMD ["node", "server.js"]')


def test_api_and_dagster_share_slim_base_and_isolate_gdal_compilers() -> None:
    base = (
        "python:3.12-slim-trixie@sha256:"
        "d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14"
    )
    for path in ("docker/api.Dockerfile", "kor-travel-geo-dagster/docker/dagster.Dockerfile"):
        text = (_ROOT / path).read_text()
        builder, runtime = text.split(f"FROM {base} AS runtime")
        assert f"FROM {base} AS builder" in builder
        assert "libgdal-dev" in builder and "libgdal-dev" not in runtime
    api = (_ROOT / "docker/api.Dockerfile").read_text()
    assert "USER 10001:10001" in api
    assert "test -w /app/data" in api
    assert "libgdal36" in api
