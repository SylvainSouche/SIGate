"""
gateways.wcs - WCS gateway (Web Coverage Service, version 1.0.0).

A WCS serves coverages: rasters whose pixel values are data (elevation, wind
speed, land cover) rather than a picture. This gateway lists them, describes
one (native CRS, extent, pixel grid, bands, formats) and builds the
GetCoverage request that returns the pixels. Version 1.0.0 is used because
every server that offers WCS at all still answers it, the request is plain
key-value pairs, and QGIS's own provider defaults to it.

Pure Python, no Qt/QGIS. Namespace-agnostic like the WFS gateway: elements are
matched by local name.
"""

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Optional, Tuple

from .atom import http_get as _default_http_get
from .base import GatewayCapabilities, GatewayError
from .ogc_constants import (
    ELEM_EXCEPTION_REPORT,
    ELEM_EXCEPTION_TEXT,
    ELEM_SERVICE_EXCEPTION,
    ELEM_SERVICE_EXCEPTION_REPORT,
    PARAM_BBOX,
    PARAM_COVERAGE,
    PARAM_CRS,
    PARAM_FORMAT,
    PARAM_HEIGHT,
    PARAM_REQUEST,
    PARAM_RESPONSE_CRS,
    PARAM_SERVICE,
    PARAM_VERSION,
    PARAM_WIDTH,
    REQUEST_DESCRIBE_COVERAGE,
    REQUEST_GET_CAPABILITIES,
    REQUEST_GET_COVERAGE,
    SERVICE_WCS,
    WCS_VERSION_1_0_0,
)
from .wfs import wfs_build_url as _build_url

CAPABILITIES = GatewayCapabilities(
    supports_query=False,  # a coverage is cut by area, not filtered by attribute
    extent_flavor="coordinate",
    supports_locale=False,
    is_file_index=False,
)

# A GetCoverage reply is a whole raster: allow far more time than a listing.
COVERAGE_TIMEOUT = 300

ELEM_COVERAGE_BRIEF = "CoverageOfferingBrief"
ELEM_COVERAGE_OFFERING = "CoverageOffering"
ELEM_LONLAT_ENVELOPE = "lonLatEnvelope"
ELEM_ENVELOPE = "Envelope"
ELEM_GRID_ENVELOPE = "GridEnvelope"
ELEM_RECTIFIED_GRID = "RectifiedGrid"
ELEM_OFFSET_VECTOR = "offsetVector"
ELEM_POS = "pos"
ELEM_LOW = "low"
ELEM_HIGH = "high"
ELEM_REQUEST_RESPONSE_CRS = "requestResponseCRSs"
ELEM_RESPONSE_CRS = "responseCRSs"
ELEM_REQUEST_CRS = "requestCRSs"
ELEM_NATIVE_CRS = "nativeCRSs"
ELEM_FORMATS = "formats"
ELEM_SUPPORTED_FORMATS = "supportedFormats"
ELEM_AXIS_DESCRIPTION = "AxisDescription"
ELEM_SINGLE_VALUE = "singleValue"
ELEM_INTERPOLATION_METHOD = "interpolationMethod"
ELEM_KEYWORD = "keyword"
ELEM_DESCRIPTION = "description"
ELEM_LABEL = "label"
ELEM_NAME = "name"
ELEM_RANGE_SET = "RangeSet"
ATTR_NATIVE_FORMAT = "nativeFormat"
ATTR_SRS_NAME = "srsName"

# Preferred reply formats, in order: a raster that keeps its values and its
# georeferencing comes first.
PREFERRED_FORMATS = ("GeoTIFF", "image/tiff", "GTiff", "TIFF")

# What a client usually wants to write the reply to.
FORMAT_EXTENSIONS = (
    ("tif", "tif"),
    ("png", "png"),
    ("jp", "jpg"),
    ("gif", "gif"),
    ("netcdf", "nc"),
    ("hdf", "hdf"),
    ("ascii", "asc"),
    ("aaigrid", "asc"),
)


class WcsServerException(GatewayError):
    """Raised when a WCS reply is an exception report (an unknown coverage, a CRS or format the coverage does not offer, a request too large) rather than raster data."""


class WcsRequestError(GatewayError):
    """Raised when a GetCoverage request cannot be built from what the caller gave (a bbox with no CRS, a missing size...)."""


@dataclass(frozen=True)
class WcsCoverageInfo:
    """One coverage of a service's capabilities document."""

    name: str  # what GetCoverage asks for, e.g. "LMI_raster:ISL_air-density_50m_3057"
    title: str
    description: str = ""
    bbox_wgs84: Optional[Tuple[float, float, float, float]] = (
        None  # min lon, min lat, max lon, max lat
    )
    keywords: Tuple[str, ...] = ()


@dataclass(frozen=True)
class WcsCoverageDescription:
    """What DescribeCoverage says about one coverage."""

    name: str
    title: str
    description: str = ""
    native_crs: str = ""  # the CRS of its pixel grid, e.g. "EPSG:3057"
    crs: Tuple[str, ...] = ()  # the CRSes a request may use (first = native when known)
    bbox: Optional[Tuple[float, float, float, float]] = (
        None  # min x, min y, max x, max y, in native_crs
    )
    width: Optional[int] = None  # pixels of the whole coverage
    height: Optional[int] = None
    resolution: Optional[Tuple[float, float]] = (
        None  # x, y size of a pixel, in native_crs units
    )
    bands: Tuple[str, ...] = ()  # the names of the values on the band axis
    formats: Tuple[str, ...] = ()
    native_format: str = ""
    interpolations: Tuple[str, ...] = ()
    bbox_wgs84: Optional[Tuple[float, float, float, float]] = None
    extra: dict = field(default_factory=dict)


def _local(tag):
    return tag.split("}")[-1]


def _text(el):
    return (el.text or "").strip() if el is not None else ""


def _floats(text):
    return [float(v) for v in text.split()]


def _first(el, local):
    for child in el.iter():
        if _local(child.tag) == local:
            return child
    return None


def _all(el, local):
    return [c for c in el.iter() if _local(c.tag) == local]


def _check_for_exception_report(raw):
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return
    if _local(root.tag) in (ELEM_EXCEPTION_REPORT, ELEM_SERVICE_EXCEPTION_REPORT):
        texts = [
            _text(el)
            for el in root.iter()
            if _local(el.tag) in (ELEM_EXCEPTION_TEXT, ELEM_SERVICE_EXCEPTION)
        ]
        raise WcsServerException(
            "; ".join(t for t in texts if t)
            or "the server returned an exception with no readable text"
        )


def _lonlat_bbox(el):
    envelope = _first(el, ELEM_LONLAT_ENVELOPE)
    if envelope is None:
        return None
    pos = [_floats(_text(p)) for p in _all(envelope, ELEM_POS)]
    if len(pos) < 2 or len(pos[0]) < 2 or len(pos[1]) < 2:
        return None
    return (pos[0][0], pos[0][1], pos[1][0], pos[1][1])


def wcs_build_url(base_url, request, params=None):
    """A WCS 1.0.0 KVP request on `base_url` (which may already carry a query string)."""
    query = {
        PARAM_SERVICE: SERVICE_WCS,
        PARAM_VERSION: WCS_VERSION_1_0_0,
        PARAM_REQUEST: request,
    }
    query.update(params or {})
    return _build_url(base_url, query)


def wcs_get_capabilities(base_url, fetch=None):
    """Fetches WCS GetCapabilities. Returns [WcsCoverageInfo, ...] in the order the service lists them."""
    fetch = fetch or _default_http_get
    raw = fetch(wcs_build_url(base_url, REQUEST_GET_CAPABILITIES))
    _check_for_exception_report(raw)
    root = ET.fromstring(raw)
    out = []
    for brief in _all(root, ELEM_COVERAGE_BRIEF):
        name = _text(next((c for c in brief if _local(c.tag) == ELEM_NAME), None))
        if not name:
            continue
        label = _text(next((c for c in brief if _local(c.tag) == ELEM_LABEL), None))
        description = _text(
            next((c for c in brief if _local(c.tag) == ELEM_DESCRIPTION), None)
        )
        out.append(
            WcsCoverageInfo(
                name=name,
                title=label or name,
                description=description,
                bbox_wgs84=_lonlat_bbox(brief),
                keywords=tuple(_text(k) for k in _all(brief, ELEM_KEYWORD) if _text(k)),
            )
        )
    return out


def _crs_list(offering):
    values = []
    for local in (ELEM_REQUEST_RESPONSE_CRS, ELEM_REQUEST_CRS, ELEM_RESPONSE_CRS):
        values += [_text(e) for e in _all(offering, local)]
    return tuple(dict.fromkeys(v for v in values if v))


def wcs_describe_coverage(base_url, name, fetch=None):
    """Fetches DescribeCoverage for one coverage and returns a WcsCoverageDescription. Raises WcsServerException when the service rejects the name."""
    fetch = fetch or _default_http_get
    raw = fetch(
        wcs_build_url(base_url, REQUEST_DESCRIBE_COVERAGE, {PARAM_COVERAGE: name})
    )
    _check_for_exception_report(raw)
    root = ET.fromstring(raw)
    offering = _first(root, ELEM_COVERAGE_OFFERING)
    if offering is None:
        raise WcsServerException(f"{name!r}: the service sent no coverage description")
    title = _text(next((c for c in offering if _local(c.tag) == ELEM_LABEL), None))
    description = _text(
        next((c for c in offering if _local(c.tag) == ELEM_DESCRIPTION), None)
    )
    real_name = (
        _text(next((c for c in offering if _local(c.tag) == ELEM_NAME), None)) or name
    )

    bbox = native_crs = None
    width = height = None
    resolution = None
    envelope = _first(offering, ELEM_ENVELOPE)
    if envelope is not None:
        pos = [_floats(_text(p)) for p in _all(envelope, ELEM_POS)]
        if len(pos) >= 2 and len(pos[0]) >= 2 and len(pos[1]) >= 2:
            bbox = (pos[0][0], pos[0][1], pos[1][0], pos[1][1])
        native_crs = envelope.get(ATTR_SRS_NAME) or None
    grid = _first(offering, ELEM_RECTIFIED_GRID)
    if grid is not None:
        native_crs = native_crs or grid.get(ATTR_SRS_NAME) or None
        low = _first(grid, ELEM_LOW)
        high = _first(grid, ELEM_HIGH)
        if low is not None and high is not None:
            lo, hi = _floats(_text(low)), _floats(_text(high))
            if len(lo) >= 2 and len(hi) >= 2:
                width, height = int(hi[0] - lo[0]) + 1, int(hi[1] - lo[1]) + 1
        offsets = [_floats(_text(o)) for o in _all(grid, ELEM_OFFSET_VECTOR)]
        if len(offsets) >= 2 and len(offsets[0]) >= 2 and len(offsets[1]) >= 2:
            resolution = (abs(offsets[0][0]), abs(offsets[1][1]))
    crs = _crs_list(offering)
    native_declared = _text(_first(offering, ELEM_NATIVE_CRS))
    native_crs = native_declared or native_crs or (crs[0] if crs else "")
    if native_crs and native_crs in crs:
        crs = (native_crs,) + tuple(c for c in crs if c != native_crs)
    elif native_crs and not crs:
        crs = (native_crs,)
    formats_el = _first(offering, ELEM_SUPPORTED_FORMATS)
    formats = tuple(
        dict.fromkeys(
            _text(f)
            for f in (_all(formats_el, ELEM_FORMATS) if formats_el is not None else [])
            if _text(f)
        )
    )
    bands = ()
    range_set = _first(offering, ELEM_RANGE_SET)
    if range_set is not None:
        bands = tuple(
            _text(v)
            for axis in _all(range_set, ELEM_AXIS_DESCRIPTION)
            for v in _all(axis, ELEM_SINGLE_VALUE)
            if _text(v)
        )
    return WcsCoverageDescription(
        name=real_name,
        title=title or real_name,
        description=description,
        native_crs=native_crs,
        crs=crs,
        bbox=bbox,
        width=width,
        height=height,
        resolution=resolution,
        bands=bands,
        formats=formats,
        native_format=(formats_el.get(ATTR_NATIVE_FORMAT) or "")
        if formats_el is not None
        else "",
        interpolations=tuple(
            _text(i) for i in _all(offering, ELEM_INTERPOLATION_METHOD) if _text(i)
        ),
        bbox_wgs84=_lonlat_bbox(offering),
    )


def choose_format(formats, wanted=None):
    """The reply format to ask for: `wanted` when the coverage offers it (compared without case), else the first of PREFERRED_FORMATS it offers, else its first format. Raises WcsRequestError when `wanted` is not offered, or the coverage offers nothing."""
    formats = list(formats)
    if wanted:
        for f in formats:
            if f.lower() == wanted.lower():
                return f
        raise WcsRequestError(
            f"the coverage does not offer the format {wanted!r}; it offers: {', '.join(formats) or 'nothing'}"
        )
    for preferred in PREFERRED_FORMATS:
        for f in formats:
            if f.lower() == preferred.lower():
                return f
    if formats:
        return formats[0]
    raise WcsRequestError("the coverage lists no format to ask for")


def file_extension(fmt):
    """The file extension (without dot) that fits a reply format, 'bin' when unknown."""
    lowered = (fmt or "").lower()
    for marker, extension in FORMAT_EXTENSIONS:
        if marker in lowered:
            return extension
    return "bin"


def wcs_build_getcoverage_url(
    base_url,
    name,
    crs,
    bbox,
    width,
    height,
    fmt,
    response_crs=None,
):
    """The GetCoverage URL for `name` cut to `bbox` (min x, min y, max x, max y, in `crs`) and resampled to width x height pixels."""
    if not crs:
        raise WcsRequestError("a CRS is needed to say what the bbox is expressed in")
    if not bbox or len(bbox) != 4 or not (bbox[0] < bbox[2] and bbox[1] < bbox[3]):
        raise WcsRequestError(
            "bbox must be (min x, min y, max x, max y) with min < max"
        )
    if not (width and height and width > 0 and height > 0):
        raise WcsRequestError("width and height (pixels) must both be positive")
    params = {
        PARAM_COVERAGE: name,
        PARAM_CRS: crs,
        PARAM_BBOX: ",".join(repr(float(v)) for v in bbox),
        PARAM_WIDTH: int(width),
        PARAM_HEIGHT: int(height),
        PARAM_FORMAT: fmt,
    }
    if response_crs:
        params[PARAM_RESPONSE_CRS] = response_crs
    return wcs_build_url(base_url, REQUEST_GET_COVERAGE, params)


def wcs_get_coverage(url, fetch=None):
    """Runs a GetCoverage URL and returns the raster bytes. Raises WcsServerException when the reply is an exception report."""
    if fetch is None:

        def fetch(u):
            return _default_http_get(u, timeout=COVERAGE_TIMEOUT)

    raw = fetch(url)
    if raw[:1] == b"<" or raw[:5] == b"<?xml":
        _check_for_exception_report(raw)
    return raw
