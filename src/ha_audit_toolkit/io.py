from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def csv_record_count(path: Path) -> int:
    with path.open(encoding="utf-8", newline="") as handle:
        return sum(1 for _ in csv.DictReader(handle))


def json_record_count(payload: Any) -> int | None:
    if isinstance(payload, list):
        return len(payload)
    if not isinstance(payload, dict):
        return None
    declared = payload.get("record_count")
    if declared is not None and (type(declared) is not int or declared < 0):
        raise ValueError("record_count must be a nonnegative integer.")
    if "records" in payload and declared is not None and not isinstance(payload["records"], list):
        raise ValueError("record_count requires a list when records is present.")
    for field in ("records", "files"):
        if isinstance(payload.get(field), list):
            actual = len(payload[field])
            if declared is not None and declared != actual:
                raise ValueError(f"record_count is {declared}, but the {field} list has {actual}.")
            return actual
    # Some collectors only provide a count, with no list to check against.
    return declared


def record_count(path: Path) -> int | None:
    if path.suffix == ".csv":
        return csv_record_count(path)
    if path.suffix == ".json":
        return json_record_count(read_json(path))
    return None
