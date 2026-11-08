---
schema_version: 2
id: 0f87-6aef-3cc2-1ead
alias: dec-embeddings-server-side
type: dec
status: recorded
origin: user statement, 2026-11-07 ('the objective would be to use the model server side not edge side, and then to build a dictionary of words embeddings that would be aggregated using numpy to perform the search against the embeddings')
created: 2026-11-07
rel_informed_by: [0f87-6aef-3b86-c6d8]
generator: model.py/2.4.0
checksum: d2fa0735a0de
---

# Layer embeddings are computed server side with the embedding model; the plugin ships a dictionary of word embeddings and aggregates them with numpy to embed a query and search against the layer embeddings, as in qgis-semantic-plugin-search; the model itself does not run in the plugin

<!-- rationale, detail, alternatives considered -->
