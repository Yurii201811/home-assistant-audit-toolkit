# Workflow Guide

## Build Registry

```bash
ha-audit-toolkit build-registry \
  --root /path/to/audit-workspace \
  --bundle ha_audit_YYYYMMDD_HHMMSS \
  --output data/home_assistant/current/manifest.json
```

The registry records each file's path, type, privacy level, record count, and
whether it is eligible for the upload pack. A nested bundle such as
`2026/december/ha_audit_20261215_100000` keeps its path relative to `--root`.
When calling `build_registry` from Python, pass `safe_names=set()` to select
nothing. Omit the argument to use the default selection.

The registry counts JSON arrays and the entries in a `records` or `files` list.
If a file also declares `record_count`, the count must agree with that list.
A count supplied without a list is recorded as declared and cannot be checked
against the original rows. If a count disagrees, inspect the collector output
and regenerate the affected section before building the registry.

## Export Safe Pack

Preview and preflight the copy plan first:

```bash
ha-audit-toolkit export-safe \
  --root /path/to/audit-workspace \
  --manifest data/home_assistant/current/manifest.json \
  --output chatgpt_exports/home_assistant_audit_current \
  --dry-run
```

Then create the pack:

```bash
ha-audit-toolkit export-safe \
  --root /path/to/audit-workspace \
  --manifest data/home_assistant/current/manifest.json \
  --output chatgpt_exports/home_assistant_audit_current
```

The export is flat and current-only. Existing files in the output directory are
cleared first unless `--no-clean` is used.

The same safety preflight runs in both modes. It completes before the output is
created or cleaned and blocks canonical-bundle escapes, raw evidence, missing
safe sources, configured secret-pattern matches, and output paths that overlap
source evidence. `--dry-run` prints each source-to-export filename mapping and
writes nothing.

## Validate

```bash
ha-audit-toolkit validate \
  --root /path/to/audit-workspace \
  --manifest data/home_assistant/current/manifest.json \
  --export-dir chatgpt_exports/home_assistant_audit_current
```

Validation fails if required files are missing, counts disagree, the export
points at the wrong bundle, raw files appear in the export, or possible secrets
are found in upload-safe files. It also verifies the SHA-256 digest of every
copied file and the generated README, and rejects missing files, symlinks,
nested directories, and other unexpected entries. The digests detect accidental
changes; they are not cryptographic signatures of the pack's author. Regenerate
older schema-version-1 exports before validating them with this version.

### When an export is out of date

An unchanged export can still contain an old version of a report. Validation
reconstructs the intended flat filenames from the supplied registry, checks the
selection in both directions and compares the copies with the selected source
files. It only reads the files. For a new or changed bundle, rebuild the registry
first so it includes any new files. Preview an export to a different folder and
validate the refreshed copy before sharing it. To verify an archived export,
use the original bundle and registry from the same snapshot.

With `--no-clean`, export preflight preserves unrelated regular files but refuses
symlinked, non-regular, case-aliased, or Unicode-aliased destination collisions
before copying anything. The export directory itself must not be a symlink.
