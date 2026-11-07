---
schema_version: 2
id: 0f87-6aee-df45-0daf
alias: req-wmts-wms
type: req
status: confirmed
origin: spec.md section 3; WMS discovery added 2026-10-07
created: 2026-11-07
rel_decided_by: [0f87-6aee-df1a-8a96, 0f87-6aee-df1a-8f89]
rel_motivated_by: [0f87-6aee-df64-393a, 0f87-6aee-df65-31fa]
rel_refines: [0f87-6aee-df45-fbcc]
generator: model.py/2.4.0
checksum: 6f7b7d6148f4
---

# The WM(T)S tab shall list the layers of WMTS and plain WMS services and add them through QGIS's wms provider; a WMS layer is requested in EPSG:3857, else 4326, else the first CRS QGIS knows; Export as GeoTIFF is WMTS-only

<!-- rationale, detail, alternatives considered -->
