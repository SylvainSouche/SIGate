"""
sources.seed - bundled default source configs, shipped with the plugin.

IGN (France) is fully populated below, covering the four gateway
instances it exposes: an unauthenticated Atom download service, an
unauthenticated WFS endpoint, a public unauthenticated WMTS endpoint, and
a separate private WMTS endpoint gated behind an API key.

Switzerland (swisstopo), Germany (BKG TopPlusOpen), the Netherlands
(PDOK), and Austria (basemap.at) were added from a broader ~30-country
candidate list, as the "mature enough to integrate now" tier - free,
unauthenticated, standards-compliant WMTS/WFS endpoints needing only
gateway types this plugin already implements at the time (wmts_wms,
wfs), each independently confirmed via multiple official sources (not
just carried over from the candidate list unchecked). Switzerland later
gained real "stac" gateway instances too (see SWISSTOPO_CH below), once
gateways/stac.py existed to back them, and a second Swiss source
(GEODIENSTE_CH) once avalanche/flood/landslide/rockfall hazard-zone data
was specifically asked about - the same standard applied here
originally: a gateway type gets seeded only once its module exists and
its endpoints are confirmed, never speculatively. Norway followed the
same path once removed from "doesn't fit at all" to "actually does,
differently": kartkatalog.geonorge.no/api/search is still a flat
search-and-facets catalog with no tree of its own, but
gateways/geonorge_catalog.py builds a real two-level Theme -> Dataset
hierarchy on top of it from one CSV export of the whole catalog (see
NORWAY_GEONORGE below and that module's own docstring) - a source shape
not fitting this tab's design was a reason to defer, not a permanent
verdict. See docs/candidate_sources.md for the full list, including the
countries still deliberately deferred and exactly why (per-user
credentials embedded in the URL itself rather than a header, no single
machine-readable endpoint, fragmented per-region/per-dataset services,
non-OGC-standard tile schemes, or a gateway type - FTP - that still has
no implementation at all).

Other countries beyond these four are not seeded yet, for the same
reason already established here: a source config referencing a gateway
type with no implementation to back it, or an endpoint not actually
confirmed to work the way this plugin expects, would be misleading. Add
one here once its gateway module exists and its endpoints are confirmed.
"""

from .seed_geonorge import geonorge_sources
from .store import AuthConfig, GatewayConfig, SourceConfig

IGN_FRANCE = SourceConfig(
    key="ign_fr",
    display_name="IGN (France)",
    country="France",
    organisation="IGN",
    gateways=[
        GatewayConfig(
            gateway_type="atom",
            base_url="https://data.geopf.fr/telechargement/capabilities",
            # No authentication required for browsing or downloading.
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://data.geopf.fr/wfs/ows",
            extra={
                # This endpoint is GeoServer-backed and accepts the
                # CQL_FILTER vendor parameter for server-side attribute
                # search, but that specific capability has not yet been
                # verified end-to-end against the live server.
                "cql_filter_confirmed": "false",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://data.geopf.fr/wmts",
            extra={"role": "public"},
            # Layer, style, and tile-matrix-set information is discovered
            # live from this endpoint's own GetCapabilities response
            # (gateways.wmts_wms), not hardcoded here.
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://data.geopf.fr/private/wmts",
            auth=AuthConfig(
                kind="apikey_header",
                header_name="apikey",
                # A published, shared key for this endpoint - not a
                # secret specific to any one user.
                value="ign_scan_ws",
            ),
            extra={"role": "private"},
        ),
        GatewayConfig(
            gateway_type="csw",
            base_url="https://data.geopf.fr/csw",
            extra={
                # This endpoint is reachable, but the metadata records it
                # returns have been found to lack a usable resource link
                # (no OnlineResource), which limits its usefulness as a
                # discovery mechanism pointing to an actual dataset. No
                # gateway module implements CSW yet.
                "router_mechanism_validated": "false",
            },
        ),
    ],
)


SWISSTOPO_CH = SourceConfig(
    key="swisstopo_ch",
    display_name="swisstopo (Switzerland)",
    country="Switzerland",
    organisation="swisstopo",
    gateways=[
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://wmts.geo.admin.ch/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "public",
                # A REST-style WMTS endpoint - the URL is already a
                # complete, static capabilities document, not a
                # KVP-driven service like IGN's. gateways.wmts_wms
                # always appends "?SERVICE=WMTS&VERSION=1.0.0&
                # REQUEST=GetCapabilities" regardless (matching IGN's
                # own KVP-style base_url convention); confirmed via
                # multiple independent official geo.admin.ch/GitHub
                # sources that this exact URL is the real, current
                # endpoint, but appending that query string to an
                # already-static resource has not been confirmed to
                # work by an actual fetch in this environment - expected
                # to be harmless (a static file server has no reason to
                # reject or vary on an unrecognized query string) but
                # flagged here rather than silently assumed.
                "capabilities_url_is_already_static": "true",
                # Defaults to the legacy CH1903/EPSG:21781 reference
                # frame unless a specific EPSG is requested via a
                # different URL path (wmts.geo.admin.ch/EPSG/{code}/...)
                # - not wired into this config; whichever TileMatrixSets
                # this default document actually declares are what
                # gateways.wmts_wms's real capabilities parsing surfaces.
                "defaults_to_legacy_epsg_21781": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://wfs.geo.admin.ch",
            extra={
                # Not confirmed to be GeoServer-backed (unlike IGN's own
                # WFS) - whether the CQL_FILTER vendor parameter this
                # plugin's WFS query-builder panel relies on is even
                # accepted here is genuinely unknown, not just unverified
                # end-to-end the way IGN's own flag means. Weaker
                # evidence than its WMTS sibling above: the only
                # reference found for this exact URL was an older
                # community mailing-list post noting "a few datasets are
                # published via a WFS service" - real, but describing
                # limited coverage, not confirmed current. Given a
                # similar, sibling guess for Germany's WFS turned out to
                # be wrong entirely (see BKG_DE below - fixed after a
                # direct report), this one is genuinely at risk of the
                # same problem and hasn't been proactively re-verified
                # to the same standard - report if this also comes back
                # empty.
                "cql_filter_confirmed": "false",
                "backend_implementation_unknown": "true",
                "endpoint_confidence": "weak_dated_reference_only",
            },
        ),
        # STAC gateways below - confirmed live and real this session
        # (data.geo.admin.ch's own /collections and /collections?
        # provider=swisstopo listings were fetched directly), unlike
        # most of the WMTS/WFS entries above which predate this and
        # carry their own, weaker confidence notes. A STAC connection
        # is scoped to one specific collection at construction time
        # (extra["collection_id"]) rather than one universal browsable
        # root - see gateways/stac.py's own module docstring for why:
        # data.geo.admin.ch alone has ~570 collections spanning every
        # federal office, not a curated single tree the way IGN's Atom
        # capabilities document is. Twelve of the datasets this
        # project's own research repeatedly returned to (topo/DEM
        # basics, plus - added in a later pass - outdoor-activity route
        # networks) are wired in below, each its own gateway instance
        # disambiguated by role - the same multi-instance pattern
        # already used for IGN's public/private WMTS. Not every one of
        # the ~570 collections belongs here; add another only once it's
        # actually been confirmed real and worth browsing, the same
        # standard applied to the twelve below.
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "swissALTI3D",
                "collection_id": "ch.swisstopo.swissalti3d",
            },
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "swissTLM3D",
                "collection_id": "ch.swisstopo.swisstlm3d",
            },
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "swissSURFACE3D",
                "collection_id": "ch.swisstopo.swisssurface3d",
            },
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "SWISSIMAGE",
                "collection_id": "ch.swisstopo.swissimage-dop10",
            },
        ),
        # Outdoor-activity datasets added directly in response to a
        # request for these specifically ("ski touring route, trekking
        # routes, huts... anything related to outdoor activities").
        # All confirmed real and current this session (opendata.swiss's
        # own listing confirms ch.swisstopo-karto.skitouren as
        # published/modified Dec 2024, vector format since a Dec 2024
        # format switch; the four ch.astra.* entries were seen directly
        # in this session's own live /collections fetch). Authored by
        # different federal offices (swisstopo-karto for the ski/
        # snowshoe route maps, ASTRA/FEDRO - the Federal Roads Office -
        # for the wanderland/veloland family) but served through the
        # same data.geo.admin.ch STAC API as everything else here, so
        # kept on this one source rather than split across several -
        # the "source" here represents the shared national platform,
        # not literally swisstopo-brand-only data (its existing wfs/
        # wmts_wms gateways above already aren't exclusively
        # swisstopo-authored either).
        #
        # Two real, explicitly requested items are NOT here, on
        # purpose, not by oversight - neither fits any gateway type
        # this plugin implements, and faking a collection_id for either
        # would be worse than leaving them out:
        #   - Avalanche hazard: real data exists (SLF's own
        #     aws.slf.ch/api/warningregion/, GeoJSON/KML), but it's a
        #     wholly separate API, not on data.geo.admin.ch's STAC
        #     catalog at all - would need a new gateway type, not just
        #     another collection_id here.
        #   - SAC mountain huts: confirmed NOT an independent
        #     swisstopo/FSDI dataset - swisstopo's own documentation on
        #     its Base Map app states partner-organisation POI layers
        #     like SAC hut data are "neither entered nor managed by
        #     swisstopo." No downloadable dataset found for this at all.
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "ski touring routes",
                "collection_id": "ch.swisstopo-karto.skitouren",
            },
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "snowshoe routes",
                "collection_id": "ch.swisstopo-karto.schneeschuhrouten",
            },
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "hiking network (Wanderland)",
                "collection_id": "ch.astra.wanderland",
            },
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "winter hiking trails",
                "collection_id": "ch.astra.winterwanderwege",
            },
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                # Distinct dataset from "snowshoe routes" above (a
                # different authoring agency, ASTRA vs swisstopo-karto)
                # - real possibility of overlapping/duplicate coverage
                # between the two, not independently checked this
                # session. Both kept in, disambiguated by role, rather
                # than guessing which one to drop.
                "role": "snowshoe trails (ASTRA)",
                "collection_id": "ch.astra.schneeschuhwanderwege",
            },
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "cycling network (Veloland)",
                "collection_id": "ch.astra.veloland",
            },
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "mountain bike network",
                "collection_id": "ch.astra.mountainbikeland",
            },
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://data.geo.admin.ch/api/stac/v1",
            extra={
                "role": "skating network",
                "collection_id": "ch.astra.skatingland",
            },
        ),
    ],
)


GEODIENSTE_CH = SourceConfig(
    key="geodienste_ch",
    display_name="Gefahrenkarten (geodienste.ch, Switzerland)",
    country="Switzerland",
    organisation="geodienste.ch",
    gateways=[
        # geodienste.ch is a genuinely different platform from
        # data.geo.admin.ch above - Switzerland's *intercantonal*
        # geodata portal ("Das interkantonale Portal für den Bezug von
        # Geodaten und -diensten"), harmonizing cantonal data under
        # shared national schemas, rather than swisstopo's federal
        # platform. Added directly in response to a follow-up question
        # about avalanche hazard zones specifically ("no wms nor wfs
        # layer with... identifies avalanche zone?") - the Gefahrenkarten
        # (hazard maps) dataset covers avalanche (Lawine) together with
        # flood, landslide, and rockfall hazard, near-nationally: 98% of
        # the area needing mapping is confirmed already covered for
        # avalanches specifically.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodienste.ch/db/gefahrenkarten_v1_3_0/deu",
            extra={
                "role": "public",
                # Best-confirmed of this source's three gateways: this
                # exact URL was fetched live this session and returned
                # a real, complete WMS 1.3.0 GetCapabilities document -
                # confirmed real avalanche-specific layers include
                # gefahrenhinweisgebiet_lawine (indicative hazard-hint
                # area), gefahrengebiet_lawine (the authoritative zone,
                # explicitly "behördenverbindlich" - legally binding),
                # and intensitaet_lawine_jaehrlichkeit_{0_30,30_100,
                # 100_300}_jahre plus intensitaet_lawine_extremereignis
                # (intensity by return period: <30/30-100/100-300 years
                # and extreme-event scenarios) - not just a binary
                # hazard/no-hazard zone.
                "capabilities_url_is_already_static": "false",
                # A plain WMS: read with the WMS GetCapabilities parser.
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://wfs.geodienste.ch/gefahrenkarten_v1_3_0/deu",
            extra={
                # Confirmed live and real, but with a genuine, specific
                # caveat worth keeping: the WMS GetCapabilities document
                # above (fetched directly) declares its own WFS sibling
                # at exactly this wfs.geodienste.ch subdomain via its
                # <OnlineResource> element - a different domain than
                # geodienste.ch/db/... (which, tried directly with
                # SERVICE=WFS, returned WMS content regardless of the
                # query parameter - a real discrepancy from what an
                # external services.csv export for this same dataset
                # had listed as the WFS GetCapabilities URL). This
                # wfs.geodienste.ch URL itself was fetched and
                # confirmed live (responded with a real XML content
                # type), but its actual FeatureType names were not
                # independently readable this session - the WFS tab
                # discovers feature types live from GetCapabilities the
                # same way it already does for every other WFS source,
                # so this doesn't block the connection from working,
                # but the exact typenames aren't pre-verified the way
                # the WMS layer names above are.
                "endpoint_confidence": "domain_corrected_from_external_metadata_typenames_unverified",
            },
        ),
        # Naturereigniskataster: the cantons' register of past natural
        # events (floods, debris flows, landslides, rockfall and - the
        # reason it is here - recorded avalanches, "prozessraum_lawine").
        # Two datasets: the base one and the "umfassend" (comprehensive)
        # one with point/line/area observations. Both WFS 2.0.0, checked
        # live: 13 and 16 feature types in EPSG:2056 (LV95), 28,066
        # prozessraum_lawine features in the base dataset. MapServer
        # backed: it silently ignores a CQL_FILTER (the query returned
        # the full count for an impossible filter), so the WFS tab's
        # query grid is not narrowed by the Filter panel on these two;
        # "Add to map" is unaffected (QGIS translates the expression
        # itself).
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geodienste.ch/db/naturereigniskataster_v1_0_0/deu",
            extra={
                "role": "Naturereigniskataster (recorded natural events)",
                "cql_filter_supported": "false",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geodienste.ch/db/naturereigniskataster_umfassend_v1_0_0/deu",
            extra={
                "role": "Naturereigniskataster umfassend (with observations)",
                "cql_filter_supported": "false",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodienste.ch/db/naturereigniskataster_v1_0_0/deu",
            extra={"role": "Naturereigniskataster (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="stac",
            base_url="https://www.geodienste.ch/stac",
            extra={
                "role": "Gefahrenkarten (all hazard types)",
                "collection_id": "gefahrenkarten",
                # Weakest-confirmed of this source's three gateways:
                # inferred from a real, live-fetched per-canton STAC
                # Item URL (".../stac/collections/gefahrenkarten/items/
                # gefahrenkarten_v1_3-AG") rather than from an
                # independently fetched Collection or Items-listing
                # response - the {root}/collections/{id}/items shape
                # this infers matches the STAC API spec and this
                # project's own gateways/stac.py convention, but hasn't
                # been fetched and confirmed live the way the WMS
                # gateway above has.
                "items_url_inferred_not_fetched": "true",
            },
        ),
    ],
)


NORWAY_GEONORGE = SourceConfig(
    key="geonorge_no",
    display_name="Geonorge kartkatalog (Norway)",
    country="Norway",
    organisation="Geonorge",
    gateways=[
        # A genuinely different shape from every other Bulk Listing
        # source: kartkatalog.geonorge.no/api/search is otherwise a
        # flat search-and-facets catalog with no browsable tree of its
        # own - originally the concrete example this project used for
        # "a source shape this tab's design doesn't fit at all" (see
        # the historical note further down in this file and in
        # docs/candidate_sources.md). Added once gateways/
        # geonorge_catalog.py existed to build a real two-level Theme
        # -> Dataset hierarchy on top of it, derived from one live CSV
        # fetch of the whole catalog rather than anything curated or
        # guessed - see that module's own docstring for the full
        # mechanism (in short: Level 1 is the real, distinct Theme
        # values among catalog rows that actually carry an Atom Feed
        # distribution; Level 2 is those rows themselves, each one's
        # href being its own real per-dataset Atom feed URL; anything
        # past that delegates straight to gateways.atom, unchanged).
        #
        # base_url intentionally duplicates gateways.geonorge_catalog.
        # CATALOG_URL as a literal string rather than importing that
        # module here - sources/seed.py holds plain config data with no
        # gateway-implementation dependency anywhere else in this file,
        # and this entry doesn't need to be the exception. Keep the two
        # in sync if this URL (limit/mediatype params in particular)
        # ever changes.
        GatewayConfig(
            gateway_type="geonorge_catalog",
            base_url="https://kartkatalog.geonorge.no/api/search?limit=10000&text=&mediatype=csv",
            extra={
                # Confirmed live this session: this exact URL returns
                # the entire catalog (8,637 records at fetch time) as
                # one flat CSV, with a dedicated "Atom-feed" column per
                # row - real, not inferred. The ~400-of-8,637 subset
                # that actually carries an Atom feed is what Level 2
                # restricts itself to; most of the catalog (WMS/WFS-
                # only services, REST APIs, etc.) simply doesn't appear
                # in this Bulk Listing connection at all - a real,
                # stated limitation, not a bug.
                "row_count_at_confirmation": "8637",
            },
        ),
    ],
)


BKG_DE = SourceConfig(
    key="bkg_de",
    display_name="BKG TopPlusOpen (Germany)",
    country="Germany",
    organisation="BKG",
    gateways=[
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://sgx.geodatenzentrum.de/wmts_topplus_open/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "public",
                # Same REST-style-endpoint caveat as swisstopo above -
                # confirmed real and current via multiple independent
                # BKG PDF documentation sources, but the exact request
                # this plugin builds (appending a KVP query string to an
                # already-static capabilities URL) has not been directly
                # fetched in this environment.
                "capabilities_url_is_already_static": "true",
                # Free under "Datenlizenz Deutschland - Namensnennung
                # 2.0" (attribution required, no cost, no key) -
                # confirmed directly from BKG's own product
                # documentation.
                "license": "dl-de-by-2.0",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://sgx.geodatenzentrum.de/wfs_vg250",
            extra={
                # Real bug, caught by direct report ("germany wfs is
                # empty") and confirmed on investigation: BKG has no
                # single, unified WFS the way IGN does - unlike the
                # WMTS above, its WFS offering is fragmented per
                # dataset, each with its own distinctly-named endpoint
                # (wfs_vg250, wfs_vg1000, wfs_gnde,
                # wfs_vertriebseinheiten, ...), the same "one country,
                # many endpoints" pattern already correctly identified
                # for Belgium/Slovakia/Ireland in
                # docs/candidate_sources.md - a bare "/wfs" was a
                # guessed URL that never corresponded to any real BKG
                # service at all, hence returning nothing. Replaced
                # with one specific, real, independently confirmed
                # dataset: VG250 (Verwaltungsgebiete 1:250 000 -
                # administrative boundaries, state through municipality
                # level), confirmed via multiple independent BKG/MIS
                # metadata-catalog sources - free, "Es gelten keine
                # Zugriffsbeschränkungen" (no access restrictions). This
                # is genuinely one dataset, not "Germany's WFS" in
                # general - other BKG WFS datasets exist at their own
                # separate wfs_* endpoints, not seeded here.
                "cql_filter_confirmed": "false",
                "represents_single_dataset_not_general_wfs": "true",
            },
        ),
    ],
)


NETHERLANDS_PDOK = SourceConfig(
    key="pdok_nl",
    display_name="PDOK (Netherlands)",
    country="Netherlands",
    organisation="PDOK",
    gateways=[
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://service.pdok.nl/brt/achtergrondkaart/wmts/v2_0/WMTSCapabilities.xml",
            extra={
                "role": "public",
                "capabilities_url_is_already_static": "true",
                # BRT Achtergrondkaart, the base topographic map -
                # confirmed real and current via multiple independent
                # official PDOK sources. PDOK also exposes this same
                # dataset as OGC API Vector Tiles
                # (api.pdok.nl/kadaster/brt-achtergrondkaart/ogc/v1),
                # a different, not-yet-implemented gateway type -
                # WMTS is what this config uses.
                "license": "cc-by-4.0",
            },
        ),
        # PDOK's Atom-style bulk downloads are deliberately not seeded
        # here yet: pdok.nl/en/products/pdok-downloads/atomfeeds is an
        # HTML landing page listing separate per-dataset Atom feed URLs,
        # not one single machine-readable capabilities document the way
        # IGN's own Atom gateway (one root URL covering every product)
        # is. Wiring this in properly would need either picking one
        # specific dataset's real feed URL, or extending the atom
        # gateway/UI to handle a source exposing many independent feeds
        # rather than one - neither decided yet. See
        # docs/candidate_sources.md.
    ],
)


BASEMAP_AT = SourceConfig(
    key="basemap_at",
    display_name="basemap.at (Austria)",
    country="Austria",
    organisation="basemap.at",
    gateways=[
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://basemap.at/wmts/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "public",
                "capabilities_url_is_already_static": "true",
                # Confirmed to an unusually high degree for this
                # project's own "independently re-checked via search,
                # not a live fetch" standard: one search result's own
                # source URL was this exact endpoint, and its returned
                # content was the real capabilities document itself
                # (OGC WMTS 1.0.0, real layer identifiers like
                # "geolandbasemap"/"bmapoverlay", real bounding boxes,
                # explicit "none" auth, City of Vienna contact details) -
                # independently corroborated by geoland.at's own official
                # nationwide-geoservices page describing the same URL
                # and listing the same real layer names. Operated by the
                # City of Vienna on behalf of Austria's federal-state
                # geoland.at cooperation; free, no key.
                "license": "cc-by-4.0",
            },
        ),
        # No WFS found for basemap.at in the source research - it
        # publishes WMTS only, no vector feature service.
    ],
)


# @impl 0f87-6aee-df91-f477
PIEMONTE_ARPA = SourceConfig(
    key="piemonte_arpa",
    display_name="Arpa Piemonte - SIVA avalanches (Italy)",
    country="Italy",
    organisation="Arpa Piemonte",
    gateways=[
        # Piemonte's regional environmental agency publishes its avalanche
        # information system (SIVA: documented avalanche events, the
        # Catasto Valanghe, etc.) through an ArcGIS Server MapServer. It
        # also has a WMS, but no WFS - the ArcGIS REST query endpoint is
        # what lets features be filtered and downloaded rather than only
        # drawn. Found by analysing the service's own web viewer; the
        # listing was fetched live (21 layers, 14 queryable).
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://webgis.arpa.piemonte.it/server/rest/services/rischi_naturali/SIVA/MapServer",
            extra={"role": "public"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://webgis.arpa.piemonte.it/server/services/rischi_naturali/SIVA/MapServer/WMSServer",
            extra={"role": "WMS (drawn map)", "service": "wms"},
        ),
    ],
)


INRAE_AVALANCHES = SourceConfig(
    key="inrae_avalanches",
    display_name="INRAE avalanches - CLPA, EPA (France)",
    country="France",
    organisation="INRAE",
    gateways=[
        # The French avalanche location map (CLPA) and the avalanche
        # events survey (EPA) from INRAE's own GeoServer, 38 feature
        # types (clpa_zonpi: 50,089 polygons; clpa_linpi: 26,946 lines).
        # This is the stand-in while the CLPA layers that used to be
        # served by the IGN Geoplateforme are missing from it after the
        # geoportail -> cartes.gouv.fr migration. GeoServer: CQL_FILTER
        # confirmed live (an impossible filter returns 0). Several layers
        # are published in EPSG:3857 or EPSG:4326 - the WFS tab reads each
        # feature type's own default CRS.
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://carto-service.inrae.fr/geoserver/siavalanches/wfs",
            extra={"role": "public", "cql_filter_confirmed": "true"},
        ),
    ],
)


FVG_IT = SourceConfig(
    key="fvg_it",
    display_name="Friuli Venezia Giulia - risk zones (Italy)",
    country="Italy",
    organisation="Friuli Venezia Giulia",
    gateways=[
        # The region's ZONE_RISC workspace: surveyed and photo-interpreted
        # avalanches (CV_VALANGHE_RILEVATE: 3,875 features), avalanche
        # danger zones, probable avalanche tracks, plus wildfire layers.
        # 14 feature types, GeoServer: CQL_FILTER confirmed live. Feature
        # types declare EPSG:6708 as default CRS (a geographic datum
        # variant) - not a case the plugin has been exercised on.
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://serviziogc.regione.fvg.it/geoserver/ZONE_RISC/wfs",
            extra={"role": "public", "cql_filter_confirmed": "true"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://serviziogc.regione.fvg.it/geoserver/ZONE_RISC/wms",
            extra={"role": "WMS (drawn map)", "service": "wms"},
        ),
    ],
)


NVE_NO = SourceConfig(
    key="nve_no",
    display_name="NVE avalanche events - Skredhendelser (Norway)",
    country="Norway",
    organisation="NVE",
    gateways=[
        # NVE's landslide/avalanche event register. The ArcGIS Enterprise
        # service publishes a WMS but no WFS (the WFSServer path answers
        # with an error page); its REST endpoint is open: 10 layers
        # (release and run-out points/areas, fatalities, consequences,
        # snow avalanche), 26,218 records in layer 9, EPSG:25833.
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kart.nve.no/enterprise/rest/services/Skredhendelser1/MapServer",
            extra={"role": "Skredhendelser (recorded events)"},
        ),
        # Avalanche awareness zones (aktsomhetsomraader): modelled from
        # the terrain for the whole country, so unlike the Tirol hazard
        # zones they cover mountain slopes. NVE's own caveat: made for
        # land-use planning, they give no probability of an avalanche and
        # do not cover slush avalanches. EPSG:25833. SnoskredAktsomhet:
        # layers S3 (359,235 polygons) and S2 with and without forest
        # effect, forest of importance, coverage map. SkredSnoSteinAkt:
        # combined snow and rockfall awareness zones (78,929 polygons).
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kart.nve.no/enterprise/rest/services/SnoskredAktsomhet/MapServer",
            extra={"role": "Snow avalanche awareness zones (modelled)"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kart.nve.no/enterprise/rest/services/SkredSnoSteinAkt/MapServer",
            extra={"role": "Snow and rockfall awareness zones (modelled)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://kart.nve.no/enterprise/services/Skredhendelser1/MapServer/WMSServer",
            extra={"role": "WMS (drawn map)", "service": "wms"},
        ),
        # Release areas (111,720 polygons) and runout areas (104,308) modelled for the
        # Norwegian Defence; same terrain-based approach and caveats as the awareness zones.
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kart.nve.no/enterprise/rest/services/SkredSnoForsvaret/MapServer",
            extra={
                "role": "Snow avalanche release and runout areas (Defence, modelled)"
            },
        ),
    ],
)


VDA_IT = SourceConfig(
    key="vda_it",
    display_name="Valle d'Aosta - avalanche cadastre (Italy)",
    country="Italy",
    organisation="Valle d'Aosta",
    gateways=[
        # The region's avalanche cadastre (Catasto Valanghe) and snow
        # gauge poles. WMS only (no WFS found); answers a 1.3.0
        # GetCapabilities live.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/CatastoValanghe",
            extra={"role": "Catasto valanghe (avalanche cadastre)", "service": "wms"},
        ),
        # The region's other public QGIS Server projects, one URL each.
        # Found through the catalogue at geoportale.regione.vda.it/wms-nuovi
        # (123 entries over 25 projects). WMS only: WFS, WMTS and OGC API
        # Features answer but list nothing; downloads need a login.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/CartaDissesti",
            extra={"role": "Carta dei dissesti (slope failures)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/CartaPAI",
            extra={"role": "Carta PAI (hydrogeological risk plan)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/Ambiti",
            extra={
                "role": "Ambiti inedificabili (building-restricted zones)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/CatastoGhiacciai",
            extra={"role": "Catasto ghiacciai (glaciers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/CTRN",
            extra={"role": "CTRN (regional topographic map)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/Viabilita",
            extra={"role": "Viabilita (roads)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/AreeTutelate",
            extra={"role": "Aree tutelate (parks and Natura 2000)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/CartaGeologicaContinua",
            extra={"role": "Carta geologica continua", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/CartaDeiSuoli",
            extra={"role": "Carta dei suoli", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/WMS_DTM",
            extra={"role": "Modello altimetrico (DTM)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/WMS_CTR2005",
            extra={"role": "CTR 2005 (topographic map)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servizisct.regione.vda.it/ows/public/WMS_Ortofoto2024",
            extra={"role": "Ortofoto 2024", "service": "wms"},
        ),
    ],
)


REGIONE_PIEMONTE = SourceConfig(
    key="regione_piemonte",
    display_name="Regione Piemonte - base cartography (Italy)",
    country="Italy",
    organisation="Regione Piemonte",
    gateways=[
        # The Region's own geoportal (IGR), distinct from Arpa Piemonte
        # above. Base maps: WMTS and WMS capabilities are static files,
        # one layer per file (EPSG:32632 tile sets, one EPSG:3857). Only
        # the current-year 2026 products and the BDTRE background maps
        # are seeded; yearly 1:10,000 B/W editions 2014-2025 exist at
        # wmts_regp_basecarto10bn_<year>.xml. Source page:
        # igr.piemonte.it/scheda-informativa/allestimenti-cartografici
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_basecarto10bn_2026.xml",
            extra={
                "role": "Base map 1:10,000 B/W 2026",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_basecarto25col_2026.xml",
            extra={
                "role": "Base map 1:25,000 colour 2026",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_basecarto50col_2026.xml",
            extra={
                "role": "Base map 1:50,000 colour 2026",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_basecarto50_geol_3col_2026.xml",
            extra={
                "role": "Base map 1:50,000 3-colour 2026",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_basecarto250col_2026.xml",
            extra={
                "role": "Base map 1:250,000 colour 2026",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_sfondo_bdtre.xml",
            extra={
                "role": "BDTRE background, colour (EPSG:32632)",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_sfondo_bdtre_epsg3857.xml",
            extra={
                "role": "BDTRE background, colour (EPSG:3857)",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geomap.reteunitaria.piemonte.it/WEBCAT/CAPABILITIES/wmts_regp_sfondo_bdtre_bn.xml",
            extra={
                "role": "BDTRE background, B/W (EPSG:32632)",
                "capabilities_url_is_already_static": "true",
            },
        ),
        # BDTRE: the base-data series in 11 themes, WFS + WMS each (page
        # igr.piemonte.it/scheda-informativa/dati-servizi). MapServer:
        # capabilities say WFS 1.0 but 2.0 requests work; CQL_FILTER is
        # ignored and the hit count is capped at 1,000 (paging still works
        # and QGIS loads well past 1,000 features). EPSG:32632.
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_aggr",
            extra={
                "role": "BDTRE Aggregated structure",
                "cql_filter_supported": "false",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_amm",
            extra={
                "role": "BDTRE Administrative boundaries",
                "cql_filter_supported": "false",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_geofoto",
            extra={
                "role": "BDTRE Aerial-photo network",
                "cql_filter_supported": "false",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_idro",
            extra={"role": "BDTRE Hydrography", "cql_filter_supported": "false"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_imm",
            extra={"role": "BDTRE Buildings", "cql_filter_supported": "false"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_oro",
            extra={
                "role": "BDTRE Relief (spot heights, breaklines)",
                "cql_filter_supported": "false",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_pert",
            extra={"role": "BDTRE Related structures", "cql_filter_supported": "false"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_serv",
            extra={"role": "BDTRE Utility networks", "cql_filter_supported": "false"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_topo",
            extra={"role": "BDTRE Toponymy", "cql_filter_supported": "false"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_veg",
            extra={"role": "BDTRE Vegetation", "cql_filter_supported": "false"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices.csi.it/ms/wfs/bdtre/rp-01/bdtrewfs/bdtre_viab",
            extra={"role": "BDTRE Roads and paths", "cql_filter_supported": "false"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_aggr",
            extra={"role": "BDTRE Aggregated structure (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_amm",
            extra={"role": "BDTRE Administrative boundaries (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_geofoto",
            extra={"role": "BDTRE Aerial-photo network (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_idro",
            extra={"role": "BDTRE Hydrography (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_imm",
            extra={"role": "BDTRE Buildings (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_oro",
            extra={
                "role": "BDTRE Relief (spot heights, breaklines) (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_pert",
            extra={"role": "BDTRE Related structures (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_serv",
            extra={"role": "BDTRE Utility networks (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_topo",
            extra={"role": "BDTRE Toponymy (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_veg",
            extra={"role": "BDTRE Vegetation (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.csi.it/ms/wms/bdtre/rp-01/bdtrewms/bdtre_viab",
            extra={"role": "BDTRE Roads and paths (WMS)", "service": "wms"},
        ),
    ],
)


TIROL_AT = SourceConfig(
    key="tirol_at",
    display_name="Land Tirol - open geodata (Austria)",
    country="Austria",
    organisation="Land Tirol",
    gateways=[
        # The state's open-data ArcGIS Server (no token), checked live
        # 2026-10-07. REST: ogd_naturgefahren holds the Wildbach- und
        # Lawinenverbauung layers (2,368 avalanche hazard-zone polygons,
        # 3,568 avalanche catchments, 5,589 torrent zones, brown/blue/
        # violet advisory areas) plus flood layers; ogd_sport has the
        # Lawinenwarndienst regions (40) and weather stations (361), ski
        # areas, lifts and 36,885 hiking paths; terrain (raster, WMS+WCS)
        # has DEM, slope, exposure and hillshade. Layers are EPSG:31254.
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_naturgefahren/MapServer",
            extra={
                "role": "Naturgefahren (WLV avalanche and torrent zones, flood zones)"
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_sport/MapServer",
            extra={"role": "Sport (avalanche regions, ski lifts, hiking paths)"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_wald/MapServer",
            extra={"role": "Wald (forest, protective forest)"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.tirol.gv.at/arcgis/rest/services/Service_Public/ogd_natur/MapServer",
            extra={"role": "Natur (biotopes, protected areas)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.tirol.gv.at/arcgis/services/Service_Public/terrain/MapServer/WMSServer",
            extra={
                "role": "Terrain (WMS: DEM, slope, exposure, hillshade)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.tirol.gv.at/arcgis/services/Service_Public/orthofoto/MapServer/WMSServer",
            extra={"role": "Orthophotos (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.tirol.gv.at/arcgis/services/Service_Public/euregio/MapServer/WMSServer",
            extra={"role": "Euregio exposure (WMS)", "service": "wms"},
        ),
    ],
)


SALZBURG_AT = SourceConfig(
    key="salzburg_at",
    display_name="Land Salzburg - SAGIS (Austria)",
    country="Austria",
    organisation="Land Salzburg",
    gateways=[
        # Open ArcGIS Server at service.salzburg.gv.at. Only the two WMS
        # below answered 2026-10-07; the slope (Hangneigung), hillshade
        # and basemap.at-style services exist as REST map services but
        # their WMS endpoints returned 503. No avalanche layers.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://service.salzburg.gv.at/arcgis/services/Orthofoto_Land_Salzburg/MapServer/WMSServer",
            extra={"role": "Orthophotos (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://service.salzburg.gv.at/arcgis/services/Inspire/Gebnaturbedrisiken_Inspire_Land_Salzburg/MapServer/WMSServer",
            extra={
                "role": "Natural hazards: flood areas HQ30/100/300 (WMS)",
                "service": "wms",
            },
        ),
    ],
)


GURS_SI = SourceConfig(
    key="gurs_si",
    display_name="GURS - surveying authority (Slovenia)",
    country="Slovenia",
    organisation="GURS",
    gateways=[
        # eProstor open OGC services, checked live 2026-10-07: the WMS
        # has 15 layers (orthophotos, 1:250,000 and 1:1,000,000 maps);
        # the WFS offer 32 spatial-unit types and 74 cadastre types.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://ipi.eprostor.gov.si/wms-si-gurs-dts/ows",
            extra={"role": "Orthophotos and topographic maps (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://ipi.eprostor.gov.si/wms-si-gurs-rpe/ows",
            extra={"role": "Spatial units (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://ipi.eprostor.gov.si/wfs-si-gurs-rpe/ows",
            extra={"role": "Spatial units (WFS)"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://ipi.eprostor.gov.si/wfs-si-gurs-kn/ows",
            extra={"role": "Real-estate cadastre (WFS)"},
        ),
    ],
)


ARSO_SI = SourceConfig(
    key="arso_si",
    display_name="ARSO - environment agency (Slovenia)",
    country="Slovenia",
    organisation="ARSO",
    gateways=[
        # ARSO's ArcGIS Server: its WMS endpoints answer 400, but every
        # cached map service publishes WMTS under .../MapServer/WMTS/
        # 1.0.0/WMTSCapabilities.xml (one layer each). The national DEM
        # (Slovenija_DMR_D96TM, an ImageServer) has no WMTS. No avalanche
        # data (the avalanche cadastre is held by ZRC SAZU, no service
        # found).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.arso.gov.si/arcgis/rest/services/DOF_D96TM_2022_2023_2024/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Orthophoto 2022-2024",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.arso.gov.si/arcgis/rest/services/DOF_D96TM_2018_2021/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Orthophoto 2018-2021",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.arso.gov.si/arcgis/rest/services/Topografske_karte_ARSO_D96TM/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Topographic maps (D96TM)",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.arso.gov.si/arcgis/rest/services/Topografske_karte_ARSO_siva_EPSG3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Topographic maps, grey (web mercator)",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.arso.gov.si/arcgis/rest/services/TOPOGRAFSKA_KARTA_Slovenija_Evropa/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Topographic map, Slovenia and Europe",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.arso.gov.si/arcgis/rest/services/Lidar_hillshade_D96TM/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "LiDAR hillshade",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.arso.gov.si/arcgis/rest/services/Narcis/Barvni_relief_Slovenije/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Colour relief",
                "capabilities_url_is_already_static": "true",
            },
        ),
    ],
)


LDBV_BY = SourceConfig(
    key="ldbv_by",
    display_name="LDBV Bayern - open geodata (Germany)",
    country="Germany",
    organisation="LDBV Bayern",
    gateways=[
        # Bavarian surveying office, geoservices.bayern.de/od/wms: open
        # data, CC BY 4.0, no registration; WMS 1.3.0 limited to 6,000 x
        # 6,000 pixels. Layers offered in EPSG:25832/25833/31468/4258.
        # The dgm1/dgm5/Hoehenlinien WMS paths answered HTTP 500.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.bayern.de/od/wms/dtk/v1/dtk25",
            extra={"role": "Topographic map 1:25,000", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.bayern.de/od/wms/dtk/v1/dtk50",
            extra={"role": "Topographic map 1:50,000", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.bayern.de/od/wms/dtk/v1/dtk100",
            extra={"role": "Topographic map 1:100,000", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.bayern.de/od/wms/dop/v1/dop40",
            extra={"role": "Orthophoto 40 cm", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.bayern.de/od/wms/dop/v1/dop20",
            extra={"role": "Orthophoto 20 cm", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.bayern.de/od/wms/dgm/v1/relief",
            extra={"role": "Terrain relief", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.bayern.de/od/wms/alkis/v1/parzellarkarte",
            extra={"role": "Parcel map (ALKIS)", "service": "wms"},
        ),
        # WMTS of the same open Geobasisdaten (6 layers: web map, grey web map, aerial,
        # colour-infrared aerial, topographic maps, labels), checked live 2026-11-07.
        # The survey's own capture gave no working URL for it; this one answers.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices.bayern.de/od/wmts/geobasis/v1/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Geobasisdaten WMTS (web map, aerial, topographic)",
                "capabilities_url_is_already_static": "true",
            },
        ),
    ],
)


LFU_BY = SourceConfig(
    key="lfu_by",
    display_name="LfU Bayern - natural hazards (Germany)",
    country="Germany",
    organisation="LfU Bayern",
    gateways=[
        # Bavarian environment agency (checked live 2026-10-07).
        # Avalanche cadastre (Lawinenkataster): recorded avalanche paths
        # ("Lawinenstriche") - monitored ones in a Lawinenkommission's
        # area and unmonitored ones with property damage; a WMS with two
        # layers, plus an INSPIRE Atom download service giving each as a
        # GeoPackage zip. Not for delimiting hazard zones without expert
        # assessment (the data owner's own caveat).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.lfu.bayern.de/gdi/wms/wasser/lawinenkataster",
            extra={
                "role": "Lawinenkataster (avalanche paths, WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="atom",
            base_url="https://www.lfu.bayern.de/gdi/dls/lawinenkataster.xml",
            extra={"role": "Lawinenkataster (avalanche paths, GeoPackage)"},
        ),
        # Georisiken: hazard-indication maps for rockfall, landslides and
        # sinkholes (WMS, 12 layers) and the GEORISK object register; the
        # Atom feed offers shapefile zips in EPSG:25832 and 4258.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.lfu.bayern.de/gdi/wms/geologie/georisiken",
            extra={
                "role": "Georisiken (rockfall, landslide, sinkhole hazard maps, WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="atom",
            base_url="https://www.lfu.bayern.de/gdi/dls/georisiken.xml",
            extra={"role": "Georisiken (shapefiles)"},
        ),
    ],
)


BOLZANO_IT = SourceConfig(
    key="bolzano_it",
    display_name="Provincia di Bolzano - natural hazards (Italy)",
    country="Italy",
    organisation="Provincia di Bolzano",
    gateways=[
        # South Tyrol's hazard services (Agency for Civil Protection),
        # GeoServer, checked live 2026-10-07: 24 WMS layers and 16 WFS
        # types. The avalanche event register (LAKA, "Catasto degli
        # eventi valanghivi"): EventsRegister-Avalanches-Events (1,400),
        # EventsRegister-Avalanches-Areas (1,968 polygons, with names
        # and years) and ProtectionStructures-AvalanchesWorks (5,778);
        # the rest covers floods, debris flows, rockfall and earthquakes.
        # Layers in EPSG:25832.
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices2.civis.bz.it/geoserver/pczs-Hazards/ows",
            extra={"role": "Hazards register (WFS)", "cql_filter_confirmed": "false"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices2.civis.bz.it/geoserver/pczs-Hazards/ows",
            extra={"role": "Hazards register (WMS)", "service": "wms"},
        ),
        # The province's other GeoServer instances (checked live 2026-11-07): Geoservices 1
        # holds administrative units, territorial plans (landscape plan), hydrology and
        # more; Geoservices 3 holds territorial plans, addresses and roads. The province
        # publishes most layers as CC0 (per the OSM wiki 'Geoservices Import Alto Adige').
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices1.civis.bz.it/geoserver/ows",
            extra={"role": "Geoservices 1 (WMS, 277 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices1.civis.bz.it/geoserver/ows",
            extra={"role": "Geoservices 1 (WFS, 208 types)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservices3.civis.bz.it/geoserver/ows",
            extra={"role": "Geoservices 3 (WMS, 143 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geoservices3.civis.bz.it/geoserver/ows",
            extra={"role": "Geoservices 3 (WFS, 126 types)"},
        ),
    ],
)


ICGC_ES = SourceConfig(
    key="icgc_es",
    display_name="ICGC - Catalonia (Spain)",
    country="Spain",
    organisation="ICGC",
    gateways=[
        # Catalonia's cartographic institute, which also issues the
        # Pyrenean avalanche bulletin. WMS "nivoallaus" (checked live
        # 2026-10-07, 12 layers): avalanche zones (photo- and field-
        # interpreted), historical avalanches from surveys, recent
        # avalanches from observations, observation points, controlled
        # areas, protections (linear, point, reforestation), slope
        # classes of possible release zones and nivoclimatic zones.
        # Original CRS EPSG:25831. Plus the INSPIRE natural-risk-zones
        # view service (one layer, NZ.SnowAvalanche).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoserveis.icgc.cat/geoserver/nivoallaus/wms",
            extra={"role": "Avalanche zones, events and protections", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoserveis.ide.cat/servei/catalunya/inspire-zones-riscos-naturals/wms",
            extra={"role": "INSPIRE avalanche risk zones", "service": "wms"},
        ),
        # Base, orthophoto, topography and summit services (checked live 2026-11-07).
        # ICGC terms: http://www.icgc.cat/condicions (copyright, per the capabilities).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoserveis.icgc.cat/servei/catalunya/mapa-base/wms",
            extra={"role": "Base map (12 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoserveis.icgc.cat/servei/catalunya/orto-territorial/wms",
            extra={
                "role": "Territorial orthophoto series (126 layers)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoserveis.icgc.cat/servei/catalunya/topografia-territorial/wms",
            extra={"role": "Territorial topography (34 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoserveis.icgc.cat/serveis/catalunya/icc_100cims/wms",
            extra={"role": "100 emblematic summits", "service": "wms"},
        ),
    ],
)


SLF_CH = SourceConfig(
    key="slf_ch",
    display_name="SLF - avalanche terrain maps (Switzerland)",
    country="Switzerland",
    organisation="SLF",
    gateways=[
        # The WSL Institute for Snow and Avalanche Research's public tile
        # service (the one White Risk and map.geo.admin.ch embed), WMTS,
        # EPSG:2056 and 3857, extent Switzerland. Checked live
        # 2026-10-07: four layers - ch.slf.terrainclassification-hybr
        # (Classified Avalanche Terrain, CAT: potential release and
        # runout areas), ch.slf.terrainclassification-hom (Avalanche
        # Terrain Hazard, ATH: release, runout and consequences),
        # ch.slf.permafrost-pgim (permafrost and ground-ice map) and
        # ch.slf.whiterisk-pistes (ski pistes, from OSM). Static terrain
        # only, not the current avalanche situation; the capabilities
        # state no licence, so terms of use were not checked.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://map.slf.ch/public/mapcache/wmts",
            extra={"role": "public"},
        ),
    ],
)


IGN_ES = SourceConfig(
    key="ign_es",
    display_name="IGN España - national maps (Spain)",
    country="Spain",
    organisation="IGN España",
    gateways=[
        # Spain's national mapping institute (IGN / CNIG, IDEE infrastructure). All answered
        # live on 2026-11-07. The national terms are mostly CC BY 4.0 (the IGN licence
        # document is linked from the survey; not read here).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.ign.es/wmts/pnoa-ma",
            extra={"role": "PNOA orthophoto, most recent (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.ign.es/wmts/ign-base",
            extra={"role": "IGN-Base street map (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.ign.es/wmts/mapa-raster",
            extra={"role": "Raster topographic map MTN (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servicios.idee.es/wmts/mdt",
            extra={"role": "Elevation model MDT (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://servicios.idee.es/wms-inspire/mdt",
            extra={
                "role": "Elevation model MDT: spot heights, contours, grid (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.ign.es/wms-inspire/pnoa-ma",
            extra={"role": "PNOA orthophoto (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.ign.es/wms-inspire/unidades-administrativas",
            extra={"role": "Administrative units (WMS)", "service": "wms"},
        ),
    ],
)


ITACYL_ES = SourceConfig(
    key="itacyl_es",
    display_name="ITACyL - Castilla y León (Spain)",
    country="Spain",
    organisation="ITACyL",
    gateways=[
        # Castilla y León's agricultural institute orthophoto WMS (Picos de Europa side).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://orto.wms.itacyl.es/WMS",
            extra={"role": "Orthophotos by year (43 layers)", "service": "wms"},
        ),
    ],
)


EUSKADI_ES = SourceConfig(
    key="euskadi_es",
    display_name="geoEuskadi - Basque Country (Spain)",
    country="Spain",
    organisation="geoEuskadi",
    gateways=[
        # Basque government cartography WMS; includes derived terrain layers (CART_DERIV_*:
        # slopes, aspects, shading). Checked live 2026-11-07.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.geo.euskadi.eus/WMS_KARTOGRAFIA",
            extra={
                "role": "Cartography incl. derived slope, aspect and hillshade (117 layers)",
                "service": "wms",
            },
        ),
    ],
)


NAVARRA_ES = SourceConfig(
    key="navarra_es",
    display_name="IDENA - Navarra (Spain)",
    country="Spain",
    organisation="IDENA Navarra",
    gateways=[
        # Navarra's IDE WMS; very large (about 1,300 layers, a slow capabilities answer).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://idena.navarra.es/ogc/wms",
            extra={
                "role": "Navarra spatial data infrastructure (about 1,300 layers)",
                "service": "wms",
            },
        ),
    ],
)


OAPN_ES = SourceConfig(
    key="oapn_es",
    display_name="OAPN - national parks (Spain)",
    country="Spain",
    organisation="OAPN",
    gateways=[
        # Spain's national parks agency (Picos de Europa among them). Served over plain http:
        # the https address fails certificate verification. CC BY-SA 3.0 ES per its
        # capabilities.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="http://sigred.oapn.es/geoserverOAPN/LimitesParquesNacionalesZPP/ows",
            extra={
                "role": "National park limits and peripheral protection zones",
                "service": "wms",
            },
        ),
    ],
)


WIEN_AT = SourceConfig(
    key="wien_at",
    display_name="Stadt Wien - open data (Austria)",
    country="Austria",
    organisation="Stadt Wien",
    gateways=[
        # Vienna's OGD geoserver (checked live 2026-11-07); urban data, not alpine.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://data.wien.gv.at/daten/geo",
            extra={"role": "City of Vienna open data (375 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://data.wien.gv.at/daten/geo",
            extra={"role": "City of Vienna open data (377 feature types)"},
        ),
    ],
)


VORARLBERG_AT = SourceConfig(
    key="vorarlberg_at",
    display_name="Land Vorarlberg - VoGIS (Austria)",
    country="Austria",
    organisation="Land Vorarlberg",
    gateways=[
        # Vorarlberg's geoinformation system. Only the aerial-photo map answers with layers;
        # the INSPIRE map file and two terrain map files tried returned none.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://vogis.cnv.at/mapserver/mapserv?map=i_luftbilder_r_wms.map",
            extra={"role": "Aerial photographs by year (36 layers)", "service": "wms"},
        ),
    ],
)


TRENTINO_IT = SourceConfig(
    key="trentino_it",
    display_name="Provincia di Trento - SIAT (Italy)",
    country="Italy",
    organisation="Provincia di Trento",
    gateways=[
        # Trentino's geoportal GeoServer, workspace 'stem' (checked live 2026-11-07).
        # The layer names suggest LiDAR-derived surface and terrain models per area;
        # this is only one workspace of the provincial portal.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://siat.provincia.tn.it/geoserver/stem/ows",
            extra={"role": "SIAT 'stem' workspace (WMS, 101 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://siat.provincia.tn.it/geoserver/stem/ows",
            extra={"role": "SIAT 'stem' workspace (WFS, 68 types)"},
        ),
    ],
)


LOMBARDIA_IT = SourceConfig(
    key="lombardia_it",
    display_name="Regione Lombardia - orthophoto (Italy)",
    country="Italy",
    organisation="Regione Lombardia",
    gateways=[
        # One orthophoto image service; the regional geoportal's other services were not
        # found at a stable address.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.cartografia.servizirl.it/arcgis5/services/BaseMap/Ortofoto2021/ImageServer/WMSServer",
            extra={"role": "Orthophoto 2021", "service": "wms"},
        ),
    ],
)


VALAIS_CH = SourceConfig(
    key="valais_ch",
    display_name="Canton du Valais - avalanches (Switzerland)",
    country="Switzerland",
    organisation="Canton du Valais",
    gateways=[
        # Valais natural-hazard services. The FeatureServer has the avalanche map (2,696
        # polygons) and the register of avalanches (4,727 events) on public ArcGIS Online.
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://services1.arcgis.com/rMlsWo8szOzlrpCq/ArcGIS/rest/services/DANAT_avalanche/FeatureServer",
            extra={"role": "Avalanche map and recorded avalanches (REST)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://sit.vs.ch/arcgis/services/DANAT/MapServer/WMSServer",
            extra={"role": "Natural hazards DANAT (WMS, 11 layers)", "service": "wms"},
        ),
    ],
)


URI_CH = SourceConfig(
    key="uri_ch",
    display_name="Kanton Uri - geoportal (Switzerland)",
    country="Switzerland",
    organisation="Kanton Uri",
    gateways=[
        # Uri's whole geoportal, including the Lawinenkataster (forst:lawinenkarte).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geo.ur.ch/wms",
            extra={"role": "Canton geoportal (WMS, 614 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geo.ur.ch/wfs",
            extra={"role": "Canton geoportal (WFS, 467 types)"},
        ),
    ],
)


KARTVERKET_NO = SourceConfig(
    key="kartverket_no",
    display_name="Kartverket - topography (Norway)",
    country="Norway",
    organisation="Kartverket",
    gateways=[
        # Norway's mapping authority (checked live 2026-11-07).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://wms.geonorge.no/skwms1/wms.topo",
            extra={"role": "Topographic maps (WMS, 227 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://cache.kartverket.no/v1/service",
            extra={"role": "Topographic and sea charts (WMTS, 4 layers)"},
        ),
        # Arctic themes, part of the Arctic SDI's offer (checked live 2026-12-28,
        # after its geoportal stopped answering).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://wms.geonorge.no/skwms1/wms.arctic_adm",
            extra={
                "role": "Arctic administrative areas (WMS)",
                "service": "wms",
                "crs": "EPSG:3575",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://wms.geonorge.no/skwms1/wms.arctic_people",
            extra={
                "role": "Arctic peoples (WMS)",
                "service": "wms",
                "crs": "EPSG:3575",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://wms.geonorge.no/skwms1/wms.arctic_physiography",
            extra={
                "role": "Arctic physiography (WMS)",
                "service": "wms",
                "crs": "EPSG:3575",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://wms.geonorge.no/skwms1/wms.arctic_ahdr",
            extra={
                "role": "Arctic Human Development Report areas (WMS)",
                "service": "wms",
                "crs": "EPSG:3575",
            },
        ),
    ],
)


LMI_IS = SourceConfig(
    key="lmi_is",
    display_name="Landmælingar Íslands - Iceland (Iceland)",
    country="Iceland",
    organisation="Landmælingar Íslands",
    gateways=[
        # National Land Survey of Iceland (checked live 2026-11-07). The WMS capabilities
        # name the service ArcticSDI_IS; the mapcache one includes IslandsDEM slope in
        # percent. Terms: the capabilities say 'no' and point to
        # https://www.natt.is/en/resources/open-data (not read).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.lmi.is/geoserver/ows",
            extra={"role": "Iceland geodata (WMS, 550 layers)", "service": "wms"},
        ),
        # The same GeoServer also serves vector data (WFS 2.0.0, 500 feature types in
        # about 40 workspaces: IS_50V and LMI_vektor from the survey itself, but also
        # Hagstofan statistics, obyggdanefnd, Minjastofnun heritage, vedur weather,
        # fjarskiptastofa telecoms, CORINE, INSPIRE...). Checked live 2026-11-10: the
        # list loads and rows come back. Only the WMS and WMTS were seeded before.
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://gis.lmi.is/geoserver/ows",
            extra={"role": "Iceland vector data (WFS, 500 feature types)"},
        ),
        # ... and rasters as data (WCS 1.0.0, 23 coverages: land cover, wind and
        # air density, ground-motion velocities, thermal imagery). Checked live
        # 2026-11-10: the list loads and a GetCoverage returns a GeoTIFF. The
        # capabilities advertise ogc.gis.is as the GetCoverage address; this host
        # answers the same requests, and is the one used.
        GatewayConfig(
            gateway_type="wcs",
            base_url="https://gis.lmi.is/geoserver/ows",
            extra={"role": "Iceland coverages (WCS, 23 rasters)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.lmi.is/geoserver/gwc/service/wmts",
            extra={"role": "Iceland tile layers (WMTS, 51 layers)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.lmi.is/mapcache/web-mercator",
            extra={
                "role": "Web-mercator cache incl. DEM slope (WMS, 28 layers)",
                "service": "wms",
            },
        ),
    ],
)


LECHNER_HU = SourceConfig(
    key="lechner_hu",
    display_name="Lechner Knowledge Centre - INSPIRE (Hungary)",
    country="Hungary",
    organisation="Lechner Knowledge Centre",
    gateways=[
        # Three open INSPIRE view services. The centre also sells services under contract
        # (general terms ASZF, 2024); only these INSPIRE endpoints were found open.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://inspire.lechnerkozpont.hu/geoserver/BU/ows",
            extra={"role": "Buildings", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://inspire.lechnerkozpont.hu/geoserver/LU.NGMHU/ows",
            extra={"role": "Land use 2023", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://inspire.lechnerkozpont.hu/geoserver/OI.2007/ows",
            extra={"role": "Orthophoto 2007", "service": "wms"},
        ),
    ],
)


IGM_EC = SourceConfig(
    key="igm_ec",
    display_name="IGM Ecuador - base maps and DTM (Ecuador)",
    country="Ecuador",
    organisation="IGM Ecuador",
    gateways=[
        # Ecuador's military geographic institute (checked live 2026-11-07).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.geoportaligm.gob.ec/25k/ows",
            extra={"role": "Base cartography 1:25,000 (147 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.geoportaligm.gob.ec/dtm/ows",
            extra={"role": "Elevation model and shading (3 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://www.geoportaligm.gob.ec/nacional/ows",
            extra={
                "role": "National base cartography 1:1,000,000 (74 layers)",
                "service": "wms",
            },
        ),
    ],
)


IGN_AR = SourceConfig(
    key="ign_ar",
    display_name="IGN Argentina - WMS (Argentina)",
    country="Argentina",
    organisation="IGN Argentina",
    gateways=[
        # Answered on 2026-11-07 after an earlier timeout from the same machine. The
        # capabilities state free reuse, including redistribution.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://wms.ign.gob.ar/geoserver/ows",
            extra={
                "role": "Instituto Geográfico Nacional (192 layers)",
                "service": "wms",
            },
        ),
    ],
)


IIAP_PE = SourceConfig(
    key="iiap_pe",
    display_name="IIAP - scientific publications (Peru)",
    country="Peru",
    organisation="IIAP",
    gateways=[
        # One thematic layer of the Peruvian Amazon research institute.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoservicios.iiap.gob.pe/geoserver/publicaciones_cientificas/ows",
            extra={"role": "Scientific publications (1 layer)", "service": "wms"},
        ),
    ],
)


IDECHILE_CL = SourceConfig(
    key="idechile_cl",
    display_name="IDE Chile - geoportal (Chile)",
    country="Chile",
    organisation="IDE Chile",
    gateways=[
        # Fourteen thematic WMS of the national spatial data infrastructure, one workspace
        # each and mostly a single layer (checked live 2026-11-07). The CSW catalogue at
        # https://geoportal.cl/csw is not used here.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Capitales/ows",
            extra={"role": "Capitals", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Centros_SERNAM/ows",
            extra={"role": "SERNAM centres", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Cuarteles_Carabineros/ows",
            extra={"role": "Carabineros barracks", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Humedales/ows",
            extra={"role": "Wetlands", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Infraestructura_Aerea/ows",
            extra={"role": "Air infrastructure", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Infraestructura_Deportiva/ows",
            extra={"role": "Sports infrastructure", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Jardines_Infantiles_Fundacion_Integra/ows",
            extra={"role": "Integra kindergartens", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Jardines_Infantiles_JUNJI/ows",
            extra={"role": "JUNJI kindergartens", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Plan_Cuadrante/ows",
            extra={"role": "Plan Cuadrante (policing quadrants)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Programas_de_Adopcion/ows",
            extra={"role": "Adoption programmes", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Programas_de_Justicia_Juvenil/ows",
            extra={"role": "Juvenile justice programmes", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Restriccion_Prohibicion_Acuiferos/ows",
            extra={"role": "Aquifer restrictions and prohibitions", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Sendero_Chile/ows",
            extra={"role": "Sendero de Chile (national trail)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geoportal.cl/geoserver/Zonificacion_Borde_Costero/ows",
            extra={"role": "Coastal zoning (26 layers)", "service": "wms"},
        ),
    ],
)


ENERGIA_CL = SourceConfig(
    key="energia_cl",
    display_name="Ministerio de Energía - Chile (Chile)",
    country="Chile",
    organisation="Ministerio de Energía",
    gateways=[
        # The URL contains an accented character; SIGate percent-encodes it since 0.0.84.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://ide-energia.minenergia.cl/server/services/IDE_Energia/Visor_IDE_Energía/MapServer/WMSServer",
            extra={
                "role": "Energy infrastructure viewer (31 layers)",
                "service": "wms",
            },
        ),
    ],
)


AGKK_BG = SourceConfig(
    key="agkk_bg",
    display_name="AGKK - cadastre agency (Bulgaria)",
    country="Bulgaria",
    organisation="AGKK",
    gateways=[
        # Bulgaria's Geodesy, Cartography and Cadastre Agency; the capabilities state that
        # no conditions apply.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://inspire.cadastre.bg/arcgis/rest/services/Administrative_Unit/MapServer/exts/InspireView/service",
            extra={"role": "INSPIRE administrative units (4 layers)", "service": "wms"},
        ),
    ],
)


ZBGIS_SK = SourceConfig(
    key="zbgis_sk",
    display_name="ÚGKK SR - ZBGIS (Slovakia)",
    country="Slovakia",
    organisation="ÚGKK SR",
    gateways=[
        # The Slovak geodesy and cartography office's ZBGIS web services. All answered live on
        # 2026-11-07 although the survey's sandbox timed out on them. Licence CC BY 4.0 per
        # the office's services page (https://www.skgeodesy.sk/geoportal-en/services).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_wms_featureinfo/service.svc/get",
            extra={"role": "Base map (150 layers) (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_ortofoto_wms/service.svc/get",
            extra={"role": "Orthophoto (3 layers) (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_dmr_wms/service.svc/get",
            extra={"role": "Elevation model (3 layers) (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_vyskopis_wms_featureinfo/service.svc/get",
            extra={"role": "Relief and elevation (7 layers) (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_povrch_wms_featureinfo/service.svc/get",
            extra={"role": "Surface (7 layers) (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_vegetacia_wms_featureinfo/service.svc/get",
            extra={"role": "Vegetation (15 layers) (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_vodstvo_wms_featureinfo/service.svc/get",
            extra={"role": "Hydrography (19 layers) (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_antropogenne_prvky_wms_featureinfo/service.svc/get",
            extra={"role": "Man-made features (56 layers) (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_administrativne_hranice_wms_featureinfo/service.svc/get",
            extra={
                "role": "Administrative boundaries (5 layers) (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_geograficke_nazvoslovie_wms/service.svc/get",
            extra={"role": "Geographical names (6 layers) (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_referencny_geodeticky_bod_wms_featureinfo/service.svc/get",
            extra={
                "role": "Geodetic reference points (20 layers) (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_letecko_navigacne_informacie_wms_featureinfo/service.svc/get",
            extra={
                "role": "Aeronautical information (2 layers) (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_wmts_sjtsk/service.svc/get",
            extra={"role": "Base map in S-JTSK (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://zbgisws.skgeodesy.sk/zbgis_ortofoto_wmts_sjtsk/service.svc/get",
            extra={"role": "Orthophoto in S-JTSK (WMTS)"},
        ),
    ],
)


CUZK_CZ = SourceConfig(
    key="cuzk_cz",
    display_name="ČÚZK - Czech land survey (Czechia)",
    country="Czechia",
    organisation="ČÚZK",
    gateways=[
        # Czech national land survey (checked live 2026-11-07). The ZTM and ZABAGED map
        # services tried returned HTTP 400 and are not seeded.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://ags.cuzk.cz/arcgis1/services/ORTOFOTO/MapServer/WMSServer",
            extra={"role": "Orthophoto (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://ags.cuzk.cz/arcgis1/rest/services/ORTOFOTO/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Orthophoto (WMTS)",
                "capabilities_url_is_already_static": "true",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://ags.cuzk.cz/arcgis2/services/dmr5g/ImageServer/WMSServer",
            extra={
                "role": "Elevation model DMR 5G with hillshade and aspect (WMS, 9 layers)",
                "service": "wms",
            },
        ),
    ],
)


GUGIK_PL = SourceConfig(
    key="gugik_pl",
    display_name="GUGiK - Polish geoportal (Poland)",
    country="Poland",
    organisation="GUGiK",
    gateways=[
        # The national geoportal (checked live 2026-11-07). The orthophoto WMS path and the
        # TOPO WMS tried returned 404 and 401 and are not seeded.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMTS/StandardResolution",
            extra={"role": "Orthophoto (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://mapy.geoportal.gov.pl/wss/service/PZGIK/NMT/GRID1/WMS/ShadedRelief",
            extra={
                "role": "Shaded relief from the terrain model (WMS)",
                "service": "wms",
            },
        ),
    ],
)


KTIMATOLOGIO_GR = SourceConfig(
    key="ktimatologio_gr",
    display_name="Ktimatologio - Hellenic Cadastre (Greece)",
    country="Greece",
    organisation="Ktimatologio",
    gateways=[
        # The Greek cadastre's open WMS, one BASEMAP layer (checked live 2026-11-07).
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.ktimanet.gr/wms/wmsopen/wmsserver.aspx",
            extra={"role": "Open base map (WMS)", "service": "wms"},
        ),
    ],
)


EXEA_BG = SourceConfig(
    key="exea_bg",
    display_name="ExEA - Environment Executive Agency (Bulgaria)",
    country="Bulgaria",
    organisation="ExEA",
    gateways=[
        # Answers over https; the survey recorded the http address, which resets the
        # connection.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://inspire.eea.government.bg/geoserver/inspire/ows",
            extra={"role": "INSPIRE environment layers (39 layers)", "service": "wms"},
        ),
    ],
)


CRAIG_FR = SourceConfig(
    key="craig_fr",
    display_name="CRAIG - Auvergne-Rhône-Alpes (France)",
    country="France",
    organisation="CRAIG",
    gateways=[
        # The Alpine regional geographic-information centre. Found through the metadata
        # records of the geOrchestra catalogue and checked live 2026-11-07. The survey only
        # recorded the portal (ids.craig.fr), whose /geoserver/ows address is a 404.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://tiles.craig.fr/mnt/service",
            extra={
                "role": "Elevation: relief, hillshade, colour, slope (WMS, 10 layers)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://tiles.craig.fr/adresse/ows",
            extra={
                "role": "Addresses and named places (WMS, 3 layers)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://tiles.craig.fr/pci/service",
            extra={"role": "Cadastral plan (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://ids.craig.fr/wxs/public/wms",
            extra={"role": "Open regional data (WMS, 154 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://ids.craig.fr/wxs/public/wfs",
            extra={"role": "Open regional data (WFS, 147 types)"},
        ),
    ],
)


ARAGON_ES = SourceConfig(
    key="aragon_es",
    display_name="IDEAragón - Aragón (Spain)",
    country="Spain",
    organisation="IDEAragón",
    gateways=[
        # Aragón (central Pyrenees) infrastructure of spatial data; the addresses come from
        # the service's own WMS page https://idearagon.aragon.es/en/wms.jsp (checked live
        # 2026-11-07). The ArcGIS-style address guessed by the survey notes is a 404.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://idearagon.aragon.es/AragonFoto",
            extra={
                "role": "Aerial and satellite imagery (WMS, 4 layers)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://idearagon.aragon.es/AragonReferencia",
            extra={"role": "Reference cartography (WMS, 3 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://idearagon.aragon.es/SIUa_WMS",
            extra={"role": "Land planning (WMS, 25 layers)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://idearagon.aragon.es/Visor2D",
            extra={"role": "Viewer layers (WMS, about 700 layers)", "service": "wms"},
        ),
    ],
)


STMK_AT = SourceConfig(
    key="stmk_at",
    display_name="Land Steiermark - open data (Austria)",
    country="Austria",
    organisation="Land Steiermark",
    gateways=[
        # One open-government layer, CC BY 4.0 per the state's own page; the state also
        # offers it as WMTS. No general index of Styrian services was found.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.stmk.gv.at/image/services/OGD_RDATA/FranziszeischerKataster/ImageServer/WMSServer",
            extra={
                "role": "Franziszeischer Kataster, historical cadastre (WMS)",
                "service": "wms",
            },
        ),
    ],
)


OOE_AT = SourceConfig(
    key="ooe_at",
    display_name="Land Oberösterreich - DORIS (Austria)",
    country="Austria",
    organisation="Land Oberösterreich",
    gateways=[
        # DORIS's INSPIRE view service (annex I to III themes), from the INSPIRE geoportal
        # record; no separate DORIS orthophoto WMS was found.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://ags.doris.at/arcgis/services/INSPIRE/MapServer/WMSServer",
            extra={"role": "INSPIRE view service (WMS, 30 layers)", "service": "wms"},
        ),
    ],
)


GENEVE_CH = SourceConfig(
    key="geneve_ch",
    display_name="Canton de Genève - SITG (Switzerland)",
    country="Switzerland",
    organisation="Canton de Genève",
    gateways=[
        # SITG orthophoto 2023. The older vector base-plan service tried (sitgags2) now
        # redirects to the canton's home page and the ORTHOPHOTOS_COLLECTION service returns
        # HTTP 499.
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://raster.sitg.ge.ch/arcgis/services/ORTHOPHOTOS_2023_EPSG2056/MapServer/WMSServer",
            extra={"role": "Orthophoto 2023 (WMS)", "service": "wms"},
        ),
    ],
)


# The Norwegian Polar Institute's own server (checked live 2026-12-28): Svalbard
# and Jan Mayen. Its sea-ice frequency WFS in polar projection comes from
# Geonorge's list (seed_geonorge.py) and is not repeated here. The folder
# Basisdata_Intern is left out: its name says it is internal. Two raster-only
# geology map services are left out too (no WMS, and no features to add).
# Licence not checked.
NPOLAR_NO = SourceConfig(
    key="npolar_no",
    display_name="Norsk Polarinstitutt - Svalbard and Jan Mayen (Norway)",
    country="Norway",
    organisation="Norsk Polarinstitutt",
    gateways=[
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_Svalbard_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Svalbard topographic base map, UTM 33 (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_Svalbard_WMTS_32633/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Svalbard topographic base map, WGS 84 UTM 33 (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_Svalbard_WMTS_3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Svalbard topographic base map, Web Mercator (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_JanMayen_WMTS_25829/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Jan Mayen topographic base map, UTM 29 (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_JanMayen_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Jan Mayen topographic base map, UTM 33 (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Basiskart_JanMayen_WMTS_3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Jan Mayen topographic base map, Web Mercator (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/FKB_Svalbard_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Svalbard detailed map (FKB), UTM 33 (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/FKB_Svalbard_WMTS_3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Svalbard detailed map (FKB), Web Mercator (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Ortofoto_Svalbard_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Svalbard orthophoto, UTM 33 (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Ortofoto_Svalbard_WMTS_3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Svalbard orthophoto, Web Mercator (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Ortofoto_Svalbard_Historisk_2008_2012_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Svalbard orthophoto 2008-2012, UTM 33 (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Satellitt_Svalbard_WMTS_25833/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Svalbard satellite image, UTM 33 (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Satellitt_Svalbard_WMTS_3857/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Svalbard satellite image, Web Mercator (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Basisdata/NP_Satellitt_JanMayen_WMTS_25829/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={"role": "Jan Mayen satellite image, UTM 29 (WMTS)"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/services/Basisdata/NP_Basiskart_Svalbard_WMS/MapServer/WMSServer",
            extra={"role": "Svalbard topographic base map (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/services/Basisdata/NP_Basiskart_JanMayen_WMS/MapServer/WMSServer",
            extra={"role": "Jan Mayen topographic base map (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/services/ArcticSDI/ArcticSDI_NO_SVA/MapServer/WMSServer",
            extra={"role": "Arctic SDI: Svalbard (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://geodata.npolar.no/arcgis/services/ArcticSDI/ArcticSDI_NO_JAN/MapServer/WMSServer",
            extra={"role": "Arctic SDI: Jan Mayen (WMS)", "service": "wms"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geodata.npolar.no/arcgis/services/Temadata/G_Geologi_DML/MapServer/WFSServer",
            extra={"role": "Geology (WFS)"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geodata.npolar.no/arcgis/services/Temadata/I_Isfrekvens_04_15_percent_EPSG25833/MapServer/WFSServer",
            extra={"role": "Sea ice frequency 4 and 15 percent, UTM 33 (WFS)"},
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://geodata.npolar.no/arcgis/services/Temadata/I_Isfrekvens_04_15_percent_EPSG3575/MapServer/WFSServer",
            extra={"role": "Sea ice frequency 4 and 15 percent, polar (WFS)"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Temadata/G_Geologi_DML/MapServer",
            extra={"role": "Geology"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Temadata/G_Geologi_Kartblad/MapServer",
            extra={"role": "Geological map sheets"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Temadata/G_Geologi_Svalbard_S250_S750/MapServer",
            extra={"role": "Geology 1:250 000 and 1:750 000"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Temadata/G_Geologi_Svalbard_S250_S750_EPSG3857/MapServer",
            extra={"role": "Geology 1:250 000 and 1:750 000, Web Mercator"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Temadata/G_Lithostratigraphic_Lexicon_of_Svalbard/MapServer",
            extra={"role": "Lithostratigraphic lexicon of Svalbard"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Temadata/I_Isfrekvens_04_15_percent_EPSG25833/MapServer",
            extra={"role": "Sea ice frequency 4 and 15 percent, UTM 33"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Temadata/I_Isfrekvens_04_15_percent_EPSG3575/MapServer",
            extra={"role": "Sea ice frequency 4 and 15 percent, polar"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Temadata/I_Isfrekvens_EPSG25833/MapServer",
            extra={"role": "Sea ice frequency, UTM 33"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Temadata/I_Isfrekvens_EPSG3575/MapServer",
            extra={"role": "Sea ice frequency, polar"},
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://geodata.npolar.no/arcgis/rest/services/Temadata/Transportation_Svalbard/MapServer",
            extra={"role": "Transport on Svalbard"},
        ),
    ],
)


# The Canadian and United States parts of the Arctic SDI's map, served by their
# own agencies (checked live 2026-12-28; the Arctic SDI geoportal and its
# combined tile map no longer answer).
NRCAN_CA = SourceConfig(
    key="nrcan_ca",
    display_name="Natural Resources Canada - Arctic SDI (Canada)",
    country="Canada",
    organisation="Natural Resources Canada",
    gateways=[
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://maps.geogratis.gc.ca/wms/arcticsdi_en",
            extra={
                "role": "Arctic SDI: Canada (WMS)",
                "service": "wms",
                # QGIS cannot work out the layers' extent in the projection
                # SIGate would pick by itself; NAD83 works.
                "crs": "EPSG:4269",
            },
        ),
    ],
)


USGS_US = SourceConfig(
    key="usgs_us",
    display_name="U.S. Geological Survey - Arctic SDI (United States)",
    country="United States",
    organisation="U.S. Geological Survey",
    gateways=[
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://partnerships.nationalmap.gov/arcgis/services/ArcticSDI_US/MapServer/WMSServer",
            extra={
                "role": "Arctic SDI: United States (WMS, draws only when zoomed in)",
                "service": "wms",
            },
        ),
    ],
)


# Greenland: Asiaq (Greenland Survey) runs NunaGIS, the country's map portal, on
# two public ArcGIS servers. These are the services the portal's own public items
# point at (checked live 2026-12-28; three empty address and place-name
# registers are left out). Asiaq's free geodata (town base maps, house numbers)
# may be used for any purpose with the credit line below; the other layers come
# from other authorities and their terms were not checked.
ASIAQ_TERMS = "https://www.asiaq.gl/wp-content/uploads/2026/04/DK_Vilkar_for_brug_af_Asiaqs_geodata.pdf"
ASIAQ_CREDIT = "Contains data from Asiaq, Greenland Survey"
ASIAQ_GL = SourceConfig(
    key="asiaq_gl",
    display_name="Asiaq - NunaGIS (Greenland)",
    country="Greenland",
    organisation="Asiaq",
    gateways=[
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://kort.nunagis.gl/server/rest/services/Hosted/greenland_merged/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Greenland background map (WMTS)",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://kort.nunagis.gl/server/rest/services/Hosted/Kystlinje_Tilelayer_Web_Mercator/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Coastline, Web Mercator (WMTS)",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://kort.nunagis.gl/server/services/Kortportal/Kortportal_Baggrundskort/MapServer/WMSServer",
            extra={
                "role": "Map portal background map (WMS, draws only when zoomed in)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://kort.nunagis.gl/server/services/Kortportal/Kortportal_Baggrundskort/MapServer/WFSServer",
            extra={
                "role": "Map portal background map (WFS)",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://kort.nunagis.gl/server/services/Lavvandskort/Lavvandskort/MapServer/WFSServer",
            extra={
                "role": "Shallow-water chart (WFS)",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://kort.nunagis.gl/server/services/Vandforsyning/Vandforsyning/MapServer/WFSServer",
            extra={
                "role": "Water supply (WFS)",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://kort.nunagis.gl/refserver/rest/services/AabentLand/Aabent_Land_kort/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Open land map (Aabent Land) (WMTS)",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://kort.nunagis.gl/refserver/services/AabentLand/Aabent_Land_kort/MapServer/WMSServer",
            extra={
                "role": "Open land map (Aabent Land) (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://kort.nunagis.gl/refserver/services/Kortportal/Kortportal_AdministrativeGraenser/MapServer/WMSServer",
            extra={
                "role": "Administrative boundaries (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://kort.nunagis.gl/refserver/services/Kortportal/Kortportal_BaggrundskortGraatoner/MapServer/WMSServer",
            extra={
                "role": "Background map, greyscale (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://kort.nunagis.gl/refserver/services/TekniskGrundkort/TekniskGrundkort_Daempet/MapServer/WMSServer",
            extra={
                "role": "Town base map, muted colours (WMS, street level only)",
                "service": "wms",
                "terms_url": ASIAQ_TERMS,
                "attribution": ASIAQ_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://kort.nunagis.gl/refserver/services/TekniskGrundkort/TekniskGrundkort_Daempet/MapServer/WFSServer",
            extra={
                "role": "Town base map, muted colours (WFS)",
                "terms_url": ASIAQ_TERMS,
                "attribution": ASIAQ_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://kort.nunagis.gl/refserver/services/TekniskGrundkort/TekniskGrundkort/MapServer/WMSServer",
            extra={
                "role": "Town base map (WMS, street level only)",
                "service": "wms",
                "terms_url": ASIAQ_TERMS,
                "attribution": ASIAQ_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://kort.nunagis.gl/refserver/services/TekniskGrundkort/TekniskGrundkort/MapServer/WFSServer",
            extra={
                "role": "Town base map (WFS)",
                "terms_url": ASIAQ_TERMS,
                "attribution": ASIAQ_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Asiaq_Data/GrundkortData_Husnummer_Bnummer/MapServer",
            extra={
                "role": "House and building numbers",
                "terms_url": ASIAQ_TERMS,
                "attribution": ASIAQ_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Asiaq_Data/Kloakker/MapServer",
            extra={
                "role": "Sewers",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Gr%C3%B8nland_og_andre_lande/MapServer",
            extra={
                "role": "Greenland and other countries",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Kortportal/Byer_og_bygder/MapServer",
            extra={
                "role": "Towns and settlements",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Kortportal/Kortportal_BaggrundkortTopografisk/MapServer",
            extra={
                "role": "Topographic background map",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Kortportal/Kortportal_Baggrundskort/MapServer",
            extra={
                "role": "Map portal background map",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Planportal/Kommuneplaner/MapServer",
            extra={
                "role": "Municipal plans",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Planportal/Planportal_EksplosiveStoffer/MapServer",
            extra={
                "role": "Planning: explosives storage",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Planportal/Planportal_Erhverv/MapServer",
            extra={
                "role": "Planning: business and industry",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Planportal/Planportal_Infrastruktur/MapServer",
            extra={
                "role": "Planning: infrastructure",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Planportal/Planportal_Kulturarv/MapServer",
            extra={
                "role": "Planning: cultural heritage",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/Planportal/Planportal_NaturMiljoe/MapServer",
            extra={
                "role": "Planning: nature and environment",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/TekniskGrundkort/TekniskGrundkort/MapServer",
            extra={
                "role": "Town base map",
                "terms_url": ASIAQ_TERMS,
                "attribution": ASIAQ_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/refserver/rest/services/TekniskGrundkort/TekniskGrundkort_Daempet/MapServer",
            extra={
                "role": "Town base map, muted colours",
                "terms_url": ASIAQ_TERMS,
                "attribution": ASIAQ_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/server/rest/services/Fikspunkter/Fikspunkter/MapServer",
            extra={
                "role": "Survey control points",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/server/rest/services/Hosted/Lokalitetsregister_gdb/FeatureServer",
            extra={
                "role": "Register of localities",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/server/rest/services/Hosted/Nunat_allat_1/FeatureServer",
            extra={
                "role": "Nunat allat",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/server/rest/services/Lavvandskort/Lavvandskort/MapServer",
            extra={
                "role": "Shallow-water chart",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/server/rest/services/Nunniffiit/Cultures/FeatureServer",
            extra={
                "role": "Ancient cultures sites",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/server/rest/services/Nunniffiit/Heritage_Acts_Public/FeatureServer",
            extra={
                "role": "Protected heritage areas",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/server/rest/services/Nunniffiit/Nunniffiit_Public/FeatureServer",
            extra={
                "role": "Heritage sites (Nunniffiit)",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/server/rest/services/Nunniffiit/UNESCO/MapServer",
            extra={
                "role": "UNESCO World Heritage areas",
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://kort.nunagis.gl/server/rest/services/Vandforsyning/Vandforsyning/MapServer",
            extra={
                "role": "Water supply",
            },
        ),
    ],
)


# The Faroe Islands: the Environment Agency's public services, the ones listed on
# foroyakort.fo/vevtaenastur (checked live 2026-12-28). Free for any use,
# commercial included, with the credit line below, the dataset's name and the date
# of download or "webservice".
FAROE_TERMS = "https://www.foroyakort.fo/um-foeroyakort/terms-and-conditions-in-english"
FAROE_CREDIT = "Data from the Faroese Environment Agency, Umhvørvisstovan"
UMHVORVISSTOVAN_FO = SourceConfig(
    key="umhvorvisstovan_fo",
    display_name="Umhvørvisstovan - Føroyakort (Faroe Islands)",
    country="Faroe Islands",
    organisation="Umhvørvisstovan",
    gateways=[
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/adressur/us_adr_husanr/MapServer/WMSServer",
            extra={
                "role": "Addresses (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/annad/us_flogmyndir/MapServer/WMSServer",
            extra={
                "role": "Aerial photo index (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/fixpunkt/us_fixpunktir/MapServer/WMSServer",
            extra={
                "role": "Survey control points (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/fyrisitingarlig_kort/us_bygdir/MapServer/WMSServer",
            extra={
                "role": "Villages (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/fyrisitingarlig_kort/us_kommunur/MapServer/WMSServer",
            extra={
                "role": "Municipalities (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/fyrisitingarlig_kort/us_markatalsbygdir/MapServer/WMSServer",
            extra={
                "role": "Land-register villages (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/fyrisitingarlig_kort/us_postnr/MapServer/WMSServer",
            extra={
                "role": "Postcode areas (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/gron_orka/us_jardhiti/MapServer/WMSServer",
            extra={
                "role": "Geothermal boreholes (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/haeddarkurvar/us_haeddarkurvar_2009_2m/MapServer/WMSServer",
            extra={
                "role": "2 m contour lines (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/rest/services/lendiskort/us_lendiskort/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Terrain background map (WMTS)",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/lendiskort/us_lendiskort/MapServer/WMSServer",
            extra={
                "role": "Terrain background map (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/matriklar/us_hagar/MapServer/WMSServer",
            extra={
                "role": "Outfields (hagar) (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/matriklar/us_matr/MapServer/WMSServer",
            extra={
                "role": "Cadastral parcels (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/rest/services/myndakort/myndakort_fotm/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Orthophoto (WMTS)",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/myndakort/myndakort_fotm/MapServer/WMSServer",
            extra={
                "role": "Orthophoto (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/oyggjar/us_oyggjar/MapServer/WMSServer",
            extra={
                "role": "Islands (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/stadarnovn/us_stadarnovn/MapServer/WMSServer",
            extra={
                "role": "Place names (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/rest/services/topo/topo_20/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
            extra={
                "role": "Topographic map 2025 (WMTS)",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/topo/topo_20/MapServer/WMSServer",
            extra={
                "role": "Topographic map 2025 (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://gis.us.fo/arcgis/services/vegir/us_vegir/MapServer/WMSServer",
            extra={
                "role": "Roads (WMS)",
                "service": "wms",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/adressur/us_adr_husanr/FeatureServer",
            extra={
                "role": "Addresses",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/annad/us_flogmyndir/MapServer",
            extra={
                "role": "Aerial photo index",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/bygningar/us_bygningar/FeatureServer",
            extra={
                "role": "Buildings",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/bygningar/us_bygningseindir/FeatureServer",
            extra={
                "role": "Building units",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/fixpunkt/us_fixpunktir/MapServer",
            extra={
                "role": "Survey control points",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/fyrisitingarlig_kort/us_bygdir/MapServer",
            extra={
                "role": "Villages",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/fyrisitingarlig_kort/us_kommunur/MapServer",
            extra={
                "role": "Municipalities",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/fyrisitingarlig_kort/us_markatalsbygdir/MapServer",
            extra={
                "role": "Land-register villages",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/fyrisitingarlig_kort/us_postnr/MapServer",
            extra={
                "role": "Postcode areas",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/gron_orka/us_jardhiti/FeatureServer",
            extra={
                "role": "Geothermal boreholes",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/haeddarkurvar/us_haeddarkurvar_2009_2m/MapServer",
            extra={
                "role": "2 m contour lines",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/matriklar/us_hagar/MapServer",
            extra={
                "role": "Outfields (hagar)",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/matriklar/us_matr/MapServer",
            extra={
                "role": "Cadastral parcels",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/oyggjar/us_oyggjar/MapServer",
            extra={
                "role": "Islands",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/stadarnovn/us_stadarnovn/MapServer",
            extra={
                "role": "Place names",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
        GatewayConfig(
            gateway_type="arcgis_rest",
            base_url="https://gis.us.fo/arcgis/rest/services/vegir/us_vegir/MapServer",
            extra={
                "role": "Roads",
                "terms_url": FAROE_TERMS,
                "attribution": FAROE_CREDIT,
            },
        ),
    ],
)


# Finland: the National Land Survey's open INSPIRE view and download services
# (checked live 2026-12-28; no key). The hydrography WFS is left out: QGIS cannot
# read its feature description. Its open WMTS, vector tiles and coverage services
# want an API key and are not listed. Terms not checked.
NLS_FI = SourceConfig(
    key="nls_fi",
    display_name="National Land Survey of Finland - INSPIRE (Finland)",
    country="Finland",
    organisation="National Land Survey of Finland",
    gateways=[
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://inspire-wms.maanmittauslaitos.fi/inspire-wms/AU/ows",
            extra={
                "role": "INSPIRE administrative units (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://inspire-wms.maanmittauslaitos.fi/inspire-wms/BU_MTK/ows",
            extra={
                "role": "INSPIRE buildings (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://inspire-wms.maanmittauslaitos.fi/inspire-wms/CP/ows",
            extra={
                "role": "INSPIRE cadastral parcels (WMS)",
                "service": "wms",
                "crs": "EPSG:3067",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://inspire-wms.maanmittauslaitos.fi/inspire-wms/GN/ows",
            extra={
                "role": "INSPIRE geographical names (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wmts_wms",
            base_url="https://inspire-wms.maanmittauslaitos.fi/inspire-wms/HY/ows",
            extra={
                "role": "INSPIRE hydrography (WMS)",
                "service": "wms",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/au/ows",
            extra={
                "role": "INSPIRE administrative units (WFS)",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/bu_mtk_point",
            extra={
                "role": "INSPIRE buildings, points (WFS)",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/bu_mtk_polygon",
            extra={
                "role": "INSPIRE buildings, areas (WFS)",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/cp/ows",
            extra={
                "role": "INSPIRE cadastral parcels (WFS)",
            },
        ),
        GatewayConfig(
            gateway_type="wfs",
            base_url="https://inspire-wfs.maanmittauslaitos.fi/inspire-wfs/gn",
            extra={
                "role": "INSPIRE geographical names (WFS)",
            },
        ),
    ],
)


def all_seed_sources():
    """Every bundled default source config. A function rather than a
    module-level list, so future seed data can be assembled conditionally
    without changing this module's public shape."""
    return [
        IGN_FRANCE,
        SWISSTOPO_CH,
        GEODIENSTE_CH,
        NORWAY_GEONORGE,
        BKG_DE,
        NETHERLANDS_PDOK,
        BASEMAP_AT,
        PIEMONTE_ARPA,
        INRAE_AVALANCHES,
        FVG_IT,
        NVE_NO,
        VDA_IT,
        REGIONE_PIEMONTE,
        TIROL_AT,
        SALZBURG_AT,
        GURS_SI,
        ARSO_SI,
        LDBV_BY,
        LFU_BY,
        BOLZANO_IT,
        ICGC_ES,
        SLF_CH,
        IGN_ES,
        ITACYL_ES,
        EUSKADI_ES,
        NAVARRA_ES,
        OAPN_ES,
        WIEN_AT,
        VORARLBERG_AT,
        TRENTINO_IT,
        LOMBARDIA_IT,
        VALAIS_CH,
        URI_CH,
        KARTVERKET_NO,
        LMI_IS,
        LECHNER_HU,
        IGM_EC,
        IGN_AR,
        IIAP_PE,
        IDECHILE_CL,
        ENERGIA_CL,
        AGKK_BG,
        ZBGIS_SK,
        CUZK_CZ,
        GUGIK_PL,
        KTIMATOLOGIO_GR,
        EXEA_BG,
        CRAIG_FR,
        ARAGON_ES,
        STMK_AT,
        OOE_AT,
        GENEVE_CH,
        NPOLAR_NO,
        NRCAN_CA,
        USGS_US,
        ASIAQ_GL,
        UMHVORVISSTOVAN_FO,
        NLS_FI,
    ] + geonorge_sources()  # Norway's WFS, ArcGIS REST and Atom services, generated
