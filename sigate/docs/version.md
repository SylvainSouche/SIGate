# SIGate — Version History

One entry per `metadata.txt` version increment actually packaged and
delivered, under this project's own build-counter convention (see
`dev_workflow.md`'s coding rules — one bump per delivered zip, not per
code change). Full technical detail for each change lives in
`dev_workflow.md`'s own chronological log; this file exists specifically
to answer "what shipped in version X," which `dev_workflow.md`'s
per-feature (not per-version) organization doesn't directly answer.

**A note on accuracy**: versions `0.0.17` through `0.0.21` are
reconstructed retrospectively from the development log rather than
recorded at the time each was delivered — the `0.0.#` convention itself
was only adopted partway through this project's development, so nothing
earlier was tracked by version number at all. The *content* of each
entry below is accurate; the exact boundary between two versions
delivered in quick succession on the same real-world day (specifically
`0.0.22`/`0.0.23`, both part of finishing the zoom-level-choice feature)
could not be reconstructed with full confidence and is presented as a
single combined entry rather than a falsely precise split. From `0.0.24`
through `0.0.33`, every entry was recorded at the time of delivery.

A second reconstruction gap exists for `0.0.34` through `0.0.66`: this
project's working environment was reset partway through, which broke
the "updated in the same turn as every version bump" practice this file
depends on for several versions running - those entries were only
condensed into this file afterward, from `dev_workflow.md`'s own
chronological log (which *was* kept current throughout, entry by entry,
regardless of the environment reset). The content is accurate - each
entry below was checked directly against `dev_workflow.md`'s own
detailed record for that version, not written from memory - but, as
with the `0.0.17`-`0.0.21` gap above, it wasn't captured live. Going
forward from `0.0.67`, this file is updated in the same turn as every
version bump again.

---

## 0.0.17

Fixed a real plugin-breaking installability bug: `metadata.txt` had a
duplicate `icon=icon.png` line, which QGIS's own metadata reader
(built on Python's `configparser`, strict mode by default) fails to
parse at all — `DuplicateOptionError`. This is exactly why QGIS's
Plugin Manager showed "Error reading metadata: general" and "Installed
version: ?" — once metadata parsing throws, QGIS can't even read the
`version` field. Reproduced and confirmed the exact failure mode before
fixing it. This version also establishes the `0.0.#` build-counter
versioning convention itself, and the `sigate-0.0.#.zip` archive-naming
convention, both requested directly.

## 0.0.18

Built "Export clipped area as GeoTIFF" for the WM(T)S tab from scratch
— a second, genuinely different action alongside the existing "Add to
map" live-connection handoff, materializing a real, standalone GeoTIFF
file clipped to an area rather than a live map layer. Ported from the
standalone `fetch_zone_tile.py` script rather than built fresh. Two
decisions were elicited directly before building, since neither was
inferable from what already existed: the clip area comes from the
current QGIS map canvas extent (not a France-specific grid file), and
the clip itself shells out to GDAL's own CLI tools (`gdal raster clip`,
`gdal_translate`) rather than reimplementing via QGIS's bundled GDAL
Python bindings. New: `gateways/wmts_export.py`, `ui/wmts_export_task.py`,
`ui/wmts_export_dialog.py`, wired into `ui/wmts_wms_widget.py`.

## 0.0.19

Fixed a real CRS-safety gap in the export feature, flagged directly
("we must be careful not to mix crs between canvas extent and
gdal_translate coordinates"). The clip's bounding box was reprojected
into the target layer's CRS before clipping, but never told to GDAL
explicitly — relying on an unstated assumption that GDAL's own derived
CRS for the WMTS dataset would already match. Checked against GDAL's
real documentation: `gdal raster clip` supports an explicit `--bbox-crs`
flag for exactly this. Added and wired through.

## 0.0.20

Fixed two related, both real, both directly reported bugs in the export
feature:
- **"error : read only /tmp...could not export the clip area"** — the
  scratch clip's temporary directory defaulted to the process's current
  working directory (`"."`), which for a GUI application is frequently
  unrelated to user data and not guaranteed writable. Fixed to default
  to the OS's real temp directory, and further hardened by having the
  export dialog pass the actual chosen output directory explicitly
  (guaranteed writable, since the user just picked it via a save
  dialog).
- **"the xml file used by gdal raster clip is actually generated within
  the plugin directory... first behavior is not acceptable"** — the
  cached WMTS XML definition file was written to a hidden QGIS
  profile-settings directory rather than somewhere the user chose or
  could see. Moved to sit alongside the output file too, matching the
  same principle just applied to the scratch directory above.

## 0.0.21

Added a pre-flight size warning for "Export clipped area as GeoTIFF",
requested after a manual size estimate for one real-world example
(10km × 20km at 20cm resolution) came out to double-digit gigabytes
uncompressed. Reused the size-warning threshold already configured for
regular downloads rather than inventing a second mechanism. Required
extending `gateways/wmts_wms.py`'s capabilities parser to capture each
layer's real per-level resolution (`TileMatrix`/`ScaleDenominator`,
previously unparsed) so the estimate is genuine, not guessed.

## 0.0.22–0.0.23

Finished and shipped the zoom-level-choice feature for GeoTIFF export
(letting a layer's available resolution levels be picked explicitly,
each labelled with its own size estimate, rather than always defaulting
to the finest) — verified beforehand against GDAL's own documentation
that its WMTS connection string supports selecting a specific
`tilematrix=` level. Two real bugs were caught and fixed while
finalizing this for delivery (a missing `Optional` import causing a
guaranteed `NameError`, and an editing slip that had merged two
unrelated tests into one function, leaving a fixture undeclared) — both
caught by linting, not by running the test suite, since the affected
files need a live QGIS install this environment doesn't have.

## 0.0.24

A comprehensive rewrite of `docs/spec.md`, requested directly ("update
specs to take all discussion into account"). The previous version had
drifted substantially — it still described the plugin as
"design discussion complete, implementation not yet started" despite
having been built, packaged, and iterated on real feedback many times
over. Rewritten section by section against the actual current
architecture and a fresh read of the real file tree, rather than
patched incrementally again.

## 0.0.25

Added three new seeded sources — Switzerland (swisstopo), Germany (BKG
TopPlusOpen), and the Netherlands (PDOK, WMTS only) — from an uploaded
~30-country candidate survey. Applied the project's existing policy for
seeding a new source (needs an already-implemented gateway type, and an
independently confirmed endpoint) rather than adding all thirty
unchecked. New `docs/candidate_sources.md` catalogs the full survey by
integration status, so the research isn't lost.

## 0.0.26

Added a fifth source, Austria (basemap.at, WMTS only), on direct
request immediately after the previous three shipped.

## 0.0.27

Fixed a real bug reported directly ("germany wfs is empty"): the
seeded BKG WFS endpoint was a guessed, generic URL that didn't
correspond to any real BKG service — BKG's WFS offering is fragmented
per dataset, the same pattern already correctly identified and
deferred for in Belgium/Slovakia/Ireland, except this one had been
shipped as a guess instead of deferred. Replaced with one specific,
confirmed real dataset (VG250, administrative boundaries).

## 0.0.28

Fixed a real, reported WFS spatial-filter failure ("`ST_Within($geom,
@map_extent)` error 400 bad request"), traced to three compounding bugs
in this project's own code, not the server: `@map_extent` had never
actually been wired to a real canvas extent anywhere (hardcoded `None`
in two places); this project's own SQL-editor autocomplete suggested
`ST_`-prefixed function names that neither GeoServer's CQL nor QGIS's
native expression engine accepts; and the geometry literal was
substituted as a quoted string, which CQL rejects outright (a type
mismatch, not just bad syntax). All three fixed for the CQL path;
surfaced a further, precisely-documented remaining gap for the
"Add to map" (QGIS-native-expression) path specifically, tracked in
`docs/spec.md` §7.

---

## 0.0.29

Two things bundled into this delivery:

- **The download directory structure feature from the previous "Unreleased" entry**, finally packaged: downloads now land under a `source/category/layer` subdirectory structure instead of flatly in one directory.
- **A full code-review remediation pass**, applied by principle rather than literally against the review's own (partially stale) snapshot: no development-history narrative left in docstrings/comments across the whole codebase; every public function/method documents its real parameter contract; every `except Exception` in `ui/` now logs full diagnostic detail via `QgsMessageLog`, not just a user-facing message; public functions in `download/`/`gateways/`/`sources/` validate their preconditions with typed errors; type hints added throughout `ui/`. Caught several genuine bugs along the way, not just style issues - most notably, `DownloadItemsTask.exception` (set on a genuinely unexpected crash) was never read anywhere at all, so the download progress dialog would silently close on a real crash with zero indication anything had gone wrong; and the same stale-selection-index risk turned out to exist in three separate places, not just the one originally flagged. Full detail in `dev_workflow.md`'s own entry for this pass.

---

## 0.0.30

Archive extraction changed on direct request, following a factual question about how it currently worked ("where and how are archives expanded, what's kept vs. deleted, is the archive itself kept or deleted"). Answering that by tracing the real code surfaced a genuine discrepancy: `docs/spec.md` had described `METADONNEES`/`SUPPLEMENTS` as surfaced/offered and an interactive checklist as if both existed, when the real code only ever extracted `DONNEES` and had just a single yes/no confirmation. Requested directly afterward: keep everything the archive contains, extracted into a folder named after the archive itself. Fixed spec.md's inaccuracy to match. A real bug was caught and fixed before shipping while building the archive-naming helper: a hardcoded `[:-4]` slice assumed `.7z` was 4 characters when it's actually 3, which would have silently dropped one extra real character from every plain-`.7z` archive's derived folder name. Also fixed: building a mosaic from a "keep everything" batch now filters to just the actual raster tiles first, since passing a metadata/supplement file straight to `gdalbuildvrt` would fail or produce a broken mosaic. Full detail in `dev_workflow.md`.

---

## 0.0.31

MD5 verification actually wired to a real hash for the first time, following a direct factual question ("do we check the md5 as we said we would?"). The checking mechanism (`download/integrity.py`) had always existed and worked correctly, but nothing in production code ever populated a real hash for it to check against - so the check had never once actually triggered in real use, despite `docs/spec.md` describing it as a working, confirmed feature. Requested directly afterward: verify integrity whenever a checksum happens to be available. WFS rows carrying an md5-like attribute now pass it straight through; Atom/Bulk Listing downloads now look for a `.md5` sidecar link within the same feed entry, fetch it, and parse the real hash out of it. `docs/spec.md` corrected to match. Full detail in `dev_workflow.md`.

---

## 0.0.32

A comprehensive review of `docs/spec.md` against the real implementation, requested directly after two real discrepancies had already turned up in quick succession. Checked a wide set of specific, verifiable claims against the actual code rather than the prose - every one held up this time, no new discrepancy found. One real, adjacent gap surfaced along the way: `ui/download_task.py`, `ui/wmts_export_task.py`, and `ui/wmts_export_dialog.py` had zero dedicated test files. Closed with 24 new tests across three new test files, exercising each class's own logic directly rather than only through another widget that happens to construct one - including catching and correcting a wrong assumption about exactly how cancellation behaves before writing the tests down as fact. Also: a full rewrite of `docs/test_scenarios.md`, the manual test plan, which had gone stale against nearly everything built this session (the WFS Filter panel's real dialog-based UX, `@map_extent` now genuinely working for one of its two actions, "keep everything" archive extraction into a per-archive subfolder, MD5 verification, the download directory structure, background progress dialogs, and command-visibility logging all had no scenarios at all) - rewritten scenario by scenario, with a closing condition-matrix table covering the specific combinations requested directly (repo-only vs. repo+destination, already-downloaded, network/permission failures, checksum present/matching/mismatched, mid-operation cancellation, size warnings, selection vs. none). Full detail in `dev_workflow.md`.

---

## 0.0.33

A full audit of the project's own file tree for whether it's actually a clean, consistent, git-able project, requested directly. Real gaps found by just listing every real file on disk: no `.gitignore` at all despite real build clutter (`__pycache__/`, `.ruff_cache/`) the whole session; no `README.md` or `LICENSE` at the repo root despite this project's own coding rules requiring both, and despite `metadata.txt`/`docs/spec.md` already naming BSD-3-Clause as the license without the actual license text existing anywhere; and - the same "documented but never actually built" pattern already caught twice this session - a Makefile `dev_workflow.md` itself already claimed was added, with a specific target list, that genuinely does not exist anywhere. All fixed: `.gitignore`, a real `LICENSE` (copyright holder name requested directly rather than fabricated, copied into `sigate/` too so it ships with the installed plugin), `README.md`, and the Makefile actually built this time - plus `pyproject.toml` for a real, pinned ruff config, corrected after an initial draft was found to silently enable a rule (`E501`) this codebase was never actually held to, confirmed byte-for-byte behavior-identical to no config at all before being trusted. Every new Makefile target actually run and confirmed working before being trusted, including a `test-pure`/`verify-pure` pair added specifically because this same sandbox's own lack of a real QGIS install (the limitation behind every `ui/` test's own caveat all session) makes the plain `test`/`verify` targets fail outright here.

## 0.0.34

Two real fixes to test infrastructure reported directly from the user's own machine once a working QGIS install let the full (not just `-pure`) suite run for the first time. First, a genuine hang: `WmtsWmsSourceSelectWidget` never had the same test-injection seam for `authcfg_provisioner` that `fetch` already had, so a test switching to IGN's apikey-gated private connection fell through to the real QGIS auth manager, which blocks waiting for a master password a headless test session can never supply. Fixed by threading `authcfg_provisioner` all the way through, with a safe fake now the test file's own default. Also added the widget-level zoom-level-choice dialog for GeoTIFF export (a level's own resolution/pixel-dimensions/size shown per entry, only appearing when a layer's tilematrixset actually declares more than one real level), catching two real bugs (a missing `Optional` import, two merged test bodies) via lint before either reached the user.

## 0.0.35

A second real `make test` failure from the user's machine: `download_items` only ever created the top-level `central_repo` directory, never the nested `subdirectory` a `DownloadItem` could carry - once real callers exercised the source/category/layer nesting added earlier, `dest_path.parent` could sit several levels below what actually existed, and any real writer failed with `FileNotFoundError`. Fixed at the shared orchestrator: `dest_path.parent` is now created immediately before every `download_fn` call, for every item, regardless of nesting depth.

## 0.0.36

The first full `make test` run against real QGIS after the previous two blocking issues were cleared - 6 failures, 363 passed. All six were test-file bugs (stale fakes never confirmed against a live QGIS/GDAL before), not production regressions: a fake `add_layer` recording everything instead of filtering by `guess_layer_kind` like the real callers do; two fakes missing a `log=None` parameter the real functions have always had; a query-builder test not isolating its own caching check from the dialog's own "always re-run on accept" behavior; and a WKT-casing/URL-encoding assumption ("POLYGON" vs QGIS's real "Polygon", plain `unquote` vs `unquote_plus`) that had simply never been checked against real output before now.

## 0.0.37

Fixed a real `QgsField` constructor deprecation warning (QGIS 3.38+ moved off `QVariant` onto `QMetaType`), confirmed against QGIS's own deprecated-API list. Added a `_string_field` helper that tries the new constructor first and falls back to the old one on any exception, since this plugin's declared minimum (`qgisMinimumVersion=3.10`) predates the new overload's existence - deliberately not branching on a version string.

## 0.0.38

Bulk Listing tab generalized to browse STAC catalogs (Switzerland) alongside Atom feeds (France) from the same connection combo. New `gateways/stac.py` implements the same functional contract already established for Atom (`fetch_page`/`fetch_all_pages`/`resolve_downloadable_files`/`Entry`/`Link`/`LargeListing`), handling STAC's real divergences directly rather than papering over them: link-based pagination instead of page numbers, and an inline sha256 multihash checksum instead of Atom's external `.md5` sidecar link. `swisstopo_ch` gained four STAC gateway instances (swissALTI3D, swissTLM3D, swissSURFACE3D, SWISSIMAGE). Norway's flat, facet-based catalog was deliberately scoped out of this generalization - it doesn't fit this tab's tree-browsing model at all, noted as a distinct future integration point rather than forced in.

## 0.0.39

Documentation and manual test scenarios brought up to date for the Atom+STAC generalization - `user_guide.md`, `spec.md`, and `test_scenarios.md` had all drifted (still describing the tab as Atom-only, or citing a stale entry count) once the previous version's code landed.

## 0.0.40

Swiss STAC coverage expanded to outdoor-activity route networks (ski touring, snowshoe, hiking, winter hiking, cycling/MTB/skating) - 8 new confirmed-real instances on `swisstopo_ch`. Avalanche hazard data and SAC mountain hut data were both explicitly investigated and confirmed genuinely out of reach for this integration: avalanche data (SLF's own live bulletin API) is a wholly separate protocol, not on the STAC catalog; hut locations are confirmed, directly from swisstopo's own documentation, as never entered or managed by swisstopo at all - not just unresearched.

## 0.0.41

A direct correction to the previous version's "genuinely out of reach" conclusion on avalanche data: a real avalanche hazard *zone* dataset (distinct from the live bulletin) was found on a third Swiss platform, `geodienste.ch` (the intercantonal geodata portal). New source `GEODIENSTE_CH` with all three gateway types, confidence stated honestly per gateway (WMTS well-confirmed with real, legally-binding hazard-zone layers; WFS confirmed live but with an unverified exact schema; STAC's URL shape inferred from one real example, not independently fetched).

## 0.0.42

Plugin icon replaced with a user-supplied 64×64 RGBA PNG.

## 0.0.43

Norway's Geonorge two-level (Theme → Dataset) hierarchy completed and verified - substantial work was already on disk from earlier in the session; this pass closed real remaining gaps (a missing type in the Bulk tab's own entry-type union, no end-to-end widget test, and four docs still stating flatly that Norway's catalog "doesn't fit this tab's design," no longer true of what had actually been built on top of it).

## 0.0.44

Fixed a real, confirmed bug: the Norway connection's catalog came back empty with no error. The real API returns Norwegian CSV column headers (`Tema`, `Tittel`), not the English ones (`Topic`, `Title`) the code and its own tests had both assumed - confirmed by fetching a real response directly. Also fixed a related risk found proactively: the real response carries a leading UTF-8 BOM, which would have silently corrupted the first column's key.

## 0.0.45

Fixed a real, reproduced crash: selecting an individual file inside a Geonorge dataset's Atom feed for download raised `AttributeError: 'Entry' object has no attribute 'checksum'`. Browsing that deep in a Geonorge connection delegates to real `gateways.atom.Entry` objects, which have no `.checksum` field at all (unlike this module's own `Entry` class) - `resolve_downloadable_files` now checks which kind of entry it actually received before assuming its own shape.

## 0.0.46

Two threads from one question ("for Switzerland, do we only have German data?"). First, wired up a real, already-documented-but-dormant mechanism: geo.admin.ch's WMS/WMTS genuinely support `?lang=de/fr/it/en`, and the plugin's own `supports_locale`/`get_locale()` scaffolding already existed but was never connected to a request or a UI field - now it is, with a locale picker added to Settings. Second, built the actually-requested feature: an LLM-assisted translation memory (`sigate/translation.py`) for sources with no native language option - discover untranslated strings, export as JSON, translate with an LLM of the user's own choosing outside the plugin, load the result back in. Also fixed a real GDAL export failure: the real GDAL error was captured but never shown (only a generic status line reached the user), and no check ever confirmed GDAL was actually new enough for `gdal raster clip`.

## 0.0.47

Fixed a second real WFS 400 from the same mistake class as an earlier fix: a user-typed `st_intersect(...)` filter (a PostGIS-style name CQL doesn't recognize) was going to the server unchanged. The earlier fix only ever helped at the point of typing (autocomplete suggestions); this one actively rewrites recognized `ST_`-prefixed names to CQL's own bare form, composed directly into the shared token-substitution function so every call site gets it automatically.

## 0.0.48

A third real WFS filter bug, resolved by elimination together with the user: a spatial filter against an EPSG:4326 feature type returned zero results with both `WITHIN` and `INTERSECTS`, ruling out a predicate-semantics mistake and pointing at axis order. EPSG:4326 is authority-defined with lat,lon coordinate order, but `QgsGeometry.asWkt()` always emits x,y - every source confirmed working until now was a projected CRS with no such ambiguity. Fixed by swapping coordinates when the target CRS's own `hasAxisInverted()` flag says to.

## 0.0.49

Fixed a real reported bug: "the vrt however is not built properly and a preexisting one was included." An existing mosaic file's mere presence was being treated as sufficient reason to reuse it, with no check that its referenced tiles actually matched what's currently on disk. New `mosaic_covers_tiles` compares an existing VRT's real source files against the current tile set and triggers a silent rebuild on any mismatch - also fixing two things needed to make that rebuild actually work (`gdalbuildvrt -overwrite`, and clearing a stale `.ovr` sidecar before rebuilding).

## 0.0.50

A second reported mosaic bug: "the vrt file is always named the same, its location doesn't follow any subdirectory logic." The mosaic for a batch of plain-file downloads was landing at a flat, generic location regardless of source or layer. Fixed by deriving the mosaic's destination from where its own tiles actually landed. Investigating this surfaced a related, deeper gap: copying a file to a separate Destination folder was flattening it, discarding the same nested structure - fixed to preserve it.

## 0.0.51

Fixed a real, simply-confirmed bug: adding a WMS/WMTS layer named it after the connection ("IGN (France)") instead of the actual layer - every layer from one connection was indistinguishable once added. Fixed to use the layer's own real title, falling back to its identifier when no title is declared.

## 0.0.52

Fixed a real bug reported directly from the resulting connection string: adding IGN's private WMTS layer produced the invalid CRS `EPSG:LAMB93`. IGN declares this TileMatrixSet's CRS as the bare name `"LAMB93"`, not a proper URN or EPSG code - the existing fallback blindly assumed any non-EPSG-prefixed value was a bare numeric code. Fixed with a small, explicitly-scoped alias for this one confirmed case, plus a validation-and-fallback check that had existed for the export path but not the "Add to map" path.

## 0.0.53

A correction to the previous version's own fix, found by the user cross-checking against QGIS's own native connection dialog on the same layer: the real CRS is `IGNF:LAMB93` (IGN's own registered authority), not `EPSG:2154`. The underlying function was rewritten to actually parse a URN's declared authority rather than assume every URN is EPSG-scoped.

## 0.0.54

Fixed a genuine duplicate-fixture staleness bug from the first full `make test` run since the repo scaffolding was restored: `test_bulk_listing_widget.py` had its own separate, never-updated copy of the Geonorge CSV header fixture from an earlier fix, still on the old wrong English header.

## 0.0.55

Fixed a real crash (`IndexError`) when double-clicking an empty or stale results tree - a defensive pattern already used elsewhere in the same file (`_selected_entries`) had never been applied to this handler.

## 0.0.56

The first full `make test` run against real QGIS after the repo scaffolding was restored - 470 passed, 6 failed. All six were genuine test-file bugs, not production issues: a stale pagination-URL assumption, two fakes missing a `log=None` parameter predating a real signature change, a query-builder test not isolating its own cache-check scenario, a WKT precision-formatting assumption, and a fake missing a `lang` parameter added earlier in the session. No production code needed changing for any of them.

## 0.0.57

A follow-up WFS 400 made clear the axis-order fix alone wasn't the whole story, and that there was no way to actually diagnose it: the real HTTP error body (typically a specific, human-readable OWS ExceptionReport for a real WFS server) was being captured but never surfaced - only a generic "HTTP Error 400: Bad Request" ever reached the user. Fixed the shared fetch function to catch `HTTPError` specifically and surface its real response body.

## 0.0.58

The real cause of the WFS 400, once the previous version's fix actually worked: `Illegal property name: geom for feature type BDTOPO_V3:itineraire_autre`. The `$geom` token was substituting the guessed default `"geom"`, which isn't a real field on this feature type - IGN's BDTOPO_V3 family uses `"geometrie"` instead, confirmed via a real working IGN query and added to the guess candidates.

## 0.0.59

A sharp follow-up question ("is the query using the correct crs?") surfaced a real, previously-unexamined gap: no WFS request this plugin makes had ever included an `SRSNAME` parameter, leaving a request's actual CRS entirely to server defaults. Fixed by sending it explicitly, using the same CRS already used to build the filter geometry itself.

## 0.0.60

The real cause of "Download of capabilities failed: Unauthorized" on IGN's private WMTS, resolved by the user directly comparing a working QGIS-native auth config against SIGate's own provisioned one: the config key for the header's own name is `"headerkey"`, not `"headername"` as this module had always written.

## 0.0.61

A second, more fundamental authcfg bug found from QGIS's own documentation and source: authcfg ids must be exactly 7 lowercase alphanumeric characters, and this module's own scheme (`"sigate_" + source_key + "_" + gateway_role`) never came close. Fixed with a stable SHA-256 hash truncated to 7 hex characters - deterministic (preserving the module's reuse-across-reloads requirement) and automatically valid.

## 0.0.62

A correction to the `"headerkey"` fix, reported directly from the actual HTTP request: QGIS's real APIHeader method has no indirection at all - it treats each stored config key as a literal header name to send. The fix now stores the real header name as the config key directly, not a generic key pointing at it.

## 0.0.63

The real, final cause of the "Illegal property name: geom" error, after two rounds of what looked like fixes: switching feature types cleared the active filter text but never the underlying `query_fieldnames` state the geometry-field guess actually reads - a stale field list from a previously-queried, unrelated feature type could be guessed from with full silent confidence. Fixed by clearing every piece of last-query state on a feature-type switch, not just the filter text. First real use of the newly added `make increment` Makefile target.

## 0.0.64

The real fix, after three rounds of patching a guessing heuristic, prompted by a direct challenge ("there should be a standard wfs way... how do wfs consumers do?"): built real `DescribeFeatureType` support - the actual OGC-standard, schema-authoritative way to know a feature type's geometry field, used by real WFS clients including QGIS's own provider. The geometry-field lookup now tries this first, cached per feature type, falling back to the old guessing heuristic only when the authoritative lookup itself has no answer.

## 0.0.65

A second, adjacent "guessing from CSV columns" bug, surfaced immediately after the previous fix let a real request further than before: `Illegal property name: BDTOPO_V3:FID`. GeoServer's CSV output automatically carries a synthetic `FID` pseudo-column regardless of a feature type's real schema; IGN's `cleabs` is the real, confirmed cross-product identifier. Fixed by reordering the id-field guess candidates to prefer it.

## 0.0.66

A third real bug in the same selection-based "Add to map" flow, found from a sharp question about where an unexplained BBOX clause in the actual request was coming from: QGIS's own native WFS provider automatically scopes every fetch to the current map canvas, and the "Add to map (N selected)" path never disabled it for an id-list-based selection - which is already a complete, canvas-independent selector. Wrong on two counts: a selected feature scrolled out of view since selection would be silently dropped, and the extra clause added unnecessary length to an already-long id-list request. Fixed by disabling canvas restriction specifically for that path.

## 0.0.67

IGN retired its LiDAR HD `:dalle` WFS layers in favour of `IGNF_LIDAR-HD_METADONNEE:metadata`, whose features each carry four download links (`url_mnt`, `url_mns`, `url_mnh`, `url_npl`) instead of one `url` - so "Download selected" stayed disabled and "Add to map" gave only footprints. The WFS tab now detects download-link columns by value (a single `http(s)` URI, not by column name), asks which products to fetch when a row has several (rasters pre-ticked, point cloud not), names files from a WMS GetMap link's `FILENAME=`, keeps rasters and point clouds in separate folders, never mosaics MNT/MNS/MNH together (each downloaded item now carries its `product`), and adds a downloaded `.copc.laz` as a point-cloud layer. Also fixes QGIS 4 / Qt 6 compatibility (the three tab widgets passed `widget_mode=0` as a bare int, which Qt 6 rejects) and a stale test. Verified on QGIS 3.44.14 and 4.0.3 (511 tests each) and the 299-test pure-Python suite; not yet exercised by hand in a live QGIS session.

## 0.0.68

Layers SIGate adds to the project now go into groups of the QGIS layer tree instead of the project's top level (36 flat layers from a 9-tile LiDAR HD download was unusable). Default hierarchy, mirroring the on-disk download folders: **source > layer > product** for downloaded files (e.g. `IGN (France) > IGNF_LIDAR-HD_METADONNEE_metadata > MNT`), **source > archive name** for extracted archives, and **source** for WM(T)S layers, GeoTIFF exports and WFS "Add to map". Existing groups are reused, so repeated downloads fill one group; a built mosaic is added instead of its tiles. Implemented in one place, the new `ui/layer_groups.py` (layers are moved after QGIS's own add signal, which has no group parameter), so a future user-configurable organisation module only has to replace the group-path decision. 518 tests pass on QGIS 3.44.14 and 4.0.3, 299 pure-Python; not yet exercised by hand in a live QGIS session.

## 0.0.69

Fixes WFS "Add to map" silently ignoring spatial filters such as `WITHIN($geom, @map_extent)`: QGIS's native WFS provider needs a QGIS expression, not the CQL text the server query uses, and quietly dropped the CQL one (loading every feature with no error). "Add to map" now translates the filter (`$geometry`, `geom_from_wkt('...')`, the extent in the feature type's CRS in QGIS's own x,y order) and passes the CRS in the request. The query path was verified correct for geographic CRSes (lat,lon for the server). Confirmed live on IGN's EPSG:4326 LiDAR HD metadata layer: 102 features WITHIN / 151 INTERSECTS for one extent, matching the server. 522 tests pass on QGIS 3.44.14 and 4.0.3, 299 pure-Python; not yet exercised by hand in a live QGIS session.

## 0.0.70

New **SIGate ArcGIS REST** tab (fourth Data Source Manager category), for sources that publish vector data through Esri's REST API and not OGC WFS. Browse a MapServer/FeatureServer's layers (group layers shown as a path, only queryable layers listed), filter with a SQL `where` clause and/or the current map extent (reprojected into the layer's own CRS), page through the matching features, and Add to map - the selected rows if any (as an `objectid IN (...)` filter), otherwise everything matching the filter - through QGIS's own `arcgisfeatureserver` provider, grouped under the source name in the layer tree. New pure gateway `gateways/arcgis_rest.py`; first seeded source Arpa Piemonte SIVA avalanches (`piemonte_arpa`: 21 layers, 14 queryable, 4,091 documented avalanches). Live check through the real widget: layer listing, query (1-200 of 4091), Add to map producing a valid layer with 4091 features. 546 tests pass on QGIS 3.44.14 and 4.0.3; not yet exercised by hand in a live QGIS GUI session.

## 0.0.71

Avalanche sources go in, and the WM(T)S tab learns plain WMS. **Seeded** (all live-checked 2026-10-06): INRAE avalanches (`inrae_avalanches`, WFS, 38 feature types incl. CLPA, the stand-in while IGN's CLPA layers are missing), Friuli Venezia Giulia (`fvg_it`, WFS 14 types + WMS), NVE Skredhendelser (`nve_no`, **ArcGIS REST** - the service has no WFS but an open REST endpoint - + WMS), Valle d'Aosta avalanche cadastre (`vda_it`, WMS), two Swiss Naturereigniskataster WFS connections under `geodienste_ch` (recorded avalanches, 28,066 in the base dataset) plus its WMS, and Piemonte's WMS. **WM(T)S tab:** new WMS 1.3.0/1.1.1 capabilities parser (`wms_get_capabilities`): named layers, inherited CRS and styles, PNG preferred, group titles kept; a layer is requested in EPSG:3857, else 4326, else the first CRS QGIS knows; connections marked `service=wms` skip the WMTS attempt, unmarked ones fall back to WMS when WMTS finds nothing. This makes the previously empty geodienste.ch Gefahrenkarten "WM(T)S" entry list its 51 layers. Export as GeoTIFF stays WMTS-only and now says so for a WMS layer. **Fixed:** the WFS and ArcGIS REST tabs read the *first* gateway of a source's type, not the selected combo entry - invisible until a source had several WFS connections (geodienste.ch now has three). **Known limitation:** the geodienste.ch servers are MapServer and silently ignore `CQL_FILTER`, so the WFS Filter panel does not narrow the query grid on them (Add to map is unaffected). 553 tests pass on QGIS 3.44.14; not yet exercised by hand in a live QGIS GUI session.

## 0.0.72

More Italian Alpine sources, seeded and live-checked 2026-10-06. **Regione Piemonte** (`regione_piemonte`, the Region's own geoportal, distinct from Arpa): eight WMTS base maps (1:10k B/W, 1:25k, 1:50k colour and 3-colour, 1:250k, three BDTRE background maps), and the BDTRE base-data series as 11 WFS + 11 WMS connections (relief, hydrography, roads and paths, vegetation, buildings, boundaries...). **Valle d'Aosta** (`vda_it`): 12 more WMS projects from the SCT catalogue (landslides, PAI risk plan, building-restricted zones, glaciers, regional topographic map, roads, protected areas, geology, soils, DTM, 2005 map, 2024 orthophoto); the region publishes WMS only (WFS/WMTS/OGC API answer but list nothing; downloads need a login). Live through the real widgets on QGIS 3.44: a 32632 WMTS base map, the 3857 background, VdA WMS layers and BDTRE WMS all load as valid layers; BDTRE WFS query (200 rows) and Add to map work. Note: on the BDTRE WFS the server's hit count is capped at 1,000 and CQL filters are ignored, but paging works and QGIS reads well past 1,000 features. 553 tests pass on QGIS 3.44.14 and 4.0.3; not yet exercised by hand in a live QGIS GUI session.

## 0.0.73

Country filter on every tab. The connection list had grown to dozens of entries (one per service of every source); a **country combo** now sits in front of it: "All countries" or one country, listing only the countries that have a connection for that tab's service type (WFS shows France, Germany, Italy, Switzerland...). The connection list below shows only that country's entries. The choice is remembered across tabs and sessions, falls back to "All countries" when a tab has nothing for the remembered country, and switches back to "All" if a connection you add, edit or load belongs to another country; connections with no country are filed under "(no country)". Changing country only reloads the tab when the selected connection actually changes. Implemented once in the shared `ConnectionManager`, so the WM(T)S, Bulk Download, WFS and ArcGIS REST tabs all get it. 560 tests pass on QGIS 3.44.14 and 4.0.3 (7 new); not yet exercised by hand in a live QGIS GUI session.

## 0.0.74

Fix for the country filter: connections typed with a country code (`NO`, `de`, `FR`) or a local name (`Norge`, `Deutschland`) were listed apart from the bundled `Norway` / `Germany` / `France`. New `sources/countries.py` maps ISO 3166 alpha-2/alpha-3 codes and common local names to one English name, case- and accent-insensitively; the country combo groups by that name. Unrecognised text is kept as typed. Stored connections are not rewritten - only the grouping changes. Checked against the real QGIS 3 profile: `NO` now joins Norway and `de` joins Germany. 579 tests pass on QGIS 3.44.14 and 4.0.3 (19 new); not yet exercised by hand in a live QGIS GUI session.

## 0.0.75

Three pickers instead of two: **country > organisation > entry**. The new middle combo lists the organisations of the picked country that have a connection for the tab (Italy on the WFS tab: Friuli Venezia Giulia, Regione Piemonte); picking one shows only its entries, named without the organisation prefix and without the trailing country ("Regione Piemonte - base cartography (Italy)" becomes "base cartography", with the service after a dash when the source offers several). With "All organisations" the full names are kept, as before. Changing country keeps the organisation if it exists there, else goes back to all; both choices are remembered across tabs and sessions. Sources now carry an optional `organisation` (stored in the connections file, set for every bundled source); when empty it is derived from the display name (the part before the first " - ", without a trailing "(country)"), so connections added by hand group sensibly, and the New/Edit dialog has an Organisation field. The connection row is now two lines (the three combos, then New/Edit/Delete/Load/Save). 602 tests pass on QGIS 3.44.14 and 4.0.3 (23 new); not yet exercised by hand in a live QGIS GUI session.

## 0.0.76

QGIS 4 compatibility declared. `metadata.txt` now carries `supportsQt6=True` and `qgisMaximumVersion=4.99`: without the first, QGIS 4 (Qt6) does not offer the plugin, and with no maximum version the plugin manager assumes 3.99, which also excludes 4.x - so the plugin showed as v3-only although the code had been running on QGIS 4.0.3 since 0.0.55. Two guard tests (`tests/test_metadata.py`) keep that declaration, and the metadata/pyproject version agreement, from regressing. No code change. Still unverified: `qgisMinimumVersion=3.10` is inherited and untested - the plugin has only been run on QGIS 3.44 and 4.0.

## 0.0.77

`qgisMinimumVersion` raised from the inherited, untested 3.10 to **3.40** (the long-term-release line), so the plugin now declares QGIS 3.40 to 4.99. The code uses scoped enums, point-cloud layers and the `copc` provider, which do not exist back to 3.10. The declared floor is a choice, not a test result: the plugin has been run on QGIS 3.44 and 4.0 only. `install_guide.md` updated to match; a guard test (`tests/test_metadata.py`) fails if the minimum drops below 3.40.

## 0.0.78

Austria, Slovenia and Bavaria, seeded and live-checked 2026-10-07 (six new sources, 28 connections). **Land Tirol** (`tirol_at`): four ArcGIS REST services - natural hazards (WLV avalanche hazard zones, 2,368 polygons; avalanche catchments; torrent zones; flood zones), sport (the 40 avalanche-warning regions and 361 weather stations, ski areas and lifts, 36,885 hiking paths), forest, nature - plus WMS for terrain (DEM, slope, exposure, hillshade), orthophotos and exposure. **Land Salzburg** (`salzburg_at`): orthophoto and flood-area WMS. **GURS** (`gurs_si`, Slovenia): WMS (orthophotos, topographic maps, spatial units) and WFS (spatial units, cadastre). **ARSO** (`arso_si`, Slovenia): seven WMTS (orthophotos 2018-2024, topographic maps, LiDAR hillshade, colour relief). **LDBV Bayern** (`ldbv_by`): seven open WMS (topographic maps 1:25k/50k/100k, orthophotos 20/40 cm, relief, parcel map). **LfU Bayern** (`lfu_by`): the Georisiken WMS (rockfall, landslide and sinkhole hazard maps). Checked through the real widgets on QGIS 3.44: Tirol's avalanche-zone layer (query 1-200 of 2368; Add to map gives 2,368 features) and avalanche-region layer (40), plus WMS/WMTS layers from Tirol, ARSO, LDBV, LfU and GURS, all valid. **Bug fixed on the way:** a WFS query returning a very large geometry (a Slovenian municipality outline is a CSV field of hundreds of KB; 9.6 MB for 200 rows) failed with Python's 128 KB csv field limit and then stalled on the slower GML fallback; the limit is now lifted (`wfs_parse_csv`), so GURS municipalities query in about 3 seconds and load (212 features, EPSG:3794). Known gaps: no avalanche data in Slovenia, Salzburg or Bavaria's LfU; BEV (Austria) needs registration; Vorarlberg's service listed nothing; Tirol's terrain WMS also lists technical Footprint/Boundary sub-layers. 606 tests pass on QGIS 3.44.14 and 4.0.3; not yet exercised by hand in a live QGIS GUI session.

## 0.0.79

**Bavarian avalanche cadastre added** (`lfu_by`). 0.0.78 said Bavaria had no avalanche data; that was wrong - the LfU publishes the Lawinenkataster: a WMS with two layers (monitored avalanche paths in a Lawinenkommission's area; unmonitored paths with property damage) and an INSPIRE Atom download service giving each as a GeoPackage zip (the monitored set: 696 polygons, EPSG:25832, checked by downloading and opening it). The source now holds four connections: cadastre WMS and GeoPackage feed, Georisiken WMS and shapefile feed (rockfall, landslide, sinkhole hazard maps). The feeds list through the Bulk Download tab. **Bug fixed:** an Atom feed without paging attributes - which is what a plain INSPIRE download-service feed is - was requested page after page, and a server that ignores the page number returns the same entries forever; resolving a dataset in these feeds hung. A short first page now ends the walk, and so does a page that only repeats entries already seen. 608 tests pass on QGIS 3.44.14 and 4.0.3 (2 new); not yet exercised by hand in a live QGIS GUI session.

## 0.0.80

Documentation correction for Tirol. Reported: the Tirol avalanche zones appear only in the valleys. Measured: *Gefahrenzone Lawine* totals about 59 km² (0.5% of the state) because it is the legal Gefahrenzonenplan for settlements and infrastructure, not an avalanche-terrain map; the catchment layer covers about 1,280 km² (10%); the planning-area layer covers the whole state but is not hazard. `sources.md` now says so, and points to slope, exposure, winter-sports slope and the avalanche-warning regions for mountain terrain. No code change. The suite also passes on the newly installed QGIS 4.2.3 (608 tests), alongside QGIS 3.44.14.

## 0.0.81

Avalanche-terrain sources. **Norway (`nve_no`)**: NVE's modelled snow-avalanche awareness zones (`SnoskredAktsomhet`: 359,235 polygons in the main layer; `SkredSnoSteinAkt`: combined snow and rockfall zones, 78,929), terrain-based and so covering mountain slopes, which Tirol's settlement hazard zones do not; NVE's caveat is that they are for land-use planning and give no probability. **South Tyrol (`bolzano_it`)**: the province's hazard services, WFS and WMS, including the avalanche event register (1,400 events, 1,968 avalanche areas, 5,778 protection works). **Catalonia (`icgc_es`)**: ICGC's avalanche WMS (12 layers: avalanche zones, surveyed and observed avalanches, protections, release-zone slope classes) and the INSPIRE avalanche view service. **SLF (`slf_ch`)**: found through Whiterisk - the institute's public WMTS carries the Classified Avalanche Terrain (CAT) and Avalanche Terrain Hazard (ATH) maps, a permafrost map and a ski-piste layer, Switzerland only; no licence is stated in the capabilities. Checked through the real widgets on QGIS 3.44: every WMS/WMTS layer tried loads (all 24 South Tyrol WMS layers, the four SLF layers), NVE queries and loads, South Tyrol's avalanche-areas WFS loads 1,968 features. 608 tests pass on QGIS 3.44.14 and 4.2.3.

## 0.0.82

**Edit on a built-in connection opens a read-only dialog** instead of an error message: every field can be selected and copied (key, display name, country, organisation, URL, additional settings), nothing can be changed, and the only button is Close; the authentication secret stays masked. It shows the connection selected in the list - not the first gateway of that type, which for a source with many (Regione Piemonte has eleven WFS) would have been the wrong one. Edit on your own connections is unchanged. 612 tests pass on QGIS 3.44.14 and 4.2.3 (4 new).

## 0.0.83

No behaviour change. A requirements model is added at the repository root (`project-model/`, not part of the installed plugin): 16 decisions, 21 requirements (two deferred: GeoPackage output and the organisation module), 2 negative requirements, 6 use cases, 15 implementation records, constraints, observations and open proposals, built from the project owner's statements and the existing docs. 15 `@impl <id>` comment markers now sit in the code (and one in `metadata.txt`) tying each requirement to the code that realises it; they are comments only. `docs/spec.md` is refreshed: four tabs, the pickers, WMS discovery, the QGIS 3.40 to 4.99 declaration, the new modules, and a section pointing to the model.

## 0.0.84

Sources from the QuickMapServices-based survey (files supplied 2026-11-07), added after checking each live, countries SIGate already had first. **Existing countries enriched:** Bavaria WMTS; Spain (IGN España national maps incl. the raster topographic map MTN and the MDT elevation model, ICGC base/orthophoto/topography, ITACyL, geoEuskadi with slope and aspect, IDENA Navarra, IDEAragón, OAPN parks); France (CRAIG Auvergne-Rhône-Alpes, with an elevation service that includes **slope** and hillshade); Austria (Wien, Vorarlberg, Steiermark, Oberösterreich); Italy (more South Tyrol GeoServers, Trento, Lombardia); Switzerland (Valais, Uri, Geneva); Norway (Kartverket, NVE Defence). **New countries:** Iceland, Hungary, Ecuador, Argentina, Peru, Chile, Slovakia, Czechia, Poland, Greece, Bulgaria. 32 new sources, 52 in all. **Fixed:** a service address containing an accented character (Chile's energy service) failed before being sent; it is now percent-encoded. **Report for manual checking:** `docs/qms_survey_2026-11.md` lists every failure with what was seen, the likely cause and what to check by hand (retired hosts: swisstopo's WFS, Romania's ANCPI, CRIGE PACA; GURS answering 403; Tirol resetting connections; ARSO's maintenance page; certificate-chain faults at the Spanish ministry and OAPN; and more) and a health check of all 195 unauthenticated seeded gateways. 613 tests pass on QGIS 3.44.14 and 4.2.3.

## 0.1.0

**The interface now sits on a service layer** other code can call; what you see is unchanged. Three new packages: `sigate.api` (no QGIS, no Qt): browse the recorded connections, connect, list layers, query features page by page, export a layer to GeoJSON or CSV, browse Atom/STAC/Geonorge file listings, build the connection strings QGIS needs for a WMS/WMTS, WFS or ArcGIS layer, and download files; usable from a script, the QGIS Python console, another plugin, or the command line (`python3 -m sigate.api`, or `sigate-api` after `pip install .`). `sigate.controllers`: what each tab does (selected layer, filter, paging, search over every page, what "Add to map" resolves to) without any widget. `sigate.qgis_adapter`: the only part that touches QGIS, and the call another plugin makes: `add_to_project(layer_source)`, canvas extent helpers, optional use of QGIS's own network stack. All four tabs are now thin views over these, and the connection list reads and writes through the same registry. The filter tokens (`$geom`, `@map_extent`) moved out of the query-builder screen into `sigate.api.filters`; the layer-group code moved to `sigate.qgis_adapter.groups` (`sigate.ui.layer_groups` still imports it). **Small changes you may notice:** listing a WFS or ArcGIS service whose address needs an API key now sends the key (before, only WMTS/WMS and Atom did); a WFS capabilities failure keeps its error message in the status line instead of being overwritten by "0 feature type(s) found"; the Bulk tab starts a new history when you switch connection; Atom checksum files are fetched even when no transport is injected. Packaging: `pyproject.toml` can now build and install the pure-Python packages (`pip install .`). 662 tests pass on QGIS 3.44.15 and 4.2.3 (34 new since 0.0.84).

## 0.1.1

**Faster tab switching.** The four tabs share one cache (15 minutes), and changing the country in a connection picker loads that country's services in the background: one request at a time per server with a short pause, different servers in parallel, the previous country's queue dropped at once (a request already under way is left to finish) and the new requests queued behind it. A tab opened afterwards finds its list ready, or waits for the one in flight instead of asking the server again; a failed load is not kept. Editing, adding or deleting a connection discards what was cached for it. A server that is slow (IGN's WFS capabilities took between 3 and 38 seconds in testing) is still slow the first time. **A failed listing says why:** the WMTS/WMS tab used to read "0 layer(s) found" after a timeout, with the reason only in the log panel; it now reads "Could not load the layers: ..." and shows "Loading layers..." before the wait starts. **For people writing other plugins and scripts:** the API is documented for third parties: a guide with worked recipes (`docs/api.md`), a reference of every public name generated from the source (`sigate/api/reference.md`, printed by `python3 -m sigate.api reference`, rewritten by `make api-docs`), `help(sigate.api)`, and full `--help` on the command line (new commands `features`, `export`, `browse`, `reference`). Every public name of `sigate.api`, `sigate.controllers` and `sigate.qgis_adapter` has a docstring and a test fails if one does not, or if the reference or the guide is out of date. New: `SigateApi.session/prefetch/cache_state/forget`, `Session.export/download/browse/files/download_plan/describe/layer_source`, `AuthConfig` exported from `sigate.api`. **Build:** `make distrib` now refuses to rebuild a version that already has a zip (run `make increment` first; `FORCE=1` overrides) and regenerates the reference. 684 tests pass on QGIS 3.44.15 and 4.2.3 (22 new since 0.1.0).

## 0.1.2

**Nothing waits for a service any more.** Changing a drop-down (country, connection, layer), paging, querying, searching every page and resolving the files to download all used to freeze QGIS until the server answered; they now run on a worker thread and the window stays usable: the status line says "Loading...", "Querying...", "Reading the layer..." and the list, grid or page fills in when the answer arrives. A newer choice supersedes an older one - if a slow answer for the connection or layer you left arrives late, it is dropped, so it can never overwrite what you chose after it. A query still under way when you pick another layer is dropped too, and the next/previous buttons are disabled while a page is loading. Measured against the real IGN services (cold, nothing cached): opening the WFS or WMTS/WMS tab returns in a few milliseconds and the list fills in 4-6 seconds later while the window keeps processing events; switching the drop-down returns in 1-2 ms. **What changed underneath:** `sigate.qgis_adapter.BackgroundRunner` runs work on a worker thread and delivers the result on the interface thread (keyed, superseding, with an error path and a synchronous mode for tests); the controllers split each request into a thread-safe *fetch* step and a main-thread *apply* step (`FeatureBrowser.plan_query/QueryPlan.fetch/apply_page`, `find_everywhere/apply_search`, `set_detail`; `BulkBrowser.fetch/apply/find_everywhere/apply_search`; `resolve_filter`), while the old blocking calls (`query`, `open`, `search_everywhere`) still exist and behave as before. Things that need the interface thread stay on it and are quick: the QGIS authentication configuration for gated WMTS layers, the map canvas extent, dialogs. **Small changes you may notice:** the filter panel opens when its first page and geometry-field lookup have arrived (and not at all if that first page fails, where it used to open empty); "Add to map" and the filter panel on an ArcGIS layer whose description is still being read say "Still reading the layer, one moment...". 694 tests pass on QGIS 3.44.15 and 4.2.3 (10 new: real worker threads, a service held back on purpose, stale answers, each tab).


## 0.1.3

**Iceland: the vector data is there.** Landmælingar Íslands runs one GeoServer (`gis.lmi.is`) that serves the same data three ways, and SIGate only listed two of them (WMS with 553 layers, WMTS with 54). The third, **WFS, was missing**: 500 feature types across about 40 workspaces - the survey's own `IS_50V` and `LMI_vektor`, but also statistics (`Hagstofan`), heritage (`Minjastofnun`), telecoms, weather, `CORINE`, `INSPIRE` and others - which could be neither queried, filtered nor exported. It is now a connection of the `lmi_is` source (`lmi_is:wfs:0`), shown in the WFS tab and usable through the API (`features`, `export`, `uri`). Checked live before adding: the 500 feature types load and rows come back with their attributes. The WMS and WMTS connections are unchanged and already matched the server.

## 0.1.4

**WCS in the API.** WCS (Web Coverage Service) serves rasters as data, such as elevation, wind and land cover, and SIGate had no support for it. The API now has a `wcs` protocol: a WCS connection lists its coverages like any layer (`kind == "coverage"`), `session.describe_coverage(name)` gives its CRS, extent, pixel grid, bands and formats, and `session.download_coverage(name, file, bbox=..., resolution=...)` writes a cut of it as a GeoTIFF. Because a whole coverage can be gigabytes, a download is always a cut, and a request above `max_pixels` (25 million by default) is refused before it is sent, as is a CRS, bbox or format the coverage does not offer (`InvalidRequest`, `CoverageTooLarge`). The command line has `coverage` and `download-coverage`; `layer_source` gives the connection string of QGIS's `wcs` provider. **First WCS source:** Iceland's `gis.lmi.is` (23 coverages), checked live: listing, description and a real GetCoverage that returned a valid GeoTIFF. **Not done:** there is no WCS tab in the plugin, and opening a WCS layer in QGIS itself is unverified (QGIS's provider did not open these coverages in the headless test setup; the API guide says to download and open the GeoTIFF meanwhile). WCS version 1.0.0 only.

## 0.1.5

**A WCS tab.** The plugin now has a fifth Data Source Manager category, **SIGate WCS**, for the coverages added to the API in 0.1.4: pick a connection (Iceland for now), filter the coverages, see a coverage's CRS, size, pixel size, bands and formats, choose the area (the map view or the whole coverage) and a pixel size, and see how many pixels and roughly how many bytes that is **before** downloading. **Download GeoTIFF...** saves that piece in the background and can add it to the map; a cut outside the coverage or above 25 million pixels cannot be started. **Add to map (live WCS)** hands QGIS's own `wcs` provider the API's connection string; **whether QGIS opens these services this way is unverified** (manual test TC12f step 7 settles it). **For developers:** `Session.coverage_cut` and `CoverageCut` (the cut a download would make, checked without downloading), `sigate.qgis_adapter.canvas_bbox_in` (the map extent in any CRS), `sigate.controllers.human_size`. 734 tests pass on QGIS 3.44 and 4.2, 441 without QGIS. A threaded test of 0.1.2 that failed about once in 25 runs (its held-back request could be the wrong one) is fixed.

## 0.1.6

**Norway's WFS services and Atom feeds.** SIGate had no Norwegian WFS and no Atom feed: Norway was the Geonorge catalogue as a file listing, NVE's ArcGIS and WMS services and Kartverket's WMS and WMTS. Geonorge's own catalogue lists **157 WFS services** (most on `wfs.geonorge.no`, plus NIBIO, Statistics Norway, Fiskeridirektoratet, NGU, Kystverket and others), **6 Atom feeds** (Geonorge's main feed alone has 1,754 entries) and three ArcGIS REST services. They are now seeded: 33 new sources, one per publishing organisation (`gn_<organisation>_no`), 167 connections in all, shown under Norway in the WFS, ArcGIS REST and Bulk Download tabs. NVE's entries sit under the existing NVE organisation and Kartverket's under Kartverket. Among them are NVE's **avalanche observations** and the **snow-avalanche awareness zones** as WFS, which the docs had said did not exist (NVE's own server has none; Geonorge serves them). **How:** the list is generated, not typed: `catalog/geonorge_seed.py` reads the catalogue (the query of Geonorge's own page) and writes `sources/geonorge_services.py` and `docs/sources_norway_geonorge.md`; run it again to refresh. The catalogue entries that are not map or feature services (address search, weather, place names, elevation APIs: 14 of them) and 7 WFS records without any address are listed in the doc as not added. Each connection links to its Geonorge record. The doc also shows what a live crawl found for each address: **157 of the 167 answered** (149 WFS, 2 ArcGIS REST, 6 Atom; 3,106 layers in all). The 10 that did not are the catalogue's own stale or wrong entries: three hosts that no longer resolve (Oslo's geoserver, `ogc.ssb.no`, `kart.gislink.no`), Matrikkelen's WFS that wants authorization (HTTP 401), a 404, two Statistics Norway services whose TLS handshake timed out, one Statistics Norway entry that is a WMS address, a test host that is not a WFS, and a server that resets the connection. They stay listed, marked in the doc. 743 tests pass on QGIS 3.44 and 4.2, 450 without QGIS.

## 0.1.7

**The Arctic.** The Arctic SDI geoportal, the common Arctic map of the eight Arctic countries' mapping agencies, stopped answering in December 2026, and with it its combined topographic tile map and its catalogue. Several countries still serve their own part, and SIGate now lists them (37 new connections): **Norsk Polarinstitutt** (new source, `npolar_no`: 14 WMTS base maps of Svalbard and Jan Mayen - topographic, detailed, orthophoto including 2008-2012, satellite -, 4 WMS, 3 WFS and 10 thematic ArcGIS REST services: geology, sea ice, transport), **Kartverket's four Arctic themes** (administrative areas, peoples, physiography, Arctic Human Development Report areas), and, as new countries, **Canada** (Natural Resources Canada) and the **United States** (U.S. Geological Survey). Iceland's part was already there. No service was found for Finland, Sweden, Greenland, the Faroes or Russia. **Good to know:** the US map draws nothing until you zoom in (its layers have scale limits); polar maps cannot be shown in Web Mercator, so a source can now name the projection of its WMS layers (`crs` in a gateway's extra), used for Kartverket's themes (EPSG:3575) and Canada (EPSG:4269). Every new connection was opened in QGIS 3.44; licences were not checked. 745 tests pass on QGIS 3.44 and 4.2, 452 without QGIS.

## 0.1.8

**Greenland.** Asiaq, Greenland Survey, runs the country's map portal (NunaGIS); SIGate now lists it as a new source (`asiaq_gl`) and a new country, **Greenland**: 37 connections - Greenland background and coastline WMTS, town base maps (they draw at street level), administrative boundaries, a shallow-water chart, water supply, survey control points, heritage and UNESCO areas, the planning portal's layers, in the WM(T)S, WFS and ArcGIS REST tabs. All 37 opened in QGIS 3.44. Asiaq's free geodata may be used for any purpose if credited "Contains data from Asiaq, Greenland Survey"; the connections concerned carry that line and the terms' address. Three empty registers are left out; the town orthophotos and terrain models are file downloads on `kortforsyning.asiaq.gl`, not added.

## 0.1.9

**The Faroe Islands and Finland.** **Faroes** (new source `umhvorvisstovan_fo`, new country): 36 connections from the Environment Agency's published services - topographic map of 2025 and of 1900, terrain background map, orthophoto, cadastral parcels, buildings, addresses, roads, place names, 2 m contours, geothermal boreholes and more, in the WM(T)S and ArcGIS REST tabs. Free for any use with the credit line "Data from the Faroese Environment Agency, Umhvørvisstovan". **Finland** (new source `nls_fi`): the National Land Survey's open INSPIRE services - administrative units, buildings, cadastral parcels, geographical names and hydrography as WMS, and the first four also as WFS. All opened in QGIS 3.44. Not added: the Finnish services that need an API key, the Finnish hydrography WFS (QGIS cannot read it), **Sweden** (every Lantmäteriet service tried asks for a login or is gone) and **Russia** (the Rosreestr sites cannot be reached).

## 0.1.10

**The map export writes tiles and a virtual raster.** On the WM(T)S tab, the export of the map view (tiled layers) used to write one GeoTIFF. It now writes GeoTIFF tiles of at most 4096 x 4096 pixels in a folder, a `.vrt` mosaic over them and its pyramids: for `area.vrt`, `area_tiles/` and `area.vrt.ovr`. Open the `.vrt`; it is added to the project as before. The tiles are exact windows of the server's pixel grid. The progress bar now counts tiles, Cancel takes effect before the next tile, and a cancelled or failed export leaves an earlier one of the same name as it was. GDAL 3.11 is no longer required: any GDAL on PATH with the WMS/WMTS driver works. The button is now "Export clipped area as GeoTIFF tiles..." (its new texts are not translated yet). Checked against the Svalbard base map: a lossless tiled export matches a direct read pixel for pixel, and the dialog's export of 9 tiles opens and draws in QGIS 3.44. 744 tests pass on QGIS 3.44 and 4.2, 448 without QGIS.

## 0.1.11

**Choose the CRS of the exported map.** The WM(T)S tab has an **Export CRS** picker above the export button. Left unset, the export is as before, in the layer's own CRS with nothing resampled. With another CRS (national grid, UTM, longitude/latitude, polar...) the map view expressed in that CRS is written as tiles and a VRT, resampled bilinearly, with a pixel size chosen on each axis to keep the source's detail; areas the layer does not cover are transparent. Needs `gdalwarp` besides the other GDAL tools. Labels drawn by the server are reprojected with the picture, so they may come out tilted. Checked against the Svalbard base map in EPSG:4326, 32633 and 3413: warped back, each matches the direct export far better than a 3-pixel shift would. 753 tests pass on QGIS 3.44 and 4.2, 453 without QGIS.
