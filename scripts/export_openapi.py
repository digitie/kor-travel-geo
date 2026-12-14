#!/usr/bin/env python
"""Export the FastAPI OpenAPI schema used by the admin UI type generator."""

from __future__ import annotations

import sys
from pathlib import Path

from kortravelcommon.openapi import openapi_cli

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kortravelgeo.api.app import create_app  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    return openapi_cli(
        lambda: create_app().openapi(), ROOT / "openapi.json", argv, description=__doc__
    )


if __name__ == "__main__":
    raise SystemExit(main())
