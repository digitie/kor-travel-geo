# SPDX-License-Identifier: GPL-3.0-or-later
# Origin: kor-travel-geo@e563ed19fbfa src/kortravelgeo/infra/ops_console.py
"""운영 원장 스키마 설정. 현재 DDL 고정본을 불러오지 않고도 생성할 수 있어야 한다."""

OPS_CONSOLE_SCHEMA = "ops"
#: 'KG' + 0x00B0 — geo의 bigint advisory 키 접두(0x4B47_xxxx)와 같은 규칙으로 고른 int4.
OPS_CONSOLE_NAMESPACE = 0x4B47_00B0
OPS_CONSOLE_SCHEMA_KEY = 0
OPS_CONSOLE_LEDGER_KEY = 1
OPS_CONSOLE_BRIDGE_KEY = 2
OPS_CONSOLE_LOCK_TIMEOUT = "30s"
OPS_CONSOLE_RUNTIME_ROLES: tuple[str, ...] = ()
OPS_CONSOLE_MAINTENANCE_ROLES: tuple[str, ...] = ()
