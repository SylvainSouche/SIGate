"""
api.rows - the pure logic around the rows a feature query returns: which
column is a download link, which is the geometry or the identifier, how to
turn rows into download items. No Qt, no QGIS. Moved here from the WFS
widget so the API, the command line and the widgets share one copy; the
widget re-imports these names.

# @impl 0f87-6af0-cebb-e0c5
"""

from typing import List, Optional, Sequence
from urllib.parse import parse_qs, unquote, urlparse

from ..download import pipeline

# URI schemes the download pipeline can fetch (urllib over HTTP/S);
# a column is only treated as a download link if its values use one.
_DOWNLOAD_SCHEMES = ("http", "https")
_FILENAME_FIELD_NAMES = ("name_download", "filename", "name")
_MD5_FIELD_NAMES = ("md5", "checksum", "checksum_md5", "hash_md5")
_GEOMETRY_FIELD_NAMES = ("wkt_geom", "geometrie", "geom", "geometry", "the_geom")
# Checked (case-insensitively, in order) when a row-selection-based
# "Add to map" needs to restrict the added layer to exactly the
# selected rows.
#
# Real, confirmed bug this order fixes: "fid" was checked first on the
# assumption that GeoServer's CSV output consistently carrying a "FID"
# column made it a reliable identifier - it does carry one, but that
# column is a synthetic pseudo-property (the raw GML feature id,
# automatically prepended to CSV output regardless of the feature
# type's own real schema), not necessarily a real, CQL_FILTER-
# filterable attribute at all. A real reported failure confirmed this
# directly: "Illegal property name: BDTOPO_V3:FID for feature type
# BDTOPO_V3:itineraire_autre" - CQL_FILTER operates on real schema
# attributes only, and this feature type's own real schema (confirmed
# via a live DescribeFeatureType fetch) has no "FID" attribute at all.
# "cleabs" ("clé absolue") is checked first instead - IGN's own real,
# confirmed cross-product unique identifier convention, present as an
# actual schema attribute across the whole BD TOPO family (confirmed
# directly in that same real schema - the very first field listed).
_ID_FIELD_NAMES = ("cleabs", "fid", "gml_id", "id", "objectid")


def is_download_uri(value) -> bool:
    """True when `value` is, as a whole, one URI with a scheme the
    downloader supports (_DOWNLOAD_SCHEMES) - no surrounding text, no
    whitespace. A JSON metadata blob, a plain id, an email address or a
    relative path is not."""
    if not isinstance(value, str) or not value or any(c.isspace() for c in value):
        return False
    parsed = urlparse(value)
    return parsed.scheme.lower() in _DOWNLOAD_SCHEMES and bool(parsed.netloc)


def url_fields_for(row: dict) -> List[str]:
    """Every download-link field in a queried feature row, in column
    order - empty for a plain vector-layer-use feature type. Decided by
    the *values*, not the column names: a field qualifies when its value
    is a URI with a supported scheme (is_download_uri). WFS schemas
    declare such columns as plain xsd:string, so neither the type nor
    the name (IGN's LiDAR HD metadata layer: url_mnt, url_mns, url_mnh,
    url_npl; the retired ":dalle" layers: url) is a dependable signal,
    while the content is. Caveat: a layer whose only link column points
    to documentation rather than data would also qualify - the user
    chose to download."""
    return [key for key, value in row.items() if is_download_uri(value)]


def url_field_for(row: dict) -> Optional[str]:
    """The first download-link field of a row, or None - see
    url_fields_for for every one."""
    fields = url_fields_for(row)
    return fields[0] if fields else None


def product_label_for(field: str) -> str:
    """A short display label for a download-link field: "url_mnt" ->
    "MNT"; a plain "url" stays "url"."""
    lowered = field.lower()
    if lowered.startswith("url_"):
        return field[4:].upper()
    if lowered.endswith("_url"):
        return field[:-4].upper()
    return field


def filename_from_url(href: str) -> str:
    """The file name a download link delivers. A WMS GetMap link (IGN's
    LiDAR HD raster links) names its file in a FILENAME query parameter,
    and its path's last segment is just the service name; otherwise the
    path's last segment, without any query string."""
    parsed = urlparse(href)
    for key, values in parse_qs(parsed.query).items():
        if key.upper() == "FILENAME" and values and values[0]:
            return values[0]
    return unquote(parsed.path.rsplit("/", 1)[-1]) or "download"


def filename_for(row: dict) -> Optional[str]:
    """The file name a feature row declares for its download (from a name-like column), or None."""
    for key in _FILENAME_FIELD_NAMES:
        if row.get(key):
            return row[key]
    return None


def md5_field_for(row: dict) -> Optional[str]:
    """The name of an md5-checksum-like field in a queried feature row,
    or None if it doesn't have one - most WFS file-index feature types
    won't; if one exists, it's used to actually verify a download's
    integrity rather than skipping that check entirely."""
    for key in row:
        if key.lower() in _MD5_FIELD_NAMES:
            return key
    return None


def guess_geometry_field(fieldnames) -> str:
    """Guesses which field is the geometry column, checked against real
    column names confirmed across different IGN WFS products this
    project has actually used - GeoServer's own CSV output has
    consistently used "wkt_geom" (LiDAR HD and similar); IGN's
    BDTOPO_V3 family (region, departement, epci, commune,
    parc_reserve, itineraire_autre, and others - confirmed via a real
    working IGN query using it, and via a real reported 400 error
    ("Illegal property name: geom") from this project's own old
    fallback guessing wrong for exactly this family) uses "geometrie"
    instead. Falls back to a plain, unconfirmed default ("geom") if
    none of these match - a real, known-imperfect trade-off: this
    function has no visibility into the feature type's actual schema
    (no DescribeFeatureType parsing exists in this project yet), and
    when the guess is wrong, the failure only surfaces as a real HTTP
    400 from the server, worded as "Illegal property name: <guess>"
    (see gateways.atom's own http_get, which now at least surfaces
    that real message rather than a generic status line) - not
    something this function can detect or warn about itself."""
    lowered = {name.lower(): name for name in fieldnames}
    for candidate in _GEOMETRY_FIELD_NAMES:
        if candidate in lowered:
            return lowered[candidate]
    return "geom"


def guess_id_field(fieldnames) -> Optional[str]:
    """Guesses which field is a reliable per-feature identifier, checked
    against _ID_FIELD_NAMES - best-effort, same convention as
    guess_geometry_field. Returns None (rather than a wrong-but-plausible
    guess) if nothing matches, since restricting "Add to map" to the
    wrong field would silently add the wrong features rather than fail
    loudly - the caller is expected to fall back to the whole-filter add
    and say why, not guess further.

    Still a guess, not the authoritative fix _current_geometry_field now
    has via DescribeFeatureType - a feature type with neither "cleabs"
    nor any of the other real candidates as an actual schema attribute,
    but that still carries a synthetic CSV "fid"/"id" pseudo-column,
    could hit the same class of failure this reordering just fixed for
    BDTOPO_V3, just for a different type. Not yet worth the added
    complexity of validating this guess against the same
    DescribeFeatureType schema already being fetched for the geometry
    field - flagged here as a real, known, deliberately-deferred gap,
    not a silently-accepted one."""
    lowered = {name.lower(): name for name in fieldnames}
    for candidate in _ID_FIELD_NAMES:
        if candidate in lowered:
            return lowered[candidate]
    return None


def build_id_list_filter(id_field: str, rows) -> str:
    """Builds a SQLite/CQL-compatible "field IN (...)" expression
    restricting to exactly the given rows' own values for id_field -
    quoted and escaped the same way manually-inserted values from the
    Values list already are (ui.expression_builder's own convention)."""
    quoted = [
        "'{}'".format(str(row.get(id_field, "")).replace("'", "''")) for row in rows
    ]
    return f"{id_field} IN ({', '.join(quoted)})"


def build_download_items_from_rows(
    rows: List[dict],
    source_display_name: str,
    layer_name: Optional[str] = None,
    fields: Optional[Sequence[str]] = None,
) -> List[pipeline.DownloadItem]:
    """Resolves query result rows carrying a url-like field into
    DownloadItems, skipping any row that doesn't have one. Each item's
    subdirectory is precomputed (source/category/layer) so a download
    batch doesn't land flatly in central_repo regardless of where it
    came from - see download.pipeline.build_download_subdirectory for
    what each segment actually means.

    fields, when given, restricts a row to those download-link fields
    (the products the user picked); otherwise a row's first link is used.
    A row with several links yields one item per chosen link, each named
    from its own URL (the row's "name_download"-style column describes
    only a single file, so it is used only for a one-link row)."""
    items = []
    for row in rows:
        row_fields = url_fields_for(row)
        chosen = (
            [f for f in row_fields if f in fields]
            if fields is not None
            else row_fields[:1]
        )
        for field in chosen:
            href = row.get(field)
            if not href:
                continue
            single_link = len(row_fields) == 1
            filename = (single_link and filename_for(row)) or filename_from_url(href)
            subdirectory = pipeline.build_download_subdirectory(
                source_display_name, filename, layer_name=layer_name
            )
            md5_field = md5_field_for(row)
            expected_md5 = row.get(md5_field) if md5_field and single_link else None
            items.append(
                pipeline.DownloadItem(
                    url=href,
                    filename=filename,
                    subdirectory=subdirectory,
                    expected_md5=expected_md5 or None,
                    product=None if single_link else product_label_for(field),
                )
            )
    return items
