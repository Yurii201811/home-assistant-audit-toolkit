# Home Assistant Audit Toolkit

[![CI](https://github.com/Yurii201811/home-assistant-audit-toolkit/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Yurii201811/home-assistant-audit-toolkit/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-2563eb.svg)](pyproject.toml)
[![License MIT](https://img.shields.io/badge/license-MIT-287a50.svg)](LICENSE)

Inspect a Home Assistant audit bundle offline, preview the files selected for sharing and
verify the exported copy. The toolkit works on files you already collected and never connects
to your live home.

[Try the demo](#quick-demo) · [Sample bundle](sample_data/example_bundle) · [Workflow guide](docs/workflow.md) · [Privacy](docs/privacy.md)

| Step | Result with the included sample |
| --- | --- |
| Validate the source | Passed with no warnings |
| Preview the export | 9 files selected, no files written |
| Create the export | 9 copies, a README and an export manifest |
| Verify the exported folder | Passed with no warnings |

## Quick demo

Use Python 3.11 or later. These commands use a macOS or Linux shell and the bundled fictional home.

```bash
git clone https://github.com/Yurii201811/home-assistant-audit-toolkit.git
cd home-assistant-audit-toolkit
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

### 1. Index and validate the sample

The registry records each file’s source, privacy level, size or record count, and export eligibility.

```bash
ha-audit-toolkit build-registry \
  --root sample_data \
  --bundle example_bundle \
  --output sample_data/current_manifest.json
```

```bash
ha-audit-toolkit validate \
  --root sample_data \
  --manifest sample_data/current_manifest.json
```

### 2. Preview which files will be shared

```bash
ha-audit-toolkit export-safe \
  --root sample_data \
  --manifest sample_data/current_manifest.json \
  --output exports/example_current \
  --dry-run
```

Compare the preview with the [normalized files](sample_data/example_bundle/normalized).
The sample excludes `entities.json` and `devices.json`. The selected files can still contain
names, areas or other private details. **Review them before sharing.**

### 3. Create and verify a copy

**Use a dedicated folder.** A successful export replaces all existing entries there
by default. The preview reports how many. Use `--no-clean` in both commands to
keep unrelated files. Validation will still flag unexpected files before sharing.

The tool prepares the copies, README and checksums in a private working folder
before replacing anything. A failed copy leaves the old export intact. See
[recovery after an interruption](docs/workflow.md#recover-an-interrupted-export)
if the tool reports an incomplete rollback.

```bash
ha-audit-toolkit export-safe \
  --root sample_data \
  --manifest sample_data/current_manifest.json \
  --output exports/example_current
```

```bash
ha-audit-toolkit validate \
  --root sample_data \
  --manifest sample_data/current_manifest.json \
  --export-dir exports/example_current
```

The final validation should print the following result.

```text
PASS Home Assistant audit bundle validation
Warnings: none
```

Open `exports/example_current/README.md` for the included files and
`safe_export_manifest.json` in the same directory for their checksums.

## What the checks cover

- The registry and validator check structure, file locations and JSON or CSV record counts. When a JSON file includes a record list and a declared count, the numbers must agree.
- The export preview checks that selected paths stay within the bundle, excludes raw evidence by default and checks for configured secret patterns.
- The final validation checks the copied files and generated README against SHA-256 hashes. It also checks each copy against the current source and flags files added to or removed from the registry selection. It reports missing or unexpected files, symlinks and nested folders.

**If validation reports an outdated copy**, review the source changes, rebuild the registry and preview a fresh export in a new folder. Keep the previous folder until you have verified the replacement.

Checksums help detect changes after export. They cannot identify who created the copy or establish that its contents are suitable for publication.

[Architecture](docs/architecture.md) · [Privacy and export safety](docs/privacy.md) · [Roadmap](docs/roadmap.md)

<details>
<summary>Expected audit bundle layout</summary>

```text
ha_audit_YYYYMMDD_HHMMSS/
  index/
    manifest.json
    progress.json
  normalized/
    system_snapshot.json
    entities.json
    devices.json
    automations.json
    scripts.json
    recommendations.json
  reports/
    00_executive_summary.md
    01_system_overview.md
    09_recommendations.md
```

A collector may produce fewer sections. Check validation messages for missing files.

</details>

## Working with your own bundle

Use the [workflow guide](docs/workflow.md) to select a bundle and output directory.
The four commands are `build-registry`, `validate`, `export-safe` and `scan-secrets`.
Run `ha-audit-toolkit --help` for options. Live collection is outside this toolkit’s scope.

## Development

From the repository root with the virtual environment active, run the same checks as [CI](.github/workflows/ci.yml) on Python 3.11–3.14.

```bash
python -m pytest
python -m compileall -q src tests
```

[Contributing](CONTRIBUTING.md) · [Report a security issue](SECURITY.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
