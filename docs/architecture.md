# Architecture

The toolkit is built around generated evidence bundles:

```mermaid
flowchart TD
  A[Home Assistant read-only collector] --> B[Audit bundle]
  B --> C[Source registry]
  C --> D[Validation]
  C --> E[Upload-safe export pack]
  E --> F[AI assistant or teammate review]
```

This public repo starts at the bundle layer. It does not collect from or mutate
Home Assistant directly.

## Modules

- `registry.py`: creates a source registry from a bundle.
- `exporter.py` stages selected files, hashes and a README beside the destination. It installs the manifest last and attempts rollback if replacement fails.
- `validator.py`: checks required files, JSON/CSV record counts, export
  structure and SHA-256 integrity, and possible secrets.
- `secret_scan.py`: shared secret-pattern scanning.
- `cli.py`: command-line entrypoint.

## Source Hierarchy

- `raw/`: direct evidence; private by default.
- `normalized/`: structured working data; useful for analysis.
- `reports/`: human-readable summaries; useful for orientation.
- `index/`: generated bundle metadata.
- safe export: current-only assistant upload surface.
