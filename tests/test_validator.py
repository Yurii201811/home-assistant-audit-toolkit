from __future__ import annotations

import json
import os
from pathlib import Path

from ha_audit_toolkit.exporter import export_safe_pack
from ha_audit_toolkit.io import sha256_file
from ha_audit_toolkit.registry import build_registry
from ha_audit_toolkit.validator import validate_bundle


def create_minimal_bundle(root: Path) -> Path:
    bundle = root / "ha_audit_20260101_000000"
    for folder in ("index", "normalized", "reports"):
        (bundle / folder).mkdir(parents=True, exist_ok=True)
    (bundle / "index" / "progress.json").write_text('{"bundle_dir":"ha_audit_20260101_000000","completeness_verdict":"safe_to_publish"}')
    (bundle / "index" / "manifest.json").write_text("{}")
    for name in ("system_snapshot", "entities", "devices", "automations", "scripts", "recommendations"):
        (bundle / "normalized" / f"{name}.json").write_text('{"record_count":0,"records":[]}')
    for name in ("00_executive_summary.md", "01_system_overview.md", "09_recommendations.md"):
        (bundle / "reports" / name).write_text("# Report\n")
    return bundle


def test_validate_bundle_and_export_pass(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    export_safe_pack(tmp_path, manifest, tmp_path / "export")

    result = validate_bundle(tmp_path, manifest, export_dir=tmp_path / "export")

    assert result.ok


def test_validate_export_rejects_modified_file(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_manifest = export_safe_pack(tmp_path, manifest, output)
    copied_file = output / export_manifest["copied_files"][0]
    copied_file.write_text("changed after export\n", encoding="utf-8")

    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert not result.ok
    assert f"Export SHA-256 mismatch for: {copied_file.name}" in result.errors


def test_validate_export_rejects_missing_file(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_manifest = export_safe_pack(tmp_path, manifest, output)
    copied_file = output / export_manifest["copied_files"][0]
    copied_file.unlink()

    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert not result.ok
    assert f"Export is missing regular file: {copied_file.name}" in result.errors


def test_validate_export_rejects_symlinked_file(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_manifest = export_safe_pack(tmp_path, manifest, output)
    copied_file = output / export_manifest["copied_files"][0]
    outside = tmp_path / "outside.txt"
    outside.write_text(copied_file.read_text(encoding="utf-8"), encoding="utf-8")
    copied_file.unlink()
    os.symlink(outside, copied_file)

    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert not result.ok
    assert f"Symlinks are not allowed in export: {copied_file.name}" in result.errors


def test_validate_export_rejects_nested_directory(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_safe_pack(tmp_path, manifest, output)
    (output / "nested").mkdir()

    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert not result.ok
    assert "Non-file entry is not allowed in export: nested" in result.errors


def test_validate_export_rejects_invalid_digest_metadata(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_manifest = export_safe_pack(tmp_path, manifest, output)
    copied_name = export_manifest["copied_files"][0]
    export_manifest["file_sha256"][copied_name] = "z" * 64
    (output / "safe_export_manifest.json").write_text(json.dumps(export_manifest), encoding="utf-8")

    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert not result.ok
    assert f"Export has invalid SHA-256 metadata for: {copied_name}" in result.errors


def test_validate_export_rejects_case_equivalent_copied_names(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_manifest = export_safe_pack(tmp_path, manifest, output)
    copied_name = export_manifest["copied_files"][0]
    alias = copied_name.upper()
    export_manifest["copied_files"].append(alias)
    export_manifest["file_sha256"][alias] = export_manifest["file_sha256"][copied_name]
    (output / "safe_export_manifest.json").write_text(json.dumps(export_manifest), encoding="utf-8")

    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert not result.ok
    assert any("after case and Unicode normalization" in error for error in result.errors)


def test_validate_export_rejects_unicode_equivalent_copied_names(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_manifest = export_safe_pack(tmp_path, manifest, output)
    composed = "Résumé.txt"
    decomposed = "Re\u0301sume\u0301.txt"
    extra = output / composed
    extra.write_text("same logical filename", encoding="utf-8")
    digest = sha256_file(extra)
    export_manifest["copied_files"].extend([composed, decomposed])
    export_manifest["file_sha256"].update({composed: digest, decomposed: digest})
    (output / "safe_export_manifest.json").write_text(json.dumps(export_manifest), encoding="utf-8")

    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert not result.ok
    assert any("after case and Unicode normalization" in error for error in result.errors)

def test_validate_checks_the_payload_even_when_the_declared_count_is_unchanged(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    entities = bundle / "normalized" / "entities.json"
    entities.write_text('{"record_count":0,"records":[{"name":"sample"}]}', encoding="utf-8")

    result = validate_bundle(tmp_path, manifest)

    assert not result.ok
    assert any("entities.json" in error and "record_count" in error for error in result.errors)


def test_validate_rejects_a_lost_record_collection(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    (bundle / "normalized" / "entities.json").write_text("{}", encoding="utf-8")

    result = validate_bundle(tmp_path, manifest)

    assert not result.ok
    assert any("entities.json" in error and "count" in error for error in result.errors)


def test_validate_export_detects_a_revised_source_even_if_sizes_match(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    source = bundle / "reports" / "00_executive_summary.md"
    source.write_text("Monday", encoding="utf-8")
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_safe_pack(tmp_path, manifest, output)
    source.write_text("Friday", encoding="utf-8")

    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert not result.ok
    assert any("00_executive_summary.md" in error and "current source" in error for error in result.errors)
    assert (output / source.name).read_text(encoding="utf-8") == "Monday"
    assert source.read_text(encoding="utf-8") == "Friday"
    refreshed = tmp_path / "refreshed"
    export_safe_pack(tmp_path, manifest, refreshed)
    assert validate_bundle(tmp_path, manifest, export_dir=refreshed).ok


def test_validate_export_checks_both_directions_of_selection_changes(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    only_summary = build_registry(tmp_path, bundle.name, safe_names={"00_executive_summary.md"})
    only_progress = build_registry(tmp_path, bundle.name, safe_names={"progress.json"})
    output = tmp_path / "export"
    export_safe_pack(tmp_path, only_summary, output)

    result = validate_bundle(tmp_path, only_progress, export_dir=output)

    assert not result.ok
    assert "Export includes a file no longer selected: 00_executive_summary.md" in result.errors
    assert "Export lacks a currently selected file: progress.json" in result.errors


def test_validate_nested_bundle_preserves_source_mapping_for_flat_names(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path / "history")
    second = bundle / "supplement" / "00_executive_summary.md"
    second.parent.mkdir()
    second.write_text("Other summary", encoding="utf-8")
    name = f"history/{bundle.name}"
    manifest = build_registry(tmp_path, name)
    assert manifest["current_canonical_bundle"] == name
    output = tmp_path / "export"
    export_safe_pack(tmp_path, manifest, output)
    assert validate_bundle(tmp_path, manifest, export_dir=output).ok

    second.write_text("Updated", encoding="utf-8")
    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert not result.ok
    assert any("supplement__00_executive_summary.md" in error for error in result.errors)


def test_validate_reports_removed_source_without_changing_export(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_safe_pack(tmp_path, manifest, output)
    source = bundle / "reports" / "00_executive_summary.md"
    source.rename(source.with_suffix(".old"))

    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert not result.ok
    assert any("Cannot verify the current export plan" in error for error in result.errors)
    assert (output / source.name).is_file()


def test_validate_export_rejects_a_link_as_the_export_directory(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_safe_pack(tmp_path, manifest, output)
    alias = tmp_path / "latest"
    alias.symlink_to(output, target_is_directory=True)

    result = validate_bundle(tmp_path, manifest, export_dir=alias)

    assert not result.ok
    assert "The export directory cannot be a symlink." in result.errors


def test_unresolvable_source_does_not_stop_export_checks(tmp_path: Path) -> None:
    bundle = create_minimal_bundle(tmp_path)
    manifest = build_registry(tmp_path, bundle.name)
    output = tmp_path / "export"
    export_safe_pack(tmp_path, manifest, output)
    source = bundle / "reports" / "00_executive_summary.md"
    source.rename(source.with_suffix(".old"))
    source.symlink_to(source.name)
    (output / "README.md").write_text("Changed", encoding="utf-8")

    result = validate_bundle(tmp_path, manifest, export_dir=output)

    assert any("Cannot verify the current export plan" in error for error in result.errors)
    assert "Export SHA-256 mismatch for: README.md" in result.errors
