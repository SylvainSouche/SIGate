---
schema_version: 2
id: 0f87-6aee-df47-fad5
alias: req-csv-large-geometry
type: req
status: proposed
origin: found in live checks 2026-10-07 and fixed by Claude; shipped in a delivered zip, not explicitly accepted by the owner
created: 2026-11-07
rel_refines: [0f87-6aee-df45-a0d9]
generator: model.py/2.4.0
checksum: 89da14722143
---

# A WFS query returning very large geometries (a CSV field over 128 KB) shall parse rather than fail

<!-- rationale, detail, alternatives considered -->
