#!/usr/bin/env python3
"""배포 전후 Dagster 일정·센서의 켜짐 상태가 같은지 확인한다(T-337). 상태를 바꾸지는 않는다.

    save  --out F              지금 상태를 새 파일에 적는다(이미 있으면 거절).
    check --before F           지금 상태가 F와 같은지 본다. 다르면 종료 코드 1.
    run   --out F -- 명령...   save → 배포 명령 → check. 명령이 실패해도 check는 한다.

표준 라이브러리만 쓴다. Dagster webserver 주소는 ``--url`` 또는 ``KTG_DAGSTER_URL``로 준다.
종료 코드: 0 같음, 1 다름, 2 확인하지 못함.
``run``은 상태가 같으면 배포 명령의 종료 코드를 그대로 준다.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

LOCATION = "kortravelgeo_dagster.definitions"
QUERY = (
    "{repositoriesOrError{__typename ... on RepositoryConnection{nodes{location{name}"
    " schedules{name scheduleState{status}} sensors{name sensorState{status}}}}}}"
)


class StateError(RuntimeError):
    """The state could not be read, so nothing can be concluded."""


def parse_states(payload: Any, location: str) -> dict[str, str]:
    """``{"schedule scheduled_backup": "RUNNING", ...}`` of one code location."""
    try:
        repositories = payload["data"]["repositoriesOrError"]
        nodes = [node for node in repositories["nodes"] if node["location"]["name"] == location]
        states = {
            f"{kind} {item['name']}": str(item[f"{kind}State"]["status"])
            for node in nodes
            for kind in ("schedule", "sensor")
            for item in node[f"{kind}s"]
        }
    except (KeyError, TypeError) as exc:
        raise StateError(f"Dagster 응답을 읽지 못했다: {exc!r}") from None
    if not states:
        raise StateError(f"{location}의 일정과 센서가 하나도 보이지 않는다")
    return states


def fetch_states(url: str, location: str) -> dict[str, str]:
    request = urllib.request.Request(
        url.rstrip("/").removesuffix("/graphql") + "/graphql",
        data=json.dumps({"query": QUERY}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except (OSError, ValueError) as exc:
        raise StateError(f"Dagster에 닿지 못했다: {exc}") from None
    return parse_states(payload, location)


def differences(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Changed or missing entries. A schedule added by the new release is not a difference."""
    return [
        f"{name}: 배포 전 {status}, 지금 {after.get(name, '없음')}"
        for name, status in sorted(before.items())
        if after.get(name) != status
    ]


def save(url: str, location: str, out: Path) -> dict[str, str]:
    states = fetch_states(url, location)
    try:
        with out.open("x", encoding="utf-8") as handle:
            json.dump({"location": location, "states": states}, handle, indent=2)
    except OSError as exc:
        raise StateError(f"상태 파일을 새로 만들지 못했다: {exc}") from None
    stopped = sorted(name for name, status in states.items() if status != "RUNNING")
    print(f"배포 전 상태 {len(states)}개를 적었다: {out}")
    print("이미 꺼져 있는 것(의도한 것인지 확인): " + (", ".join(stopped) or "없음"))
    return states


def load(path: Path, location: str) -> dict[str, str]:
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["location"] != location:
            raise StateError(f"{path}는 {location}의 상태 파일이 아니다")
        return {str(name): str(status) for name, status in saved["states"].items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise StateError(f"상태 파일을 읽지 못했다: {exc!r}") from None


def check(url: str, location: str, before: dict[str, str], wait_seconds: float) -> int:
    """Compare until equal or ``wait_seconds`` pass (a replaced code server needs time to load)."""
    deadline = time.monotonic() + wait_seconds
    while True:
        problems: list[str] = []
        error: StateError | None = None
        added: list[str] = []
        try:
            after = fetch_states(url, location)
            problems = differences(before, after)
            added = [f"{name}({after[name]})" for name in sorted(set(after) - set(before))]
        except StateError as exc:
            error = exc
        if error is None and not problems:
            print(f"일정과 센서 {len(before)}개가 배포 전과 같다.")
            if added:
                print("새로 생긴 것(켤지 정한다): " + ", ".join(added))
            return 0
        if time.monotonic() >= deadline:
            break
        time.sleep(5)
    if error is not None:
        raise error
    print("배포 전과 다르다. 원래대로 되돌린 뒤 다시 확인한다.", file=sys.stderr)
    for line in problems:
        print("  " + line, file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="배포 전후 Dagster 일정 상태 비교")
    parser.add_argument("--url", default=os.environ.get("KTG_DAGSTER_URL"))
    parser.add_argument("--location", default=LOCATION)
    commands = parser.add_subparsers(dest="command", required=True)
    save_parser = commands.add_parser("save")
    save_parser.add_argument("--out", type=Path, required=True)
    check_parser = commands.add_parser("check")
    check_parser.add_argument("--before", type=Path, required=True)
    run_parser = commands.add_parser("run")
    run_parser.add_argument("--out", type=Path, required=True)
    run_parser.add_argument("deploy", nargs=argparse.REMAINDER)
    for sub in (check_parser, run_parser):
        sub.add_argument("--wait", type=float, default=180.0, help="같아질 때까지 기다리는 초")
    args = parser.parse_args(argv)
    if not args.url:
        parser.error("--url 또는 KTG_DAGSTER_URL이 필요하다")
    try:
        if args.command == "save":
            save(args.url, args.location, args.out)
            return 0
        if args.command == "check":
            before = load(args.before, args.location)
            return check(args.url, args.location, before, args.wait)
        deploy = args.deploy[1:] if args.deploy[:1] == ["--"] else args.deploy
        if not deploy:
            parser.error("run에는 `-- 배포 명령`이 필요하다")
        before = save(args.url, args.location, args.out)
        try:
            deploy_code = subprocess.run(deploy, check=False).returncode
        except OSError as exc:
            print(f"배포 명령을 시작하지 못했다: {exc}", file=sys.stderr)
            deploy_code = 127
        except KeyboardInterrupt:  # the interrupted deploy is the case that leaves schedules off
            print("배포 명령이 중단됐다.", file=sys.stderr)
            deploy_code = 130
        print(f"배포 명령 종료 코드: {deploy_code}")
        return check(args.url, args.location, before, args.wait) or deploy_code
    except StateError as exc:
        print(f"확인하지 못함: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
