"""
api.uris - the connection strings QGIS's own data providers take, built
without QGIS.

QGIS writes these with QgsDataSourceUri: parameters sorted by name, each as
key='value' with backslash and quote escaped, and, for ArcGIS, the filter as
a trailing sql=... . These builders produce the same text (the test suite
compares them with QgsDataSourceUri whenever QGIS is available), so a script
or another plugin can build a layer's source with no QGIS import at all.

# @impl 0f87-6af0-cebb-e0c5
"""

from typing import Dict, Optional

WFS_PROVIDER_KEY = "WFS"  # upper case, unlike the WMS provider's "wms"
WMS_PROVIDER_KEY = "wms"
ARCGIS_FEATURE_PROVIDER_KEY = "arcgisfeatureserver"
WCS_PROVIDER_KEY = "wcs"

WFS_DEFAULT_VERSION = "2.0.0"


def _quote(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _join(params: Dict[str, str]) -> str:
    return "".join(f" {key}={_quote(params[key])}" for key in sorted(params))


def wfs_uri(
    base_url: str,
    typename: str,
    srsname: Optional[str] = None,
    filter_expression: Optional[str] = None,
    restrict_to_bbox: bool = True,
    version: str = WFS_DEFAULT_VERSION,
) -> str:
    """Connection string for QGIS's native WFS provider.

    Raises ValueError for an empty base_url or typename: either would give a
    string the provider cannot use, with no clear error at the point it is
    built."""
    if not base_url or not typename:
        raise ValueError("base_url and typename must both be non-empty")
    params = {
        "url": base_url,
        "typename": typename,
        "version": version,
        "pagingEnabled": "true",
        "restrictToRequestBBOX": "1" if restrict_to_bbox else "0",
    }
    if srsname:
        params["srsname"] = srsname
    if filter_expression:
        params["filter"] = filter_expression
    return _join(params)


def wcs_uri(base_url: str, identifier: str) -> str:
    """Connection string for QGIS's native WCS provider: the service address and the coverage identifier.

    Raises ValueError for an empty base_url or identifier. The string follows the form QGIS writes for a WCS layer in a project; opening it in a running QGIS has not been checked by this project's tests (see docs/api.md)."""
    if not base_url or not identifier:
        raise ValueError("base_url and identifier must both be non-empty")
    return _join({"dpiMode": "7", "identifier": identifier, "url": base_url})


def arcgis_feature_uri(
    layer_url: str, epsg: Optional[str] = None, where: Optional[str] = None
) -> str:
    """Connection string for QGIS's native ArcGIS FeatureServer provider.
    The layer's own CRS is stated rather than left to the provider to guess;
    the filter goes in sql= (see the ArcGIS widget's notes)."""
    params = {"url": layer_url}
    if epsg:
        params["crs"] = epsg
    text = _join(params)
    if where:
        text += f" sql={where}"
    return text
