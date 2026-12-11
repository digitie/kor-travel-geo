"""T-228/T-328 backup disk-space fail-fast preflight.

``estimate_backup_space_requirement`` budgets dump (temp) and archive (destination) at
``expected_archive x backup_space_safety_factor`` each. The expected archive is the newest
finished backup of the same shape scaled by database growth (T-328); without one it falls
back to the whole ``pg_database_size`` (T-228). When temp and destination share a
filesystem their requirements are summed against the single free figure. Tests mock
``shutil.disk_usage`` so they are device-independent.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from kortravelgeo.infra import backup
from kortravelgeo.infra.backup import BackupSizeReference, estimate_backup_space_requirement
from kortravelgeo.settings import Settings


def _settings(factor: float = 1.3) -> Settings:
    return Settings(backup_space_safety_factor=factor)


@pytest.fixture
def dirs(tmp_path: Path) -> tuple[Path, Path]:
    temp = tmp_path / "temp"
    dest = tmp_path / "dest"
    temp.mkdir()
    dest.mkdir()
    return temp, dest


def _fixed_free(monkeypatch: pytest.MonkeyPatch, free: int) -> None:
    monkeypatch.setattr(
        backup.shutil, "disk_usage", lambda _p: SimpleNamespace(total=free * 10, used=0, free=free)
    )


def test_required_bytes_apply_safety_factor(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _fixed_free(monkeypatch, 1_000_000)
    est = estimate_backup_space_requirement(
        db_size_bytes=100, settings=_settings(1.3), temp_dir=temp, destination_dir=dest
    )
    assert est.required_temp_bytes == 130
    assert est.required_dest_bytes == 130
    assert est.ok is True


def test_same_filesystem_requires_dump_plus_archive(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs  # both under tmp_path → same device
    # need temp(130) + dest(130) = 260 on the single filesystem.
    _fixed_free(monkeypatch, 200)
    est = estimate_backup_space_requirement(
        db_size_bytes=100, settings=_settings(1.3), temp_dir=temp, destination_dir=dest
    )
    assert est.same_filesystem is True
    assert est.ok is False  # 200 < 260

    _fixed_free(monkeypatch, 300)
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
    _fixed_free(monkeypatch, 0)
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


# --- T-328: odroid 2026-12-03 — 63 scheduled db_backup runs failed this preflight ---------
#
# Real numbers from the failed runs' error messages and ops.artifacts (read-only):
# pg_database_size 48,957,126,335 B, free 56,692,240,384 B on the shared NVMe for both
# temp and destination (container overlay root vs bind mount → st_dev differs), while
# every finished serving-ready archive was ~4.76 GB (ratio 0.0973 of the db size).
_ODROID_DB_SIZE = 48_957_126_335
_ODROID_FREE = 56_692_240_384
_ODROID_TOTAL = 1_006_980_812_800
_ODROID_REFERENCE = BackupSizeReference(archive_bytes=4_764_146_827, db_size_bytes=48_961_115_839)


def _odroid_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    # Both anchors report the same NVMe filesystem, but stat() device ids differ
    # (overlay vs bind mount) — exactly what the failed runs logged as same_fs=False.
    monkeypatch.setattr(backup, "_same_filesystem", lambda _a, _b: False)
    monkeypatch.setattr(
        backup.shutil,
        "disk_usage",
        lambda _p: SimpleNamespace(total=_ODROID_TOTAL, used=0, free=_ODROID_FREE),
    )


def test_odroid_20261203_db_size_basis_reproduces_the_failure(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _odroid_disk(monkeypatch)
    est = estimate_backup_space_requirement(
        db_size_bytes=_ODROID_DB_SIZE, settings=_settings(1.3), temp_dir=temp, destination_dir=dest
    )
    # Without a size reference the old db-size budget (63.6 GB per side) cannot fit 56.7 GB.
    assert est.basis == "database_size"
    assert est.required_temp_bytes == int(_ODROID_DB_SIZE * 1.3)
    assert est.ok is False


def test_odroid_20261203_previous_backup_basis_passes(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _odroid_disk(monkeypatch)
    est = estimate_backup_space_requirement(
        db_size_bytes=_ODROID_DB_SIZE,
        settings=_settings(1.3),
        temp_dir=temp,
        destination_dir=dest,
        reference=_ODROID_REFERENCE,
    )
    assert est.basis == "previous_backup"
    # The db shrank slightly since the reference → no growth scaling, reference size kept.
    assert est.expected_archive_bytes == _ODROID_REFERENCE.archive_bytes
    # Recognised as one filesystem despite different st_dev → dump + archive summed:
    # 2 x 4.76 GB x 1.3 ≈ 12.4 GB, well within 56.7 GB.
    assert est.same_filesystem is True
    assert est.required_temp_bytes + est.required_dest_bytes < 13_000_000_000
    assert est.ok is True


def test_reference_scales_with_database_growth(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    _fixed_free(monkeypatch, 10**12)
    est = estimate_backup_space_requirement(
        db_size_bytes=2_000,
        settings=_settings(1.0),
        temp_dir=temp,
        destination_dir=dest,
        reference=BackupSizeReference(archive_bytes=100, db_size_bytes=1_000),
    )
    assert est.expected_archive_bytes == 200  # db doubled → archive budget doubled
    assert est.required_temp_bytes == 200


@pytest.mark.parametrize(
    "reference",
    [
        None,
        BackupSizeReference(archive_bytes=0, db_size_bytes=1_000),
        BackupSizeReference(archive_bytes=100, db_size_bytes=0),
    ],
)
def test_unusable_reference_falls_back_to_database_size(
    monkeypatch: pytest.MonkeyPatch,
    dirs: tuple[Path, Path],
    reference: BackupSizeReference | None,
) -> None:
    temp, dest = dirs
    _fixed_free(monkeypatch, 10**12)
    est = estimate_backup_space_requirement(
        db_size_bytes=1_000,
        settings=_settings(1.3),
        temp_dir=temp,
        destination_dir=dest,
        reference=reference,
    )
    assert est.basis == "database_size"
    assert est.required_temp_bytes == 1_300


def test_real_shortage_still_fails_with_previous_backup_basis(
    monkeypatch: pytest.MonkeyPatch, dirs: tuple[Path, Path]
) -> None:
    temp, dest = dirs
    monkeypatch.setattr(backup, "_same_filesystem", lambda _a, _b: False)
    # Same filesystem by usage, 10 GB free: 2 x 4.76 GB x 1.3 ≈ 12.4 GB does not fit.
    monkeypatch.setattr(
        backup.shutil,
        "disk_usage",
        lambda _p: SimpleNamespace(total=_ODROID_TOTAL, used=0, free=10_000_000_000),
    )
    est = estimate_backup_space_requirement(
        db_size_bytes=_ODROID_DB_SIZE,
        settings=_settings(1.3),
        temp_dir=temp,
        destination_dir=dest,
        reference=_ODROID_REFERENCE,
    )
    assert est.same_filesystem is True
    assert est.ok is False


@pytest.mark.parametrize(
    ("temp_total", "temp_free", "dest_total", "dest_free", "expected"),
    [
        (1_000, 500, 1_000, 500, True),
        (1_000, 500, 1_000, 500 + 1024**3, True),  # drift within tolerance
        (1_000, 500, 1_000, 501 + 1024**3, False),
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
