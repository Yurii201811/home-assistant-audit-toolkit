"""Refresh only temporary, fictional bundles and inject failures into the handoff."""
from __future__ import annotations

import errno
from pathlib import Path

import pytest

from ha_audit_toolkit import exporter
from ha_audit_toolkit.cli import main
from ha_audit_toolkit.io import write_json
from ha_audit_toolkit.registry import build_registry


def sample(root: Path) -> tuple[Path, dict]:
    reports = root / "bundle" / "reports"
    reports.mkdir(parents=True)
    (reports / "00_executive_summary.md").write_text("First version", encoding="utf-8")
    (reports / "09_recommendations.md").write_text("Second file", encoding="utf-8")
    output = root / "handoff"
    exporter.export_safe_pack(root, build_registry(root, "bundle"), output)
    (output / "unrelated").mkdir()
    (output / "unrelated" / "note.txt").write_text("Unrelated", encoding="utf-8")
    (reports / "00_executive_summary.md").write_text("New version", encoding="utf-8")
    return output, build_registry(root, "bundle")


def snapshot(folder: Path) -> dict[str, bytes | None]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() if p.is_file() else None for p in folder.rglob("*")}


@pytest.mark.parametrize("clean", [True, False])
def test_staging_failure_leaves_all_old_bytes_and_no_partial_new_folder(tmp_path, monkeypatch, clean):
    output, manifest = sample(tmp_path)
    before = snapshot(tmp_path)

    def no_space(*args):
        raise OSError(errno.ENOSPC, "simulated full disk")

    monkeypatch.setattr(exporter, "write_json", no_space)
    for target in (output, tmp_path / "new"):
        with pytest.raises(OSError, match="full disk"):
            exporter.export_safe_pack(tmp_path, manifest, target, clean=clean)
        assert snapshot(tmp_path) == before


@pytest.mark.parametrize("clean", [True, False])
def test_interrupt_after_every_move_restores_original_files(tmp_path, monkeypatch, clean):
    output, manifest = sample(tmp_path)
    before = snapshot(tmp_path)
    original_rename = Path.rename
    # Two reports, README and manifest move out, then in. Clean mode also
    # moves aside a directory whose contents are unrelated to the export.
    moves = 9 if clean else 8
    for interrupt_at in range(1, moves + 1):
        calls = 0

        def interrupt(path, destination):
            nonlocal calls
            result = original_rename(path, destination)
            calls += 1
            if calls == interrupt_at:
                raise KeyboardInterrupt
            return result

        with monkeypatch.context() as patch:
            patch.setattr(Path, "rename", interrupt)
            with pytest.raises(KeyboardInterrupt):
                exporter.export_safe_pack(tmp_path, manifest, output, clean=clean)
        assert snapshot(tmp_path) == before, interrupt_at


@pytest.mark.parametrize("clean", [True, False])
def test_successful_refresh_retains_directory_and_respects_clean_mode(tmp_path, clean):
    output, manifest = sample(tmp_path)
    original = output.stat()
    result = exporter.export_safe_pack(tmp_path, manifest, output, clean=clean)
    assert output.stat().st_ino == original.st_ino
    assert (output / "00_executive_summary.md").read_text(encoding="utf-8") == "New version"
    assert (output / "unrelated" / "note.txt").exists() == (not clean)
    assert "unrelated" not in result["copied_files"]
    assert not list(tmp_path.glob(".ha-audit-export-*"))


def test_rollback_error_keeps_the_backup_and_reports_its_location(tmp_path, monkeypatch):
    output, manifest = sample(tmp_path)
    before = snapshot(output)
    original_rename = Path.rename

    def fail_twice(path, destination):
        if path.parent.name == "previous" or (
            path.parent.name == "ready" and path.name == "safe_export_manifest.json"
        ):
            raise PermissionError("simulated permission change")
        return original_rename(path, destination)

    monkeypatch.setattr(Path, "rename", fail_twice)
    with pytest.raises(exporter.ExportRecoveryError, match="rollback incomplete") as failure:
        exporter.export_safe_pack(tmp_path, manifest, output)
    workspace, = tmp_path.glob(".ha-audit-export-*")
    assert str(workspace.resolve()) in str(failure.value)
    assert snapshot(workspace / "previous") == before


def test_preview_checks_preserved_destinations_and_describes_replacement(tmp_path, capsys):
    output, manifest = sample(tmp_path)
    registry = tmp_path / "registry.json"
    write_json(registry, manifest)
    args = ["export-safe", "--root", str(tmp_path), "--manifest", str(registry), "--output", str(output)]
    before = snapshot(tmp_path)
    assert main([*args, "--dry-run"]) == 0
    assert "replace all 5 existing entries" in capsys.readouterr().out
    assert main([*args, "--dry-run", "--no-clean"]) == 0
    assert "keep unrelated entries" in capsys.readouterr().out
    assert snapshot(tmp_path) == before

    (output / "README.md").rename(output / "old-readme")
    (output / "README.md").mkdir()
    before = snapshot(tmp_path)
    for flags in (["--dry-run"], []):
        assert main([*args, "--no-clean", *flags]) == 1
        assert "not a regular file" in capsys.readouterr().err
        assert snapshot(tmp_path) == before
