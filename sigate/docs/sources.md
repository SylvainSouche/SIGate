# SIGate — Included Backends and the Content They Serve

What is bundled in `sources/seed.py`, backend by backend: the endpoint, which SIGate tab uses it, whether it needs a key, and — the part the code alone doesn't tell you — what it actually serves.

**How to read the counts.** Every number below comes from running SIGate's own gateway parsers (`gateways/wmts_wms.py`, `wfs.py`, `atom.py`, `stac.py`, `geonorge_catalog.py`) against the live endpoints on **2026-09-21**. Servers add and retire layers, so treat counts as a snapshot, not a contract. Anything not re-fetched that day is marked as coming from the seed file's own notes.

Sources that were researched but are *not* bundled live in [`candidate_sources.md`](candidate_sources.md); this file covers only what ships.

---

## At a glance

| Source (`key`) | Country | Gateways | Tab(s) | Auth | State on 2026-09-21 |
|---|---|---|---|---|---|
| IGN (`ign_fr`) | France | Atom, WFS, WMTS public, WMTS private, CSW | Bulk Download, WFS, WM(T)S | Private WMTS: `apikey` header (shared key, seeded) | Working. LiDAR HD now via `IGNF_LIDAR-HD_METADONNEE:metadata` (old `:dalle` layers retired); CSW configured but unused |
| swisstopo (`swisstopo_ch`) | Switzerland | WMTS, WFS, STAC ×12 | WM(T)S, WFS, Bulk Download | None | WMTS and STAC working. **WFS host does not resolve** |
| Gefahrenkarten (`geodienste_ch`) | Switzerland | "WM(T)S", WFS ×3, STAC | WM(T)S, WFS, Bulk Download | None | WFS (hazard maps + two Naturereigniskataster) and STAC working; the WFS filter panel does not narrow the query grid on this MapServer. **WM(T)S entry lists no layers** (server is WMS-only) |
| Geonorge kartkatalog (`geonorge_no`) | Norway | Geonorge catalog (over Atom) | Bulk Download | None | Working |
| BKG (`bkg_de`) | Germany | WMTS, WFS | WM(T)S, WFS | None | Working |
| PDOK (`pdok_nl`) | Netherlands | WMTS | WM(T)S | None | Working |
| basemap.at (`basemap_at`) | Austria | WMTS | WM(T)S | None | Working |
| Arpa Piemonte SIVA (`piemonte_arpa`) | Italy | ArcGIS REST, WMS | ArcGIS REST, WM(T)S | None | Working (live-checked 2026-10-06) |
| INRAE avalanches (`inrae_avalanches`) | France | WFS | WFS | None | Working; CLPA stand-in (live-checked 2026-10-06) |
| Friuli Venezia Giulia (`fvg_it`) | Italy | WFS, WMS | WFS, WM(T)S | None | Working (live-checked 2026-10-06) |
| NVE Skredhendelser (`nve_no`) | Norway | ArcGIS REST ×3, WMS | ArcGIS REST, WM(T)S | None | Working (live-checked 2026-10-06) |
| Valle d'Aosta SCT (`vda_it`) | Italy | WMS ×13 | WM(T)S | None | Working (live-checked 2026-10-06) |
| Regione Piemonte base cartography (`regione_piemonte`) | Italy | WMTS ×8, WFS ×11, WMS ×11 | WM(T)S, WFS | None | Working (live-checked 2026-10-06) |
| Land Tirol (`tirol_at`) | Austria | ArcGIS REST ×4, WMS ×3 | ArcGIS REST, WM(T)S | None | Working (live-checked 2026-10-07) |
| Land Salzburg (`salzburg_at`) | Austria | WMS ×2 | WM(T)S | None | Working; other Salzburg WMS returned 503 |
| GURS (`gurs_si`) | Slovenia | WMS ×2, WFS ×2 | WM(T)S, WFS | None | Working (live-checked 2026-10-07) |
| ARSO (`arso_si`) | Slovenia | WMTS ×7 | WM(T)S | None | Working (live-checked 2026-10-07) |
| LDBV Bayern (`ldbv_by`) | Germany | WMS ×7 | WM(T)S | None | Working (live-checked 2026-10-07) |
| LfU Bayern (`lfu_by`) | Germany | WMS ×2, Atom ×2 | WM(T)S, Bulk Download | None | Working (live-checked 2026-10-07) |
| Provincia di Bolzano (`bolzano_it`) | Italy | WFS, WMS | WFS, WM(T)S | None | Working (live-checked 2026-10-07) |
| ICGC avalanches (`icgc_es`) | Spain | WMS ×2 | WM(T)S | None | Working (live-checked 2026-10-07) |
| SLF terrain maps (`slf_ch`) | Switzerland | WMTS | WM(T)S | None | Working (live-checked 2026-10-07); terms of use not stated |
| IGN España (`ign_es`) | Spain | WMS, WMTS | WM(T)S | None | Working (live-checked 2026-11-07) |
| ITACyL, Castilla y León (`itacyl_es`) | Spain | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| geoEuskadi, Basque Country (`euskadi_es`) | Spain | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| IDENA, Navarra (`navarra_es`) | Spain | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| OAPN, national parks (`oapn_es`) | Spain | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| Stadt Wien (`wien_at`) | Austria | WFS, WMS | WFS, WM(T)S | None | Working (live-checked 2026-11-07) |
| Land Vorarlberg, VoGIS (`vorarlberg_at`) | Austria | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| Provincia di Trento, SIAT (`trentino_it`) | Italy | WFS, WMS | WFS, WM(T)S | None | Working (live-checked 2026-11-07) |
| Regione Lombardia (`lombardia_it`) | Italy | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| Canton du Valais, avalanches (`valais_ch`) | Switzerland | ArcGIS REST, WMS | ArcGIS REST, WM(T)S | None | Working (live-checked 2026-11-07) |
| Kanton Uri, geoportal (`uri_ch`) | Switzerland | WFS, WMS | WFS, WM(T)S | None | Working (live-checked 2026-11-07) |
| Kartverket (`kartverket_no`) | Norway | WMS, WMTS | WM(T)S | None | Working (live-checked 2026-11-07) |
| Landmælingar Íslands (`lmi_is`) | Iceland | WFS, WCS, WMS, WMTS | WFS, WM(T)S (WCS: API only) | None | Working (live-checked 2026-11-07; WFS and WCS added and checked 2026-11-10) |
| Lechner Knowledge Centre (`lechner_hu`) | Hungary | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| IGM (`igm_ec`) | Ecuador | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| IGN (`ign_ar`) | Argentina | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| IIAP (`iiap_pe`) | Peru | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| IDE Chile geoportal (`idechile_cl`) | Chile | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| Ministerio de Energía (`energia_cl`) | Chile | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| AGKK (`agkk_bg`) | Bulgaria | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| ÚGKK SR, ZBGIS (`zbgis_sk`) | Slovakia | WMS, WMTS | WM(T)S | None | Working (live-checked 2026-11-07) |
| ČÚZK (`cuzk_cz`) | Czechia | WMS, WMTS | WM(T)S | None | Working (live-checked 2026-11-07) |
| GUGiK (`gugik_pl`) | Poland | WMS, WMTS | WM(T)S | None | Working (live-checked 2026-11-07) |
| Ktimatologio (`ktimatologio_gr`) | Greece | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| ExEA (`exea_bg`) | Bulgaria | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| CRAIG, Auvergne-Rhône-Alpes (`craig_fr`) | France | WFS, WMS | WFS, WM(T)S | None | Working (live-checked 2026-11-07) |
| IDEAragón, Aragón (`aragon_es`) | Spain | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| Land Steiermark (`stmk_at`) | Austria | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| Land Oberösterreich, DORIS (`ooe_at`) | Austria | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |
| Canton de Genève, SITG (`geneve_ch`) | Switzerland | WMS | WM(T)S | None | Working (live-checked 2026-11-07) |

The four tabs each accept certain gateway types: **ArcGIS REST** takes ArcGIS REST MapServer/FeatureServer services; **Bulk Download** takes Atom, STAC and the Geonorge catalog; **WFS** takes WFS; **WM(T)S** takes WMTS and plain WMS (a connection marked `service=wms` is read as WMS; an unmarked one tries WMTS first and falls back to WMS). Export as GeoTIFF is WMTS-only.

---

## France — IGN (`ign_fr`)

IGN's Géoplateforme, one host (`data.geopf.fr`) exposing several services.

### Atom download — Bulk Download tab
- Endpoint: `https://data.geopf.fr/telechargement/capabilities` · no auth
- **116 top-level products** (3 pages of 50). Each product is a folder → editions → downloadable files (`.zip`, `.7z`, split `.7z.001…`), with checksums where the entry links a `.md5`.
- Seen on the first page: ADMIN EXPRESS (COG, COG CARTO, CARTOPLUS variants), ADRESSE PREMIUM, BAN PLUS, BD ALTI, BD CARTO (and its État-major edition), BD FORET, BD ORTHO (and Historique), BD PARCELLAIRE, BD TOPO (plus Différentiel, EXPRESS, Historique), CORINE Land Cover, COSIA, Courbes de niveau, EuroGlobalMap, GEOFLA, France RELIEF, Contours IRIS, Cartes anciennes, geodesy/levelling data. Pages 2–3 were not inspected for this list.
- Archives follow IGN's numbered `{N}_{ROLE}_LIVRAISON` layout (DONNEES / METADONNEES / SUPPLEMENTS); see `spec.md` §4.3.

### WFS — WFS tab
- Endpoint: `https://data.geopf.fr/wfs/ows` · no auth · GeoServer-backed
- **806 feature types**. Main families (count of feature types):

| Family | Count | What it is |
|---|---|---|
| `ADMINEXPRESS-COG`, `-CARTO`, `-CARTO-PE` | 123 / 18 / 48 | Administrative boundaries, one set per edition (2021 … 2026, `.LATEST`) |
| `BDTOPO_V3` | 55 | BD TOPO topographic vector database (roads, buildings, hydrography, vegetation, paths such as `itineraire_autre`, …) |
| `BDTOPO_V3_DIFF` | 50 | BD TOPO change layers |
| `BDCARTO_V5`, `BDCARTO_ETAT-MAJOR` | 36 / 22 | BD CARTO, and the historical État-major map data |
| `LANDCOVER`, `RPG` | 23 / 23 | Land cover; agricultural parcels (RPG) |
| `LIMITES_ADMINISTRATIVES_EXPRESS` | 17 | Continuously updated boundaries |
| `wfs_du`, `wfs_sup`, `wfs_scot` | 17 / 10 / 4 | Urban-planning documents (communes, *documents d'urbanisme*), public-utility easements (*servitudes d'utilité publique*), SCoT planning |
| `CADASTRALPARCELS`, `ORTHOIMAGERY` | 12 / 14 | Cadastral parcels (PCI Vecteur) and cadastre mosaic graphs; orthophoto mosaic graphs (which source image is used where, for BDORTHO, historical series and SPOT satellite mosaics) |
| `IGNF_GEODESIE`, `IGNF_LIDAR-HD_METADONNEE` | 7 / 1 | Geodesy; LiDAR HD metadata |

  The list also carries per-department OCS GE layers, flood-warning layers (`VIGICRUES*`), and a number of test or obsolete layers (`test_*`, `ZZZ_*`, titles marked "(obsolete)").
- **LiDAR HD tile index — `IGNF_LIDAR-HD_METADONNEE:metadata`** (507,791 tiles on 2026-09-21; EPSG:4326, geometry field `geom`). One feature per 1 km tile, with four download links: `url_mnt` (terrain model), `url_mns` (surface model), `url_mnh` (canopy height model) — each a WMS GetMap link returning a 1 km, 0.5 m GeoTIFF whose name is in the link's `FILENAME=` — and `url_npl`, a `.copc.laz` point cloud (about 340 MB for a mainland tile). Also carries `capteur`, `code_mission`, acquisition dates, `nombre_points`, `procede_classement`, and the height/planimetric systems. The WFS tab downloads from it (product choice dialog; see `user_guide.md`). IGN staff's guidance in the LiDAR HD user workgroup chat (informal, not published documentation): use only this layer; the vector-tile feed exists only to draw the cartes.gouv.fr download interface; speak of *dalles* (1 km tiles with their metadata) rather than *blocs*.
- **Retired: the LiDAR HD `…:dalle` layers** (`IGNF_NUAGES-DE-POINTS-LIDAR-HD:dalle`, `IGNF_MNS-LIDAR-HD:dalle`, `IGNF_MNT-LIDAR-HD:dalle`, `IGNF_MNH-LIDAR-HD:dalle`). Absent from `GetCapabilities`; requesting one returns "Unknown namespace". They had one `url` per feature. Still available on the Atom side (Bulk Download tab): `LiDARHD-NUALID` point clouds (224 entries), `MNS Correl`, `RGE ALTI`.

### WMTS, public — WM(T)S tab
- Endpoint: `https://data.geopf.fr/wmts` · no auth
- **710 layers** in EPSG:3857, EPSG:2154 (Lambert-93) and IGNF:WGS84G. Largest families:

| Prefix | Count | Content |
|---|---|---|
| `ORTHOIMAGERY` | 174 | Current orthophotos (`ORTHOIMAGERY.ORTHOPHOTOS`, `.BDORTHO`), false-colour infrared (`.IRC`, `.IRC-EXPRESS.2023–2026`), historical aerial series (`1950-1965`, `1965-1980`, `1980-1995`), regional/thematic sets |
| `GEOGRAPHICALGRIDSYSTEMS` | 68 | Mostly historical and educational maps: EDUGEO regional maps (1950s–90s), a 1906 Paris topographic map, First World War front maps, coastal maps. Plan IGN sits under its own `PLANIGN` prefix (2 layers); the SCAN 25 maps are on the private endpoint below |
| `LANDCOVER`, `LANDUSE`, `OCSGE` | 67 / 19 / 19 | Land cover and land use, including OCS GE |
| `ELEVATION` | 10 | `CONTOUR.LINE`, `ELEVATIONGRIDCOVERAGE` (+ `.HIGHRES`, `.HIGHRES.MNS`, `.SHADOW` hillshade, `.SRTM3`, `.THRESHOLD`), `LEVEL0`, `SLOPES`, `SLOPES.HIGHRES` |
| `INSEE`, `ADMINEXPRESS-COG`, `HYDROGRAPHY`, `CADASTRALPARCELS`, `TRANSPORTNETWORKS` | 20 / 11 / 9 / 7 / 4 | Statistics units, boundaries, hydrography, cadastre, transport |
| energy, forestry and other thematic sets | remainder | `POTENTIEL`, `ENREZO`, `SECUROUTE`, `ADEME_*` hedgerow layers, … |

### WMTS, private — WM(T)S tab
- Endpoint: `https://data.geopf.fr/private/wmts` · header `apikey: ign_scan_ws`
- The key is IGN's published shared key for this endpoint, seeded in `sources/seed.py` on purpose; SIGate provisions a QGIS authentication configuration for it (`ui/authcfg.py`).
- **4 layers**, EPSG:3857 and `IGNF:LAMB93`: `GEOGRAPHICALGRIDSYSTEMS.MAPS` (classic IGN maps), `…MAPS.SCAN-OACI` (aeronautical VFR chart), `…MAPS.SCAN25TOUR` (TOPO 25 / SCAN 25), `…MAPS.SCAN25TOUR.L93` (SCAN 25 Touristique, Lambert-93 — the layer the GeoTIFF export was built around).

### CSW — configured, not used
- `https://data.geopf.fr/csw` is in the config so it isn't lost, but no gateway module implements CSW and the records seen lacked usable resource links.

---

## Switzerland — swisstopo (`swisstopo_ch`)

The seed treats this as the shared **federal platform** (`data.geo.admin.ch`), so it also carries data authored by other federal offices (ASTRA, BAFU, …).

### WMTS — WM(T)S tab
- Endpoint: `https://wmts.geo.admin.ch/1.0.0/WMTSCapabilities.xml` · no auth
- **688 layers**, from about 24 data providers: BAFU 291, swisstopo 136, BAKOM 45, BLW 36, BFE 31, ASTRA 24, ARE 21, BAZL 20, BFS 16, VBS 14, BAV 12, MeteoSchweiz 12, Agroscope 10, and a long tail.
- Useful ones for outdoor and terrain work: `ch.swisstopo.pixelkarte-farbe` (national map; also `-winter`, `-grau`, and fixed scales PK25 to PK1000), `ch.swisstopo.swissimage` (orthophoto; plus a 1946 set), `ch.swisstopo.swissalti3d-reliefschattierung` (hillshade), `ch.swisstopo.hangneigung-ueber_30` (slopes above 30°), `ch.swisstopo-karto.skitouren`, `ch.bafu.silvaprotect-lawinen` (SilvaProtect avalanche layer), `ch.swisstopo.swisstlm3d-wanderwege` (hiking trails).
- **CRS caveat:** the default capabilities document declares only the legacy **CH1903 / EPSG:21781** tile matrix set. Newer LV95 sets live under a different URL path that the seed does not use.

### WFS — WFS tab
- Endpoint: `https://wfs.geo.admin.ch`
- **Not usable: the hostname does not resolve** (no DNS record, checked 2026-09-21). The seed already flagged this endpoint as weakly evidenced (`endpoint_confidence: weak_dated_reference_only`). Nothing is served.

### STAC — Bulk Download tab
- Root: `https://data.geo.admin.ch/api/stac/v1` · no auth · **12 gateway instances**, each scoped to one collection. Each collection's items are tiles or features you can download; STAC carries a checksum inline, which SIGate verifies (sha256).
- All collections report the STAC license value `proprietary`, which STAC uses for "see the dataset's own terms".

| Role in the connection list | Collection id | What it is |
|---|---|---|
| swissALTI3D | `ch.swisstopo.swissalti3d` | Very precise digital elevation model (terrain without vegetation or buildings), Switzerland and Liechtenstein, 6-year update cycle |
| swissTLM3D | `ch.swisstopo.swisstlm3d` | Large-scale 3D topographic landscape model (vector: natural and man-made features, names) |
| swissSURFACE3D | `ch.swisstopo.swisssurface3d` | Digital surface model (DSM) in 1 km² tiles |
| SWISSIMAGE | `ch.swisstopo.swissimage-dop10` | Orthophoto mosaic, 10 cm in lowlands and main valleys, 25 cm over the Alps, 3-year cycle |
| ski touring routes | `ch.swisstopo-karto.skitouren` | Digital ski routes, produced with the Swiss Alpine Club, updated annually |
| snowshoe routes | `ch.swisstopo-karto.schneeschuhrouten` | Snowshoe routes. The server publishes the **same title and description as the ski routes** ("Ski routes"), so the two entries look alike in metadata |
| hiking network (Wanderland) | `ch.astra.wanderland` | SchweizMobil national, regional and local hiking routes, incl. barrier-free trails |
| winter hiking trails | `ch.astra.winterwanderwege` | Signposted winter hiking trails |
| snowshoe trails (ASTRA) | `ch.astra.schneeschuhwanderwege` | Snowshoe trails; may overlap the swisstopo snowshoe routes above |
| cycling network (Veloland) | `ch.astra.veloland` | National, regional and local cycling routes |
| mountain bike network | `ch.astra.mountainbikeland` | Mountain-bike routes |
| skating network | `ch.astra.skatingland` | Inline-skating routes |

**Requested but not available** (from the seed's notes): SAC hut data — swisstopo states partner POI data is "neither entered nor managed by swisstopo", and no downloadable dataset was found. SLF's live avalanche bulletin is a separate API with no gateway type here.

---

## Switzerland — Gefahrenkarten, geodienste.ch (`geodienste_ch`)

The **intercantonal** geodata portal: cantonal hazard maps harmonised under one national schema. Added for avalanche hazard zones; it also covers flood, landslide, rockfall and subsidence. Per the seed's research, avalanche coverage reaches about 98% of the area that needs mapping (not re-checked today).

### "WM(T)S" — WM(T)S tab
- Endpoint: `https://geodienste.ch/db/gefahrenkarten_v1_3_0/deu` · no auth · **plain WMS 1.3.0** (`service=wms` in the seed): 51 layers, including `gefahrenhinweisgebiet_lawine`, the legally binding `gefahrengebiet_lawine`, and `intensitaet_lawine_*` by return period. Layers are offered in EPSG:3857, 4326 or 2056.
- Also WMS: `https://geodienste.ch/db/naturereigniskataster_v1_0_0/deu` (the Naturereigniskataster, 21 layers; same URL as its WFS below).

### WFS — WFS tab
- Endpoint: `https://wfs.geodienste.ch/gefahrenkarten_v1_3_0/deu` · no auth
- **40 feature types**, all in the `ms:` namespace: indicative hazard-hint areas (`gefahrenhinweisgebiet_*`) and authoritative hazard zones (`gefahrengebiet_*`) for water, landslide (`rutschung`), rockfall (`sturz`) and avalanche (`lawine`); intensity layers by return period (0–30, 30–100, 100–300 years, extreme event) for water, sudden and permanent landslides, rockfall, avalanche and subsidence; flood depth and velocity; debris-flow height and velocity; survey areas.
- Names are the server's own, typos included (for example `gefahrengebiet_ruschtung`, and a `…_300_100_jahre` intensity layer).

### WFS — Naturereigniskataster (WFS tab, two connections)
The cantons' register of past natural events - floods, debris flows, landslides, rockfall and **recorded avalanches** (`prozessraum_lawine`).
- Base dataset: `https://geodienste.ch/db/naturereigniskataster_v1_0_0/deu` · 13 feature types, EPSG:2056 (LV95): `sammelereignis`, `basisinformationen` and one `prozessraum_*` per process (water ×4, `rutschung`, `sturz`, `lawine`, `einsturz`, `absenkung`, `anderer_prozess`...). `prozessraum_lawine` holds 28,066 features.
- Comprehensive dataset: `https://geodienste.ch/db/naturereigniskataster_umfassend_v1_0_0/deu` · 16 feature types, the same plus point, line and area observations (`beobachtung_*`).
- No auth. **The server ignores CQL filters** (MapServer): an impossible `CQL_FILTER` still returned the full count. The Filter panel therefore does not narrow the query grid on these (nor on the Gefahrenkarten WFS above); "Add to map" is unaffected, since QGIS translates the expression itself.

### STAC — Bulk Download tab
- Root: `https://www.geodienste.ch/stac` · collection `gefahrenkarten` ("Gefahrenkarten", extent covers Switzerland)
- One item per canton (for example `gefahrenkarten_v1_3-AG`). The collection metadata was fetched today; the per-canton items URL shape is inferred (`items_url_inferred_not_fetched` in the seed).

---

## Norway — Geonorge kartkatalog (`geonorge_no`)

- Endpoint: `https://kartkatalog.geonorge.no/api/search?limit=10000&text=&mediatype=csv` · no auth · Bulk Download tab
- The source is a flat catalog with no tree, so `gateways/geonorge_catalog.py` builds one: **Theme → Dataset**, from a single CSV export of the whole catalog. Once you open a dataset, you are browsing its own INSPIRE Atom feed exactly like IGN's.
- **18 themes** today: Annen, Basis geodata, Befolkning, Eiendom, Energi, Flyfoto, Forurensning, Friluftsliv, Geologi, Høydedata, Kulturminner, Kyst og fiskeri, Landbruk, Landskap, Natur, Plan, Samferdsel, Samfunnssikkerhet.
- **Only a small part of the catalog appears.** Just records that carry an Atom feed are listed; the seed's own figure is roughly 400 of 8,637 records. WMS/WFS-only services and REST APIs are not shown here.

---

## Germany — BKG (`bkg_de`)

Licence for both services: *Datenlizenz Deutschland – Namensnennung 2.0* (attribution, free, no key).

- **WMTS — TopPlusOpen.** `https://sgx.geodatenzentrum.de/wmts_topplus_open/1.0.0/WMTSCapabilities.xml` · 6 layers, EPSG:3857: `web`, `web_grau`, `web_scale`, `web_scale_grau`, `web_light`, `web_light_grau` (colour, grey, upscale and light variants of the national base map).
- **WFS — VG250 only.** `https://sgx.geodatenzentrum.de/wfs_vg250` · 8 feature types: Staat, Bundesland, Regierungsbezirk, Kreis, Verwaltungsgebiete, Gemeinden, Grenzlinien, Gemeindepunkte (administrative boundaries at 1:250 000). BKG has no single WFS; this is one dataset, and its other datasets sit at their own `wfs_*` endpoints that are not seeded.

## Netherlands — PDOK (`pdok_nl`)

- **WMTS — BRT Achtergrondkaart.** `https://service.pdok.nl/brt/achtergrondkaart/wmts/v2_0/WMTSCapabilities.xml` · 5 layers, EPSG:28992 (RD): `standaard`, `grijs`, `pastel`, `water`, `labels`. Licence CC-BY-4.0 (from the seed).
- PDOK's Atom downloads and its OGC API vector tiles are not integrated.

## Austria — basemap.at (`basemap_at`)

- **WMTS.** `https://basemap.at/wmts/1.0.0/WMTSCapabilities.xml` · 7 layers, EPSG:3857: `geolandbasemap`, `bmapoverlay`, `bmapgrau`, `bmaphidpi`, `bmaporthofoto30cm`, `bmapgelaende` (terrain shading), `bmapoberflaeche` (surface). Free, no key; CC-BY-4.0 (from the seed). No WFS exists for it.
- The BEV INSPIRE services are deliberately not included: they need a manual, form-based registration (see `candidate_sources.md`).

## Italy — Arpa Piemonte SIVA (`piemonte_arpa`)

Piemonte's regional environmental agency; the avalanche information system (SIVA).

### ArcGIS REST — ArcGIS REST tab
- Service: `https://webgis.arpa.piemonte.it/server/rest/services/rischi_naturali/SIVA/MapServer` · no auth
- 21 layers including group layers; **14 can be queried** (the rest are groups). The service also has a WMS but **no WFS**, which is why this source needs the ArcGIS REST tab.
- **WMS** (WM(T)S tab, drawn map only): `https://webgis.arpa.piemonte.it/server/services/rischi_naturali/SIVA/MapServer/WMSServer` · 14 layers.
- Queries use a SQL `where` clause and an optional bounding box; one page is capped by the server's `maxRecordCount`. The tab hands "Add to map" to QGIS's own `arcgisfeatureserver` provider, with the filter passed as `sql=`.

## France — INRAE avalanches (`inrae_avalanches`)

INRAE's own GeoServer: the CLPA (avalanche location map) and the EPA avalanche events survey.

### WFS — WFS tab
- Endpoint: `https://carto-service.inrae.fr/geoserver/siavalanches/wfs` · no auth · CQL filters work.
- 38 feature types, in EPSG:4326, 3857 or 2154 depending on the layer. `clpa_zonpi` (50,089 probable-avalanche zones), `clpa_linpi` (26,946 lines), `clpa_zont` / `clpa_lint` (the same for the "T" series), `epa_*` (survey sites and events), `bda_*` and `massifs` (communes, departments, mountain massifs) and many `matvue_*` / `vue_*` database views.
- This is the stand-in for the CLPA layers that were served by the IGN Géoplateforme before the geoportail → cartes.gouv.fr migration; they are expected to come back.
- Its **WMS capabilities hang** at the workspace level (GetMap works), so there is no WMS route.

## Italy — Friuli Venezia Giulia (`fvg_it`)

### WFS — WFS tab
- Endpoint: `https://serviziogc.regione.fvg.it/geoserver/ZONE_RISC/wfs` · no auth · CQL filters work.
- 14 feature types: avalanches (`CV_VALANGHE_RILEVATE` surveyed, 3,875 features; `CV_VALANGHE_FOTOINT` photo-interpreted), avalanche danger zones (`CV_ZONE_PERIC_*`), probable avalanche tracks (`VAL_POS_CONT_*`), local hazard (`CV_PERICOLO_LOCAL_*`), plus wildfire layers (`SITFOR_PERICOLO_INCENDI`, `SUPERFICIE_*_BRUCIATA`, `V_INCENDI_*`).
- Feature types declare EPSG:6708 as their default CRS.
- **WMS** (WM(T)S tab): `https://serviziogc.regione.fvg.it/geoserver/ZONE_RISC/wms` · 14 layers.

## Norway — NVE Skredhendelser (`nve_no`)

### ArcGIS REST — ArcGIS REST tab
- Service: `https://kart.nve.no/enterprise/rest/services/Skredhendelser1/MapServer` · no auth
- 10 layers, EPSG:25833: Skredtype, release and run-out points and areas (`Skredhendelse_Utlosnings*`, `Skredhendelse_Utlops*`), fatalities, consequences (transport, forest/agriculture, buildings) and snow avalanches. Layer 9 holds 26,218 records. Page size capped at 2,000.
- **WMS** (WM(T)S tab): `https://kart.nve.no/enterprise/services/Skredhendelser1/MapServer/WMSServer` · 10 layers. NVE's own server has no WFS, but NVE publishes 11 WFS through Geonorge (0.1.6), among them **Skredhendelser** (`https://wfs.geonorge.no/skwms1/wfs.skredhendelser`, the historical avalanche observations) and the **snow-avalanche awareness zones** (`.../wfs.aktsomhetskartforsnoskred`); see [sources_norway_geonorge.md](sources_norway_geonorge.md).
- **Avalanche awareness zones** (ArcGIS REST tab): modelled from the terrain for the whole country, so - unlike Tirol's hazard zones - they cover mountain slopes. NVE's caveat: made for land-use planning, they give no probability of an avalanche and do not cover slush avalanches. EPSG:25833.
  - Snow avalanche awareness zones (modelled): `https://kart.nve.no/enterprise/rest/services/SnoskredAktsomhet/MapServer`
  - Snow and rockfall awareness zones (modelled): `https://kart.nve.no/enterprise/rest/services/SkredSnoSteinAkt/MapServer`
  - `SnoskredAktsomhet` has six layers: S3 awareness zones (359,235 polygons), S2 without and with forest effect (369,620 and 289,317), forest of importance for avalanches (1,303,740) and a coverage map. `SkredSnoSteinAkt` combines snow and rockfall zones (78,929 polygons). Also on that server, not seeded: `SkredSnoForsvaret` (release areas 111,720, runout areas 104,308) and `Skredfaresoner3` (hazard zones with return periods).
- Snow avalanche release and runout areas (Defence, modelled): `https://kart.nve.no/enterprise/rest/services/SkredSnoForsvaret/MapServer` — release areas (111,720 polygons) and runout areas (104,308) modelled for the Norwegian Defence; same terrain-based approach and caveats as the awareness zones. Added 2026-11-07.

## Italy — Valle d'Aosta, SCT (`vda_it`)

The Region's Sistema delle Conoscenze Territoriali. Catalogue (123 entries, 13 pages): `https://geoportale.regione.vda.it/wms-nuovi/`; server: QGIS Server at `servizisct.regione.vda.it`, one project per URL (`/ows/public/<project>`). 25 projects sit behind the catalogue; 13 are seeded.

### WMS — WM(T)S tab
- Catasto valanghe (avalanche cadastre): `https://servizisct.regione.vda.it/ows/public/CatastoValanghe`
- Carta dei dissesti (slope failures): `https://servizisct.regione.vda.it/ows/public/CartaDissesti`
- Carta PAI (hydrogeological risk plan): `https://servizisct.regione.vda.it/ows/public/CartaPAI`
- Ambiti inedificabili (building-restricted zones): `https://servizisct.regione.vda.it/ows/public/Ambiti`
- Catasto ghiacciai (glaciers): `https://servizisct.regione.vda.it/ows/public/CatastoGhiacciai`
- CTRN (regional topographic map): `https://servizisct.regione.vda.it/ows/public/CTRN`
- Viabilita (roads): `https://servizisct.regione.vda.it/ows/public/Viabilita`
- Aree tutelate (parks and Natura 2000): `https://servizisct.regione.vda.it/ows/public/AreeTutelate`
- Carta geologica continua: `https://servizisct.regione.vda.it/ows/public/CartaGeologicaContinua`
- Carta dei suoli: `https://servizisct.regione.vda.it/ows/public/CartaDeiSuoli`
- Modello altimetrico (DTM): `https://servizisct.regione.vda.it/ows/public/WMS_DTM`
- CTR 2005 (topographic map): `https://servizisct.regione.vda.it/ows/public/WMS_CTR2005`
- Ortofoto 2024: `https://servizisct.regione.vda.it/ows/public/WMS_Ortofoto2024`

Not seeded, same server: the remaining projects (`AttivitaAgricole`, `FEASR`, `Inerti`, the other orthophoto years 1999-2022, `WMS_Mista`, `WMS_Ortofoto_CTR`, `WMS_Pittorica`).

- **WMS only.** WFS, WMTS and OGC API Features answer on every project but list no feature types, tile layers or collections; WCS answers (the DTM project; coverages not checked).
- **Downloads** (84 of the catalogue's 123 entries) sit behind a single-sign-on login and cannot be fetched by the plugin.

## Italy — Regione Piemonte, base cartography (`regione_piemonte`)

The Region's own geoportal (IGR) - a different organisation and server from Arpa Piemonte above. Pages: `igr.piemonte.it/scheda-informativa/allestimenti-cartografici` (base maps) and `.../dati-servizi` (BDTRE).

### WMTS — WM(T)S tab (base maps)
Static capabilities files, one layer each, PNG. All EPSG:32632 tile sets except the EPSG:3857 background.
- Base map 1:10,000 B/W 2026: `https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_basecarto10bn_2026.xml`
- Base map 1:25,000 colour 2026: `https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_basecarto25col_2026.xml`
- Base map 1:50,000 colour 2026: `https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_basecarto50col_2026.xml`
- Base map 1:50,000 3-colour 2026: `https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_basecarto50_geol_3col_2026.xml`
- Base map 1:250,000 colour 2026: `https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_basecarto250col_2026.xml`
- BDTRE background, colour (EPSG:32632): `https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_sfondo_bdtre.xml`
- BDTRE background, colour (EPSG:3857): `https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_sfondo_bdtre_epsg3857.xml`
- BDTRE background, B/W (EPSG:32632): `https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_sfondo_bdtre_bn.xml`

The same page lists yearly 1:10,000 black-and-white editions for 2014-2025 (`wmts_regp_basecarto10bn_<year>.xml`, 2020 missing) and WMS twins (`wms_regp_*.xml`) of all of these; not seeded.

### WFS — WFS tab (BDTRE base data, 11 themes)
MapServer. Capabilities declare WFS 1.0 but 2.0.0 requests work. **CQL filters are ignored**, so the Filter panel does not narrow the query grid, and the server's feature *count* is **capped at 1,000** - only the count: paging works and QGIS loads past 1,000 features (6,000+ read from `pt_quo` in a test). EPSG:32632.
- BDTRE Aggregated structure: `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_aggr`
- BDTRE Administrative boundaries: `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_amm`
- BDTRE Aerial-photo network: `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_geofoto`
- BDTRE Hydrography: `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_idro`
- BDTRE Buildings: `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_imm`
- BDTRE Relief (spot heights, breaklines): `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_oro`
- BDTRE Related structures: `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_pert`
- BDTRE Utility networks: `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_serv`
- BDTRE Toponymy: `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_topo`
- BDTRE Vegetation: `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_veg`
- BDTRE Roads and paths: `https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_viab`

### WMS — WM(T)S tab (BDTRE, the same 11 themes)
- BDTRE Aggregated structure (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_aggr`
- BDTRE Administrative boundaries (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_amm`
- BDTRE Aerial-photo network (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_geofoto`
- BDTRE Hydrography (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_idro`
- BDTRE Buildings (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_imm`
- BDTRE Relief (spot heights, breaklines) (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_oro`
- BDTRE Related structures (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_pert`
- BDTRE Utility networks (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_serv`
- BDTRE Toponymy (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_topo`
- BDTRE Vegetation (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_veg`
- BDTRE Roads and paths (WMS): `https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_viab`

## Austria — Land Tirol (`tirol_at`)

The state's open-data ArcGIS Server, `gis.tirol.gv.at/arcgis`, no token. Layers are in EPSG:31254 (MGI / Austria GK West).

### ArcGIS REST — ArcGIS REST tab
- Naturgefahren (WLV avalanche and torrent zones, flood zones): `https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_naturgefahren/MapServer`
- Sport (avalanche regions, ski lifts, hiking paths): `https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_sport/MapServer`
- Wald (forest, protective forest): `https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_wald/MapServer`
- Natur (biotopes, protected areas): `https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_natur/MapServer`
- **Naturgefahren** holds the Wildbach- und Lawinenverbauung (WLV) layers: *Gefahrenzone Lawine* (2,368 polygons), *Einzugsgebiete Lawine* (3,568), *Gefahrenzone Wildbach* (5,589), the brown, blue and violet advisory areas, plus water-authority flood layers (HQ30/100/300, hazard zones).
- **What the WLV layers cover - and don't.** *Gefahrenzone Lawine* is the legal hazard-zone plan (Gefahrenzonenplan) for settlements and infrastructure: its 2,368 polygons add up to only about **59 km²**, about 0.5% of Tirol's roughly 12,650 km², and sit in the valleys. It does **not** describe avalanche terrain in the mountains. *Einzugsgebiete Lawine* (3,568 catchment areas, about 1,280 km², roughly 10% of Tirol) reaches higher but only around places that have zones. The *GZW Planungsbereich* layer (1,441 polygons, about 12,650 km², i.e. the whole state) is the planning-area coverage, not hazard. For ski touring and mountain terrain use the slope, exposure and winter-sports slope rasters (`terrain` WMS), the Lawinenwarndienst regions and the avalanche bulletin instead. (Areas measured 2026-10-07 by summing the loaded polygons.)
- **Sport** holds the Lawinenwarndienst: *LWD-Lawinenregionen* (40) and *LWD-Wetterstationen* (361), ski-area boundaries (103), lifts (896), toboggan runs, 36,885 hiking paths (*Bergwege Tirol*) and a winter-sports slope raster.

### WMS — WM(T)S tab
- Terrain (WMS: DEM, slope, exposure, hillshade): `https://gis.tirol.gv.at/arcgis/services/Service_Public/terrain/MapServer/WMSServer`
- Orthophotos (WMS): `https://gis.tirol.gv.at/arcgis/services/Service_Public/orthofoto/MapServer/WMSServer`
- Euregio exposure (WMS): `https://gis.tirol.gv.at/arcgis/services/Service_Public/euregio/MapServer/WMSServer`
- `terrain` has 43 WMS layers: 5 m and 50 cm terrain and surface models, slope (degrees and percent, plus a winter-sports variant), exposure and hillshades. The same service offers WCS. The raster layers can only be drawn, not queried, in SIGate.

## Austria — Land Salzburg (`salzburg_at`)

### WMS — WM(T)S tab
- Orthophotos (WMS): `https://service.salzburg.gv.at/arcgis/services/Orthofoto_Land_Salzburg/MapServer/WMSServer`
- Natural hazards: flood areas HQ30/100/300 (WMS): `https://service.salzburg.gv.at/arcgis/services/Inspire/Gebnaturbedrisiken_Inspire_Land_Salzburg/MapServer/WMSServer`
- The slope (`Hangneigung_Land_Salzburg`) and hillshade services exist on `service.salzburg.gv.at/arcgis/rest/services` but their WMS endpoints answered 503, so they are not seeded. No avalanche layers.

## Slovenia — GURS (`gurs_si`)

The Surveying and Mapping Authority's eProstor services, open.

### WMS — WM(T)S tab
- Orthophotos and topographic maps (WMS): `https://ipi.eprostor.gov.si/wms-si-gurs-dts/ows`
- Spatial units (WMS): `https://ipi.eprostor.gov.si/wms-si-gurs-rpe/ows`
- The first has 15 layers: orthophotos and the 1:250,000 and 1:1,000,000 maps; layers come in EPSG:4326, 3794, 3912 and 3857.

### WFS — WFS tab
- Spatial units (WFS): `https://ipi.eprostor.gov.si/wfs-si-gurs-rpe/ows`
- Real-estate cadastre (WFS): `https://ipi.eprostor.gov.si/wfs-si-gurs-kn/ows`
- 32 spatial-unit types (settlements, municipalities, regions...) and 74 cadastre types.

## Slovenia — ARSO (`arso_si`)

The environment agency's ArcGIS Server, open. Its WMS endpoints answer 400; the cached map services publish WMTS instead, one layer per document.

### WMTS — WM(T)S tab
- Orthophoto 2022-2024: `https://gis.arso.gov.si/arcgis/rest/services/DOF_D96TM_2022_2023_2024/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Orthophoto 2018-2021: `https://gis.arso.gov.si/arcgis/rest/services/DOF_D96TM_2018_2021/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Topographic maps (D96TM): `https://gis.arso.gov.si/arcgis/rest/services/Topografske_karte_ARSO_D96TM/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Topographic maps, grey (web mercator): `https://gis.arso.gov.si/arcgis/rest/services/Topografske_karte_ARSO_siva_EPSG3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Topographic map, Slovenia and Europe: `https://gis.arso.gov.si/arcgis/rest/services/TOPOGRAFSKA_KARTA_Slovenija_Evropa/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- LiDAR hillshade: `https://gis.arso.gov.si/arcgis/rest/services/Lidar_hillshade_D96TM/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Colour relief: `https://gis.arso.gov.si/arcgis/rest/services/Narcis/Barvni_relief_Slovenije/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- The national DEM (`Slovenija_DMR_D96TM`, an ImageServer) has no WMTS and is not reachable from SIGate. There is no avalanche data here: the avalanche cadastre (about 1,250 avalanches) is kept by ZRC SAZU and the water-management company, and no web service was found.

## Germany — LDBV Bayern (`ldbv_by`)

The Bavarian surveying office's open WMS, `geoservices.bayern.de/od/wms`: CC BY 4.0, no registration, requests limited to 6,000 × 6,000 pixels. Layers are offered in EPSG:25832, 25833, 31468 and 4258.

### WMS — WM(T)S tab
- Topographic map 1:25,000: `https://geoservices.bayern.de/od/wms/dtk/v1/dtk25`
- Topographic map 1:50,000: `https://geoservices.bayern.de/od/wms/dtk/v1/dtk50`
- Topographic map 1:100,000: `https://geoservices.bayern.de/od/wms/dtk/v1/dtk100`
- Orthophoto 40 cm: `https://geoservices.bayern.de/od/wms/dop/v1/dop40`
- Orthophoto 20 cm: `https://geoservices.bayern.de/od/wms/dop/v1/dop20`
- Terrain relief: `https://geoservices.bayern.de/od/wms/dgm/v1/relief`
- Parcel map (ALKIS): `https://geoservices.bayern.de/od/wms/alkis/v1/parzellarkarte`
- The `dgm1`, `dgm5` and contour-line WMS paths answered HTTP 500 and are not seeded.
- WMTS Geobasisdaten (web map, grey web map, aerial, colour-infrared aerial, topographic maps, labels; 6 layers): `https://geoservices.bayern.de/od/wmts/geobasis/v1/1.0.0/WMTSCapabilities.xml` (added 2026-11-07; the survey's own capture recorded no working URL).

## Germany — LfU Bayern, natural hazards (`lfu_by`)

The Bavarian environment agency. No authentication.

### WMS — WM(T)S tab
- Lawinenkataster (avalanche paths, WMS): `https://www.lfu.bayern.de/gdi/wms/wasser/lawinenkataster` — two layers, `ueberwachte_lawinenstriche` (paths in a Lawinenkommission's area) and `nicht_ueberwachte_lawinenstriche` (unmonitored paths with property damage). Layers in EPSG:4326, 4258, 31467. The data owner's caveat: avalanche paths away from endangered objects are generally not recorded, and the cadastre must not be used to delimit hazard zones without expert assessment.
- Georisiken (rockfall, landslide, sinkhole hazard maps, WMS): `https://www.lfu.bayern.de/gdi/wms/geologie/georisiken` — 12 layers: hazard-indication maps (`ghk_*`: sinkholes, subsidence, shallow slope failures, slide susceptibility, deep slides, rockfall with and without forest damping) and the GEORISK object register (deposit areas, release areas, point objects).

### Atom — Bulk Download tab
- Lawinenkataster (avalanche paths, GeoPackage): `https://www.lfu.bayern.de/gdi/dls/lawinenkataster.xml` — two datasets, each one GeoPackage zip.
- Georisiken (shapefiles): `https://www.lfu.bayern.de/gdi/dls/georisiken.xml` — two datasets (GEORISK objects, hazard-indication maps), each as shapefile zips in EPSG:25832 and 4258.
- These are plain INSPIRE download-service feeds: no paging, and each dataset is a second-level feed.

## Italy — Provincia di Bolzano / South Tyrol (`bolzano_it`)

The province's civil-protection hazard services (GeoServer, no authentication, layers in EPSG:25832).

### WFS and WMS — WFS tab, WM(T)S tab
- Hazards register (WFS): `https://geoservices2.civis.bz.it/geoserver/pczs-Hazards/ows`
- Hazards register (WMS): `https://geoservices2.civis.bz.it/geoserver/pczs-Hazards/ows`
- The avalanche event register (LAKA, *Catasto degli eventi valanghivi*): `EventsRegister-Avalanches-Events` (1,400 features), `EventsRegister-Avalanches-Areas` (1,968 polygons with names and years) and `ProtectionStructures-AvalanchesWorks` (5,778). 16 WFS types and 24 WMS layers in all, also covering floods, debris flows, rockfall and earthquakes.

### Other provincial GeoServers (added 2026-11-07)
- Geoservices 1 (WMS, 277 layers): `https://geoservices1.civis.bz.it/geoserver/ows`
- Geoservices 1 (WFS, 208 types): `https://geoservices1.civis.bz.it/geoserver/ows`
- Geoservices 3 (WMS, 143 layers): `https://geoservices3.civis.bz.it/geoserver/ows`
- Geoservices 3 (WFS, 126 types): `https://geoservices3.civis.bz.it/geoserver/ows`
- Geoservices 1 holds administrative units, territorial plans (landscape plan), hydrology and more; Geoservices 3 holds territorial plans, addresses and roads. The province publishes most layers as CC0 (OSM wiki, "Geoservices Import Alto Adige").

## Spain — ICGC, avalanches in Catalonia (`icgc_es`)

The Cartographic and Geological Institute of Catalonia, which also issues the Pyrenean avalanche bulletin.

### WMS — WM(T)S tab
- Avalanche zones, events and protections: `https://geoserveis.icgc.cat/geoserver/nivoallaus/wms`
- INSPIRE avalanche risk zones: `https://geoserveis.ide.cat/servei/catalunya/inspire-zones-riscos-naturals/wms`
- `nivoallaus` has 12 layers: avalanche zones (photo- and field-interpreted), historical avalanches from surveys, recent avalanches from observations, observation points, controlled areas, linear, point and reforestation protections, slope classes of possible release zones, and nivoclimatic zones. Original CRS EPSG:25831. The INSPIRE service has one layer, `NZ.SnowAvalanche`.

### Base maps, orthophotos and topography (added 2026-11-07)
- Base map (12 layers): `https://geoserveis.icgc.cat/servei/catalunya/mapa-base/wms`
- Territorial orthophoto series (126 layers): `https://geoserveis.icgc.cat/servei/catalunya/orto-territorial/wms`
- Territorial topography (34 layers): `https://geoserveis.icgc.cat/servei/catalunya/topografia-territorial/wms`
- 100 emblematic summits: `https://geoserveis.icgc.cat/serveis/catalunya/icc_100cims/wms`
- ICGC's terms are at `http://www.icgc.cat/condicions` (copyright, per the capabilities).

## Switzerland — SLF avalanche terrain maps (`slf_ch`)

The WSL Institute for Snow and Avalanche Research's public tile service, the one that White Risk and map.geo.admin.ch use.

### WMTS — WM(T)S tab
- `https://map.slf.ch/public/mapcache/wmts`
- Four layers, EPSG:2056 and 3857, Switzerland only: `ch.slf.terrainclassification-hybr` (Classified Avalanche Terrain, CAT: potential release and runout areas), `ch.slf.terrainclassification-hom` (Avalanche Terrain Hazard, ATH: release, runout and consequences), `ch.slf.permafrost-pgim` (permafrost and ground-ice map) and `ch.slf.whiterisk-pistes` (ski pistes from OSM).
- The maps describe static terrain, not the current avalanche situation, and assume small to large (not very large) avalanches; they disregard narrow ridges, dense forest and slopes over 50°. The capabilities state **no licence**: the terms of use have not been checked.

## Spain — IGN España (`ign_es`)

Spain's national mapping institute (IGN/CNIG, IDEE). All answered live on 2026-11-07. National terms are mostly CC BY 4.0 (not re-read here). Layers include the PNOA orthophoto, IGN-Base street map, the raster topographic map MTN, and the elevation model MDT (spot heights, contours, grid).

### WMS — WM(T)S tab
- Elevation model MDT: spot heights, contours, grid (WMS): `https://servicios.idee.es/wms-inspire/mdt`
- PNOA orthophoto (WMS): `https://www.ign.es/wms-inspire/pnoa-ma`
- Administrative units (WMS): `https://www.ign.es/wms-inspire/unidades-administrativas`

### WMTS — WM(T)S tab
- PNOA orthophoto, most recent (WMTS): `https://www.ign.es/wmts/pnoa-ma`
- IGN-Base street map (WMTS): `https://www.ign.es/wmts/ign-base`
- Raster topographic map MTN (WMTS): `https://www.ign.es/wmts/mapa-raster`
- Elevation model MDT (WMTS): `https://servicios.idee.es/wmts/mdt`


## Spain — ITACyL, Castilla y León (`itacyl_es`)

The agricultural technology institute's orthophoto WMS (43 layers by year); Castilla y León borders the Picos de Europa.

### WMS — WM(T)S tab
- Orthophotos by year (43 layers): `https://orto.wms.itacyl.es/WMS`


## Spain — geoEuskadi, Basque Country (`euskadi_es`)

The Basque government's cartography WMS (117 layers), including derived terrain layers (`CART_DERIV_*`: slopes, aspects, shading).

### WMS — WM(T)S tab
- Cartography incl. derived slope, aspect and hillshade (117 layers): `https://www.geo.euskadi.eus/WMS_KARTOGRAFIA`


## Spain — IDENA, Navarra (`navarra_es`)

Navarra's spatial data infrastructure. About 1,300 layers, so the capabilities answer is slow (8 s).

### WMS — WM(T)S tab
- Navarra spatial data infrastructure (about 1,300 layers): `https://idena.navarra.es/ogc/wms`


## Spain — OAPN, national parks (`oapn_es`)

Spain's national parks agency; limits and peripheral protection zones (Picos de Europa among them). CC BY-SA 3.0 ES per its capabilities. **Served over plain http**: the https address fails certificate verification.

### WMS — WM(T)S tab
- National park limits and peripheral protection zones: `http://sigred.oapn.es/geoserverOAPN/LimitesParquesNacionalesZPP/ows`


## Austria — Stadt Wien (`wien_at`)

Vienna's open-data geoserver: 375 WMS layers and 377 WFS types. Urban data, not alpine.

### WFS — WFS tab
- City of Vienna open data (377 feature types): `https://data.wien.gv.at/daten/geo`

### WMS — WM(T)S tab
- City of Vienna open data (375 layers): `https://data.wien.gv.at/daten/geo`


## Austria — Land Vorarlberg, VoGIS (`vorarlberg_at`)

Vorarlberg's geoinformation system. Only the aerial-photo map file answers with layers (36, by year); the INSPIRE map file and two terrain map files tried returned none.

### WMS — WM(T)S tab
- Aerial photographs by year (36 layers): `https://vogis.cnv.at/mapserver/mapserv?map=i_luftbilder_r_wms.map`


## Italy — Provincia di Trento, SIAT (`trentino_it`)

Trentino's geoportal GeoServer, workspace `stem` only (101 WMS layers, 68 WFS types). The layer names suggest LiDAR-derived surface and terrain models per area.

### WFS — WFS tab
- SIAT 'stem' workspace (WFS, 68 types): `https://siat.provincia.tn.it/geoserver/stem/ows`

### WMS — WM(T)S tab
- SIAT 'stem' workspace (WMS, 101 layers): `https://siat.provincia.tn.it/geoserver/stem/ows`


## Italy — Regione Lombardia (`lombardia_it`)

A single orthophoto image service. The regional geoportal's other services were not found at a stable address.

### WMS — WM(T)S tab
- Orthophoto 2021: `https://www.cartografia.servizirl.it/arcgis5/services/BaseMap/Ortofoto2021/ImageServer/WMSServer`


## Switzerland — Canton du Valais, avalanches (`valais_ch`)

Valais natural-hazard services: the FeatureServer holds the avalanche map (2,696 polygons) and the register of recorded avalanches (4,727 events) on public ArcGIS Online; the WMS has 11 layers.

### ArcGIS REST — ArcGIS REST tab
- Avalanche map and recorded avalanches (REST): `https://services1.arcgis.com/rMlsWo8szOzlrpCq/ArcGIS/rest/services/DANAT_avalanche/FeatureServer`

### WMS — WM(T)S tab
- Natural hazards DANAT (WMS, 11 layers): `https://sit.vs.ch/arcgis/services/DANAT/MapServer/WMSServer`


## Switzerland — Kanton Uri, geoportal (`uri_ch`)

Uri's whole geoportal: 614 WMS layers and 467 WFS types, including the Lawinenkataster (`forst:lawinenkarte`).

### WFS — WFS tab
- Canton geoportal (WFS, 467 types): `https://geo.ur.ch/wfs`

### WMS — WM(T)S tab
- Canton geoportal (WMS, 614 layers): `https://geo.ur.ch/wms`


## Arctic (0.1.7)

Added after the Arctic SDI geoportal stopped answering (December 2026): its combined topographic tile map (`basemap.arctic-sdi.org`) and metadata catalogue no longer answer, but several countries serve their own part. Iceland's is the `ArcticSDI_IS` layer of `lmi_is`. Greenland (0.1.8), the Faroe Islands and Finland (0.1.9) are listed below. Nothing was added for **Sweden**: every Lantmäteriet service tried on 2026-12-28 asked for a login (HTTP 401) or was gone (404). Nothing for **Russia**: the Rosreestr sites reset the connection. Every connection below was opened in QGIS 3.44 on 2026-12-28; licences were not checked.

### Norway — Norsk Polarinstitutt (`npolar_no`)

Svalbard and Jan Mayen, from `geodata.npolar.no`. The folder `Basisdata_Intern` and two raster-only geology services (no WMS, no features) are left out; the polar sea-ice frequency WFS is in the Geonorge list.

- Svalbard topographic base map, UTM 33 (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_Svalbard_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Svalbard topographic base map, WGS 84 UTM 33 (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_Svalbard_WMTS_32633/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Svalbard topographic base map, Web Mercator (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_Svalbard_WMTS_3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Jan Mayen topographic base map, UTM 29 (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_JanMayen_WMTS_25829/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Jan Mayen topographic base map, UTM 33 (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_JanMayen_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Jan Mayen topographic base map, Web Mercator (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_JanMayen_WMTS_3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Svalbard detailed map (FKB), UTM 33 (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/FKB_Svalbard_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Svalbard detailed map (FKB), Web Mercator (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/FKB_Svalbard_WMTS_3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Svalbard orthophoto, UTM 33 (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Ortofoto_Svalbard_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Svalbard orthophoto, Web Mercator (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Ortofoto_Svalbard_WMTS_3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Svalbard orthophoto 2008-2012, UTM 33 (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Ortofoto_Svalbard_Historisk_2008_2012_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Svalbard satellite image, UTM 33 (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Satellitt_Svalbard_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Svalbard satellite image, Web Mercator (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Satellitt_Svalbard_WMTS_3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Jan Mayen satellite image, UTM 29 (WMTS) (wmts_wms): `https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Satellitt_JanMayen_WMTS_25829/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Svalbard topographic base map (WMS) (wmts_wms): `https://geodata.npolar.no/arcgis/services/Basisdata/NP_Basiskart_Svalbard_WMS/MapServer/WMSServer`
- Jan Mayen topographic base map (WMS) (wmts_wms): `https://geodata.npolar.no/arcgis/services/Basisdata/NP_Basiskart_JanMayen_WMS/MapServer/WMSServer`
- Arctic SDI: Svalbard (WMS) (wmts_wms): `https://geodata.npolar.no/arcgis/services/ArcticSDI/ArcticSDI_NO_SVA/MapServer/WMSServer`
- Arctic SDI: Jan Mayen (WMS) (wmts_wms): `https://geodata.npolar.no/arcgis/services/ArcticSDI/ArcticSDI_NO_JAN/MapServer/WMSServer`
- Geology (WFS) (wfs): `https://geodata.npolar.no/arcgis/services/Temadata/G_Geologi_DML/MapServer/WFSServer`
- Sea ice frequency 4 and 15 percent, UTM 33 (WFS) (wfs): `https://geodata.npolar.no/arcgis/services/Temadata/I_Isfrekvens_04_15_percent_EPSG25833/MapServer/WFSServer`
- Sea ice frequency 4 and 15 percent, polar (WFS) (wfs): `https://geodata.npolar.no/arcgis/services/Temadata/I_Isfrekvens_04_15_percent_EPSG3575/MapServer/WFSServer`
- Geology (arcgis_rest): `https://geodata.npolar.no/arcgis/rest/services/Temadata/G_Geologi_DML/MapServer`
- Geological map sheets (arcgis_rest): `https://geodata.npolar.no/arcgis/rest/services/Temadata/G_Geologi_Kartblad/MapServer`
- Geology 1:250 000 and 1:750 000 (arcgis_rest): `https://geodata.npolar.no/arcgis/rest/services/Temadata/G_Geologi_Svalbard_S250_S750/MapServer`
- Geology 1:250 000 and 1:750 000, Web Mercator (arcgis_rest): `https://geodata.npolar.no/arcgis/rest/services/Temadata/G_Geologi_Svalbard_S250_S750_EPSG3857/MapServer`
- Lithostratigraphic lexicon of Svalbard (arcgis_rest): `https://geodata.npolar.no/arcgis/rest/services/Temadata/G_Lithostratigraphic_Lexicon_of_Svalbard/MapServer`
- Sea ice frequency 4 and 15 percent, UTM 33 (arcgis_rest): `https://geodata.npolar.no/arcgis/rest/services/Temadata/I_Isfrekvens_04_15_percent_EPSG25833/MapServer`
- Sea ice frequency 4 and 15 percent, polar (arcgis_rest): `https://geodata.npolar.no/arcgis/rest/services/Temadata/I_Isfrekvens_04_15_percent_EPSG3575/MapServer`
- Sea ice frequency, UTM 33 (arcgis_rest): `https://geodata.npolar.no/arcgis/rest/services/Temadata/I_Isfrekvens_EPSG25833/MapServer`
- Sea ice frequency, polar (arcgis_rest): `https://geodata.npolar.no/arcgis/rest/services/Temadata/I_Isfrekvens_EPSG3575/MapServer`
- Transport on Svalbard (arcgis_rest): `https://geodata.npolar.no/arcgis/rest/services/Temadata/Transportation_Svalbard/MapServer`

### Norway — Kartverket Arctic themes (`kartverket_no`)

Shown in EPSG:3575: Web Mercator cannot show them.

- Arctic administrative areas (WMS) (wmts_wms): `https://wms.geonorge.no/skwms1/wms.arctic_adm`
- Arctic peoples (WMS) (wmts_wms): `https://wms.geonorge.no/skwms1/wms.arctic_people`
- Arctic physiography (WMS) (wmts_wms): `https://wms.geonorge.no/skwms1/wms.arctic_physiography`
- Arctic Human Development Report areas (WMS) (wmts_wms): `https://wms.geonorge.no/skwms1/wms.arctic_ahdr`

### Canada — Natural Resources Canada (`nrcan_ca`)

Shown in NAD83 (EPSG:4269), the projection in which QGIS can work out the layers' extent.

- Arctic SDI: Canada (WMS) (wmts_wms): `https://maps.geogratis.gc.ca/wms/arcticsdi_en`

### United States — U.S. Geological Survey (`usgs_us`)

Its layers have scale limits: nothing is drawn until the map is zoomed in (about 1:470,000; hillshade from 1:4.7 million).

- Arctic SDI: United States (WMS, draws only when zoomed in) (wmts_wms): `https://partnerships.nationalmap.gov/arcgis/services/ArcticSDI_US/MapServer/WMSServer`

### Greenland — Asiaq, NunaGIS (`asiaq_gl`, 0.1.8)

Asiaq, Greenland Survey, runs NunaGIS on two public ArcGIS servers (`kort.nunagis.gl`). Listed: the services the portal's own public items point at, each opened in QGIS 3.44 on 2026-12-28; three empty address and place-name registers are left out. Asiaq's free geodata (town base maps, house numbers) may be used for any purpose, commercial included, if credited **"Contains data from Asiaq, Greenland Survey"** with the dataset name ([terms](https://www.asiaq.gl/wp-content/uploads/2026/04/DK_Vilkar_for_brug_af_Asiaqs_geodata.pdf)); the other layers (planning, heritage...) come from other authorities and their terms were not checked. Terrain models and orthophotos of towns are downloads at `kortforsyning.asiaq.gl`, not added.

- Greenland background map (WMTS) (wmts_wms): `https://kort.nunagis.gl/server/rest/services/Hosted/greenland_merged/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Coastline, Web Mercator (WMTS) (wmts_wms): `https://kort.nunagis.gl/server/rest/services/Hosted/Kystlinje_Tilelayer_Web_Mercator/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Map portal background map (WMS, draws only when zoomed in) (wmts_wms): `https://kort.nunagis.gl/server/services/Kortportal/Kortportal_Baggrundskort/MapServer/WMSServer`
- Map portal background map (WFS) (wfs): `https://kort.nunagis.gl/server/services/Kortportal/Kortportal_Baggrundskort/MapServer/WFSServer`
- Shallow-water chart (WFS) (wfs): `https://kort.nunagis.gl/server/services/Lavvandskort/Lavvandskort/MapServer/WFSServer`
- Water supply (WFS) (wfs): `https://kort.nunagis.gl/server/services/Vandforsyning/Vandforsyning/MapServer/WFSServer`
- Open land map (Aabent Land) (WMTS) (wmts_wms): `https://kort.nunagis.gl/refserver/rest/services/AabentLand/Aabent_Land_kort/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Open land map (Aabent Land) (WMS) (wmts_wms): `https://kort.nunagis.gl/refserver/services/AabentLand/Aabent_Land_kort/MapServer/WMSServer`
- Administrative boundaries (WMS) (wmts_wms): `https://kort.nunagis.gl/refserver/services/Kortportal/Kortportal_AdministrativeGraenser/MapServer/WMSServer`
- Background map, greyscale (WMS) (wmts_wms): `https://kort.nunagis.gl/refserver/services/Kortportal/Kortportal_BaggrundskortGraatoner/MapServer/WMSServer`
- Town base map, muted colours (WMS, street level only) (wmts_wms): `https://kort.nunagis.gl/refserver/services/TekniskGrundkort/TekniskGrundkort_Daempet/MapServer/WMSServer`
- Town base map, muted colours (WFS) (wfs): `https://kort.nunagis.gl/refserver/services/TekniskGrundkort/TekniskGrundkort_Daempet/MapServer/WFSServer`
- Town base map (WMS, street level only) (wmts_wms): `https://kort.nunagis.gl/refserver/services/TekniskGrundkort/TekniskGrundkort/MapServer/WMSServer`
- Town base map (WFS) (wfs): `https://kort.nunagis.gl/refserver/services/TekniskGrundkort/TekniskGrundkort/MapServer/WFSServer`
- House and building numbers (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Asiaq_Data/GrundkortData_Husnummer_Bnummer/MapServer`
- Sewers (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Asiaq_Data/Kloakker/MapServer`
- Greenland and other countries (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Gr%C3%B8nland_og_andre_lande/MapServer`
- Towns and settlements (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Kortportal/Byer_og_bygder/MapServer`
- Topographic background map (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Kortportal/Kortportal_BaggrundkortTopografisk/MapServer`
- Map portal background map (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Kortportal/Kortportal_Baggrundskort/MapServer`
- Municipal plans (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Planportal/Kommuneplaner/MapServer`
- Planning: explosives storage (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Planportal/Planportal_EksplosiveStoffer/MapServer`
- Planning: business and industry (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Planportal/Planportal_Erhverv/MapServer`
- Planning: infrastructure (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Planportal/Planportal_Infrastruktur/MapServer`
- Planning: cultural heritage (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Planportal/Planportal_Kulturarv/MapServer`
- Planning: nature and environment (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/Planportal/Planportal_NaturMiljoe/MapServer`
- Town base map (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/TekniskGrundkort/TekniskGrundkort/MapServer`
- Town base map, muted colours (arcgis_rest): `https://kort.nunagis.gl/refserver/rest/services/TekniskGrundkort/TekniskGrundkort_Daempet/MapServer`
- Survey control points (arcgis_rest): `https://kort.nunagis.gl/server/rest/services/Fikspunkter/Fikspunkter/MapServer`
- Register of localities (arcgis_rest): `https://kort.nunagis.gl/server/rest/services/Hosted/Lokalitetsregister_gdb/FeatureServer`
- Nunat allat (arcgis_rest): `https://kort.nunagis.gl/server/rest/services/Hosted/Nunat_allat_1/FeatureServer`
- Shallow-water chart (arcgis_rest): `https://kort.nunagis.gl/server/rest/services/Lavvandskort/Lavvandskort/MapServer`
- Ancient cultures sites (arcgis_rest): `https://kort.nunagis.gl/server/rest/services/Nunniffiit/Cultures/FeatureServer`
- Protected heritage areas (arcgis_rest): `https://kort.nunagis.gl/server/rest/services/Nunniffiit/Heritage_Acts_Public/FeatureServer`
- Heritage sites (Nunniffiit) (arcgis_rest): `https://kort.nunagis.gl/server/rest/services/Nunniffiit/Nunniffiit_Public/FeatureServer`
- UNESCO World Heritage areas (arcgis_rest): `https://kort.nunagis.gl/server/rest/services/Nunniffiit/UNESCO/MapServer`
- Water supply (arcgis_rest): `https://kort.nunagis.gl/server/rest/services/Vandforsyning/Vandforsyning/MapServer`

### Faroe Islands — Umhvørvisstovan (`umhvorvisstovan_fo`, 0.1.9)

The services listed on [foroyakort.fo/vevtaenastur](https://www.foroyakort.fo/vevtaenastur), on `gis.us.fo`. Free for any use, commercial included, if credited **"Data from the Faroese Environment Agency, Umhvørvisstovan"** with the dataset names and the download date or "webservice" ([terms](https://www.foroyakort.fo/um-foeroyakort/terms-and-conditions-in-english)).

- Addresses (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/adressur/us_adr_husanr/MapServer/WMSServer`
- Aerial photo index (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/annad/us_flogmyndir/MapServer/WMSServer`
- Survey control points (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/fixpunkt/us_fixpunktir/MapServer/WMSServer`
- Villages (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/fyrisitingarlig_kort/us_bygdir/MapServer/WMSServer`
- Municipalities (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/fyrisitingarlig_kort/us_kommunur/MapServer/WMSServer`
- Land-register villages (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/fyrisitingarlig_kort/us_markatalsbygdir/MapServer/WMSServer`
- Postcode areas (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/fyrisitingarlig_kort/us_postnr/MapServer/WMSServer`
- Geothermal boreholes (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/gron_orka/us_jardhiti/MapServer/WMSServer`
- 2 m contour lines (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/haeddarkurvar/us_haeddarkurvar_2009_2m/MapServer/WMSServer`
- Terrain background map (WMTS) (wmts_wms): `https://gis.us.fo/arcgis/rest/services/lendiskort/us_lendiskort/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Terrain background map (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/lendiskort/us_lendiskort/MapServer/WMSServer`
- Outfields (hagar) (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/matriklar/us_hagar/MapServer/WMSServer`
- Cadastral parcels (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/matriklar/us_matr/MapServer/WMSServer`
- Orthophoto (WMTS) (wmts_wms): `https://gis.us.fo/arcgis/rest/services/myndakort/myndakort_fotm/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Orthophoto (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/myndakort/myndakort_fotm/MapServer/WMSServer`
- Islands (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/oyggjar/us_oyggjar/MapServer/WMSServer`
- Place names (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/stadarnovn/us_stadarnovn/MapServer/WMSServer`
- Topographic map 2025 (WMTS) (wmts_wms): `https://gis.us.fo/arcgis/rest/services/topo/topo_20/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`
- Topographic map 2025 (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/topo/topo_20/MapServer/WMSServer`
- Roads (WMS) (wmts_wms): `https://gis.us.fo/arcgis/services/vegir/us_vegir/MapServer/WMSServer`
- Addresses (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/adressur/us_adr_husanr/FeatureServer`
- Aerial photo index (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/annad/us_flogmyndir/MapServer`
- Buildings (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/bygningar/us_bygningar/FeatureServer`
- Building units (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/bygningar/us_bygningseindir/FeatureServer`
- Survey control points (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/fixpunkt/us_fixpunktir/MapServer`
- Villages (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/fyrisitingarlig_kort/us_bygdir/MapServer`
- Municipalities (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/fyrisitingarlig_kort/us_kommunur/MapServer`
- Land-register villages (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/fyrisitingarlig_kort/us_markatalsbygdir/MapServer`
- Postcode areas (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/fyrisitingarlig_kort/us_postnr/MapServer`
- Geothermal boreholes (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/gron_orka/us_jardhiti/FeatureServer`
- 2 m contour lines (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/haeddarkurvar/us_haeddarkurvar_2009_2m/MapServer`
- Outfields (hagar) (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/matriklar/us_hagar/MapServer`
- Cadastral parcels (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/matriklar/us_matr/MapServer`
- Islands (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/oyggjar/us_oyggjar/MapServer`
- Place names (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/stadarnovn/us_stadarnovn/MapServer`
- Roads (arcgis_rest): `https://gis.us.fo/arcgis/rest/services/vegir/us_vegir/MapServer`

### Finland — National Land Survey (`nls_fi`, 0.1.9)

The open INSPIRE services. The hydrography WFS is left out (QGIS cannot read its feature description); the open WMTS, vector-tile and coverage interfaces need an API key and are not listed. The cadastral WMS is shown in EPSG:3067. Terms not checked.

- INSPIRE administrative units (WMS) (wmts_wms): `https://inspire-wms.maanmittauslaitos.fi/inspire-wms/AU/ows`
- INSPIRE buildings (WMS) (wmts_wms): `https://inspire-wms.maanmittauslaitos.fi/inspire-wms/BU_MTK/ows`
- INSPIRE cadastral parcels (WMS) (wmts_wms): `https://inspire-wms.maanmittauslaitos.fi/inspire-wms/CP/ows`
- INSPIRE geographical names (WMS) (wmts_wms): `https://inspire-wms.maanmittauslaitos.fi/inspire-wms/GN/ows`
- INSPIRE hydrography (WMS) (wmts_wms): `https://inspire-wms.maanmittauslaitos.fi/inspire-wms/HY/ows`
- INSPIRE administrative units (WFS) (wfs): `https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/au/ows`
- INSPIRE buildings, points (WFS) (wfs): `https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/bu_mtk_point`
- INSPIRE buildings, areas (WFS) (wfs): `https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/bu_mtk_polygon`
- INSPIRE cadastral parcels (WFS) (wfs): `https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/cp/ows`
- INSPIRE geographical names (WFS) (wfs): `https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/gn`

## Norway — services listed by Geonorge (generated, 0.1.6)

Geonorge's catalogue lists the services each Norwegian organisation publishes. SIGate seeds its **WFS services, ArcGIS REST services and Atom feeds**: one source per organisation (`gn_<organisation>_no`), each service a connection in the WFS, ArcGIS REST or Bulk Download tab. The list and its addresses are in [sources_norway_geonorge.md](sources_norway_geonorge.md), generated by `catalog/geonorge_seed.py` from the catalogue (run it again to refresh); the same file shows what the last crawl found for each address and which catalogue entries were not added (generic web APIs, records without an address).

## Norway — Kartverket (`kartverket_no`)

Norway's mapping authority: a topographic WMS (227 layers) and a WMTS (`topo`, `toporaster`, `sjokartraster`, `topograatone`).

### WMS — WM(T)S tab
- Topographic maps (WMS, 227 layers): `https://wms.geonorge.no/skwms1/wms.topo`

### WMTS — WM(T)S tab
- Topographic and sea charts (WMTS, 4 layers): `https://cache.kartverket.no/v1/service`


## Iceland — Landmælingar Íslands (`lmi_is`)

The National Land Survey of Iceland. The WMS capabilities name the service ArcticSDI_IS; the tile cache includes IslandsDEM slope in percent. The capabilities state "no" under fees and point to `https://www.natt.is/en/resources/open-data`, which was not read.

### WMS — WM(T)S tab
- Iceland geodata (WMS, 550 layers): `https://gis.lmi.is/geoserver/ows`
- Web-mercator cache incl. DEM slope (WMS, 28 layers): `https://gis.lmi.is/mapcache/web-mercator`

### WFS — WFS tab
- Iceland vector data (WFS 2.0.0, 500 feature types): `https://gis.lmi.is/geoserver/ows`. About 40 workspaces on one GeoServer: the survey's own `IS_50V` and `LMI_vektor`, and also statistics (`Hagstofan`), the unsettled-areas commission (`obyggdanefnd`), heritage (`Minjastofnun`), telecoms (`fjarskiptastofa`), weather (`vedur`), `CORINE` and `INSPIRE`. Added 2026-11-10: only the WMS and WMTS below had been seeded, so none of these vector layers could be queried or exported.

### WCS — API only (no tab yet)
- Iceland coverages (WCS 1.0.0, 23 rasters): `https://gis.lmi.is/geoserver/ows`. Land cover (`High_Resolution_Layer`), wind and air density at 50 m, ground-motion velocities (EGMS), thermal imagery and others. Listed and downloaded through the API (`session.describe_coverage`, `session.download_coverage`, the `coverage` and `download-coverage` commands); a GetCoverage returned a GeoTIFF when checked. The capabilities advertise `ogc.gis.is` for GetCoverage; the same requests are sent to the host above.

### WMTS — WM(T)S tab
- Iceland tile layers (WMTS, 51 layers): `https://gis.lmi.is/geoserver/gwc/service/wmts`


## Hungary — Lechner Knowledge Centre (`lechner_hu`)

Three open INSPIRE view services (buildings, land use 2023, orthophoto 2007). The centre also sells services under contract (general terms ASZF 2024); only these INSPIRE endpoints were found open.

### WMS — WM(T)S tab
- Buildings: `https://inspire.lechnerkozpont.hu/geoserver/BU/ows`
- Land use 2023: `https://inspire.lechnerkozpont.hu/geoserver/LU.NGMHU/ows`
- Orthophoto 2007: `https://inspire.lechnerkozpont.hu/geoserver/OI.2007/ows`


## Ecuador — IGM (`igm_ec`)

Ecuador's military geographic institute: base cartography 1:25,000 and 1:1,000,000 and an elevation model with shading.

### WMS — WM(T)S tab
- Base cartography 1:25,000 (147 layers): `https://www.geoportaligm.gob.ec/25k/ows`
- Elevation model and shading (3 layers): `https://www.geoportaligm.gob.ec/dtm/ows`
- National base cartography 1:1,000,000 (74 layers): `https://www.geoportaligm.gob.ec/nacional/ows`


## Argentina — IGN (`ign_ar`)

The national geographic institute's WMS, 192 layers. Its capabilities state free reuse including redistribution. It timed out once from the same machine before answering.

### WMS — WM(T)S tab
- Instituto Geográfico Nacional (192 layers): `https://wms.ign.gob.ar/geoserver/ows`


## Peru — IIAP (`iiap_pe`)

One thematic layer of the Peruvian Amazon research institute.

### WMS — WM(T)S tab
- Scientific publications (1 layer): `https://geoservicios.iiap.gob.pe/geoserver/publicaciones_cientificas/ows`


## Chile — IDE Chile geoportal (`idechile_cl`)

Fourteen thematic WMS of the national spatial data infrastructure, one workspace each and mostly one layer; most are social infrastructure (kindergartens, police, sports). Of outdoor interest: Sendero de Chile, wetlands, coastal zoning (26 layers). The CSW catalogue at `https://geoportal.cl/csw` is not used.

### WMS — WM(T)S tab
- Capitals: `https://geoportal.cl/geoserver/Capitales/ows`
- SERNAM centres: `https://geoportal.cl/geoserver/Centros_SERNAM/ows`
- Carabineros barracks: `https://geoportal.cl/geoserver/Cuarteles_Carabineros/ows`
- Wetlands: `https://geoportal.cl/geoserver/Humedales/ows`
- Air infrastructure: `https://geoportal.cl/geoserver/Infraestructura_Aerea/ows`
- Sports infrastructure: `https://geoportal.cl/geoserver/Infraestructura_Deportiva/ows`
- Integra kindergartens: `https://geoportal.cl/geoserver/Jardines_Infantiles_Fundacion_Integra/ows`
- JUNJI kindergartens: `https://geoportal.cl/geoserver/Jardines_Infantiles_JUNJI/ows`
- Plan Cuadrante (policing quadrants): `https://geoportal.cl/geoserver/Plan_Cuadrante/ows`
- Adoption programmes: `https://geoportal.cl/geoserver/Programas_de_Adopcion/ows`
- Juvenile justice programmes: `https://geoportal.cl/geoserver/Programas_de_Justicia_Juvenil/ows`
- Aquifer restrictions and prohibitions: `https://geoportal.cl/geoserver/Restriccion_Prohibicion_Acuiferos/ows`
- Sendero de Chile (national trail): `https://geoportal.cl/geoserver/Sendero_Chile/ows`
- Coastal zoning (26 layers): `https://geoportal.cl/geoserver/Zonificacion_Borde_Costero/ows`


## Chile — Ministerio de Energía (`energia_cl`)

The energy ministry's infrastructure viewer, 31 layers. The URL contains an accented character, which SIGate percent-encodes since version 0.0.84.

### WMS — WM(T)S tab
- Energy infrastructure viewer (31 layers): `https://ide-energia.minenergia.cl/server/services/IDE_Energia/Visor_IDE_Energía/MapServer/WMSServer`


## Bulgaria — AGKK (`agkk_bg`)

The cadastre agency's INSPIRE view service: four administrative-unit layers; the capabilities state that no conditions apply.

### WMS — WM(T)S tab
- INSPIRE administrative units (4 layers): `https://inspire.cadastre.bg/arcgis/rest/services/Administrative_Unit/MapServer/exts/InspireView/service`


## Slovakia — ÚGKK SR, ZBGIS (`zbgis_sk`)

The geodesy and cartography office's ZBGIS services: 12 WMS and 2 WMTS (S-JTSK), all answering live on 2026-11-07 although the survey's sandbox timed out on them. Licence CC BY 4.0 per the office's services page.

### WMS — WM(T)S tab
- Base map (150 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_wms_featureinfo/service.svc/get`
- Orthophoto (3 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_ortofoto_wms/service.svc/get`
- Elevation model (3 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_dmr_wms/service.svc/get`
- Relief and elevation (7 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_vyskopis_wms_featureinfo/service.svc/get`
- Surface (7 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_povrch_wms_featureinfo/service.svc/get`
- Vegetation (15 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_vegetacia_wms_featureinfo/service.svc/get`
- Hydrography (19 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_vodstvo_wms_featureinfo/service.svc/get`
- Man-made features (56 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_antropogenne_prvky_wms_featureinfo/service.svc/get`
- Administrative boundaries (5 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_administrativne_hranice_wms_featureinfo/service.svc/get`
- Geographical names (6 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_geograficke_nazvoslovie_wms/service.svc/get`
- Geodetic reference points (20 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_referencny_geodeticky_bod_wms_featureinfo/service.svc/get`
- Aeronautical information (2 layers) (WMS): `https://zbgisws.skgeodesy.sk/zbgis_letecko_navigacne_informacie_wms_featureinfo/service.svc/get`

### WMTS — WM(T)S tab
- Base map in S-JTSK (WMTS): `https://zbgisws.skgeodesy.sk/zbgis_wmts_sjtsk/service.svc/get`
- Orthophoto in S-JTSK (WMTS): `https://zbgisws.skgeodesy.sk/zbgis_ortofoto_wmts_sjtsk/service.svc/get`


## Czechia — ČÚZK (`cuzk_cz`)

The national land survey: orthophoto in WMS and WMTS and the DMR 5G elevation model with hillshade and aspect layers. The ZTM and ZABAGED map services tried returned HTTP 400 and are not seeded.

### WMS — WM(T)S tab
- Orthophoto (WMS): `https://ags.cuzk.cz/arcgis1/services/ORTOFOTO/MapServer/WMSServer`
- Elevation model DMR 5G with hillshade and aspect (WMS, 9 layers): `https://ags.cuzk.cz/arcgis2/services/dmr5g/ImageServer/WMSServer`

### WMTS — WM(T)S tab
- Orthophoto (WMTS): `https://ags.cuzk.cz/arcgis1/rest/services/ORTOFOTO/MapServer/WMTS/1.0.0/WMTSCapabilities.xml`


## Poland — GUGiK (`gugik_pl`)

The national geoportal: orthophoto WMTS and a shaded-relief WMS. The orthophoto WMS path and the TOPO WMS tried returned 404 and 401.

### WMS — WM(T)S tab
- Shaded relief from the terrain model (WMS): `https://mapy.geoportal.gov.pl/wss/service/PZGIK/NMT/GRID1/WMS/ShadedRelief`

### WMTS — WM(T)S tab
- Orthophoto (WMTS): `https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMTS/StandardResolution`


## Greece — Ktimatologio (`ktimatologio_gr`)

The Hellenic Cadastre's open WMS, a single BASEMAP layer.

### WMS — WM(T)S tab
- Open base map (WMS): `https://gis.ktimanet.gr/wms/wmsopen/wmsserver.aspx`


## Bulgaria — ExEA (`exea_bg`)

The Environment Executive Agency's INSPIRE services (39 layers). Answers over https; the survey recorded the http address, which resets the connection.

### WMS — WM(T)S tab
- INSPIRE environment layers (39 layers): `https://inspire.eea.government.bg/geoserver/inspire/ows`


## France — CRAIG, Auvergne-Rhône-Alpes (`craig_fr`)

The Alpine regional geographic-information centre. The `tiles.craig.fr/mnt` service has relief, hillshade, colour and **slope** layers; the open WMS and WFS carry about 150 regional layers each. Found through the geOrchestra metadata records and checked live on 2026-11-07; the survey recorded only the portal.

### WFS — WFS tab
- Open regional data (WFS, 147 types): `https://ids.craig.fr/wxs/public/wfs`

### WMS — WM(T)S tab
- Elevation: relief, hillshade, colour, slope (WMS, 10 layers): `https://tiles.craig.fr/mnt/service`
- Addresses and named places (WMS, 3 layers): `https://tiles.craig.fr/adresse/ows`
- Cadastral plan (WMS): `https://tiles.craig.fr/pci/service`
- Open regional data (WMS, 154 layers): `https://ids.craig.fr/wxs/public/wms`


## Spain — IDEAragón, Aragón (`aragon_es`)

Aragón's spatial-data infrastructure (central Pyrenees). The addresses come from the service's own WMS page, `https://idearagon.aragon.es/en/wms.jsp`.

### WMS — WM(T)S tab
- Aerial and satellite imagery (WMS, 4 layers): `https://idearagon.aragon.es/AragonFoto`
- Reference cartography (WMS, 3 layers): `https://idearagon.aragon.es/AragonReferencia`
- Land planning (WMS, 25 layers): `https://idearagon.aragon.es/SIUa_WMS`
- Viewer layers (WMS, about 700 layers): `https://idearagon.aragon.es/Visor2D`


## Austria — Land Steiermark (`stmk_at`)

One open-government layer (the Franziszeischer Kataster, a historical cadastre), CC BY 4.0 per the state's page; also offered as WMTS. No general index of Styrian services was found.

### WMS — WM(T)S tab
- Franziszeischer Kataster, historical cadastre (WMS): `https://gis.stmk.gv.at/image/services/OGD_RDATA/FranziszeischerKataster/ImageServer/WMSServer`


## Austria — Land Oberösterreich, DORIS (`ooe_at`)

DORIS's INSPIRE view service (annex I to III themes, 30 layers). No separate orthophoto WMS was found.

### WMS — WM(T)S tab
- INSPIRE view service (WMS, 30 layers): `https://ags.doris.at/arcgis/services/INSPIRE/MapServer/WMSServer`


## Switzerland — Canton de Genève, SITG (`geneve_ch`)

The orthophoto 2023. The older vector base-plan service tried now redirects to the canton's home page; see the findings report.

### WMS — WM(T)S tab
- Orthophoto 2023 (WMS): `https://raster.sitg.ge.ch/arcgis/services/ORTHOPHOTOS_2023_EPSG2056/MapServer/WMSServer`


---

## Keeping this document current

`sources/seed.py` is the source of truth for *what is configured*. This file adds *what is served*, which only a live fetch can show, so counts drift.

A test (`tests/test_sources.py`) checks that every seeded source key and every gateway URL appears here, so adding or changing a source without updating this document fails the pure-Python suite. It cannot check the counts and descriptions; refresh those by running the plugin's parsers against each endpoint, as this snapshot was made.
