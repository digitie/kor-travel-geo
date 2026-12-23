"""이미지의 최종 interpreter bytecode 준비와 Common 고정 계약.

API 생존 점검(curl) 계약은 ``test_image_curl_healthcheck.py``가 소유한다.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement

_ROOT = Path(__file__).resolve().parents[2]
_COMMON_COMMIT = "450f50ceafdf110adc4866e456c11ab979371869"
_BUILD_ARGV = ["-I", "-m", "kortravelcommon.build_bytecode", "--stdlib"]


def _instructions(path: str) -> list[tuple[str, str]]:
    text = re.sub(r"\\\n", " ", (_ROOT / path).read_text())
    return [
        (match[1].upper(), match[2])
        for line in text.splitlines()
        if (match := re.match(r"^(FROM|RUN|COPY|USER|HEALTHCHECK)\s+(.*)", line))
    ]


@pytest.mark.parametrize("path", [
    "docker/api.Dockerfile", "kor-travel-geo-dagster/docker/dagster.Dockerfile",
])
def test_final_runtime_compiles_stdlib_once_as_root_after_common_install(
    path: str, tmp_path: Path,
) -> None:
    instructions = _instructions(path)
    builds = [
        (index, value) for index, (kind, value) in enumerate(instructions)
        if kind == "RUN" and "kortravelcommon.build_bytecode" in value
    ]
    assert len(builds) == 1
    index, command = builds[0]
    assert command == "python -I -m kortravelcommon.build_bytecode --stdlib"
    stage = max(i for i, (kind, _) in enumerate(instructions[:index]) if kind == "FROM")
    assert stage == max(i for i, (kind, _) in enumerate(instructions) if kind == "FROM")
    users = [value for kind, value in instructions[stage:index] if kind == "USER"]
    assert not users or users[-1] in {"root", "0"}
    # 최종 interpreter의 stdlib를 덮는 COPY가 뒤에 오면 cache 준비가 무효화된다.
    assert not any(
        kind == "COPY" and (
            shlex.split(value)[-1] == "/usr/local"
            or shlex.split(value)[-1].startswith("/usr/local/lib/")
        )
        for kind, value in instructions[index + 1:]
    )
    install_before = instructions[stage:index]
    assert any(
        (kind == "COPY" and value == "--from=builder /install /usr/local")
        or (kind == "COPY" and value == "--from=builder /usr/local /usr/local")
        for kind, value in install_before
    )
    probe = tmp_path / "python"
    output = tmp_path / "argv.json"
    probe.write_text(
        "#!" + os.sys.executable + "\nimport json,os,sys; "
        "open(os.environ['ARGV_OUT'],'w').write(json.dumps(sys.argv[1:])); "
        "sys.exit(int(os.environ.get('PROBE_EXIT','0')))\n"
    )
    probe.chmod(0o755)
    env = dict(os.environ, PATH=str(tmp_path), ARGV_OUT=str(output))
    result = subprocess.run(["/bin/sh", "-c", command], env=env, check=False)
    assert result.returncode == 0
    assert json.loads(output.read_text()) == _BUILD_ARGV
    # 컴파일 실패를 뒤의 무조건 성공으로 감추지 않는다.
    result = subprocess.run(
        ["/bin/sh", "-c", command], env={**env, "PROBE_EXIT": "1"}, check=False,
    )
    assert result.returncode == 1


def test_common_is_api_only_core_dependency_and_same_pin_as_code_server() -> None:
    project = tomllib.loads((_ROOT / "pyproject.toml").read_text())["project"]
    assert all(Requirement(value).name != "kor-travel-common" for value in project["dependencies"])
    api = [Requirement(value) for value in project["optional-dependencies"]["api"]]
    common = next(value for value in api if value.name == "kor-travel-common")
    # 운영 콘솔(T-329) ops + 공개 API 입장 제한·GeoIP·결과 캐시·요청 시간(web·geoip)
    assert common.extras == {"ops", "web", "geoip", "secrets"}
    assert common.url == (
        "git+https://github.com/digitie/kor-travel-common.git@"
        f"{_COMMON_COMMIT}#subdirectory=packages/py/kor-travel-common"
    )
    dagster = tomllib.loads(
        (_ROOT / "kor-travel-geo-dagster/pyproject.toml").read_text(),
    )["project"]["dependencies"]
    server = next(Requirement(value) for value in dagster if Requirement(value).name == common.name)
    assert server.url == common.url
    assert server.extras == {"dagster", "grpc-health", "secrets"}
