"""T-228/T-328 backup disk-space fail-fast preflight.

``estimate_backup_space_requirement`` budgets dump (temp) and archive (destination) at
``expected_archive x backup_space_safety_factor`` each, plus a free-space reserve that must
remain afterwards. The expected archive is the larger of the newest finished backup of the
same shape (scaled by database growth) and ``db_size x backup_space_min_archive_ratio``;
right after a backup that failed past the preflight it is the whole ``pg_database_size``.
When temp and destination share a filesystem their requirements are summed against the
single free figure. Tests mock ``shutil.disk_usage`` so they are device-independent.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from kortravelgeo.infra import backup
from kortravelgeo.infra.backup import (
    BackupSizeReference,
    build_pg_dump_command,
    estimate_backup_space_requirement,
)
from kortravelgeo.settings import Settings

GiB = 1024**3


def _settings(
    factor: float = 1.3,
    *,
    min_ratio: float = 1.0,
    reserve_bytes: int = 0,
    reserve_ratio: float = 0.0,
) -> Settings:
    """Arithmetic-only settings: ratio floor 1.0 (= db size) and no reserve unless asked."""
    return Settings(
        backup_space_safety_factor=factor,
        backup_space_min_archive_ratio=min_ratio,
        backup_space_min_free_reserve_bytes=reserve_bytes,
        backup_space_min_free_reserve_ratio=reserve_ratio,
    )


@pytest.fixture
def dirs(tmp_path: Path) -> tuple[Path, Path]:
    temp = tmp_path / "temp"
    dest = tmp_path / "dest"
    temp.mkdir()
    dest.mkdir()
    return temp, dest


def _same_fs_free(monkeypatch: pytest.MonkeyPatch, free: int, total: int | None = None) -> None:
    """Both anchors on one filesystem (same tmp_path device and same usage figures)."""
    monkeypatch.setattr(
        backup.shutil,
        "disk_usage",
        lambda _p: SimpleNamespace(total=total or free * 10, used=0, free=free),
    )


def test_required_bytes_apply_safety_factor(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _same_fs_free(monkeypatch, 1_000_000)
    est = estimate_backup_space_requirement(
        db_size_bytes=100, settings=_settings(1.3), temp_dir=temp, destination_dir=dest
    )
    assert est.required_temp_bytes == 130
    assert est.required_dest_bytes == 130
    assert est.same_filesystem is True
    assert est.ok is True


def test_same_filesystem_requires_dump_plus_archive(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs  # both under tmp_path → same device
    # need temp(130) + dest(130) = 260 on the single filesystem.
    _same_fs_free(monkeypatch, 200)
    est = estimate_backup_space_requirement(
        db_size_bytes=100, settings=_settings(1.3), temp_dir=temp, destination_dir=dest
    )
    assert est.same_filesystem is True
    assert est.ok is False  # 200 < 260

    _same_fs_free(monkeypatch, 300)
    est_ok = estimate_backup_space_requirement(
        db_size_bytes=100, settings=_settings(1.3), temp_dir=temp, destination_dir=dest
    )
    assert est_ok.ok is True  # 300 >= 260


def test_different_filesystem_checks_each_independently(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    monkeypatch.setattr(backup, "_same_filesystem", lambda _a, _b: False)
    # temp has plenty (200 >= 130) but dest is short (100 < 130) → overall fail.
    monkeypatch.setattr(
        backup.shutil,
        "disk_usage",
        lambda p: SimpleNamespace(
            total=1_000 if Path(p).name == "dest" else 2_000,
            used=0,
            free=100 if Path(p).name == "dest" else 200,
        ),
    )
    est = estimate_backup_space_requirement(
        db_size_bytes=100, settings=_settings(1.3), temp_dir=temp, destination_dir=dest
    )
    assert est.same_filesystem is False
    assert est.ok is False


def test_zero_size_database_is_trivially_ok(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _same_fs_free(monkeypatch, 0, total=1)
    est = estimate_backup_space_requirement(
        db_size_bytes=0, settings=_settings(), temp_dir=temp, destination_dir=dest
    )
    assert est.required_temp_bytes == 0
    assert est.ok is True


def test_existing_ancestor_walks_up_to_existing_dir(tmp_path: Path) -> None:
    nested = tmp_path / "a" / "b" / "c"  # does not exist
    assert backup._existing_ancestor(nested) == tmp_path.resolve()


def test_settings_defaults() -> None:
    settings = Settings()
    assert settings.backup_require_free_space_check is True
    assert settings.backup_space_safety_factor == pytest.approx(1.3)
    assert settings.backup_space_min_archive_ratio == pytest.approx(0.2)
    assert settings.backup_space_min_free_reserve_bytes == 20 * GiB
    assert settings.backup_space_min_free_reserve_ratio == pytest.approx(0.02)


def test_dump_stays_compressed_for_the_temp_budget(tmp_path: Path) -> None:
    """The temp budget ≈ archive size assumes directory-format default compression."""
    cmd = build_pg_dump_command(
        "postgresql://u:p@localhost:5432/db", tmp_path / "dump", profile="serving-ready", jobs=4
    )
    assert "--format=directory" in cmd.argv
    assert not any(
        a.startswith(("--compress", "-Z")) or a == "--no-compression" for a in cmd.argv
    )


# --- T-328: odroid 2026-12-03 — 63 scheduled db_backup runs failed this preflight ---------
#
# Real numbers from the failed runs' error messages and ops.artifacts (read-only):
# pg_database_size 48,957,126,335 B, free 52.4~62.0 GB (56,692,240,384 B on the last one)
# on the shared NVMe for both temp and destination (container overlay root vs bind mount →
# st_dev differs), while every finished serving-ready archive was ~4.76 GB (0.0973 of db).
_ODROID_DB_SIZE = 48_957_126_335
_ODROID_FREE = 56_692_240_384
_ODROID_FREE_MIN = 52_440_805_376
_ODROID_TOTAL = 1_006_980_812_800
_ODROID_REFERENCE = BackupSizeReference(archive_bytes=4_764_146_827, db_size_bytes=48_961_115_839)


def _odroid_disk(monkeypatch: pytest.MonkeyPatch, free: int = _ODROID_FREE) -> None:
    # Both anchors report the same NVMe filesystem, but stat() device ids differ
    # (overlay vs bind mount) — exactly what the failed runs logged as same_fs=False.
    monkeypatch.setattr(backup, "_same_filesystem", lambda _a, _b: False)
    monkeypatch.setattr(
        backup.shutil,
        "disk_usage",
        lambda _p: SimpleNamespace(total=_ODROID_TOTAL, used=0, free=free),
    )


def test_odroid_20261203_old_formula_reproduces_the_failure(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _odroid_disk(monkeypatch)
    # The pre-T-328 budget: whole db size per side (floor 1.0), no reserve.
    est = estimate_backup_space_requirement(
        db_size_bytes=_ODROID_DB_SIZE, settings=_settings(1.3), temp_dir=temp, destination_dir=dest
    )
    assert est.required_temp_bytes == int(_ODROID_DB_SIZE * 1.3)  # 63.6 GB
    assert est.ok is False


@pytest.mark.parametrize("free", [_ODROID_FREE, _ODROID_FREE_MIN])
def test_odroid_20261203_passes_with_defaults(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path], free: int
) -> None:
    temp, dest = dirs
    _odroid_disk(monkeypatch, free)
    est = estimate_backup_space_requirement(
        db_size_bytes=_ODROID_DB_SIZE,
        settings=Settings(),
        temp_dir=temp,
        destination_dir=dest,
        reference=_ODROID_REFERENCE,
    )
    # The reference (0.097 of db) is below the 0.2 floor → floor wins: 9.79 GB archive.
    assert est.basis == "database_ratio"
    assert est.expected_archive_bytes == int(_ODROID_DB_SIZE * 0.2)
    # Recognised as one filesystem despite different st_dev → dump + archive summed
    # (≈25.5 GB) + reserve max(20 GiB, 2% of 1 TB) ≈ 21.5 GB ≈ 47 GB ≤ 52.4 GB.
    assert est.same_filesystem is True
    assert est.reserve_temp_bytes == 20 * GiB
    need = est.required_temp_bytes + est.required_dest_bytes + est.reserve_temp_bytes
    assert 46_000_000_000 < need < 48_000_000_000
    assert est.ok is True


def test_reserve_blocks_a_backup_that_would_starve_the_shared_disk(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    # 40 GB free: dump + archive (≈25.5 GB) fit, but would leave < 20 GiB for PostgreSQL.
    _odroid_disk(monkeypatch, 40_000_000_000)
    est = estimate_backup_space_requirement(
        db_size_bytes=_ODROID_DB_SIZE, settings=Settings(), temp_dir=temp, destination_dir=dest
    )
    assert est.required_temp_bytes + est.required_dest_bytes < 40_000_000_000
    assert est.ok is False


def test_reserve_ratio_applies_on_a_large_filesystem(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _same_fs_free(monkeypatch, 10**12, total=4 * 10**12)
    est = estimate_backup_space_requirement(
        db_size_bytes=1, settings=Settings(), temp_dir=temp, destination_dir=dest
    )
    assert est.reserve_temp_bytes == int(4 * 10**12 * 0.02)  # 80 GB > 20 GiB


def test_different_filesystems_each_keep_their_reserve(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    monkeypatch.setattr(backup, "_same_filesystem", lambda _a, _b: False)
    monkeypatch.setattr(
        backup.shutil,
        "disk_usage",
        lambda p: SimpleNamespace(
            total=1_000 if Path(p).name == "dest" else 2_000,
            used=0,
            free=150 if Path(p).name == "dest" else 1_000,
        ),
    )
    settings = _settings(1.0, reserve_bytes=60)
    est = estimate_backup_space_requirement(
        db_size_bytes=100, settings=settings, temp_dir=temp, destination_dir=dest
    )
    assert est.same_filesystem is False
    assert est.ok is False  # dest: 150 < 100 + 60


def test_failure_past_preflight_forces_database_size(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _odroid_disk(monkeypatch)
    est = estimate_backup_space_requirement(
        db_size_bytes=_ODROID_DB_SIZE,
        settings=Settings(),
        temp_dir=temp,
        destination_dir=dest,
        reference=_ODROID_REFERENCE,
        force_database_size=True,
    )
    assert est.basis == "database_size"
    assert est.expected_archive_bytes == _ODROID_DB_SIZE
    assert est.ok is False  # 2 x 63.6 GB + reserve does not fit 56.7 GB


def test_large_reference_ratio_beats_the_floor(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _same_fs_free(monkeypatch, 10**12)
    est = estimate_backup_space_requirement(
        db_size_bytes=1_000,
        settings=_settings(1.0, min_ratio=0.2),
        temp_dir=temp,
        destination_dir=dest,
        reference=BackupSizeReference(archive_bytes=400, db_size_bytes=1_000),
    )
    assert est.basis == "previous_backup"
    assert est.expected_archive_bytes == 400


def test_reference_scales_with_database_growth(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _same_fs_free(monkeypatch, 10**12)
    est = estimate_backup_space_requirement(
        db_size_bytes=2_000,
        settings=_settings(1.0, min_ratio=0.2),
        temp_dir=temp,
        destination_dir=dest,
        reference=BackupSizeReference(archive_bytes=500, db_size_bytes=1_000),
    )
    assert est.basis == "previous_backup"
    assert est.expected_archive_bytes == 1_000  # db doubled → archive budget doubled


def test_tiny_bootstrap_reference_with_huge_growth_hits_the_floor(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    """Reviewer repro: a reference from a near-empty DB (60 KB of 9 MB) scaled to 48.9 GB
    gave 0.33 GB vs ~4.76 GB real. The ratio floor keeps it at 0.2 x db."""
    temp, dest = dirs
    _same_fs_free(monkeypatch, 10**13)
    est = estimate_backup_space_requirement(
        db_size_bytes=48_900_000_000,
        settings=Settings(),
        temp_dir=temp,
        destination_dir=dest,
        reference=BackupSizeReference(archive_bytes=60_000, db_size_bytes=9_000_000),
    )
    assert est.basis == "database_ratio"
    assert est.expected_archive_bytes == int(48_900_000_000 * 0.2)  # ≥ 2x the real 4.76 GB


def test_shrink_then_grow_keeps_the_floor(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    """Reference from a bloated 100 GB db (5 GB archive); after VACUUM FULL + reload the db
    is 100 GB again but with twice the data (~10 GB real archive). Growth = 1 → the
    reference says 5 GB; the floor (20 GB) still covers the real dump."""
    temp, dest = dirs
    _same_fs_free(monkeypatch, 10**13)
    est = estimate_backup_space_requirement(
        db_size_bytes=100_000_000_000,
        settings=Settings(),
        temp_dir=temp,
        destination_dir=dest,
        reference=BackupSizeReference(archive_bytes=5_000_000_000, db_size_bytes=100_000_000_000),
    )
    assert est.expected_archive_bytes == 20_000_000_000 > 10_000_000_000


@pytest.mark.parametrize(
    "reference",
    [
        None,
        BackupSizeReference(archive_bytes=0, db_size_bytes=1_000),
        BackupSizeReference(archive_bytes=100, db_size_bytes=0),
    ],
)
def test_unusable_reference_falls_back_to_the_ratio_floor(
    monkeypatch: pytest.MonkeyPatch,
    dirs: tuple[Path, Path],
    reference: BackupSizeReference | None,
) -> None:
    temp, dest = dirs
    _same_fs_free(monkeypatch, 10**12)
    est = estimate_backup_space_requirement(
        db_size_bytes=1_000,
        settings=_settings(1.3, min_ratio=0.2),
        temp_dir=temp,
        destination_dir=dest,
        reference=reference,
    )
    assert est.basis == "database_ratio"
    assert est.required_temp_bytes == 260


def test_same_fs_uses_the_smaller_free_reading_within_tolerance(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    monkeypatch.setattr(backup, "_same_filesystem", lambda _a, _b: False)
    # Two readings 0.5 GiB apart on one filesystem: the check must use the lower one.
    monkeypatch.setattr(
        backup.shutil,
        "disk_usage",
        lambda p: SimpleNamespace(
            total=100 * GiB,
            used=0,
            free=10 * GiB if Path(p).name == "dest" else 10 * GiB + GiB // 2,
        ),
    )
    settings = _settings(1.0)
    fits_low = estimate_backup_space_requirement(
        db_size_bytes=5 * GiB, settings=settings, temp_dir=temp, destination_dir=dest
    )
    assert fits_low.same_filesystem is True
    assert fits_low.ok is True  # 10 GiB >= 5 + 5
    over_low = estimate_backup_space_requirement(
        db_size_bytes=5 * GiB + GiB // 8, settings=settings, temp_dir=temp, destination_dir=dest
    )
    assert over_low.ok is False  # needs 10.25 GiB: fits the higher reading, not the lower


@pytest.mark.parametrize(
    ("temp_total", "temp_free", "dest_total", "dest_free", "expected"),
    [
        (1_000, 500, 1_000, 500, True),
        (1_000, 500, 1_000, 500 + GiB, True),  # drift within tolerance
        (1_000, 500, 1_000, 501 + GiB, False),
        (1_000, 500, 2_000, 500, False),  # different size → different filesystem
        (0, 0, 0, 0, False),  # unknown totals never count as a match
    ],
)
def test_usage_based_same_filesystem_detection(
    temp_total: int, temp_free: int, dest_total: int, dest_free: int, expected: bool
) -> None:
    assert (
        backup._usage_looks_like_same_filesystem(
            temp_total=temp_total, temp_free=temp_free, dest_total=dest_total, dest_free=dest_free
        )
        is expected
    )


class _FailingEngine:
    def connect(self) -> object:
        raise RuntimeError("db down")


async def test_reference_query_errors_fall_back_to_none() -> None:
    assert (
        await backup._query_backup_size_reference(
            _FailingEngine(),  # type: ignore[arg-type]
            profile="serving-ready",
            include_materialized_views=True,
        )
        is None
    )
    assert await backup._last_backup_failed_after_preflight(_FailingEngine()) is False  # type: ignore[arg-type]
