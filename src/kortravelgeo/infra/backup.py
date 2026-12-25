"""Database backup/restore helpers for long-running admin jobs."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import shutil
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from typing import Any, Protocol
from urllib.parse import urlparse
from uuid import uuid4

import httpx
from kortravelcommon.backoff import exponential_delay
from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from kortravelgeo.core.redaction import hash_confirmation
from kortravelgeo.dto.admin import (
    BackupCopyResult,
    BackupCreateRequest,
    BackupVerifyResult,
    OpsArtifact,
    RestoreCreateRequest,
    RestoreDryRunResult,
)
from kortravelgeo.exceptions import InvalidInputError, NotFoundError, UnsupportedOnInstanceError
from kortravelgeo.infra.admin_repo import AdminRepository, source_yyyymm_by_kind
from kortravelgeo.infra.db_capabilities import require_db_lifecycle
from kortravelgeo.infra.ops_calllog import call_log_client_kwargs
from kortravelgeo.infra.ops_console import reset_ops_console_after_restore
from kortravelgeo.infra.ops_console_runtime_sql import RUNTIME_ROLE
from kortravelgeo.infra.restore_migrate import (
    alembic_config_path,
    head_revision,
    is_known_revision,
    restored_revision,
    upgrade_argv,
    upgrade_env,
)
from kortravelgeo.infra.restore_toc import (
    RESTORE_TARGET_ROLE_SQL,
    RestoreTargetRole,
    filter_preprovisioned_toc,
)
from kortravelgeo.settings import Settings
from kortravelgeo.version import __version__

_LOG = logging.getLogger(__name__)

BACKUP_ARTIFACT_TYPE = "db_backup"
# T-328: recorded in a failed backup artifact's manifest as ``failure_stage``.
BACKUP_FAILURE_STAGE_PREFLIGHT = "preflight"
BACKUP_FAILURE_STAGE_EXECUTION = "execution"
RESTORE_LOG_ARTIFACT_TYPE = "db_restore_log"
_DATABASE_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")
_MAX_DATABASE_IDENTIFIER_LENGTH = 63
#: Default retention class for a finalized backup (T-229). The retention janitor
#: (T-230) treats anything other than ``pinned`` as eligible once ``expires_at`` passes.
DEFAULT_BACKUP_RETENTION_CLASS = "default"
BACKUP_MEDIA_TYPE = "application/x-tar"
DEFAULT_BACKUP_DISPLAY_PREFIX = "kor_travel_geo_backup"
ROW_COUNT_OBJECTS = (
    "tl_juso_text",
    "tl_juso_parcel_link",
    "tl_locsum_entrc",
    "tl_roadaddr_entrc",
    "tl_navi_buld_centroid",
    "tl_navi_entrc",
    "tl_spbd_buld_polygon",
    "tl_spbd_eqb",
    "mv_geocode_target",
    "mv_geocode_text_search",
)


class ProgressReporter(Protocol):
    async def __call__(
        self,
        *,
        progress: float | None = None,
        stage: str | None = None,
        message: str | None = None,
    ) -> None: ...


@dataclass(frozen=True)
class PreparedCommand:
    argv: tuple[str, ...]
    safe_argv: tuple[str, ...]
    env: Mapping[str, str] | None = None


@dataclass(frozen=True)
class CallbackDeliveryResult:
    state: str
    attempts: int
    callback_ids: tuple[str, ...]
    last_error: str | None = None


@dataclass(frozen=True)
class SizeProgressSample:
    current_bytes: int
    total_bytes: int | None = None


@dataclass
class SizeProgressProbe:
    path: Path
    label: str
    total_bytes: int | None = None
    emit_interval_s: float = 5.0
    sample_interval_s: float | None = None
    _last_emit_at: float = field(default=0.0, init=False, repr=False)
    _last_sample_at: float = field(default=0.0, init=False, repr=False)
    _last_sample: SizeProgressSample | None = field(default=None, init=False, repr=False)

    def sample(self, *, force: bool = False) -> SizeProgressSample:
        now = monotonic()
        interval = (
            self.emit_interval_s if self.sample_interval_s is None else self.sample_interval_s
        )
        if (
            not force
            and self._last_sample is not None
            and interval > 0
            and now - self._last_sample_at < interval
        ):
            return self._last_sample
        sample = SizeProgressSample(
            current_bytes=path_size_bytes(self.path),
            total_bytes=self.total_bytes,
        )
        self._last_sample = sample
        self._last_sample_at = now
        return sample

    def maybe_message(self, sample: SizeProgressSample, *, force: bool = False) -> str | None:
        now = monotonic()
        if not force and now - self._last_emit_at < self.emit_interval_s:
            return None
        self._last_emit_at = now
        if sample.total_bytes and sample.total_bytes > 0:
            return (
                f"{self.label} {format_bytes(sample.current_bytes)}"
                f"/{format_bytes(sample.total_bytes)}"
            )
        return f"{self.label} {format_bytes(sample.current_bytes)}"


async def run_backup_job(
    engine: AsyncEngine,
    settings: Settings,
    payload: dict[str, Any],
    cancel_event: asyncio.Event,
    progress: ProgressReporter,
    *,
    job_id: str | None = None,
) -> None:
    req = BackupCreateRequest.model_validate(payload)
    callback_url = validate_callback_url(req.callback_url, settings.backup_callback_allowed_hosts)
    destination_dir = resolve_backup_destination(req.destination_dir, settings)
    jobs = req.jobs or settings.backup_default_jobs
    compression_level = req.compression_level or settings.backup_default_compression_level
    artifact_id = str(uuid4())
    display_name = req.display_name or default_backup_filename(compression_level=compression_level)
    archive_path = safe_artifact_path(destination_dir, display_name)
    partial_archive_path = archive_path.with_name(f"{archive_path.name}.part")
    work_dir = (settings.backup_temp_dir / f"backup_{artifact_id}").resolve()
    dump_dir = work_dir / "dump"
    log_dir = work_dir / "logs"
    log_path = log_dir / "backup-job.ndjson"
    repo = AdminRepository(engine)
    artifact = await repo.insert_artifact(
        artifact_id=artifact_id,
        artifact_type=BACKUP_ARTIFACT_TYPE,
        state="creating",
        storage_kind="local_file",
        storage_uri=str(archive_path),
        display_name=archive_path.name,
        media_type=BACKUP_MEDIA_TYPE,
        compression="zstd",
        # T-239: tag the retention class at insert time so a scheduled backup is
        # identifiable while still in ``creating`` state (before finalize). This lets
        # the due-check find an in-flight scheduled run and avoid double-enqueue.
        retention_class=req.retention_class,
        job_id=job_id,
        manifest={
            "artifact_schema_version": 1,
            "backup": {
                "format": req.format,
                "profile": req.profile,
                "jobs": jobs,
                "compression_level": compression_level,
            },
        },
        callback_url=callback_url,
        callback_state="pending" if callback_url else None,
    )
    failure_stage = BACKUP_FAILURE_STAGE_PREFLIGHT
    disk_preflight: dict[str, Any] | None = None
    try:
        await progress(progress=0.02, stage="preflight", message="backup preflight 시작")
        _preflight_backup_tools()
        _ensure_not_cancelled(cancel_event)
        if settings.backup_require_free_space_check:
            db_size_bytes = await _query_database_size_bytes(engine)
            reference = await _query_backup_size_reference(
                engine,
                profile=req.profile,
                include_materialized_views=req.include_materialized_views,
            )
            estimate = estimate_backup_space_requirement(
                db_size_bytes=db_size_bytes,
                settings=settings,
                temp_dir=settings.backup_temp_dir,
                destination_dir=destination_dir,
                reference=reference,
                force_database_size=await _last_backup_failed_after_preflight(engine),
            )
            disk_preflight = asdict(estimate)
            await progress(
                progress=0.03,
                stage="preflight",
                message=(
                    f"disk preflight: db={format_bytes(db_size_bytes)} "
                    f"예상 아카이브={format_bytes(estimate.expected_archive_bytes)}"
                    f"({estimate.basis}) "
                    f"필요(temp/dest)={format_bytes(estimate.required_temp_bytes)}/"
                    f"{format_bytes(estimate.required_dest_bytes)} "
                    f"남길 여유(temp/dest)={format_bytes(estimate.reserve_temp_bytes)}/"
                    f"{format_bytes(estimate.reserve_dest_bytes)} "
                    f"여유(temp/dest)={format_bytes(estimate.free_temp_bytes)}/"
                    f"{format_bytes(estimate.free_dest_bytes)} same_fs={estimate.same_filesystem}"
                ),
            )
            if not estimate.ok:
                msg = (
                    "insufficient disk space for backup "
                    f"(expected archive={estimate.expected_archive_bytes}B "
                    f"basis={estimate.basis} db={db_size_bytes}B "
                    f"x factor {settings.backup_space_safety_factor}; "
                    f"required temp={estimate.required_temp_bytes}B "
                    f"dest={estimate.required_dest_bytes}B "
                    f"+ reserve temp={estimate.reserve_temp_bytes}B "
                    f"dest={estimate.reserve_dest_bytes}B; "
                    f"free temp={estimate.free_temp_bytes}B dest={estimate.free_dest_bytes}B; "
                    f"same_fs={estimate.same_filesystem}). "
                    "Set KTG_BACKUP_REQUIRE_FREE_SPACE_CHECK=false to override."
                )
                raise InvalidInputError(msg)
        failure_stage = BACKUP_FAILURE_STAGE_EXECUTION
        destination_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(destination_dir, 0o700)
        work_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(work_dir, 0o700)
        dump_dir.mkdir()
        log_dir.mkdir()
        partial_archive_path.unlink(missing_ok=True)

        manifest = await build_backup_manifest(
            engine,
            settings=settings,
            req=req,
            artifact_id=artifact.artifact_id,
            jobs=jobs,
            compression_level=compression_level,
        )
        if disk_preflight is not None:
            # load_jobs.log_tail keeps only the last lines, so the dump's size messages push the
            # preflight line out long before the backup ends (T-328).
            manifest["disk_preflight"] = disk_preflight
        dump_cmd = build_pg_dump_command(
            settings.pg_dsn,
            dump_dir,
            profile=req.profile,
            jobs=jobs,
            include_materialized_views=req.include_materialized_views,
        )
        await progress(
            progress=0.05,
            stage="dump",
            message=f"pg_dump 시작: {' '.join(dump_cmd.safe_argv)}",
        )
        await run_process_with_progress(
            dump_cmd,
            cancel_event=cancel_event,
            progress=progress,
            stage="dump",
            bounds=(0.05, 0.65),
            log_path=log_path,
            size_probe=SizeProgressProbe(dump_dir, "dump 디렉터리"),
        )
        manifest_path = work_dir / "manifest.json"
        write_json(manifest_path, manifest)
        checksums_path = work_dir / "checksums.sha256"
        await progress(
            progress=0.65,
            stage="dump",
            message=f"dump checksum 생성 시작: {format_bytes(path_size_bytes(dump_dir))}",
        )
        await write_checksums(
            checksums_path,
            roots=(manifest_path, dump_dir),
            base_dir=work_dir,
            cancel_event=cancel_event,
            progress=progress,
            bounds=(0.65, 0.70),
        )

        archive_input_bytes = path_size_bytes(work_dir)
        tar_cmd = build_tar_create_command(
            partial_archive_path,
            work_dir,
            compression_level=compression_level,
        )
        await progress(
            progress=0.70,
            stage="archive",
            message=(
                f"archive 생성 시작: {' '.join(tar_cmd.safe_argv)} "
                f"(입력 {format_bytes(archive_input_bytes)})"
            ),
        )
        await run_process_with_progress(
            tar_cmd,
            cancel_event=cancel_event,
            progress=progress,
            stage="archive",
            bounds=(0.70, 0.90),
            log_path=log_path,
            size_probe=SizeProgressProbe(
                partial_archive_path,
                "archive 파일",
                total_bytes=archive_input_bytes,
            ),
        )
        os.chmod(partial_archive_path, 0o600)

        await progress(progress=0.90, stage="checksum", message="archive sha256 계산")
        archive_sha256 = await sha256_file(
            partial_archive_path,
            cancel_event=cancel_event,
            progress=progress,
            bounds=(0.90, 0.97),
        )
        size_bytes = partial_archive_path.stat().st_size
        partial_archive_path.replace(archive_path)
        os.chmod(archive_path, 0o600)
        manifest["checksums"] = {"archive_sha256": archive_sha256}
        manifest["artifact"] = {
            "artifact_id": artifact.artifact_id,
            "storage_uri": str(archive_path),
            "size_bytes": size_bytes,
            "sha256": archive_sha256,
        }

        await progress(progress=0.97, stage="finalize", message="artifact metadata 저장")
        # T-291e: FK-link this artifact to the active serving release/snapshot it was taken
        # from (already captured in manifest["active_serving"], best-effort — None when the
        # DB had no active release yet). Mirrors the restore-side wiring in resolve_restore_*.
        active_serving = manifest.get("active_serving") or {}
        updated_artifact = await repo.update_artifact(
            artifact.artifact_id,
            state="available",
            size_bytes=size_bytes,
            sha256=archive_sha256,
            manifest=manifest,
            # T-229: record TTL so the retention janitor (T-230) and ops.artifacts
            # `expired` count have a basis. expires_at is anchored at finalize time.
            # T-239: keep the request's retention_class (``scheduled``/``pinned``/default).
            retention_class=req.retention_class or DEFAULT_BACKUP_RETENTION_CLASS,
            expires_at=artifact_expires_at(settings, req.retention_days),
            dataset_snapshot_id=active_serving.get("dataset_snapshot_id"),
            serving_release_id=active_serving.get("serving_release_id"),
            finished=True,
        )
        if updated_artifact is None:
            msg = f"backup artifact disappeared: {artifact.artifact_id}"
            raise RuntimeError(msg)
        artifact = updated_artifact
        callback_result = await deliver_callback(
            artifact,
            settings=settings,
            event="db_backup.done",
        )
        if callback_result is not None:
            await record_callback_delivery(repo, artifact, callback_result)
        await progress(progress=1.0, stage="finalize", message=f"backup 완료: {archive_path}")
    except asyncio.CancelledError:
        await repo.update_artifact(
            artifact.artifact_id,
            state="failed",
            manifest={"error": "cancelled", "failure_stage": failure_stage},
            finished=True,
        )
        raise
    except Exception as exc:
        failed = await repo.update_artifact(
            artifact.artifact_id,
            state="failed",
            manifest={"error": str(exc), "failure_stage": failure_stage},
            finished=True,
        )
        if failed is not None:
            callback_result = await deliver_callback(
                failed,
                settings=settings,
                event="db_backup.failed",
            )
            if callback_result is not None:
                await record_callback_delivery(repo, failed, callback_result)
        raise
    finally:
        partial_archive_path.unlink(missing_ok=True)
        shutil.rmtree(work_dir, ignore_errors=True)


async def _snapshot_row(
    engine: AsyncEngine, *, table: str, pk_column: str, pk_value: str
) -> dict[str, Any] | None:
    """T-292: read a row's full current content so :func:`_reinsert_row` can put it back
    after a ``replace_current`` restore's ``pg_restore --clean --if-exists`` drops and
    recreates ``table`` from the BACKUP's old content (which never had this row, since it
    didn't exist yet when the backup was taken). ``SELECT *`` (not a fixed column list) so
    this keeps working if either table gains columns later."""
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text(f"SELECT * FROM {table} WHERE {pk_column} = :pk"),
                {"pk": pk_value},
            )
        ).mappings().first()
    return dict(row) if row is not None else None


async def _snapshot_restore_audit_events(
    engine: AsyncEngine, *, job_id: str | None, maintenance_window_id: str
) -> list[dict[str, Any]]:
    """T-296: every ``ops.audit_events`` row written while setting up a ``replace_current``
    restore, on the same database ``--clean`` is about to wipe. Not just
    ``maintenance_window.authorize`` (recorded by this module, right before ``pg_restore``
    runs) — real callers also record ``maintenance_window.create`` (``resource_id`` = the
    window id, no ``job_id`` yet at that point — the window is opened before the restore job
    even exists) and ``db_restore.submit`` (``job_id`` = this restore's job id, recorded by
    the API router right after launching it, before ``run_restore_job`` itself runs). Matched
    by ``job_id`` OR ``resource_id = maintenance_window_id`` rather than a fixed action list,
    so this doesn't need updating every time a new audit call joins this setup sequence."""
    conditions = ["resource_id = :window_id"]
    params: dict[str, Any] = {"window_id": maintenance_window_id}
    if job_id is not None:
        conditions.append("job_id = :job_id")
        params["job_id"] = job_id
    async with engine.connect() as conn:
        rows = (
            await conn.execute(
                text(f"SELECT * FROM ops.audit_events WHERE {' OR '.join(conditions)}"),
                params,
            )
        ).mappings().all()
    return [dict(row) for row in rows]


async def _reinsert_row(
    engine: AsyncEngine,
    *,
    table: str,
    row: Mapping[str, Any],
    jsonb_columns: Sequence[str],
    upsert_pk: str | None = None,
) -> None:
    """Companion to :func:`_snapshot_row` — re-INSERT the exact row content captured before
    ``pg_restore`` ran. ``jsonb_columns`` must be cast explicitly (psycopg can't infer JSONB
    from a plain Python dict/list parameter the way asyncpg can).

    ``upsert_pk`` (T-296): most snapshotted rows (``load_jobs``, the restore-log artifact,
    ``ops.maintenance_windows``) are guaranteed absent after ``pg_restore --clean`` — they
    were created strictly after the backup being restored was taken, so a plain INSERT is
    correct. The source backup artifact's own ``ops.artifacts`` row is different: it was
    inserted (``state='creating'``) *before* that backup's own ``pg_dump`` ran, so the
    backup's dump — and thus the restored table — already contains a stale pre-finalization
    copy of it. Restoring the row we snapshotted (``state='available'``, real checksum) needs
    ``INSERT ... ON CONFLICT (upsert_pk) DO UPDATE``, not a plain INSERT, or it collides with
    that stale copy's primary key."""
    columns = list(row.keys())
    stmt_sql = (
        f"INSERT INTO {table} ({', '.join(columns)}) "
        f"VALUES ({', '.join(f':{c}' for c in columns)})"
    )
    if upsert_pk is not None:
        update_columns = [c for c in columns if c != upsert_pk]
        stmt_sql += f" ON CONFLICT ({upsert_pk}) DO UPDATE SET " + ", ".join(
            f"{c} = EXCLUDED.{c}" for c in update_columns
        )
    stmt = text(stmt_sql).bindparams(
        *(bindparam(c, type_=JSONB) for c in jsonb_columns if c in row)
    )
    async with engine.begin() as conn:
        await conn.execute(stmt, dict(row))


async def run_restore_job(
    engine: AsyncEngine,
    settings: Settings,
    payload: dict[str, Any],
    cancel_event: asyncio.Event,
    progress: ProgressReporter,
    *,
    job_id: str | None = None,
) -> None:
    req = RestoreCreateRequest.model_validate(payload)
    if not req.target_dsn:
        # T-312: a restore that runs with the app's own credentials (target_database) needs DB
        # lifecycle rights (new DB / cleanup via the maintenance DB). Refuse before any artifact
        # row or extraction — the Dagster db_restore op and `ktgctl restore create` hit this
        # first line; the API already refused before creating the job. An explicit target_dsn
        # carries its own credentials and is left to the operator.
        await require_db_lifecycle(engine, settings, "db_restore")
    callback_url = validate_callback_url(req.callback_url, settings.backup_callback_allowed_hosts)
    jobs = req.jobs or settings.backup_default_jobs
    repo = AdminRepository(engine)
    archive_path, source_artifact = await resolve_restore_archive(req, repo, settings)
    target_dsn = resolve_restore_target_dsn(req, settings)
    target_database = database_name_from_dsn(target_dsn)
    if target_database is None:
        msg = "restore target database name could not be resolved"
        raise InvalidInputError(msg)
    target_database = validate_database_identifier(target_database, "target_database")
    job_owns_target = False  # T-235: True only after we verify the target was empty
    # T-292: replace_current's target IS the database `repo`/`engine` are already connected
    # to — pg_restore --clean --if-exists (added so restoring onto this already-populated
    # target doesn't fail with "already exists" on every object) drops and recreates EVERY
    # table in that database from the backup's old content, including load_jobs and ops.
    # maintenance_windows. Rows this function's own caller (or this function itself, for the
    # restore_artifact below) wrote into those tables before pg_restore runs are gone the
    # same way once it completes — snapshotted here, re-inserted right after the restore
    # command succeeds (see the `req.mode == "replace_current"` block after run_process_
    # with_progress(restore_cmd, ...)).
    job_row_snapshot: dict[str, Any] | None = None
    window_row_snapshot: dict[str, Any] | None = None
    # T-296a: every ops.audit_events row written while setting up this restore (the API
    # router's db_restore.submit, the client's maintenance_window.create, and this module's
    # own maintenance_window.authorize below) is written before pg_restore and wiped the same
    # way — see _snapshot_restore_audit_events.
    audit_event_snapshots: list[dict[str, Any]] = []
    # T-296b: the source backup artifact's own ops.artifacts row is different from the other
    # three — it was inserted (state='creating') BEFORE that backup's own pg_dump ran, so the
    # backup's dump already contains a stale pre-finalization copy of it. Re-inserting the
    # snapshot we take here needs an UPSERT (see _reinsert_row's upsert_pk), not a plain
    # INSERT, or it collides with that stale copy once pg_restore recreates the table.
    source_artifact_snapshot: dict[str, Any] | None = None
    if req.mode == "replace_current":
        confirmation = validate_replace_current_restore_request(
            req,
            settings=settings,
            target_database=target_database,
        )
        window = await repo.require_active_maintenance_window(
            kind="restore",
            confirmation=confirmation,
        )
        if job_id is not None:
            job_row_snapshot = await _snapshot_row(
                engine, table="load_jobs", pk_column="job_id", pk_value=job_id
            )
        window_row_snapshot = await _snapshot_row(
            engine,
            table="ops.maintenance_windows",
            pk_column="maintenance_window_id",
            pk_value=window.maintenance_window_id,
        )
        if source_artifact is not None:
            source_artifact_snapshot = await _snapshot_row(
                engine,
                table="ops.artifacts",
                pk_column="artifact_id",
                pk_value=source_artifact.artifact_id,
            )
        await repo.record_audit_event(
            action="maintenance_window.authorize",
            actor_type="system",
            outcome="succeeded",
            payload={
                "kind": "restore",
                "mode": req.mode,
                "target_database": target_database,
                "confirmation_hash": hash_confirmation(confirmation),
                "source_artifact_id": source_artifact.artifact_id if source_artifact else None,
            },
            resource_type="maintenance_window",
            resource_id=window.maintenance_window_id,
            job_id=job_id,
        )
        audit_event_snapshots = await _snapshot_restore_audit_events(
            engine, job_id=job_id, maintenance_window_id=window.maintenance_window_id
        )
    else:
        current_database = database_name_from_dsn(settings.pg_dsn)
        if current_database == target_database:
            msg = "restore target_database must differ from the current database"
            raise InvalidInputError(msg)
        await ensure_target_database_empty(target_dsn)
        alembic_config_path()  # 긴 복원을 마친 뒤에야 없는 것을 알지 않도록 먼저 본다.
        # The target was empty when we started, so this job owns whatever it fills —
        # safe to drop/quarantine on cancel/fail (T-235).
        job_owns_target = True

    artifact_id = str(uuid4())
    work_dir = (settings.backup_temp_dir / f"restore_{artifact_id}").resolve()
    extract_dir = work_dir / "extract"
    log_dir = work_dir / "logs"
    log_path = log_dir / "restore-job.ndjson"
    restore_artifact = await repo.insert_artifact(
        artifact_id=artifact_id,
        artifact_type=RESTORE_LOG_ARTIFACT_TYPE,
        state="creating",
        storage_kind="none",
        display_name=f"restore_{target_database}_{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}",
        media_type="application/x-ndjson",
        job_id=job_id,
        manifest={
            "source_artifact_id": source_artifact.artifact_id if source_artifact else None,
            "archive_path": str(archive_path),
            "target_database": target_database,
        },
        callback_url=callback_url,
        callback_state="pending" if callback_url else None,
    )
    try:
        await progress(progress=0.02, stage="preflight", message="restore preflight 시작")
        _preflight_restore_tools()
        # T-243 fix: an allow_partial restore must reach per-file (internal) checksum
        # partitioning even for artifact_id restores. The archive-level sha256 covers the whole
        # .tar.zst, so bit rot in one dump/<id>.dat fails it too — hard-failing here would skip
        # the partial path entirely. So downgrade the archive mismatch to a recorded warning and
        # let internal checksum partitioning split skippable vs critical. Default path stays strict.
        archive_checksum_warning: str | None = None
        if req.allow_partial:
            try:
                await verify_archive_checksum(archive_path, source_artifact)
            except InvalidInputError as exc:
                archive_checksum_warning = str(exc)
                await progress(
                    progress=0.03,
                    stage="preflight",
                    message=f"부분 복원: archive sha256 불일치를 경고로 강등 — {exc}",
                )
        else:
            await verify_archive_checksum(archive_path, source_artifact)
        work_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(work_dir, 0o700)
        extract_dir.mkdir()
        log_dir.mkdir()

        extract_cmd = build_tar_extract_command(archive_path, extract_dir)
        archive_size_bytes = archive_path.stat().st_size
        await progress(
            progress=0.05,
            stage="extract",
            message=f"archive 해제 시작: {format_bytes(archive_size_bytes)}",
        )
        await run_process_with_progress(
            extract_cmd,
            cancel_event=cancel_event,
            progress=progress,
            stage="extract",
            bounds=(0.05, 0.20),
            log_path=log_path,
            size_probe=SizeProgressProbe(
                extract_dir,
                "extract 디렉터리",
                total_bytes=archive_size_bytes,
            ),
        )
        manifest = read_json(extract_dir / "manifest.json")
        dump_dir = extract_dir / "dump"
        if not dump_dir.is_dir():
            msg = f"restore archive does not contain dump directory: {archive_path}"
            raise InvalidInputError(msg)
        # T-243: allow_partial restores intact tables and skips corrupted data files; the
        # default path verifies every checksum strictly (zero regression).
        partial_restore_info: dict[str, Any] | None = None
        use_list_path: Path | None = None
        if req.allow_partial:
            partial_restore_info, use_list_path = await _plan_partial_restore(
                extract_dir,
                dump_dir,
                work_dir,
                cancel_event=cancel_event,
                progress=progress,
                archive_checksum_warning=archive_checksum_warning,
            )
        else:
            await verify_internal_checksums(extract_dir, cancel_event=cancel_event)

        # T-234: hard-fail on PostgreSQL major / PostGIS major.minor mismatch unless
        # explicitly overridden. Query the actual target DSN so external target_dsn
        # restores are checked against their own cluster, not the app's current DB.
        manifest_db = manifest.get("database") or {}
        allow_version_mismatch = (
            req.allow_version_mismatch or settings.restore_allow_version_mismatch
        )
        target_pg_version, target_gis_version = await _query_cluster_versions_for_dsn(
            target_dsn
        )
        version_block = restore_version_mismatch_blocker(
            manifest_postgres_version=manifest_db.get("postgres_version"),
            manifest_postgis_version=manifest_db.get("postgis_version"),
            target_postgres_version=target_pg_version,
            target_postgis_version=target_gis_version,
            allow_mismatch=allow_version_mismatch,
        )
        if version_block is not None:
            msg = (
                f"restore blocked by version mismatch: {version_block}. "
                "Set allow_version_mismatch=true "
                "(or KTG_RESTORE_ALLOW_VERSION_MISMATCH=true) to override."
            )
            raise InvalidInputError(msg)

        # T-312: restoring as a non-superuser (shared instance app role) must skip the
        # admin-provisioned extension/x_extension entries and ownership/ACL statements.
        target_role = await inspect_restore_target_role(target_dsn)
        use_list_path, preprovisioned_skipped = await _apply_preprovisioned_toc_filter(
            dump_dir, work_dir, use_list_path, target_role
        )
        if preprovisioned_skipped:
            await progress(
                progress=0.20,
                stage="restore",
                message=(
                    "대상 DB에 미리 설치된 extension/schema TOC "
                    f"{len(preprovisioned_skipped)}개 제외 (비-superuser 복원)"
                ),
            )
        if req.mode == "replace_current":
            await check_in_place_ops_revision(engine, dump_dir)
        restore_cmd = build_pg_restore_command(
            target_dsn,
            dump_dir,
            jobs=jobs,
            use_list=use_list_path,
            role_neutral=not target_role.is_superuser,
        )
        await progress(
            progress=0.20,
            stage="restore",
            message=(
                f"pg_restore 시작: {' '.join(restore_cmd.safe_argv)} "
                f"(dump {format_bytes(path_size_bytes(dump_dir))})"
            ),
        )
        await run_process_with_progress(
            restore_cmd,
            cancel_event=cancel_event,
            progress=progress,
            stage="restore",
            bounds=(0.20, 0.80),
            log_path=log_path,
        )
        schema_upgrade: dict[str, str | None] | None = None
        # 권한은 지금 판의 표에 준다. 옛 백업이면 먼저 head까지 올려야 그 표가 있다.
        # 덮어 복원은 판이 같을 때만 진행하므로 새 DB에서만 올린다.
        if req.mode == "new_database":
            schema_upgrade = await _upgrade_restored_database(
                target_dsn, cancel_event=cancel_event, progress=progress, log_path=log_path
            )
        # T-329: 복원한 원장은 seq가 백업 시점으로 돌아간다 — ledger_id를 새로 뽑고 singleton 행과
        # role-neutral 복원이 버린 ACL을 되살린다(옛 백업이라 원장이 없으면 아무것도 하지 않는다).
        await reset_restored_ops_console(target_dsn)
        if req.mode == "replace_current":
            # T-292/T-296: re-insert every row snapshotted before pg_restore ran, in FK
            # dependency order — load_jobs FIRST, since ops.artifacts.job_id, ops.audit_
            # events.job_id, and ops.maintenance_windows.created_by_job_id/closed_by_job_id
            # all reference it (re-inserting any of them with a job_id pg_restore just made
            # unresolvable would trade one crash for another, exactly as it did before this
            # ordering existed).
            #
            # ops.maintenance_windows goes SECOND, right after load_jobs and before the T-296
            # audit-events/source-artifact steps — deliberately, not just historically. Each
            # _reinsert_row call is its own short transaction with no shared rollback, so a
            # failure partway through this sequence leaves everything after it un-reinserted.
            # The window row is the one with an operator-visible failure mode if it's missing
            # (end_maintenance_window 404s on a documented runbook step — T-292's original
            # finding); the audit-events/source-artifact rows are comparatively low-stakes
            # (a lost/stale audit trail entry, not a broken operator workflow). Keeping the
            # highest-impact row's reinsert as early as possible minimizes the window in which
            # a failure in a LATER step could still leave it un-reinserted.
            if job_row_snapshot is not None:
                await _reinsert_row(
                    engine,
                    table="load_jobs",
                    row=job_row_snapshot,
                    jsonb_columns=("payload", "source_set", "log_tail", "payload_summary"),
                )
            if window_row_snapshot is not None:
                await _reinsert_row(
                    engine,
                    table="ops.maintenance_windows",
                    row=window_row_snapshot,
                    jsonb_columns=("blocks",),
                )
            for event_snapshot in audit_event_snapshots:
                await _reinsert_row(
                    engine,
                    table="ops.audit_events",
                    row=event_snapshot,
                    jsonb_columns=("payload_redacted",),
                )
            if source_artifact_snapshot is not None:
                await _reinsert_row(
                    engine,
                    table="ops.artifacts",
                    row=source_artifact_snapshot,
                    jsonb_columns=("manifest",),
                    upsert_pk="artifact_id",
                )
            restore_artifact = await repo.insert_artifact(
                artifact_id=artifact_id,
                artifact_type=RESTORE_LOG_ARTIFACT_TYPE,
                state="creating",
                storage_kind="none",
                display_name=restore_artifact.display_name,
                media_type="application/x-ndjson",
                job_id=job_id,
                manifest=restore_artifact.manifest,
                callback_url=callback_url,
                callback_state="pending" if callback_url else None,
            )
        if req.run_analyze:
            await progress(progress=0.80, stage="analyze", message="target DB ANALYZE 시작")
            await analyze_database(target_dsn)
        if req.run_smoke_test:
            await progress(progress=0.90, stage="validate", message="restore smoke test 시작")
            await smoke_test_restore(target_dsn)
        if req.run_consistency:
            await progress(
                progress=0.95,
                stage="validate",
                message="복원 후 consistency는 별도 target API 연결에서 수행해야 함",
            )
        reconcile_block: dict[str, Any] | None = None
        # T-292b: real post-restore counts (what's actually in the restored DB), preferred
        # over source_manifest's backup-time row_counts when available — see
        # record_restore_candidate's row_counts_override docstring.
        row_counts_override: dict[str, int] | None = None
        if req.run_row_count_check:
            # T-233: catch a silent partial restore by comparing manifest row counts /
            # MV / sppn against the restored DB. Local import avoids an import cycle.
            from kortravelgeo.infra.restore_reconcile import compare_restore_against_manifest

            await progress(
                progress=0.93, stage="validate", message="복원 후 row count reconcile 시작"
            )
            reconcile = await compare_restore_against_manifest(manifest, target_dsn)
            reconcile_block = reconcile.model_dump()
            row_counts_override = {
                diff.object: diff.actual for diff in reconcile.row_count_diffs
            }
            if not reconcile.ok:
                await progress(
                    progress=0.94,
                    stage="validate",
                    message=f"row count reconcile 경고: {'; '.join(reconcile.warnings)}",
                )
        restore_manifest = {
            "source_artifact_id": source_artifact.artifact_id if source_artifact else None,
            "archive_path": str(archive_path),
            "target_database": target_database,
            "source_manifest": manifest,
            "row_count_verification": reconcile_block,
            "partial_restore": partial_restore_info,
            "schema_upgrade": schema_upgrade,
            "preprovisioned_toc_skipped": list(preprovisioned_skipped) or None,
        }
        updated_restore_artifact = await repo.update_artifact(
            restore_artifact.artifact_id,
            state="available",
            manifest=restore_manifest,
            finished=True,
        )
        if updated_restore_artifact is None:
            msg = f"restore artifact disappeared: {restore_artifact.artifact_id}"
            raise RuntimeError(msg)
        restore_artifact = updated_restore_artifact
        await progress(
            progress=0.98,
            stage="finalize",
            message="restore snapshot/release 후보 기록",
        )
        snapshot, release = await repo.record_restore_candidate(
            restore_artifact_id=restore_artifact.artifact_id,
            target_database=target_database,
            source_manifest=manifest,
            source_artifact_id=source_artifact.artifact_id if source_artifact else None,
            job_id=job_id,
            activate=req.mode == "replace_current",
            row_counts_override=row_counts_override,
        )
        relinked_restore_artifact = await repo.update_artifact(
            restore_artifact.artifact_id,
            dataset_snapshot_id=snapshot.dataset_snapshot_id,
            serving_release_id=release.serving_release_id,
            manifest={
                **restore_manifest,
                "dataset_snapshot_id": snapshot.dataset_snapshot_id,
                "serving_release_id": release.serving_release_id,
                "release_state": release.state,
            },
        )
        if relinked_restore_artifact is not None:
            restore_artifact = relinked_restore_artifact
        await progress(
            progress=0.99,
            stage="finalize",
            message="복원 후 source quick reconcile (재구성 가능성 검증)",
        )
        source_verification = await run_restore_source_verification(
            settings,
            target_dsn=target_dsn,
            entrypoint="pg_restore",
            actor=f"system:{job_id or 'db_restore'}",
        )
        if source_verification is not None:
            restore_manifest = {
                **restore_manifest,
                "source_verification": source_verification,
            }
            await repo.update_artifact(
                restore_artifact.artifact_id,
                manifest={
                    **restore_manifest,
                    "dataset_snapshot_id": snapshot.dataset_snapshot_id,
                    "serving_release_id": release.serving_release_id,
                    "release_state": release.state,
                },
            )
        callback_result = await deliver_callback(
            restore_artifact,
            settings=settings,
            event="db_restore.done",
        )
        if callback_result is not None:
            await record_callback_delivery(repo, restore_artifact, callback_result)
        await progress(progress=1.0, stage="finalize", message=f"restore 완료: {target_database}")
    except asyncio.CancelledError:
        await repo.update_artifact(
            restore_artifact.artifact_id,
            state="failed",
            manifest={"error": "cancelled"},
            finished=True,
        )
        await _cleanup_restore_target_on_failure(
            repo,
            settings,
            mode=req.mode,
            target_dsn=target_dsn,
            job_owns_target=job_owns_target,
            job_id=job_id,
        )
        raise
    except Exception as exc:
        failed = await repo.update_artifact(
            restore_artifact.artifact_id,
            state="failed",
            manifest={"error": str(exc)},
            finished=True,
        )
        if failed is not None:
            callback_result = await deliver_callback(
                failed,
                settings=settings,
                event="db_restore.failed",
            )
            if callback_result is not None:
                await record_callback_delivery(repo, failed, callback_result)
        await _cleanup_restore_target_on_failure(
            repo,
            settings,
            mode=req.mode,
            target_dsn=target_dsn,
            job_owns_target=job_owns_target,
            job_id=job_id,
        )
        raise
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


async def _cleanup_restore_target_on_failure(
    repo: AdminRepository,
    settings: Settings,
    *,
    mode: str,
    target_dsn: str,
    job_owns_target: bool,
    job_id: str | None,
) -> None:
    """Best-effort drop/quarantine of a job-owned target on restore failure (T-235).

    Never raises (must not mask the original restore error) and never touches a
    ``replace_current`` target.
    """
    action = restore_target_cleanup_action(
        mode=mode,
        policy=settings.restore_failed_target_cleanup,
        job_owns_target=job_owns_target,
    )
    if action is None:
        return
    try:
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        result_name = await cleanup_orphan_restore_target(
            target_dsn, action=action, timestamp=timestamp
        )
        await repo.record_audit_event(
            action="db_restore.target_cleanup",
            actor_type="system",
            outcome="succeeded",
            payload={"action": action, "result": result_name},
            resource_type="load_job",
            job_id=job_id,
        )
    except Exception:
        # cleanup is best-effort; never mask the original restore error.
        with suppress(Exception):
            await repo.record_audit_event(
                action="db_restore.target_cleanup",
                actor_type="system",
                outcome="failed",
                payload={"action": action},
                resource_type="load_job",
                job_id=job_id,
            )


async def run_restore_source_verification(
    settings: Settings,
    *,
    target_dsn: str,
    entrypoint: str,
    actor: str | None,
) -> dict[str, Any] | None:
    """Run the post-restore source verification matrix (T-208, doc ~1896-1902).

    Shared by BOTH restore entrypoints — the ``pg_restore`` manifest restore (this
    module) and the ADR-036 rename hot-swap (CLI/serving path). Opens an engine on
    the restored target DB, resolves its active snapshot's ``source_match_set_id``,
    and runs ONE source ``quick`` reconcile against RustFS object availability. A
    legacy snapshot (no FK) skips the reconcile. RustFS being disabled makes this a
    no-op (verification only runs when storage is reachable). Returns the
    verification result as a dict for the restore manifest, or ``None``.
    """
    from kortravelgeo.infra.rustfs import RustfsClient, load_rustfs_config
    from kortravelgeo.infra.source_restore_service import verify_restore_source

    engine = create_async_engine(normalize_sqlalchemy_dsn(target_dsn))
    try:
        config = load_rustfs_config(settings)
        rustfs = (
            RustfsClient(config)
            if config.enabled and config.credentials_configured
            else None
        )
        try:
            result = await verify_restore_source(
                engine,
                entrypoint=entrypoint,  # type: ignore[arg-type]
                rustfs=rustfs,
                actor=actor,
                rolling_deep_days=settings.source_reconcile_rolling_deep_days,
                object_limit=settings.source_reconcile_object_limit,
            )
        except Exception:  # source verification must never fail the restore itself
            return None
    finally:
        await engine.dispose()
    return result.model_dump()


def default_backup_filename(*, compression_level: int) -> str:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{DEFAULT_BACKUP_DISPLAY_PREFIX}_{timestamp}_zstd{compression_level}.tar.zst"


def resolve_backup_destination(destination_dir: str | None, settings: Settings) -> Path:
    roots = allowed_backup_roots(settings)
    if not roots:
        msg = "KTG_BACKUP_ALLOWED_DIRS must contain at least one directory"
        raise InvalidInputError(msg)
    if destination_dir:
        raw = Path(destination_dir).expanduser()
        candidate = raw if raw.is_absolute() else roots[0] / raw
    else:
        candidate = roots[0]
    resolved = candidate.resolve(strict=False)
    if not any(_is_relative_to(resolved, root) for root in roots):
        joined = ", ".join(str(root) for root in roots)
        msg = f"backup destination escapes allowed roots: {resolved}; allowed={joined}"
        raise InvalidInputError(msg)
    return resolved


def resolve_existing_archive_path(path: str, settings: Settings) -> Path:
    roots = allowed_backup_roots(settings)
    candidate = Path(path).expanduser().resolve(strict=True)
    if not any(_is_relative_to(candidate, root) for root in roots):
        msg = f"restore archive escapes allowed roots: {candidate}"
        raise InvalidInputError(msg)
    if not candidate.is_file():
        msg = f"restore archive is not a file: {candidate}"
        raise InvalidInputError(msg)
    return candidate


def allowed_backup_roots(settings: Settings) -> tuple[Path, ...]:
    return tuple(path.expanduser().resolve(strict=False) for path in settings.backup_allowed_dirs)


def allowed_backup_copy_roots(settings: Settings) -> tuple[Path, ...]:
    """Allowed roots for off-host backup copies (T-236; falls back to backup roots)."""
    if settings.backup_copy_targets:
        return tuple(
            path.expanduser().resolve(strict=False) for path in settings.backup_copy_targets
        )
    return allowed_backup_roots(settings)


def resolve_backup_copy_target(target_dir: str, settings: Settings) -> Path:
    roots = allowed_backup_copy_roots(settings)
    if not roots:
        msg = "no allowed backup copy targets configured"
        raise InvalidInputError(msg)
    resolved = Path(target_dir).expanduser().resolve(strict=False)
    if not any(_is_relative_to(resolved, root) for root in roots):
        joined = ", ".join(str(root) for root in roots)
        msg = f"backup copy target escapes allowed roots: {resolved}; allowed={joined}"
        raise InvalidInputError(msg)
    return resolved


async def copy_backup_artifact(
    artifact: OpsArtifact,
    settings: Settings,
    *,
    target_dir: str,
) -> BackupCopyResult:
    """Copy a stored backup archive to another allowlisted dir with sha256 re-check (T-236).

    Streams the file (no full in-memory load), re-hashes the copy and compares it to the
    source; on mismatch the partial copy is removed and an error raised. Filesystem only
    (RustFS/S3 are out of scope). The 3-2-1 guard against a single disk failure.
    """
    if not artifact.storage_uri:
        msg = "backup artifact has no storage_uri"
        raise InvalidInputError(msg)
    source = resolve_existing_archive_path(artifact.storage_uri, settings)
    dest_dir = resolve_backup_copy_target(target_dir, settings)
    dest_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(dest_dir, 0o700)
    dest = safe_artifact_path(dest_dir, artifact.display_name or source.name)
    if dest.resolve(strict=False) == source.resolve(strict=False):
        msg = "backup copy target resolves to the source archive"
        raise InvalidInputError(msg)
    if dest.exists():
        msg = f"backup copy target already exists: {dest}"
        raise InvalidInputError(msg)
    event = asyncio.Event()
    source_sha256 = await sha256_file(source, cancel_event=event)
    try:
        await asyncio.to_thread(shutil.copyfile, source, dest)
        os.chmod(dest, 0o600)
        dest_sha256 = await sha256_file(dest, cancel_event=event)
        if dest_sha256 != source_sha256:
            msg = f"backup copy sha256 mismatch: {dest}"
            raise InvalidInputError(msg)
    except BaseException:
        with suppress(FileNotFoundError):
            dest.unlink()
        raise
    return BackupCopyResult(
        artifact_id=artifact.artifact_id,
        source_path=str(source),
        destination_path=str(dest),
        sha256=dest_sha256,
        verified=True,
    )


def safe_artifact_path(destination_dir: Path, display_name: str) -> Path:
    safe_name = Path(display_name).name
    if not safe_name.endswith(".tar.zst"):
        safe_name = f"{safe_name}.tar.zst"
    candidate = (destination_dir / safe_name).resolve(strict=False)
    if not _is_relative_to(candidate, destination_dir.resolve(strict=False)):
        msg = f"backup artifact path escapes destination: {display_name}"
        raise InvalidInputError(msg)
    if candidate.exists():
        stem = candidate.name.removesuffix(".tar.zst")
        candidate = candidate.with_name(f"{stem}_{uuid4().hex[:8]}.tar.zst")
    return candidate


def validate_callback_url(url: str | None, allowed_hosts: tuple[str, ...]) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        msg = "callback_url must be an http(s) URL"
        raise InvalidInputError(msg)
    allowed = {host.lower() for host in allowed_hosts}
    if parsed.hostname.lower() not in allowed:
        msg = f"callback host is not allowed: {parsed.hostname}"
        raise InvalidInputError(msg)
    return url


def build_pg_dump_command(
    dsn: str,
    dump_dir: Path,
    *,
    profile: str,
    jobs: int,
    include_materialized_views: bool = True,
) -> PreparedCommand:
    libpq_dsn, env = to_process_safe_libpq_dsn(dsn)
    # T-328: the disk preflight budgets the dump directory at about the final archive size.
    # That holds only because --format=directory compresses each table file by default
    # (gzip); never add --compress=0 / -Z0 here without revisiting
    # estimate_backup_space_requirement (tests/unit/test_backup_space_preflight.py pins it).
    argv: list[str] = [
        "pg_dump",
        "--format=directory",
        f"--jobs={jobs}",
        "--verbose",
        # T-312: owners and ACLs stay in the dump on purpose. The shared instance's only grant
        # that matters — the admin's `GRANT USAGE ON SCHEMA x_extension TO <app role>` — lives
        # solely in the dump's `ACL - SCHEMA x_extension` entry: a superuser `pg_restore --clean`
        # drops and recreates x_extension from the dump, so a --no-privileges dump would leave
        # the app role unable to resolve any PostGIS/pg_trgm function after the restore.
        # Ownership/ACL are stripped at restore time instead, only where the restoring role
        # cannot apply them (build_pg_restore_command(role_neutral=True)). --no-owner would be
        # ignored here anyway: pg_dump keeps owners in the TOC for archive formats (PG16).
        "--file",
        str(dump_dir),
        "--dbname",
        libpq_dsn,
    ]
    if profile == "lean-serving":
        argv.append("--exclude-table-data=geo_cache")
    if not include_materialized_views:
        argv.append("--exclude-table-data=mv_geocode_target")
        argv.append("--exclude-table-data=mv_geocode_text_search")
    return PreparedCommand(tuple(argv), tuple(redact_command(argv)), env or None)


def build_pg_restore_command(
    target_dsn: str,
    dump_dir: Path,
    *,
    jobs: int,
    use_list: Path | None = None,
    role_neutral: bool = False,
) -> PreparedCommand:
    libpq_dsn, env = to_process_safe_libpq_dsn(target_dsn)
    argv = [
        "pg_restore",
        "--format=directory",
        f"--jobs={jobs}",
        "--verbose",
        # T-292: --clean --if-exists so a restore over an ALREADY-POPULATED target (T-235
        # new_database mode's target is verified empty first, but replace_current's target
        # is by definition the currently-serving DB) drops each object before recreating it
        # instead of erroring "already exists" on every table/index/constraint. A no-op for
        # a genuinely empty target (IF EXISTS finds nothing to drop).
        "--clean",
        "--if-exists",
    ]
    # T-312: a non-superuser (the shared instance's app role) cannot ALTER OWNER TO another
    # role or GRANT to roles that only existed on the old dedicated instance — restore every
    # object as the restoring role and skip ACLs. A superuser restore keeps the dump's owners.
    if role_neutral:
        argv += ["--no-owner", "--no-privileges"]
    # T-243: restore only the (non-commented) entries in the filtered TOC list, skipping
    # the corrupted table data files identified by partial-restore planning.
    if use_list is not None:
        argv += ["--use-list", str(use_list)]
    argv += ["--dbname", libpq_dsn, str(dump_dir)]
    return PreparedCommand(tuple(argv), tuple(redact_command(argv)), env or None)


def build_pg_restore_list_command(dump_dir: Path) -> PreparedCommand:
    """``pg_restore -l`` (TOC listing) for partial-restore planning (T-243)."""
    argv = ["pg_restore", "--format=directory", "--list", str(dump_dir)]
    return PreparedCommand(tuple(argv), tuple(redact_command(argv)), None)


def build_tar_create_command(
    archive_path: Path,
    work_dir: Path,
    *,
    compression_level: int,
) -> PreparedCommand:
    argv = [
        "tar",
        f"--use-compress-program=zstd -T0 -{compression_level}",
        "-cf",
        str(archive_path),
        "-C",
        str(work_dir),
        "manifest.json",
        "checksums.sha256",
        "logs",
        "dump",
    ]
    return PreparedCommand(tuple(argv), tuple(argv))


def build_tar_extract_command(archive_path: Path, extract_dir: Path) -> PreparedCommand:
    argv = [
        "tar",
        "--use-compress-program=zstd",
        "-xf",
        str(archive_path),
        "-C",
        str(extract_dir),
    ]
    return PreparedCommand(tuple(argv), tuple(argv))


def redact_command(argv: list[str] | tuple[str, ...]) -> list[str]:
    redacted: list[str] = []
    redact_next = False
    for item in argv:
        if redact_next:
            redacted.append(redact_dsn(item))
            redact_next = False
            continue
        redacted.append(item)
        if item == "--dbname":
            redact_next = True
    return redacted


def to_libpq_dsn(dsn: str) -> str:
    url = make_url(dsn)
    if url.drivername.startswith("postgresql+"):
        url = url.set(drivername="postgresql")
    return url.render_as_string(hide_password=False)


def to_process_safe_libpq_dsn(dsn: str) -> tuple[str, dict[str, str]]:
    url = make_url(dsn)
    if url.drivername.startswith("postgresql+"):
        url = url.set(drivername="postgresql")
    # DB 접속 목록에서 백업·복원을 API와 구분한다. 병렬 작업의 접속에도 모두 붙는다.
    env = {"PGAPPNAME": "geo-backup"}
    if url.password:
        env["PGPASSWORD"] = url.password
        url = URL.create(
            url.drivername,
            username=url.username,
            host=url.host,
            port=url.port,
            database=url.database,
            query=url.query,
        )
    return url.render_as_string(hide_password=False), env


def normalize_sqlalchemy_dsn(dsn: str) -> str:
    if dsn.startswith("postgresql://"):
        return dsn.replace("postgresql://", "postgresql+psycopg://", 1)
    return dsn


def redact_dsn(dsn: str) -> str:
    try:
        url = make_url(dsn)
    except Exception:
        return dsn
    if url.drivername.startswith("postgresql+"):
        url = url.set(drivername="postgresql")
    return url.render_as_string(hide_password=True)


def database_name_from_dsn(dsn: str) -> str | None:
    try:
        return make_url(dsn).database
    except Exception:
        return None


def validate_database_identifier(value: str, field_name: str = "database") -> str:
    """Validate the project-supported PostgreSQL database identifier shape."""
    if not _DATABASE_IDENTIFIER_RE.fullmatch(value):
        msg = f"{field_name} must match {_DATABASE_IDENTIFIER_RE.pattern}"
        raise InvalidInputError(msg)
    return value


def quote_database_identifier(value: str) -> str:
    return f'"{validate_database_identifier(value)}"'


def quarantine_restore_database_name(target_database: str, timestamp: str) -> str:
    suffix = f"_quarantine_{timestamp}"
    max_prefix_length = _MAX_DATABASE_IDENTIFIER_LENGTH - len(suffix)
    if max_prefix_length < 1:
        msg = "quarantine timestamp suffix is too long"
        raise InvalidInputError(msg)
    base = validate_database_identifier(target_database, "target_database")[
        :max_prefix_length
    ]
    return validate_database_identifier(f"{base}{suffix}", "quarantine_database")


def resolve_restore_target_dsn(req: RestoreCreateRequest, settings: Settings) -> str:
    if req.target_dsn:
        return normalize_sqlalchemy_dsn(req.target_dsn)
    if not req.target_database:
        msg = "restore requires target_database or target_dsn"
        raise InvalidInputError(msg)
    target_database = validate_database_identifier(req.target_database, "target_database")
    current = make_url(settings.pg_dsn)
    return current.set(database=target_database).render_as_string(hide_password=False)


def validate_replace_current_restore_request(
    req: RestoreCreateRequest,
    *,
    settings: Settings,
    target_database: str,
) -> str:
    current_database = database_name_from_dsn(settings.pg_dsn)
    if current_database is None:
        msg = "current database name could not be resolved"
        raise InvalidInputError(msg)
    if req.target_dsn is not None:
        msg = "replace_current requires target_database, not target_dsn"
        raise InvalidInputError(msg)
    if req.target_database != current_database or target_database != current_database:
        msg = "replace_current target_database must match the current database"
        raise InvalidInputError(msg)
    expected = f"RESTORE {current_database}"
    if req.confirmation != expected:
        msg = f"replace_current requires confirmation: {expected}"
        raise InvalidInputError(msg)
    return expected


async def resolve_restore_archive(
    req: RestoreCreateRequest,
    repo: AdminRepository,
    settings: Settings,
) -> tuple[Path, OpsArtifact | None]:
    if req.artifact_id:
        artifact = await repo.get_artifact(req.artifact_id)
        if artifact is None or artifact.artifact_type != BACKUP_ARTIFACT_TYPE:
            raise NotFoundError(f"backup artifact not found: {req.artifact_id}")
        if artifact.state != "available" or not artifact.storage_uri:
            msg = f"backup artifact is not downloadable: {req.artifact_id}"
            raise InvalidInputError(msg)
        return resolve_existing_archive_path(artifact.storage_uri, settings), artifact
    if req.archive_path:
        return resolve_existing_archive_path(req.archive_path, settings), None
    msg = "restore requires artifact_id or archive_path"
    raise InvalidInputError(msg)


async def build_backup_manifest(
    engine: AsyncEngine,
    *,
    settings: Settings,
    req: BackupCreateRequest,
    artifact_id: str,
    jobs: int,
    compression_level: int,
) -> dict[str, Any]:
    async with engine.connect() as conn:
        db = (
            await conn.execute(
                text(
                    """
SELECT current_database() AS name,
       current_setting('server_version') AS postgres_version,
       pg_database_size(current_database())::bigint AS database_size_bytes,
       (SELECT extversion FROM pg_extension WHERE extname = 'postgis') AS postgis_version
"""
                )
            )
        ).mappings().one()
        row_counts = await collect_row_counts(conn)
        active_serving = await build_active_serving_summary(conn)
    # T-237: record reproducibility context — the active match set, its RustFS object
    # inventory verification, and the active serving release/snapshot. Best-effort: a
    # backup must always succeed, so these degrade to skipped on any failure.
    match_set_block = await _infer_source_match_set_block(engine)
    source_inventory_verification = await build_source_inventory_verification(
        settings, match_set_block
    )
    return {
        "artifact_schema_version": 1,
        "artifact_id": artifact_id,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "app_version": __version__,
        "git_commit": os.environ.get("KTG_GIT_COMMIT", "unknown"),
        "database": {
            "name": db["name"],
            "postgres_version": db["postgres_version"],
            "postgis_version": db["postgis_version"],
            "database_size_bytes": int(db["database_size_bytes"] or 0),
        },
        "backup": {
            "format": req.format,
            "compression": "zstd",
            "compression_level": compression_level,
            "jobs": jobs,
            "profile": req.profile,
            "include_materialized_views": req.include_materialized_views,
            "exclude_table_data": _excluded_table_data(req),
            "retention_days": req.retention_days or settings.backup_artifact_ttl_days,
        },
        "source_set": await infer_source_set(engine),
        "source_match_set": match_set_block,
        "source_inventory_verification": source_inventory_verification,
        "active_serving": active_serving,
        "row_counts": row_counts,
        "checksums": {},
}


def _iter_match_set_files(block: object) -> list[dict[str, Any]]:
    """Collect every per-file dict (has object_key + size_bytes) from a match-set block."""
    files: list[dict[str, Any]] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if "object_key" in node and "size_bytes" in node:
                files.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(block)
    return files


def summarize_source_inventory(
    files: list[dict[str, Any]],
    present_sizes: Mapping[str, int],
    head_errors: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Inventory-verification summary (T-237). ``present_sizes`` maps an existing
    object_key to its storage size; absent keys are missing. Pure (no I/O)."""
    total = present = missing = size_mismatch = head_error = 0
    items: list[dict[str, Any]] = []
    errors = head_errors or {}
    for file in files:
        total += 1
        key = file.get("object_key")
        if isinstance(key, str) and key in errors:
            head_error += 1
            items.append(
                {
                    "object_key": key,
                    "status": "head_error",
                    "error": errors[key],
                }
            )
            continue
        expected = file.get("size_bytes")
        if not isinstance(key, str) or key not in present_sizes:
            missing += 1
            items.append({"object_key": key, "status": "missing"})
            continue
        present += 1
        if isinstance(expected, int) and present_sizes[key] != expected:
            size_mismatch += 1
            items.append({"object_key": key, "status": "size_mismatch"})
        else:
            items.append({"object_key": key, "status": "ok"})
    return {
        "total": total,
        "present": present,
        "missing": missing,
        "size_mismatch": size_mismatch,
        "head_error": head_error,
        "ok": missing == 0 and size_mismatch == 0 and head_error == 0,
        "secret_included": False,
        "items": items,
    }


async def build_source_inventory_verification(
    settings: Settings,
    match_set_block: dict[str, Any] | None,
) -> dict[str, Any]:
    """HEAD each active match-set object and summarize presence/size (T-237).

    Skipped (never an error) when there is no active match set or RustFS is
    unavailable, so the backup still completes. Secrets are never recorded.
    """
    if match_set_block is None:
        return {"skipped": True, "reason": "no_active_match_set"}
    from kortravelgeo.infra.rustfs import RustfsClient, load_rustfs_config

    config = load_rustfs_config(settings)
    if not (config.enabled and config.credentials_configured):
        return {"skipped": True, "reason": "rustfs_unavailable"}
    files = _iter_match_set_files(match_set_block)
    client = RustfsClient(config)
    present_sizes: dict[str, int] = {}
    head_errors: dict[str, str] = {}
    for file in files:
        key = file.get("object_key")
        if not isinstance(key, str):
            continue
        try:
            head = await client.head_object(key)
        except NotFoundError:
            continue
        except Exception as exc:
            head_errors[key] = f"{type(exc).__name__}: {exc}"
            continue
        present_sizes[key] = head.size
    return summarize_source_inventory(files, present_sizes, head_errors=head_errors)


async def build_active_serving_summary(conn: Any) -> dict[str, Any] | None:
    """Active serving release/snapshot/match-set ids at backup time (T-237), or None."""
    with suppress(Exception):
        row = (
            await conn.execute(
                text(
                    "SELECT r.serving_release_id::text AS release, "
                    "r.dataset_snapshot_id::text AS snapshot, "
                    "s.source_match_set_id::text AS match_set "
                    "FROM ops.serving_releases r "
                    "LEFT JOIN ops.dataset_snapshots s "
                    "ON s.dataset_snapshot_id = r.dataset_snapshot_id "
                    "WHERE r.state = 'active' ORDER BY r.created_at DESC LIMIT 1"
                )
            )
        ).mappings().first()
        if row is not None:
            return {
                "serving_release_id": row["release"],
                "dataset_snapshot_id": row["snapshot"],
                "source_match_set_id": row["match_set"],
            }
    return None


async def _infer_source_match_set_block(engine: AsyncEngine) -> dict[str, Any] | None:
    """Active match set manifest block (T-208, doc ~1848-1886), or ``None``.

    Records "what source archives reconstruct this DB" — the active match set's
    id/name/profile/``source_set_hash``/``yyyymm_by_category`` + per-category group
    with per-file ``sha256``/``size_bytes``/``object_key``/``storage_uri`` +
    ``omitted_optional`` — WITHOUT copying the archives. ``None`` when there is no
    active match set (a legacy / fresh DB).
    """
    from kortravelgeo.infra.source_restore_service import read_active_match_set_block

    block = await read_active_match_set_block(engine)
    return block.as_manifest() if block is not None else None


def _excluded_table_data(req: BackupCreateRequest) -> list[str]:
    excluded: list[str] = []
    if req.profile == "lean-serving":
        excluded.append("geo_cache")
    if not req.include_materialized_views:
        excluded.extend(["mv_geocode_target", "mv_geocode_text_search"])
    return excluded


async def collect_row_counts(conn: Any) -> dict[str, int]:
    row_counts: dict[str, int] = {}
    for name in ROW_COUNT_OBJECTS:
        exists = await conn.scalar(text("SELECT to_regclass(:name)"), {"name": f"public.{name}"})
        if exists is None:
            continue
        count = await conn.scalar(text(f"SELECT count(*)::bigint FROM public.{name}"))
        row_counts[name] = int(count or 0)
    return row_counts


async def infer_source_set(engine: AsyncEngine) -> dict[str, Any]:
    tables = {
        "juso": "tl_juso_text",
        "parcel_link": "tl_juso_parcel_link",
        "locsum": "tl_locsum_entrc",
        "navi": "tl_navi_buld_centroid",
        "shp": "tl_spbd_buld_polygon",
        "roadaddr_entrance": "tl_roadaddr_entrc",
    }
    # T-319: 원천 테이블 전수 scan(max(source_yyyymm)) 대신 load_manifest를 읽는다.
    async with engine.connect() as conn:
        yyyymm_by_kind = await source_yyyymm_by_kind(conn, tables)
    values = {value for value in yyyymm_by_kind.values() if value}
    return {
        "yyyymm_by_kind": yyyymm_by_kind,
        "mixed_yyyymm": len(values) > 1,
    }


async def run_process_with_progress(
    cmd: PreparedCommand,
    *,
    cancel_event: asyncio.Event,
    progress: ProgressReporter,
    stage: str,
    bounds: tuple[float, float],
    log_path: Path,
    size_probe: SizeProgressProbe | None = None,
) -> None:
    with log_path.open("a", encoding="utf-8") as log_file:
        _write_log(log_file, stage=stage, message=f"exec: {' '.join(cmd.safe_argv)}")
        process = await asyncio.create_subprocess_exec(
            *cmd.argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env={**os.environ, **(cmd.env or {})},
        )
        assert process.stdout is not None
        line_count = 0
        while True:
            if cancel_event.is_set():
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), timeout=10)
                except TimeoutError:
                    process.kill()
                    await process.wait()
                raise asyncio.CancelledError
            try:
                line = await asyncio.wait_for(process.stdout.readline(), timeout=1)
            except TimeoutError:
                if process.returncode is not None:
                    break
                sample = size_probe.sample() if size_probe is not None else None
                await progress(
                    progress=_estimated_progress(bounds, line_count, sample),
                    stage=stage,
                    message=(
                        size_probe.maybe_message(sample)
                        if size_probe is not None and sample is not None
                        else None
                    ),
                )
                continue
            if not line:
                if process.returncode is not None or process.stdout.at_eof():
                    break
                continue
            line_count += 1
            decoded = line.decode("utf-8", errors="replace").rstrip()
            _write_log(log_file, stage=stage, message=decoded)
            sample = size_probe.sample() if size_probe is not None else None
            size_message = (
                size_probe.maybe_message(sample)
                if size_probe is not None and sample is not None
                else None
            )
            message = _trim_message(decoded)
            if size_message is not None:
                message = _trim_message(f"{message} ({size_message})")
            await progress(
                progress=_estimated_progress(bounds, line_count, sample),
                stage=stage,
                message=message,
            )
        return_code = await process.wait()
        if return_code != 0:
            _write_log(log_file, stage=stage, message=f"exit={return_code}")
            msg = f"{stage} command failed ({return_code}): {' '.join(cmd.safe_argv)}"
            raise RuntimeError(msg)


def _estimated_progress(
    bounds: tuple[float, float],
    line_count: int,
    sample: SizeProgressSample | None = None,
) -> float:
    start, end = bounds
    line_value = start + (end - start) * min(0.98, line_count / 200)
    if sample is None or sample.total_bytes is None or sample.total_bytes <= 0:
        return min(end, line_value)
    size_fraction = min(0.98, sample.current_bytes / sample.total_bytes)
    size_value = start + (end - start) * size_fraction
    return min(end, max(line_value, size_value))


def _trim_message(message: str) -> str:
    return message if len(message) <= 500 else f"{message[:497]}..."


def path_size_bytes(path: Path) -> int:
    if path.is_file():
        return _safe_path_size(path)
    if not path.is_dir():
        return 0
    total = 0
    try:
        for child in path.rglob("*"):
            if child.is_file():
                total += _safe_path_size(child)
    except OSError:
        return total
    return total


def _safe_path_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def format_bytes(value: int) -> str:
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    size = float(max(0, value))
    for unit in units:
        if size < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{int(size)} B"


def _write_log(log_file: Any, *, stage: str, message: str) -> None:
    payload = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "stage": stage,
        "message": message,
    }
    log_file.write(json.dumps(payload, ensure_ascii=False) + "\n")
    log_file.flush()


async def sha256_file(
    path: Path,
    *,
    cancel_event: asyncio.Event,
    progress: ProgressReporter | None = None,
    bounds: tuple[float, float] | None = None,
) -> str:
    digest = hashlib.sha256()
    total = path.stat().st_size  # noqa: ASYNC240
    read_bytes = 0
    last_emit_at = 0.0
    with path.open("rb") as fh:
        while True:
            _ensure_not_cancelled(cancel_event)
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            read_bytes += len(chunk)
            if progress is not None and bounds is not None and total > 0:
                start, end = bounds
                value = start + (end - start) * min(1.0, read_bytes / total)
                now = monotonic()
                message = None
                if now - last_emit_at >= 5.0 or read_bytes >= total:
                    last_emit_at = now
                    message = (
                        f"checksum {format_bytes(read_bytes)}/{format_bytes(total)}"
                    )
                await progress(progress=value, stage="checksum", message=message)
    return digest.hexdigest()


async def write_checksums(
    target: Path,
    *,
    roots: tuple[Path, ...],
    base_dir: Path,
    cancel_event: asyncio.Event,
    progress: ProgressReporter | None = None,
    bounds: tuple[float, float] | None = None,
) -> None:
    lines: list[str] = []
    files = [path for root in roots for path in _iter_checksum_files(root)]
    total_bytes = sum(_safe_path_size(path) for path in files)
    processed_bytes = 0
    last_emit_at = 0.0
    for path in files:
        digest = await sha256_file(path, cancel_event=cancel_event)
        processed_bytes += _safe_path_size(path)
        lines.append(f"{digest}  {path.relative_to(base_dir).as_posix()}")
        if progress is not None and bounds is not None and total_bytes > 0:
            start, end = bounds
            value = start + (end - start) * min(1.0, processed_bytes / total_bytes)
            now = monotonic()
            message = None
            if now - last_emit_at >= 5.0 or processed_bytes >= total_bytes:
                last_emit_at = now
                message = (
                    f"dump checksum {format_bytes(processed_bytes)}"
                    f"/{format_bytes(total_bytes)}"
                )
            await progress(progress=value, stage="dump", message=message)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")  # noqa: ASYNC240
    os.chmod(target, 0o600)


async def verify_internal_checksums(
    extract_dir: Path,
    *,
    cancel_event: asyncio.Event,
) -> None:
    checksum_file = extract_dir / "checksums.sha256"
    if not checksum_file.is_file():
        msg = "restore archive is missing checksums.sha256"
        raise InvalidInputError(msg)
    for line in checksum_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, relative = line.split("  ", 1)
        path = extract_dir / relative
        if not path.is_file():
            msg = f"restore archive checksum target missing: {relative}"
            raise InvalidInputError(msg)
        actual = await sha256_file(path, cancel_event=cancel_event)
        if actual != digest:
            msg = f"restore archive checksum mismatch: {relative}"
            raise InvalidInputError(msg)


async def collect_internal_checksum_failures(
    extract_dir: Path,
    *,
    cancel_event: asyncio.Event,
) -> list[str]:
    """T-243: like :func:`verify_internal_checksums` but collect ALL bad relative paths.

    Returns every corrupted-or-missing file (sha256 mismatch or absent target) instead of
    raising on the first. Used only by the ``allow_partial`` restore path; a missing
    ``checksums.sha256`` is still a hard failure (there is nothing to verify against).
    """
    checksum_file = extract_dir / "checksums.sha256"
    if not checksum_file.is_file():
        msg = "restore archive is missing checksums.sha256"
        raise InvalidInputError(msg)
    failures: list[str] = []
    for line in checksum_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, relative = line.split("  ", 1)
        path = extract_dir / relative
        if not path.is_file():
            failures.append(relative)
            continue
        actual = await sha256_file(path, cancel_event=cancel_event)
        if actual != digest:
            failures.append(relative)
    return failures


async def _plan_partial_restore(
    extract_dir: Path,
    dump_dir: Path,
    work_dir: Path,
    *,
    cancel_event: asyncio.Event,
    progress: ProgressReporter,
    archive_checksum_warning: str | None = None,
) -> tuple[dict[str, Any] | None, Path | None]:
    """Plan a best-effort partial restore (T-243): which tables to skip + the use-list file.

    Returns ``(None, None)`` when nothing is corrupted (normal full restore). Raises if a
    critical file (``manifest.json``/``dump/toc.dat``) is corrupted — there is no trustworthy
    TOC to selectively restore from. Otherwise writes a filtered ``pg_restore --use-list`` and
    returns the ``partial_restore`` manifest block describing the skipped tables.
    ``archive_checksum_warning`` (downgraded archive-level sha256 mismatch) is recorded for
    traceability even when every per-file checksum still passes.
    """
    from kortravelgeo.infra.partial_restore import (
        build_partial_restore_uselist,
        partial_restore_block,
        partition_checksum_failures,
    )

    failures = await collect_internal_checksum_failures(extract_dir, cancel_event=cancel_event)
    if not failures:
        if archive_checksum_warning is not None:
            # Archive sha256 differed but every internal checksum passed → the dump payload is
            # intact (corruption was outside it). Record it and proceed with a full restore.
            return {
                "enabled": False,
                "skipped_count": 0,
                "archive_sha256_warning": archive_checksum_warning,
            }, None
        return None, None
    partition = partition_checksum_failures(failures)
    if not partition.can_partial_restore:
        msg = "partial restore impossible; critical files corrupted: " + ", ".join(
            partition.critical
        )
        raise InvalidInputError(msg)
    toc_lines = await capture_pg_restore_toc(dump_dir)
    use_list = build_partial_restore_uselist(toc_lines, partition.skippable_data_ids)
    use_list_path = work_dir / "partial-use-list.txt"
    use_list_path.write_text("\n".join(use_list.lines) + "\n", encoding="utf-8")
    os.chmod(use_list_path, 0o600)
    await progress(
        progress=0.19,
        stage="restore",
        message=(
            f"부분 복원(비상): 손상 테이블 데이터 {len(use_list.skipped_ids)}개 스킵, "
            "나머지만 복원"
        ),
    )
    block = partial_restore_block(partition, use_list)
    if archive_checksum_warning is not None:
        block["archive_sha256_warning"] = archive_checksum_warning
    return block, use_list_path


async def inspect_restore_target_role(target_dsn: str) -> RestoreTargetRole:
    """How the restoring role sees the target DB (T-312): superuser? + unmanageable extensions.

    Queried on the restore target itself (``pg_extension``/``pg_namespace`` are per-database).
    """
    target_engine = create_async_engine(normalize_sqlalchemy_dsn(target_dsn))
    try:
        async with target_engine.connect() as conn:
            row = (await conn.execute(text(RESTORE_TARGET_ROLE_SQL))).mappings().one()
    finally:
        await target_engine.dispose()
    return RestoreTargetRole(
        is_superuser=bool(row["is_superuser"]),
        unmanaged_extensions=tuple(row["extensions"] or ()),
        unmanaged_extension_schemas=tuple(row["schemas"] or ()),
    )


async def _apply_preprovisioned_toc_filter(
    dump_dir: Path,
    work_dir: Path,
    use_list_path: Path | None,
    target_role: RestoreTargetRole,
) -> tuple[Path | None, tuple[str, ...]]:
    """Comment out the target's admin-provisioned extension/schema TOC entries (T-312).

    Composes with a T-243 partial-restore use-list (filters that list instead of the full TOC).
    Returns the use-list to pass to ``pg_restore`` and the skipped entries; a superuser target
    (nothing unmanageable) returns ``use_list_path`` unchanged.
    """
    if not (target_role.unmanaged_extensions or target_role.unmanaged_extension_schemas):
        return use_list_path, ()
    toc_lines = (
        (await asyncio.to_thread(use_list_path.read_text, encoding="utf-8")).splitlines()
        if use_list_path is not None
        else await capture_pg_restore_toc(dump_dir)
    )
    filtered = filter_preprovisioned_toc(
        toc_lines,
        extensions=target_role.unmanaged_extensions,
        schemas=target_role.unmanaged_extension_schemas,
    )
    if not filtered.skipped_entries:
        return use_list_path, ()
    filtered_path = work_dir / "restore-use-list.txt"
    filtered_path.write_text("\n".join(filtered.lines) + "\n", encoding="utf-8")
    os.chmod(filtered_path, 0o600)
    return filtered_path, filtered.skipped_entries


async def _upgrade_restored_database(
    target_dsn: str,
    *,
    cancel_event: asyncio.Event,
    progress: ProgressReporter,
    log_path: Path,
) -> dict[str, str | None] | None:
    dsn = normalize_sqlalchemy_dsn(target_dsn)
    restored = await restored_revision(dsn)
    if restored is None:  # Alembic을 쓰지 않은 DB
        return None
    revision, owner = restored
    config_path = alembic_config_path()
    head = await asyncio.to_thread(head_revision, config_path)
    result = {"from": revision, "to": revision, "image_head": head}
    if revision == head:
        return result
    if not await asyncio.to_thread(is_known_revision, revision, config_path):
        await progress(
            progress=0.79,
            stage="restore_migrate",
            message=f"이 이미지가 모르는 판이라 올리지 않음: {revision}",
        )
        return result
    argv = upgrade_argv(config_path)
    # env.py의 로깅 설정이 이 프로세스의 로거를 끄지 않도록 따로 실행한다.
    await run_process_with_progress(
        PreparedCommand(argv=argv, safe_argv=argv, env=upgrade_env(dsn, config_path, owner)),
        cancel_event=cancel_event,
        progress=progress,
        stage="restore_migrate",
        bounds=(0.79, 0.80),
        log_path=log_path,
    )
    return {**result, "to": head}


async def check_in_place_ops_revision(engine: AsyncEngine, dump_dir: Path) -> None:
    """Keep a migrated runtime installation compatible across an in-place restore."""
    async with engine.connect() as conn:
        if await conn.scalar(text("SELECT to_regclass('public.alembic_version')")) is None:
            return
        current = await conn.scalar(text("SELECT version_num FROM public.alembic_version"))
        if not await conn.scalar(text(
            "SELECT EXISTS (SELECT FROM pg_roles WHERE rolname = :role "
            "AND has_schema_privilege(oid, to_regnamespace('ops'), 'USAGE'))"
        ), {"role": RUNTIME_ROLE}):
            return
    process = await asyncio.create_subprocess_exec(
        "pg_restore", "--format=directory", "--data-only", "--table=alembic_version",
        "--schema=public", "--file=-", str(dump_dir),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    stdout, _ = await process.communicate()
    copy_rows = re.findall(
        rb"^COPY public[.]alembic_version [(]version_num[)] FROM stdin;\n([^\n]+)\n\\[.]$",
        stdout, flags=re.MULTILINE,
    )
    if process.returncode or not current or copy_rows != [str(current).encode()]:
        raise InvalidInputError(
            "restore archive must match the current Alembic revision when Geo ops runtime "
            "grants are active; restore into a separate database and upgrade it first"
        )


async def capture_pg_restore_toc(dump_dir: Path) -> list[str]:
    """Run ``pg_restore -l`` and return the TOC listing lines (T-243)."""
    prepared = build_pg_restore_list_command(dump_dir)
    process = await asyncio.create_subprocess_exec(
        *prepared.argv,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=prepared.env,
    )
    stdout, stderr = await process.communicate()
    if process.returncode != 0:
        detail = stderr.decode("utf-8", errors="replace")[:500]
        msg = f"pg_restore -l failed (corrupt toc.dat?): {detail}"
        raise InvalidInputError(msg)
    return stdout.decode("utf-8", errors="replace").splitlines()


async def verify_archive_checksum(archive_path: Path, artifact: OpsArtifact | None) -> None:
    if artifact is None or artifact.sha256 is None:
        return
    event = asyncio.Event()

    async def noop(
        *,
        progress: float | None = None,
        stage: str | None = None,
        message: str | None = None,
    ) -> None:
        _ = (progress, stage, message)

    actual = await sha256_file(archive_path, cancel_event=event, progress=noop)
    if actual != artifact.sha256:
        msg = f"backup archive sha256 mismatch: {artifact.artifact_id}"
        raise InvalidInputError(msg)


async def _noop_progress(
    *,
    progress: float | None = None,
    stage: str | None = None,
    message: str | None = None,
) -> None:
    _ = (progress, stage, message)


async def verify_backup_artifact(
    artifact: OpsArtifact,
    settings: Settings,
    *,
    mode: str = "quick",
) -> BackupVerifyResult:
    """Non-destructive integrity check of a stored backup (T-231).

    ``quick`` = recompute the archive sha256 and compare to the recorded value.
    ``deep`` = also extract to a temp dir, verify the internal ``checksums.sha256``
    and that ``manifest.json`` parses with required fields. Corruption is returned
    as a structured ``ok=False`` result (with ``errors``), never raised.
    """
    event = asyncio.Event()
    errors: list[str] = []
    archive_sha256: str | None = None
    archive_matches: bool | None = None
    internal_ok: bool | None = None
    manifest_ok: bool | None = None
    row_counts: dict[str, int] | None = None

    def _build() -> BackupVerifyResult:
        return BackupVerifyResult(
            artifact_id=artifact.artifact_id,
            mode="deep" if mode == "deep" else "quick",
            ok=not errors,
            archive_sha256=archive_sha256,
            archive_sha256_matches=archive_matches,
            internal_checksums_ok=internal_ok,
            manifest_ok=manifest_ok,
            row_counts=row_counts,
            errors=tuple(errors),
        )

    if not artifact.storage_uri:
        errors.append("backup artifact has no storage_uri")
        return _build()
    try:
        archive_path = resolve_existing_archive_path(artifact.storage_uri, settings)
    except (FileNotFoundError, InvalidInputError) as exc:
        errors.append(f"archive unavailable: {exc}")
        return _build()

    archive_sha256 = await sha256_file(archive_path, cancel_event=event)
    if artifact.sha256 is not None:
        archive_matches = archive_sha256 == artifact.sha256
        if not archive_matches:
            errors.append("archive sha256 mismatch")

    if mode == "deep":
        work_dir = (
            settings.backup_temp_dir / f"verify_{artifact.artifact_id}_{uuid4().hex}"
        ).resolve()
        extract_dir = work_dir / "extract"
        log_path = work_dir / "verify.ndjson"
        try:
            work_dir.mkdir(parents=True)
            extract_dir.mkdir()
            await run_process_with_progress(
                build_tar_extract_command(archive_path, extract_dir),
                cancel_event=event,
                progress=_noop_progress,
                stage="verify",
                bounds=(0.0, 1.0),
                log_path=log_path,
            )
            try:
                await verify_internal_checksums(extract_dir, cancel_event=event)
                internal_ok = True
            except InvalidInputError as exc:
                internal_ok = False
                errors.append(str(exc))
            manifest_path = extract_dir / "manifest.json"
            if not manifest_path.is_file():
                manifest_ok = False
                errors.append("manifest.json missing")
            else:
                try:
                    manifest = read_json(manifest_path)
                    missing = [k for k in ("database", "backup", "row_counts") if k not in manifest]
                    manifest_ok = not missing
                    raw_counts = manifest.get("row_counts")
                    if isinstance(raw_counts, dict):
                        row_counts = {
                            str(k): int(v)
                            for k, v in raw_counts.items()
                            if isinstance(v, (int, float))
                        }
                    if missing:
                        errors.append(f"manifest missing fields: {', '.join(missing)}")
                except Exception as exc:
                    manifest_ok = False
                    errors.append(f"manifest parse failed: {exc}")
        except Exception as exc:
            errors.append(f"archive extract failed: {exc}")
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    return _build()


def _postgres_major(version: str | None) -> int | None:
    if not version:
        return None
    match = re.match(r"\s*(\d+)", version)
    return int(match.group(1)) if match else None


def _postgis_major_minor(version: str | None) -> str | None:
    if not version:
        return None
    match = re.match(r"\s*(\d+)\.(\d+)", version)
    return f"{match.group(1)}.{match.group(2)}" if match else None


def check_restore_version_compatibility(
    *,
    manifest_postgres_version: str | None,
    manifest_postgis_version: str | None,
    target_postgres_version: str | None,
    target_postgis_version: str | None,
) -> list[str]:
    """Version-mismatch notes between a backup and a restore target (empty = OK).

    Flags PostgreSQL **major** (16 vs 17) and PostGIS **major.minor** differences;
    PostgreSQL minor/patch (16.3 vs 16.4) is allowed. Shared by the restore dry-run
    (warnings, T-232) and the hard-fail version guard (T-234).
    """
    notes: list[str] = []
    src_pg = _postgres_major(manifest_postgres_version)
    tgt_pg = _postgres_major(target_postgres_version)
    if src_pg is not None and tgt_pg is not None and src_pg != tgt_pg:
        notes.append(f"PostgreSQL major mismatch: backup {src_pg} vs target {tgt_pg}")
    src_gis = _postgis_major_minor(manifest_postgis_version)
    tgt_gis = _postgis_major_minor(target_postgis_version)
    if src_gis is not None and tgt_gis is not None and src_gis != tgt_gis:
        notes.append(f"PostGIS major.minor mismatch: backup {src_gis} vs target {tgt_gis}")
    return notes


def restore_target_cleanup_action(
    *,
    mode: str,
    policy: str,
    job_owns_target: bool,
) -> str | None:
    """Whether/how to clean a partially-filled restore target on cancel/fail (T-235).

    ``replace_current`` (the live serving DB) is **never** auto-cleaned. Otherwise only
    a target this job filled (verified empty at start → ``job_owns_target``) is eligible;
    ``policy`` selects ``drop`` | ``quarantine`` (rename) | ``keep`` (returns ``None``).
    """
    if mode == "replace_current" or not job_owns_target:
        return None
    if policy in ("drop", "quarantine"):
        return policy
    return None


async def cleanup_orphan_restore_target(
    target_dsn: str,
    *,
    action: str,
    timestamp: str,
) -> str:
    """Drop or quarantine (rename) a restore target via a maintenance connection (T-235).

    Returns the dropped name (``drop``) or the new quarantine name (``quarantine``).
    Runs in AUTOCOMMIT because DROP/ALTER DATABASE cannot run in a transaction.
    """
    url = make_url(target_dsn)
    target_db = url.database
    if not target_db:
        msg = "cannot clean restore target: DSN has no database"
        raise InvalidInputError(msg)
    target_db = validate_database_identifier(target_db, "target_database")
    # str(url) masks the password as "***" (SQLAlchemy URL.__str__ default) — that silently
    # broke this maintenance connection whenever the DSN carries a real password, so the
    # drop/quarantine cleanup on restore failure/cancel always failed (#299, caught by an
    # actual live run of the fault-injection suite). render_as_string(hide_password=False)
    # keeps the real credentials.
    maintenance_engine = create_async_engine(
        url.set(database="postgres").render_as_string(hide_password=False),
        isolation_level="AUTOCOMMIT",
    )
    try:
        async with maintenance_engine.connect() as conn:
            await conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :db AND pid <> pg_backend_pid()"
                ),
                {"db": target_db},
            )
            if action == "drop":
                await conn.execute(
                    text(f"DROP DATABASE IF EXISTS {quote_database_identifier(target_db)}")
                )
                return target_db
            quarantine_name = quarantine_restore_database_name(target_db, timestamp)
            await conn.execute(
                text(
                    "ALTER DATABASE "
                    f"{quote_database_identifier(target_db)} "
                    f"RENAME TO {quote_database_identifier(quarantine_name)}"
                )
            )
            return quarantine_name
    finally:
        await maintenance_engine.dispose()


def restore_version_mismatch_blocker(
    *,
    manifest_postgres_version: str | None,
    manifest_postgis_version: str | None,
    target_postgres_version: str | None,
    target_postgis_version: str | None,
    allow_mismatch: bool,
) -> str | None:
    """Block message if a restore should hard-fail on version mismatch, else ``None``.

    T-234: a major PostgreSQL / major.minor PostGIS difference blocks the restore
    unless ``allow_mismatch`` is set. Reuses :func:`check_restore_version_compatibility`.
    """
    notes = check_restore_version_compatibility(
        manifest_postgres_version=manifest_postgres_version,
        manifest_postgis_version=manifest_postgis_version,
        target_postgres_version=target_postgres_version,
        target_postgis_version=target_postgis_version,
    )
    if notes and not allow_mismatch:
        return "; ".join(notes)
    return None


async def _query_cluster_versions(engine: AsyncEngine) -> tuple[str | None, str | None]:
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT current_setting('server_version') AS pg, "
                    "(SELECT extversion FROM pg_extension WHERE extname='postgis') AS gis"
                )
            )
        ).mappings().one()
    return row["pg"], row["gis"]


async def _query_cluster_versions_for_dsn(target_dsn: str) -> tuple[str | None, str | None]:
    target_engine = create_async_engine(normalize_sqlalchemy_dsn(target_dsn))
    try:
        return await _query_cluster_versions(target_engine)
    finally:
        await target_engine.dispose()


async def run_restore_dry_run(
    engine: AsyncEngine,
    settings: Settings,
    req: RestoreCreateRequest,
) -> RestoreDryRunResult:
    """Preflight a restore without running pg_restore (T-232).

    Resolves+checksums the archive, extracts to a temp dir to verify the internal
    ``checksums.sha256`` and ``manifest.json``, checks target restorability, and
    compares versions — returning ``can_restore`` + ``blockers`` + ``warnings``.
    Never mutates the target; never spawns pg_restore.
    """
    blockers: list[str] = []
    warnings: list[str] = []
    archive_ok: bool | None = None
    internal_ok: bool | None = None
    manifest_ok: bool | None = None
    backup_pg: str | None = None
    backup_gis: str | None = None
    target_pg: str | None = None
    target_gis: str | None = None
    row_counts: dict[str, int] | None = None
    repo = AdminRepository(engine)
    target_dsn = resolve_restore_target_dsn(req, settings)
    target_database = database_name_from_dsn(target_dsn)
    current_database = database_name_from_dsn(settings.pg_dsn)
    if target_database is not None:
        target_database = validate_database_identifier(target_database, "target_database")

    if not req.target_dsn:
        # T-312: mirror run_restore_job's capability gate so can_restore stays honest.
        try:
            await require_db_lifecycle(engine, settings, "db_restore")
        except UnsupportedOnInstanceError as exc:
            blockers.append(f"{exc.message} ({exc.hint})" if exc.hint else exc.message)
        except Exception as exc:
            blockers.append(f"DB lifecycle capability check failed: {exc}")

    if req.mode == "replace_current":
        if target_database != current_database:
            blockers.append("replace_current target must match the current database")
    elif current_database == target_database:
        blockers.append("new_database target must differ from the current database")
    else:
        try:
            await ensure_target_database_empty(target_dsn)
        except InvalidInputError as exc:
            blockers.append(f"target not restorable: {exc}")
        except Exception as exc:
            blockers.append(f"target not restorable: {exc}")

    try:
        archive_path, source_artifact = await resolve_restore_archive(req, repo, settings)
    except (InvalidInputError, NotFoundError, FileNotFoundError) as exc:
        blockers.append(f"archive unavailable: {exc}")
        return RestoreDryRunResult(
            can_restore=False,
            mode=req.mode,
            target_database=target_database,
            blockers=tuple(blockers),
            warnings=tuple(warnings),
        )

    try:
        await verify_archive_checksum(archive_path, source_artifact)
        archive_ok = True
    except InvalidInputError as exc:
        archive_ok = False
        blockers.append(str(exc))

    work_dir = (settings.backup_temp_dir / f"dryrun_{uuid4().hex}").resolve()
    extract_dir = work_dir / "extract"
    log_path = work_dir / "dryrun.ndjson"
    event = asyncio.Event()
    try:
        work_dir.mkdir(parents=True)
        extract_dir.mkdir()
        await run_process_with_progress(
            build_tar_extract_command(archive_path, extract_dir),
            cancel_event=event,
            progress=_noop_progress,
            stage="dryrun",
            bounds=(0.0, 1.0),
            log_path=log_path,
        )
        try:
            await verify_internal_checksums(extract_dir, cancel_event=event)
            internal_ok = True
        except InvalidInputError as exc:
            internal_ok = False
            blockers.append(str(exc))
        manifest_path = extract_dir / "manifest.json"
        if not manifest_path.is_file():
            manifest_ok = False
            blockers.append("manifest.json missing")
        else:
            try:
                manifest = read_json(manifest_path)
                db_block = manifest.get("database") or {}
                backup_pg = db_block.get("postgres_version")
                backup_gis = db_block.get("postgis_version")
                raw_counts = manifest.get("row_counts")
                if isinstance(raw_counts, dict):
                    row_counts = {
                        str(k): int(v)
                        for k, v in raw_counts.items()
                        if isinstance(v, (int, float))
                    }
                manifest_ok = all(k in manifest for k in ("database", "backup", "row_counts"))
                if not manifest_ok:
                    blockers.append("manifest missing required fields")
                if manifest.get("source_match_set"):
                    warnings.append(
                        "manifest carries a source match set "
                        "(run-validation reconstructable after restore)"
                    )
            except Exception as exc:
                manifest_ok = False
                blockers.append(f"manifest parse failed: {exc}")
    except Exception as exc:
        blockers.append(f"archive extract failed: {exc}")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    try:
        target_pg, target_gis = await _query_cluster_versions_for_dsn(target_dsn)
    except Exception as exc:
        blockers.append(f"target version query failed: {exc}")
    version_notes = check_restore_version_compatibility(
        manifest_postgres_version=backup_pg,
        manifest_postgis_version=backup_gis,
        target_postgres_version=target_pg,
        target_postgis_version=target_gis,
    )
    if version_notes:
        # mirror the actual guard (T-234): a mismatch blocks unless override is set.
        if req.allow_version_mismatch or settings.restore_allow_version_mismatch:
            warnings.extend(version_notes)
        else:
            blockers.extend(version_notes)

    return RestoreDryRunResult(
        can_restore=not blockers,
        mode=req.mode,
        target_database=target_database,
        blockers=tuple(blockers),
        warnings=tuple(warnings),
        archive_sha256_ok=archive_ok,
        internal_checksums_ok=internal_ok,
        manifest_ok=manifest_ok,
        backup_postgres_version=backup_pg,
        backup_postgis_version=backup_gis,
        target_postgres_version=target_pg,
        target_postgis_version=target_gis,
        row_counts=row_counts,
    )


def _iter_checksum_files(root: Path) -> tuple[Path, ...]:
    if root.is_file():
        return (root,)
    return tuple(sorted(path for path in root.rglob("*") if path.is_file()))


def write_json(path: Path, value: Mapping[str, Any]) -> None:
    payload = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)
    path.write_text(payload, encoding="utf-8")
    os.chmod(path, 0o600)


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        msg = f"manifest not found: {path}"
        raise InvalidInputError(msg)
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        msg = f"manifest must be a JSON object: {path}"
        raise InvalidInputError(msg)
    return value


async def ensure_target_database_empty(target_dsn: str) -> None:
    engine = create_async_engine(target_dsn)
    try:
        async with engine.connect() as conn:
            count = await conn.scalar(
                text(
                    """
SELECT count(*)::bigint
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE n.nspname IN ('public', 'ops')
   AND c.relkind IN ('r','p','m')
"""
                )
            )
    finally:
        await engine.dispose()
    if int(count or 0) > 0:
        msg = "restore target database is not empty"
        raise InvalidInputError(msg)


async def reset_restored_ops_console(target_dsn: str) -> bool:
    engine = create_async_engine(target_dsn)
    try:
        return await reset_ops_console_after_restore(engine)
    finally:
        await engine.dispose()


async def analyze_database(target_dsn: str) -> None:
    engine = create_async_engine(target_dsn)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("ANALYZE"))
    finally:
        await engine.dispose()


async def smoke_test_restore(target_dsn: str) -> None:
    engine = create_async_engine(target_dsn)
    try:
        async with engine.connect() as conn:
            table_count = await conn.scalar(
                text(
                    """
SELECT count(*)::bigint
  FROM information_schema.tables
 WHERE table_schema IN ('public', 'ops')
"""
                )
            )
            postgis = await conn.scalar(
                text("SELECT count(*)::bigint FROM pg_extension WHERE extname = 'postgis'")
            )
            # T-312: the app role (= the target DB's owner on the shared instance) resolves
            # PostGIS/pg_trgm through its search_path, which needs USAGE on the extension
            # schema. A restore that dropped the admin's grant on x_extension still passes the
            # checks above, then fails every geocode after the swap — catch it here. Only the
            # extensions geo calls are checked: an unrelated one (e.g. postgis_tiger_geocoder's
            # `tiger` from template_postgis) must not fail a restore / roll back a hot-swap.
            usage_result = await conn.execute(
                text(
                    """
SELECT DISTINCT d.datdba::regrole::text AS db_owner, n.nspname::text AS schema_name
  FROM pg_extension e
  JOIN pg_namespace n ON n.oid = e.extnamespace
  JOIN pg_database d ON d.datname = current_database()
 WHERE e.extname IN ('postgis', 'pg_trgm', 'unaccent')
   AND NOT has_schema_privilege(d.datdba, n.oid, 'USAGE')
 ORDER BY 1, 2
"""
                )
            )
            no_usage = usage_result.mappings().all()
    finally:
        await engine.dispose()
    if int(table_count or 0) == 0:
        msg = "restore smoke test found no public/ops tables"
        raise InvalidInputError(msg)
    if int(postgis or 0) == 0:
        msg = "restore smoke test found no postgis extension"
        raise InvalidInputError(msg)
    if no_usage:
        owner = no_usage[0]["db_owner"]
        schemas = ", ".join(sorted({row["schema_name"] for row in no_usage}))
        msg = (
            f"restore smoke test: database owner {owner} has no USAGE on extension schema "
            f"{schemas} (PostGIS/pg_trgm calls would fail) — "
            f"GRANT USAGE ON SCHEMA {schemas} TO {owner}"
        )
        raise InvalidInputError(msg)


async def deliver_callback(
    artifact: OpsArtifact,
    *,
    settings: Settings,
    event: str,
) -> CallbackDeliveryResult | None:
    if not artifact.callback_url:
        return None
    validate_callback_url(artifact.callback_url, settings.backup_callback_allowed_hosts)
    attempts = max(1, settings.backup_callback_max_attempts)
    backoff_s = settings.backup_callback_backoff_ms / 1_000
    callback_ids: list[str] = []
    last_error: str | None = None
    try:
        async with httpx.AsyncClient(
            timeout=5.0, **call_log_client_kwargs("backup-callback")
        ) as client:
            for attempt in range(1, attempts + 1):
                callback_id = f"cb_{uuid4().hex}"
                callback_ids.append(callback_id)
                timestamp = datetime.now(UTC).isoformat(timespec="seconds")
                body = callback_payload_bytes(
                    artifact,
                    event=event,
                    callback_id=callback_id,
                    timestamp=timestamp,
                    attempt=attempt,
                    max_attempts=attempts,
                )
                headers = callback_headers(
                    settings,
                    event=event,
                    callback_id=callback_id,
                    timestamp=timestamp,
                    body=body,
                )
                try:
                    response = await client.post(
                        artifact.callback_url,
                        content=body,
                        headers=headers,
                    )
                    response.raise_for_status()
                    return CallbackDeliveryResult(
                        state="delivered",
                        attempts=attempt,
                        callback_ids=tuple(callback_ids),
                    )
                except Exception as exc:
                    last_error = str(exc)
                    if attempt < attempts and backoff_s > 0:
                        await asyncio.sleep(exponential_delay(backoff_s, attempt - 1))
    except Exception as exc:
        last_error = str(exc)
    return CallbackDeliveryResult(
        state="failed",
        attempts=len(callback_ids) or 1,
        callback_ids=tuple(callback_ids),
        last_error=last_error,
    )


async def record_callback_delivery(
    repo: AdminRepository,
    artifact: OpsArtifact,
    result: CallbackDeliveryResult,
) -> None:
    manifest = dict(artifact.manifest)
    manifest["callback_delivery"] = {
        "state": result.state,
        "attempts": result.attempts,
        "callback_ids": list(result.callback_ids),
        "last_error": result.last_error,
        "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    await repo.update_artifact(
        artifact.artifact_id,
        callback_state=result.state,
        manifest=manifest,
    )


def callback_payload_bytes(
    artifact: OpsArtifact,
    *,
    event: str,
    callback_id: str,
    timestamp: str,
    attempt: int,
    max_attempts: int,
) -> bytes:
    payload = {
        "event": event,
        "callback_id": callback_id,
        "timestamp": timestamp,
        "attempt": attempt,
        "max_attempts": max_attempts,
        "artifact_id": artifact.artifact_id,
        "artifact_type": artifact.artifact_type,
        "state": artifact.state,
        "size_bytes": artifact.size_bytes,
        "sha256": artifact.sha256,
        "job_id": artifact.job_id,
    }
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


def callback_headers(
    settings: Settings,
    *,
    event: str,
    callback_id: str,
    timestamp: str,
    body: bytes,
) -> dict[str, str]:
    signature = callback_signature(
        settings,
        callback_id=callback_id,
        timestamp=timestamp,
        body=body,
    )
    return {
        "content-type": "application/json",
        "x-kor-travel-geo-event": event,
        "x-kor-travel-geo-callback-id": callback_id,
        "x-kor-travel-geo-timestamp": timestamp,
        "x-kor-travel-geo-signature": f"sha256={signature}",
    }


def callback_signature(
    settings: Settings,
    *,
    callback_id: str,
    timestamp: str,
    body: bytes,
) -> str:
    message = timestamp.encode() + b"." + callback_id.encode() + b"." + body
    return hmac.new(_callback_secret(settings), message, hashlib.sha256).hexdigest()


def backup_download_token(artifact: OpsArtifact, settings: Settings) -> str:
    key = _download_token_secret(settings)
    message = f"{artifact.artifact_id}:{artifact.sha256 or ''}".encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def validate_download_token(artifact: OpsArtifact, settings: Settings, token: str) -> None:
    expected = backup_download_token(artifact, settings)
    if not secrets.compare_digest(expected, token):
        msg = "invalid backup download token"
        raise InvalidInputError(msg)


def backup_download_url(artifact: OpsArtifact, settings: Settings) -> str:
    token = backup_download_token(artifact, settings)
    return f"/v1/admin/backups/{artifact.artifact_id}/download?token={token}"


def _download_token_secret(settings: Settings) -> bytes:
    secret = settings.backup_download_token_secret
    if secret is not None:
        return secret.get_secret_value().encode()
    return hashlib.sha256(settings.pg_dsn.encode()).digest()


def _callback_secret(settings: Settings) -> bytes:
    secret = settings.backup_callback_secret
    if secret is not None:
        return secret.get_secret_value().encode()
    return _download_token_secret(settings)


def _preflight_backup_tools() -> None:
    missing = [name for name in ("pg_dump", "tar", "zstd") if shutil.which(name) is None]
    if missing:
        msg = f"backup tools missing: {', '.join(missing)}"
        raise InvalidInputError(msg)


@dataclass(frozen=True, slots=True)
class BackupSizeReference:
    """Size of the most recent finished backup with the same dump shape (T-328).

    ``archive_bytes`` is the final ``.tar.zst`` size and ``db_size_bytes`` the
    ``pg_database_size`` recorded in that backup's manifest. Their ratio is the observed
    dump/database ratio (odroid 2026-07~12: 0.096~0.134 for ``serving-ready``), far below
    the old ``db_size x factor`` assumption — indexes and MV storage are not dumped and
    ``pg_dump --format=directory`` compresses table data.
    """

    archive_bytes: int
    db_size_bytes: int


@dataclass(frozen=True, slots=True)
class BackupSpaceEstimate:
    """Disk-space sufficiency estimate for a backup (T-228, T-328).

    ``expected_archive_bytes`` is chosen by ``basis``:

    * ``database_size`` — the whole ``pg_database_size``. Used right after a backup that
      failed past the preflight (it may have hit ENOSPC mid-dump, so the cheap estimate is
      not trusted again until a backup succeeds).
    * ``previous_backup`` — the newest finished backup of the same shape, scaled up by
      database growth since then, when that is larger than the ratio floor.
    * ``database_ratio`` — ``db_size x backup_space_min_archive_ratio``. The floor: covers
      a missing reference (first backup) and references that no longer represent the data
      (taken from a near-empty bootstrap DB, before/after bloat or VACUUM FULL).

    The dump directory (temp) and the archive (destination) are each budgeted at
    ``expected_archive_bytes x backup_space_safety_factor`` — the compressed directory dump
    and its zstd tar are about the same size (see ``build_pg_dump_command``). When temp and
    destination share a filesystem, both coexist during ``tar`` so their requirements are
    summed. On top, ``reserve_*_bytes`` must remain free afterwards: the disk is shared with
    the PostgreSQL data directory, which must not be starved by a backup.
    """

    db_size_bytes: int
    expected_archive_bytes: int
    basis: str
    required_temp_bytes: int
    required_dest_bytes: int
    reserve_temp_bytes: int
    reserve_dest_bytes: int
    free_temp_bytes: int
    free_dest_bytes: int
    same_filesystem: bool
    ok: bool


# Two ``disk_usage`` readings of one filesystem taken back to back can differ by whatever
# other writers did in between; this is the drift still treated as "the same free figure".
_SAME_FS_FREE_TOLERANCE_BYTES = 1024**3


def _existing_ancestor(path: Path) -> Path:
    """Nearest existing ancestor of ``path`` (so ``disk_usage`` works pre-mkdir)."""
    candidate = path.expanduser().resolve(strict=False)
    while not candidate.exists() and candidate != candidate.parent:
        candidate = candidate.parent
    return candidate


def _same_filesystem(a: Path, b: Path) -> bool:
    try:
        return a.stat().st_dev == b.stat().st_dev
    except OSError:
        return a == b


def _usage_looks_like_same_filesystem(
    *, temp_total: int, temp_free: int, dest_total: int, dest_free: int
) -> bool:
    """Same total size and (almost) the same free bytes → treat as one filesystem (T-328).

    ``st_dev`` misses this case in a container: the default temp dir lives on the overlay
    root while the destination is a bind mount, so the device ids differ even though both
    are the same NVMe filesystem (odroid: identical total/free on every failed preflight,
    ``same_fs=False``). Two genuinely separate disks of identical size and free bytes are
    also taken as one; that only makes the check stricter (requirements summed), never
    looser.
    """
    return (
        temp_total > 0
        and temp_total == dest_total
        and abs(temp_free - dest_free) <= _SAME_FS_FREE_TOLERANCE_BYTES
    )


def _expected_archive_bytes(
    *,
    db_size_bytes: int,
    reference: BackupSizeReference | None,
    min_ratio: float,
    force_database_size: bool,
) -> tuple[int, str]:
    if force_database_size:
        return db_size_bytes, "database_size"
    floor = int(db_size_bytes * min_ratio)
    if reference is None or reference.archive_bytes <= 0 or reference.db_size_bytes <= 0:
        return floor, "database_ratio"
    # Scale by growth only: a database that shrank since the reference keeps the reference
    # size (a smaller dump is not something to bet free space on).
    growth = max(1.0, db_size_bytes / reference.db_size_bytes)
    scaled = int(reference.archive_bytes * growth)
    if scaled > floor:
        return scaled, "previous_backup"
    return floor, "database_ratio"


def _free_reserve_bytes(settings: Settings, total_bytes: int) -> int:
    return max(
        settings.backup_space_min_free_reserve_bytes,
        int(total_bytes * settings.backup_space_min_free_reserve_ratio),
    )


def estimate_backup_space_requirement(
    *,
    db_size_bytes: int,
    settings: Settings,
    temp_dir: Path,
    destination_dir: Path,
    reference: BackupSizeReference | None = None,
    force_database_size: bool = False,
) -> BackupSpaceEstimate:
    factor = settings.backup_space_safety_factor
    expected_archive, basis = _expected_archive_bytes(
        db_size_bytes=db_size_bytes,
        reference=reference,
        min_ratio=settings.backup_space_min_archive_ratio,
        force_database_size=force_database_size,
    )
    required_temp = int(expected_archive * factor)
    required_dest = int(expected_archive * factor)
    temp_anchor = _existing_ancestor(temp_dir)
    dest_anchor = _existing_ancestor(destination_dir)
    temp_usage = shutil.disk_usage(temp_anchor)
    dest_usage = shutil.disk_usage(dest_anchor)
    free_temp = temp_usage.free
    free_dest = dest_usage.free
    reserve_temp = _free_reserve_bytes(settings, temp_usage.total)
    reserve_dest = _free_reserve_bytes(settings, dest_usage.total)
    same_fs = _same_filesystem(temp_anchor, dest_anchor) or _usage_looks_like_same_filesystem(
        temp_total=temp_usage.total,
        temp_free=free_temp,
        dest_total=dest_usage.total,
        dest_free=free_dest,
    )
    if same_fs:
        reserve = max(reserve_temp, reserve_dest)
        ok = min(free_temp, free_dest) >= required_temp + required_dest + reserve
    else:
        ok = free_temp >= required_temp + reserve_temp and free_dest >= required_dest + reserve_dest
    return BackupSpaceEstimate(
        db_size_bytes=db_size_bytes,
        expected_archive_bytes=expected_archive,
        basis=basis,
        required_temp_bytes=required_temp,
        required_dest_bytes=required_dest,
        reserve_temp_bytes=reserve_temp,
        reserve_dest_bytes=reserve_dest,
        free_temp_bytes=free_temp,
        free_dest_bytes=free_dest,
        same_filesystem=same_fs,
        ok=ok,
    )


async def _query_backup_size_reference(
    engine: AsyncEngine, *, profile: str, include_materialized_views: bool
) -> BackupSizeReference | None:
    """Newest finished db_backup with the same profile/MV choice, or ``None`` (T-328).

    Only rows with a recorded ``size_bytes`` (i.e. the archive was finalized) count; the
    file itself may since have expired or been deleted — its size is still a valid sample.
    Any query/cast error yields ``None`` (ratio floor) instead of failing the backup.
    """
    try:
        async with engine.connect() as conn:
            row = (
                await conn.execute(
                    text(
                        """
SELECT size_bytes,
       (manifest -> 'database' ->> 'database_size_bytes')::bigint AS db_size_bytes
  FROM ops.artifacts
 WHERE artifact_type = :artifact_type
   AND size_bytes IS NOT NULL
   AND state IN ('available', 'expired', 'deleted')
   AND manifest -> 'backup' ->> 'profile' = :profile
   AND COALESCE((manifest -> 'backup' ->> 'include_materialized_views')::boolean, true)
       = :include_mv
   AND manifest -> 'database' ->> 'database_size_bytes' IS NOT NULL
 ORDER BY created_at DESC
 LIMIT 1
"""
                    ),
                    {
                        "artifact_type": BACKUP_ARTIFACT_TYPE,
                        "profile": profile,
                        "include_mv": include_materialized_views,
                    },
                )
            ).first()
    except Exception:  # an estimate input must never fail the backup
        _LOG.warning("backup size reference query failed; using the ratio floor", exc_info=True)
        return None
    if row is None:
        return None
    return BackupSizeReference(archive_bytes=int(row[0]), db_size_bytes=int(row[1]))


async def _last_backup_failed_after_preflight(engine: AsyncEngine) -> bool:
    """True if the newest settled db_backup failed past the disk preflight (T-328).

    Such a failure may be ENOSPC mid-dump, so the next attempt budgets the whole database
    size until a backup succeeds again. ``creating`` rows (including the current attempt's
    own artifact) are ignored, and an operator cancel is not a disk signal. A query error
    counts as "no" — the ratio floor still applies.
    """
    try:
        async with engine.connect() as conn:
            stage = await conn.scalar(
                text(
                    """
SELECT CASE
         WHEN state = 'failed' AND manifest ->> 'error' IS DISTINCT FROM 'cancelled'
         THEN manifest ->> 'failure_stage'
       END
  FROM ops.artifacts
 WHERE artifact_type = :artifact_type
   AND state <> 'creating'
 ORDER BY created_at DESC
 LIMIT 1
"""
                ),
                {"artifact_type": BACKUP_ARTIFACT_TYPE},
            )
    except Exception:  # an estimate input must never fail the backup
        _LOG.warning("last backup failure lookup failed; assuming none", exc_info=True)
        return False
    return bool(stage == BACKUP_FAILURE_STAGE_EXECUTION)


async def _query_database_size_bytes(engine: AsyncEngine) -> int:
    async with engine.connect() as conn:
        value: int | None = (
            await conn.execute(
                text("SELECT pg_database_size(current_database())::bigint AS size")
            )
        ).scalar_one()
    return int(value or 0)


def _preflight_restore_tools() -> None:
    missing = [name for name in ("pg_restore", "tar", "zstd") if shutil.which(name) is None]
    if missing:
        msg = f"restore tools missing: {', '.join(missing)}"
        raise InvalidInputError(msg)


def _ensure_not_cancelled(cancel_event: asyncio.Event) -> None:
    if cancel_event.is_set():
        raise asyncio.CancelledError


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def artifact_expires_at(settings: Settings, retention_days: int | None) -> datetime:
    days = retention_days or settings.backup_artifact_ttl_days
    return datetime.now(UTC) + timedelta(days=days)
