from __future__ import annotations

from pathlib import Path

import pytest

from ha_audit_toolkit.io import json_record_count
from ha_audit_toolkit.registry import build_registry


def test_build_registry_marks_raw_unsafe(tmp_path: Path) -> None:
    root = tmp_path
    bundle = root / "ha_audit_20260101_000000"
    (bundle / "index").mkdir(parents=True)
    (bundle / "normalized").mkdir()
    (bundle / "raw" / "api").mkdir(parents=True)
    (bundle / "index" / "progress.json").write_text('{"bundle_dir":"ha_audit_20260101_000000","completeness_verdict":"safe_to_publish"}')
    (bundle / "normalized" / "system_snapshot.json").write_text('{"records":[{"home_assistant_version":"2026.1"}]}')
    (bundle / "raw" / "api" / "states.json").write_text("[]")

    manifest = build_registry(root, bundle.name)

    raw = next(entry for entry in manifest["files"] if entry["bundle_relative_path"] == "raw/api/states.json")
    assert raw["privacy_sensitivity"] == "high"
    assert raw["safe_to_upload"] is False


def test_empty_selection_does_not_reset_to_defaults(tmp_path: Path) -> None:
    report = tmp_path / "snapshot" / "reports" / "00_executive_summary.md"
    report.parent.mkdir(parents=True)
    report.write_text("Example only", encoding="utf-8")

    default = build_registry(tmp_path, "snapshot")
    excluded = build_registry(tmp_path, "snapshot", safe_names=set())

    assert default["files"][0]["safe_to_upload"] is True
    assert excluded["files"][0]["safe_to_upload"] is False


def test_build_registry_reports_bad_count_with_file_context(tmp_path: Path) -> None:
    path = tmp_path / "snapshot" / "normalized" / "entities.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"record_count":3,"records":[1,2]}', encoding="utf-8")
    with pytest.raises(ValueError, match=r"normalized/entities.json: record_count is 3, but the records list has 2"):
        build_registry(tmp_path, "snapshot")


@pytest.mark.parametrize("records", ['{"version":"1"}', '["unknown"]'])
def test_invalid_snapshot_reports_the_file(tmp_path: Path, records: str) -> None:
    path = tmp_path / "snapshot" / "normalized" / "system_snapshot.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"record_count":1,"records":' + records + '}', encoding="utf-8")

    with pytest.raises(ValueError, match="normalized/system_snapshot.json"):
        build_registry(tmp_path, "snapshot")


def test_supported_count_shapes() -> None:
    assert json_record_count([{}, {}]) == 2
    assert json_record_count({"files": ["one"]}) == 1
    assert json_record_count({"records": []}) == 0
    assert json_record_count({"record_count": 5}) == 5
    assert json_record_count({"description": "unstructured"}) is None
    for count in (True, -1, "1", 1.5):
        with pytest.raises(ValueError, match="record_count"):
            json_record_count({"record_count": count, "records": [1]})
    with pytest.raises(ValueError, match="record_count"):
        json_record_count({"record_count": 1, "records": {}})
