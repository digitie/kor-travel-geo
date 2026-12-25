"""Package version."""

from __future__ import annotations

import re
from pathlib import Path

__version__ = "0.1.0"

#: 이미지를 만들 때 적는 소스 커밋. 환경값으로 두면 컨테이너를 바꿀 때 옛 값이 이어질 수 있다.
_COMMIT_FILE = Path("/app/GIT_COMMIT")


def source_commit() -> str | None:
    """지금 도는 이미지를 만든 커밋. 이미지 밖이거나 적지 않았으면 ``None``."""
    try:
        value = _COMMIT_FILE.read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return value if re.fullmatch(r"[0-9a-f]{40}", value) else None
