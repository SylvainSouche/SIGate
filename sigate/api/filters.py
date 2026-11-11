"""
api.filters - the filter-expression tokens SIGate offers on top of the
server's own filter language, resolved without Qt or QGIS.

A user types $geom and @map_extent; the controller replaces them with the
layer's geometry field and the current map extent (a WKT polygon its caller
supplies) before the filter reaches the server (CQL) or QGIS's own provider
(a QGIS expression).

# @impl 0f87-6af0-cebb-e0c5
"""

import re
from typing import Optional

GEOM_TOKEN = "$geom"
MAP_EXTENT_TOKEN = "@map_extent"

# Maps common SQL/PostGIS-style "ST_"-prefixed spatial predicate names
# to CQL_FILTER's own bare names - added after a *second* real reported
# 400 Bad Request from this exact class of mistake ("st_intersect(...)"),
# following the first one ("ST_Within(...)") that DEFAULT_SPATIAL_FUNCTIONS'
# own autocomplete list above was meant to steer people away from.
# Autocomplete hints alone didn't stop a second person from typing a
# SQL-style name anyway - most people reaching for spatial-filter syntax
# already know PostGIS's ST_-prefixed names from elsewhere and reach for
# them out of habit, so normalizing the mistake at the point of use,
# not just hinting away from it at the point of typing, is the fix that
# actually holds. Restricted to exactly the predicate names this module
# already confirms real (DEFAULT_SPATIAL_FUNCTIONS above) - not
# extended with additional PostGIS names (e.g. ST_Crosses, ST_Equals)
# that haven't been independently confirmed as real CQL_FILTER
# functions for this project's actual sources.
_ST_PREFIXED_ALIASES = {
    "st_within": "WITHIN",
    "st_intersects": "INTERSECTS",
    "st_intersect": "INTERSECTS",  # not a real PostGIS name itself, but an easy, unambiguous typo of st_intersects
    "st_contains": "CONTAINS",
    "st_dwithin": "DWITHIN",
    "st_overlaps": "OVERLAPS",
    "st_touches": "TOUCHES",
    "st_disjoint": "DISJOINT",
}
_ST_PREFIXED_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in _ST_PREFIXED_ALIASES) + r")\s*\(",
    re.IGNORECASE,
)


def normalize_spatial_function_names(expression_text: str) -> str:
    """Rewrites common SQL/PostGIS-style ST_-prefixed spatial predicate
    names (ST_Intersects, st_within, ...) to CQL_FILTER's own bare names
    (INTERSECTS, WITHIN, ...) - see _ST_PREFIXED_ALIASES's own comment
    above for why this exists as an active rewrite rather than only an
    autocomplete hint. Matches case-insensitively (SQL conventionally
    isn't case-sensitive for function names) and only where the name is
    immediately followed by an opening parenthesis (a real function
    call), so this won't misfire mid-identifier (e.g.
    "field_st_intersects_something") the way a bare substring match
    would. Not a real CQL/ECQL tokenizer, though: a quoted string
    literal value that happens to itself contain e.g. "st_intersect("
    would still be rewritten, since this only looks at surrounding
    characters, not string-literal context. Accepted as a real but
    vanishingly unlikely edge case for what this expression language is
    actually used for, rather than justifying a full parser for it."""

    def _replace(match: "re.Match") -> str:
        alias = match.group(1).lower()
        return _ST_PREFIXED_ALIASES[alias] + "("

    return _ST_PREFIXED_PATTERN.sub(_replace, expression_text)


def substitute_tokens(
    expression_text: str, geometry_field_name: str, map_extent_wkt: Optional[str]
) -> str:
    """Prepares a raw, user-typed expression for actual use: replaces
    the two special literal tokens with real values (plain text
    substitution, not real QGIS expression evaluation), and normalizes
    any SQL/PostGIS-style ST_-prefixed spatial predicate name to
    CQL_FILTER's own bare form (see normalize_spatial_function_names).
    Applied at the point an expression is actually used (sent as a
    query, or handed to QGIS's native WFS provider), not stored
    pre-substituted, so the editor always displays what the user
    actually typed.

    map_extent_wkt is substituted unquoted - confirmed, after the same
    real reported failure that fixed DEFAULT_SPATIAL_FUNCTIONS above,
    that CQL's own spatial predicate functions take a bare geometry
    literal directly (WITHIN(geom, POLYGON((...))), not a quoted string
    (WITHIN(geom, 'POLYGON((...))') was a real, confirmed 400 Bad
    Request - CQL's parser expects a geometry there, not a string, and a
    quoted value is the wrong type entirely, not just wrong syntax)."""
    result = expression_text.replace(GEOM_TOKEN, geometry_field_name)
    if map_extent_wkt is not None:
        result = result.replace(MAP_EXTENT_TOKEN, map_extent_wkt)
    return normalize_spatial_function_names(result)


def substitute_tokens_for_qgis(
    expression_text: str, map_extent_wkt: Optional[str]
) -> str:
    """The counterpart of substitute_tokens for the "Add to map" path,
    where the filter is handed to QGIS's own native WFS provider, which
    parses a QGIS *expression*, not CQL.

    Confirmed live against IGN's LiDAR HD metadata layer: given SIGate's
    CQL text (WITHIN(geom, POLYGON((...)))) the provider silently drops
    the filter and loads every feature, with no error; given the same
    predicate as a QGIS expression it returns exactly what the server's
    own CQL query does (102 features WITHIN, 151 INTERSECTS for the same
    extent). So here $geom becomes $geometry (QGIS's geometry reference,
    not a server-side field name) and @map_extent becomes
    geom_from_wkt('...') - a function call over a quoted string, where
    CQL wants a bare literal. The spatial function names themselves
    (within, intersects, contains, ...) are identical in both languages;
    ST_-prefixed aliases are normalized the same way. map_extent_wkt must
    be in the layer's CRS with QGIS's own x,y order - not the
    authority-order swap the CQL path applies for geographic CRSes."""
    result = expression_text.replace(GEOM_TOKEN, "$geometry")
    if map_extent_wkt is not None:
        result = result.replace(MAP_EXTENT_TOKEN, f"geom_from_wkt('{map_extent_wkt}')")
    return normalize_spatial_function_names(result)
