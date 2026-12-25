"""Alembic environment for kortravelgeo."""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from kortravelgeo.settings import get_settings

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = None


def get_url() -> str:
    return get_settings().pg_dsn


def run_migrations_offline() -> None:
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def connection_options() -> str:
    options = "-c search_path=public,x_extension"
    # superuser로 복원한 DB를 올릴 때 새 표도 기존 표의 소유자로 만든다. 접속할 때 정해야
    # Alembic이 자기 transaction을 연다.
    if role := os.environ.get("KTG_MIGRATION_ROLE"):
        escaped = role.replace("\\", "\\\\").replace(" ", "\\ ")
        options += f" -c role={escaped}"
    return options


def run_migrations_online() -> None:
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_url()
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args={"options": connection_options()},
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

