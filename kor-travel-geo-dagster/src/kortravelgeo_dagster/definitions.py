"""Dagster code location entrypoint.

Aggregates the per-domain job/schedule/sensor/asset lists into a single
module-level ``defs`` and assembles resources with a 2-way fallback:

    real @resource  ->  missing-guard

The guard raises a key-specific ``RuntimeError`` at *resource init* (not import),
so ``dagster dev -m kortravelgeo_dagster.definitions`` always loads the code
location even when a credential is missing.
"""

from __future__ import annotations

from typing import Any, Final, cast

from dagster import Definitions, ResourceDefinition, resource
from kortravelcommon.dagster import infrastructure_retry_sensor

from .backup import BACKUP_JOBS, BACKUP_SCHEDULES
from .backup_execute import DB_BACKUP_JOBS
from .backup_maintenance import (
    BACKUP_MAINTENANCE_JOBS,
    BACKUP_MAINTENANCE_SCHEDULES,
    backup_verify_job,
)
from .collection_screen import start_sampler
from .consistency_execute import CONSISTENCY_JOBS
from .db_restore_execute import DB_RESTORE_JOBS
from .full_load_execute import FULL_LOAD_JOBS
from .mv import MV_REFRESH_JOBS
from .recovery import LOCATION_NAME, PROJECT, native_recovery_sensors, policy_for_job
from .resources import admin_api_resource, client_resource, rustfs_resource, settings_resource
from .source_rebuild_execute import SOURCE_REBUILD_JOBS

REQUIRED_RESOURCE_KEYS: Final[tuple[str, ...]] = (
    "admin_api",
    "client",
    "rustfs",
    "settings",
)
"""Resource keys the geo Dagster jobs/ops require."""

DEFAULT_RESOURCE_DEFINITIONS: Final[dict[str, ResourceDefinition]] = {
    "admin_api": admin_api_resource,
    "client": client_resource,
    "rustfs": rustfs_resource,
    "settings": settings_resource,
}
"""Default Dagster resources backed by real env-driven implementations."""


def _missing_resource(key: str) -> ResourceDefinition:
    @resource(description=f"{key} resource must be replaced with a real one in a deployment.")
    def _resource() -> object:
        raise RuntimeError(
            f"Dagster resource {key!r} is not configured. "
            "Inject a real resource in the kor-travel-geo Dagster deployment settings."
        )

    return _resource


defs = Definitions(
    jobs=cast(
        "Any",
        [
            *MV_REFRESH_JOBS,
            *BACKUP_JOBS,
            *DB_BACKUP_JOBS,
            *DB_RESTORE_JOBS,
            *FULL_LOAD_JOBS,
            *CONSISTENCY_JOBS,
            *SOURCE_REBUILD_JOBS,
            *BACKUP_MAINTENANCE_JOBS,
        ],
    ),
    schedules=cast("Any", [*BACKUP_SCHEDULES, *BACKUP_MAINTENANCE_SCHEDULES]),
    sensors=cast(
        "Any",
        [
            *native_recovery_sensors(),
            infrastructure_retry_sensor(
                name="geo_infrastructure_retry_backup_verify",
                project=PROJECT,
                location_name=LOCATION_NAME,
                job=backup_verify_job,
                policy=policy_for_job("backup_verify"),
            ),
        ],
    ),
    resources={
        key: (
            DEFAULT_RESOURCE_DEFINITIONS[key]
            if key in DEFAULT_RESOURCE_DEFINITIONS
            else _missing_resource(key)
        )
        for key in REQUIRED_RESOURCE_KEYS + tuple(DEFAULT_RESOURCE_DEFINITIONS)
    },
)
"""``dagster dev -m kortravelgeo_dagster.definitions`` entrypoint."""

start_sampler()
