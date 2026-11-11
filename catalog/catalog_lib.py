"""
catalog_lib - parsers and discovery helpers behind catalog/build_catalog.py.

Reads service descriptions (OGC capabilities documents, ArcGIS REST JSON, Atom
feeds), never data. Pure standard library; the only plugin code used is the
HTTP helper and the seed.

# @impl 0f87-6aef-0ac0-b546
"""

import gzip
import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable, Dict, List, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def children(el, name: str):
    return [c for c in el if local(c.tag) == name]


def child(el, name: str):
    for c in el:
        if local(c.tag) == name:
            return c
    return None


def text_of(el, name: str) -> str:
    c = child(el, name) if el is not None else None
    return (c.text or "").strip() if c is not None and c.text else ""


def deep_text(el, name: str) -> str:
    """First descendant text by local name."""
    if el is None:
        return ""
    for c in el.iter():
        if local(c.tag) == name and c.text and c.text.strip():
            return c.text.strip()
    return ""


def keywords_of(el) -> str:
    out = []
    if el is None:
        return ""
    for k in el.iter():
        if local(k.tag).lower() == "keyword" and k.text and k.text.strip():
            out.append(k.text.strip())
    return "; ".join(dict.fromkeys(out))


def href_of(el) -> str:
    if el is None:
        return ""
    for k, v in el.attrib.items():
        if local(k) == "href" and v:
            return v
    for c in el.iter():
        for k, v in c.attrib.items():
            if local(k) == "href" and v:
                return v
    return (el.text or "").strip()


def lang_of(el) -> str:
    """xml:lang / lang attribute of the element, if the service states one."""
    if el is None:
        return ""
    for k, v in el.attrib.items():
        if local(k) == "lang" and v:
            return v.strip()
    return ""


def compact(d: Dict) -> Dict:
    """Drop empty values so the stored JSON stays small."""
    return {k: v for k, v in d.items() if v not in ("", None, [], {})}


LAYER_COLUMNS = (
    "service_id,name,title,abstract,keywords,path,crs,crs_count,bbox,queryable,"
    "styles,metadata_url,props"
)


def layer_row(service_id, layer: Dict) -> tuple:
    """The values of one layer row, in LAYER_COLUMNS order: the same row for
    the catalog database and for the crawler's."""
    return (
        service_id,
        layer["name"],
        layer["title"],
        layer["abstract"],
        layer["keywords"],
        layer["path"],
        ",".join(layer["crs"].split(",")[:8]),
        len([x for x in layer["crs"].split(",") if x]),
        layer["bbox"],
        layer["queryable"],
        layer["styles"],
        layer["metadata_url"],
        json.dumps(layer["props"], ensure_ascii=False) if layer.get("props") else "",
    )


# ---------------------------------------------------------------- URL helpers


def with_params(url: str, params: Dict[str, str]) -> str:
    parts = urlsplit(url)
    existing = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in {p.lower() for p in params}
    ]
    q = urlencode(existing + list(params.items()))
    return urlunsplit(parts._replace(query=q))


def capabilities_url(url: str, protocol: str) -> str:
    if url.lower().split("?")[0].endswith((".xml", ".json")):
        return url
    if protocol == "WMS":
        return with_params(
            url, {"SERVICE": "WMS", "REQUEST": "GetCapabilities", "VERSION": "1.3.0"}
        )
    if protocol == "WMTS":
        return with_params(url, {"SERVICE": "WMTS", "REQUEST": "GetCapabilities"})
    if protocol == "WFS":
        return with_params(
            url, {"SERVICE": "WFS", "REQUEST": "GetCapabilities", "VERSION": "2.0.0"}
        )
    if protocol == "CSW":
        return with_params(
            url, {"SERVICE": "CSW", "REQUEST": "GetCapabilities", "VERSION": "2.0.2"}
        )
    if protocol == "WCS":
        return with_params(
            url, {"SERVICE": "WCS", "REQUEST": "GetCapabilities", "VERSION": "1.0.0"}
        )
    return url


def endpoint_key(url: str) -> str:
    """Canonical identity of a service endpoint (host + path, no query)."""
    p = urlsplit(url)
    return f"{p.netloc.lower()}{p.path.rstrip('/').lower()}"


# ----------------------------------------------------------------------- cache


class Fetcher:
    """HTTP with an on-disk gzip cache keyed by URL, so a rebuild can run
    offline, and a per-host failure counter so dead hosts are skipped."""

    def __init__(
        self,
        http_get: Callable,
        cache_dir: Path,
        offline: bool = False,
        forget_errors: bool = False,
    ):
        self.forget_errors = forget_errors
        self.http_get = http_get
        self.cache = cache_dir
        self.cache.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.host_failures: Dict[str, int] = {}

    def _path(self, url: str) -> Path:
        return self.cache / (hashlib.sha1(url.encode()).hexdigest() + ".gz")

    def get(self, url: str, timeout: int = 20) -> bytes:
        path = self._path(url)
        if path.exists():
            return gzip.decompress(path.read_bytes())
        err = path.with_suffix(".err")
        if err.exists() and not self.forget_errors:
            raise RuntimeError(err.read_text())
        if self.offline:
            raise RuntimeError("not in cache (offline)")
        host = urlsplit(url).netloc
        if self.host_failures.get(host, 0) >= 3:
            raise RuntimeError("skipped: host failed 3 times in a row")
        last = None
        for attempt in (1, 2):
            try:
                raw = self.http_get(url, timeout=timeout)
                self.host_failures[host] = 0
                path.write_bytes(gzip.compress(raw))
                return raw
            except Exception as e:  # noqa: BLE001
                last = e
                if str(e).startswith("HTTP "):
                    # The server answered (404, 403...): retrying will not
                    # change it, and it is not a dead host. Remember it.
                    err.write_text(str(e)[:300])
                    raise
                time.sleep(1.5)
        # Network-level failure twice: count it against the host.
        self.host_failures[host] = self.host_failures.get(host, 0) + 1
        raise last


# --------------------------------------------------------------------- parsers


def detect_ogc(root) -> str:
    name = local(root.tag)
    if name in ("WMS_Capabilities", "WMT_MS_Capabilities"):
        return "WMS"
    if name == "WFS_Capabilities":
        return "WFS"
    if name == "WCS_Capabilities":
        return "WCS"
    if name == "Capabilities":
        if child(root, "Contents") is not None:
            return "WMTS"
        if child(root, "OperationsMetadata") is not None and any(
            local(c.tag) == "Filter_Capabilities" for c in root
        ):
            return "CSW"
        return "CSW" if "csw" in root.tag.lower() else "WMTS"
    if "Exception" in name:
        return "ERROR"
    return "UNKNOWN"


def _contact(el) -> Dict[str, str]:
    if el is None:
        return {
            "provider_name": "",
            "contact_name": "",
            "contact_email": "",
            "provider_site": "",
        }
    return {
        "provider_name": deep_text(el, "ContactOrganization")
        or deep_text(el, "ProviderName")
        or deep_text(el, "OrganisationName"),
        "contact_name": deep_text(el, "ContactPerson")
        or deep_text(el, "IndividualName"),
        "contact_email": deep_text(el, "ContactElectronicMailAddress")
        or deep_text(el, "ElectronicMailAddress"),
        "provider_site": href_of(child(el, "ProviderSite"))
        if child(el, "ProviderSite") is not None
        else "",
    }


def _bbox_wms(layer) -> str:
    g = child(layer, "EX_GeographicBoundingBox")
    if g is not None:
        vals = [
            text_of(g, n)
            for n in (
                "westBoundLongitude",
                "southBoundLatitude",
                "eastBoundLongitude",
                "northBoundLatitude",
            )
        ]
        if all(vals):
            return ",".join(vals)
    b = child(layer, "LatLonBoundingBox")
    if b is not None:
        return ",".join(b.get(k, "") for k in ("minx", "miny", "maxx", "maxy"))
    return ""


def parse_wms(root) -> Tuple[Dict, List[Dict]]:
    service = child(root, "Service")
    meta = {
        "version": root.get("version", ""),
        "title": text_of(service, "Title"),
        "abstract": text_of(service, "Abstract"),
        "keywords": keywords_of(service),
        "fees": text_of(service, "Fees"),
        "access_constraints": text_of(service, "AccessConstraints"),
        "website": href_of(child(service, "OnlineResource"))
        if service is not None
        else "",
    }
    meta.update(
        _contact(child(service, "ContactInformation") if service is not None else None)
    )
    capability = child(root, "Capability")
    layers: List[Dict] = []

    def walk(el, crs: List[str], bbox: str, path: List[str], inh: Dict):
        own_crs = list(crs)
        for c in el:
            if local(c.tag) in ("CRS", "SRS") and c.text:
                for tok in c.text.split():
                    if tok not in own_crs:
                        own_crs.append(tok)
        own_bbox = _bbox_wms(el) or bbox
        name = text_of(el, "Name")
        title = text_of(el, "Title")
        # scale hints and attribution are inherited down the layer tree
        att = child(el, "Attribution")
        inh = dict(inh)
        for key, tag in (
            ("min_scale", "MinScaleDenominator"),
            ("max_scale", "MaxScaleDenominator"),
        ):
            if text_of(el, tag):
                inh[key] = text_of(el, tag)
        if att is not None and text_of(att, "Title"):
            inh["attribution"] = text_of(att, "Title")
        if name:
            md = child(el, "MetadataURL")
            styles = children(el, "Style")
            dims = [
                f"{d.get('name', '')}:{(d.text or '').strip()[:60]}"
                for d in children(el, "Dimension")
            ]
            legend = ""
            for st in styles:
                legend = (
                    href_of(child(st, "LegendURL"))
                    if child(st, "LegendURL") is not None
                    else ""
                )
                if legend:
                    break
            layers.append(
                {
                    "name": name,
                    "title": title,
                    "abstract": text_of(el, "Abstract"),
                    "keywords": keywords_of(child(el, "KeywordList")),
                    "path": " / ".join(path),
                    "crs": ",".join(own_crs),
                    "bbox": own_bbox,
                    "queryable": 1 if el.get("queryable") in ("1", "true") else 0,
                    "styles": len(children(el, "Style")),
                    "metadata_url": href_of(md) if md is not None else "",
                    "props": compact(
                        {
                            "min_scale": inh.get("min_scale", ""),
                            "max_scale": inh.get("max_scale", ""),
                            "attribution": inh.get("attribution", ""),
                            "dimensions": dims,
                            "styles": [
                                (text_of(st, "Name"), text_of(st, "Title"))
                                for st in styles
                            ],
                            "legend_url": legend,
                            "opaque": el.get("opaque", ""),
                            "identifier": text_of(el, "Identifier"),
                            "data_url": href_of(child(el, "DataURL"))
                            if child(el, "DataURL") is not None
                            else "",
                            "lang": lang_of(el),
                            "child_layers": len(children(el, "Layer")),
                        }
                    ),
                }
            )
        for sub in children(el, "Layer"):
            walk(sub, own_crs, own_bbox, path + ([title] if title else []), inh)

    if capability is not None:
        for top in children(capability, "Layer"):
            walk(top, [], "", [], {})
    return meta, layers


def parse_wmts(root) -> Tuple[Dict, List[Dict]]:
    ident = child(root, "ServiceIdentification")
    provider = child(root, "ServiceProvider")
    meta = {
        "version": root.get("version", ""),
        "title": text_of(ident, "Title"),
        "abstract": text_of(ident, "Abstract"),
        "keywords": keywords_of(ident),
        "fees": text_of(ident, "Fees"),
        "access_constraints": text_of(ident, "AccessConstraints"),
        "website": "",
    }
    meta.update(_contact(provider))
    layers: List[Dict] = []
    contents = child(root, "Contents")
    if contents is not None:
        for l in children(contents, "Layer"):
            wb = child(l, "WGS84BoundingBox")
            bbox = ""
            if wb is not None:
                lo = text_of(wb, "LowerCorner").split()
                up = text_of(wb, "UpperCorner").split()
                if len(lo) == 2 and len(up) == 2:
                    bbox = ",".join([lo[0], lo[1], up[0], up[1]])
            tms = [
                text_of(x, "TileMatrixSet") for x in children(l, "TileMatrixSetLink")
            ]
            md = child(l, "MetadataURL")
            wmts_props = compact(
                {
                    "formats": [(f.text or "").strip() for f in children(l, "Format")],
                    "info_formats": [
                        (f.text or "").strip() for f in children(l, "InfoFormat")
                    ],
                    "styles": [
                        (text_of(st, "Identifier"), text_of(st, "Title"))
                        for st in children(l, "Style")
                    ],
                    "dimensions": [
                        f"{text_of(d, 'Identifier')}:{text_of(d, 'Default')}"
                        for d in children(l, "Dimension")
                    ],
                    "tile_matrix_sets": tms,
                    "lang": lang_of(l),
                }
            )
            layers.append(
                {
                    "name": text_of(l, "Identifier"),
                    "title": text_of(l, "Title"),
                    "abstract": text_of(l, "Abstract"),
                    "keywords": keywords_of(l),
                    "path": "",
                    "crs": ",".join(tms),
                    "bbox": bbox,
                    "queryable": 0,
                    "styles": len(children(l, "Style")),
                    "metadata_url": href_of(md) if md is not None else "",
                    "props": wmts_props,
                }
            )
    return meta, layers


def parse_wfs(root) -> Tuple[Dict, List[Dict]]:
    ident = child(root, "ServiceIdentification") or child(root, "Service")
    provider = child(root, "ServiceProvider")
    meta = {
        "version": root.get("version", ""),
        "title": text_of(ident, "Title"),
        "abstract": text_of(ident, "Abstract"),
        "keywords": keywords_of(ident),
        "fees": text_of(ident, "Fees"),
        "access_constraints": text_of(ident, "AccessConstraints"),
        "website": href_of(child(ident, "OnlineResource"))
        if ident is not None and child(ident, "OnlineResource") is not None
        else "",
    }
    meta.update(_contact(provider))
    layers: List[Dict] = []
    ftl = child(root, "FeatureTypeList")
    if ftl is not None:
        for ft in children(ftl, "FeatureType"):
            bbox = ""
            wb = child(ft, "WGS84BoundingBox")
            if wb is not None:
                lo = text_of(wb, "LowerCorner").split()
                up = text_of(wb, "UpperCorner").split()
                if len(lo) == 2 and len(up) == 2:
                    bbox = ",".join([lo[0], lo[1], up[0], up[1]])
            else:
                ll = child(ft, "LatLongBoundingBox")
                if ll is not None:
                    bbox = ",".join(
                        ll.get(k, "") for k in ("minx", "miny", "maxx", "maxy")
                    )
            crs = [
                text_of(ft, "DefaultCRS")
                or text_of(ft, "DefaultSRS")
                or text_of(ft, "SRS")
            ]
            crs += [
                (c.text or "").strip()
                for c in ft
                if local(c.tag) in ("OtherCRS", "OtherSRS")
            ]
            md = child(ft, "MetadataURL")
            wfs_props = compact(
                {
                    "default_crs": crs[0],
                    "output_formats": [
                        (f.text or "").strip()
                        for o in children(ft, "OutputFormats")
                        for f in o
                        if f.text
                    ],
                    "lang": lang_of(ft),
                }
            )
            layers.append(
                {
                    "name": text_of(ft, "Name"),
                    "title": text_of(ft, "Title"),
                    "abstract": text_of(ft, "Abstract"),
                    "keywords": keywords_of(ft),
                    "path": "",
                    "crs": ",".join(c for c in crs if c),
                    "bbox": bbox,
                    "queryable": 1,
                    "styles": 0,
                    "metadata_url": href_of(md) if md is not None else "",
                    "props": wfs_props,
                }
            )
    return meta, layers


def parse_wcs(root) -> Tuple[Dict, List[Dict]]:
    """WCS 1.0.0 capabilities: the service block and one layer per coverage.
    A coverage's CRSes are not in the capabilities document (DescribeCoverage
    has them), so `crs` is empty; its WGS 84 box is."""
    service = child(root, "Service")
    contact = child(service, "responsibleParty") if service is not None else None
    meta = {
        "version": root.get("version", ""),
        "title": text_of(service, "label") or text_of(service, "name"),
        "abstract": text_of(service, "description"),
        "keywords": keywords_of(service),
        "fees": text_of(service, "fees"),
        "access_constraints": text_of(service, "accessConstraints"),
        "provider_name": deep_text(contact, "organisationName"),
        "contact_name": deep_text(contact, "individualName"),
        "contact_email": deep_text(contact, "electronicMailAddress"),
        "provider_site": href_of(child(contact, "onlineResource"))
        if contact is not None and child(contact, "onlineResource") is not None
        else "",
    }
    layers: List[Dict] = []
    content = child(root, "ContentMetadata")
    if content is not None:
        for brief in children(content, "CoverageOfferingBrief"):
            bbox = ""
            envelope = child(brief, "lonLatEnvelope")
            if envelope is not None:
                pos = [
                    (p.text or "").split() for p in envelope if local(p.tag) == "pos"
                ]
                if len(pos) >= 2 and len(pos[0]) >= 2 and len(pos[1]) >= 2:
                    bbox = ",".join([pos[0][0], pos[0][1], pos[1][0], pos[1][1]])
            link = child(brief, "metadataLink")
            layers.append(
                {
                    "name": text_of(brief, "name"),
                    "title": text_of(brief, "label"),
                    "abstract": text_of(brief, "description"),
                    "keywords": keywords_of(brief),
                    "path": "",
                    "crs": "",
                    "bbox": bbox,
                    "queryable": 0,
                    "styles": 0,
                    "metadata_url": href_of(link) if link is not None else "",
                    "props": {},
                }
            )
    return meta, layers


def parse_csw(root) -> Tuple[Dict, List[Dict]]:
    ident = child(root, "ServiceIdentification")
    meta = {
        "version": root.get("version", ""),
        "title": text_of(ident, "Title"),
        "abstract": text_of(ident, "Abstract"),
        "keywords": keywords_of(ident),
        "fees": text_of(ident, "Fees"),
        "access_constraints": text_of(ident, "AccessConstraints"),
        "website": "",
    }
    meta.update(_contact(child(root, "ServiceProvider")))
    return meta, []


def parse_arcgis(data: dict) -> Tuple[Dict, List[Dict]]:
    info = data.get("documentInfo") or {}
    meta = {
        "version": str(data.get("currentVersion", "")),
        "title": info.get("Title") or data.get("mapName") or data.get("name") or "",
        "abstract": re.sub(
            r"<[^>]+>",
            " ",
            data.get("serviceDescription") or data.get("description") or "",
        ).strip()[:1500],
        "keywords": info.get("Keywords", "") or "",
        "fees": "",
        "access_constraints": (data.get("accessInformation") or "")[:500],
        "website": "",
        "provider_name": info.get("Author", "") or data.get("copyrightText", "")[:200],
        "contact_name": "",
        "contact_email": "",
        "provider_site": "",
    }
    meta["capabilities"] = data.get("capabilities", "")
    meta["supported_extensions"] = data.get("supportedExtensions", "") or ""
    layers = []
    by_id = {l.get("id"): l for l in data.get("layers") or []}

    def path_for(l):
        names, seen, p = [], set(), by_id.get(l.get("parentLayerId"))
        while p is not None and p.get("id") not in seen:
            names.append(p.get("name", ""))
            seen.add(p.get("id"))
            p = by_id.get(p.get("parentLayerId"))
        return " / ".join(reversed(names))

    for l in data.get("layers") or []:
        is_group = bool(l.get("subLayerIds"))
        layers.append(
            {
                "name": f"{l.get('id')}",
                "title": (l.get("name") or "").strip(),
                "abstract": "group layer" if is_group else "",
                "keywords": "",
                "path": path_for(l),
                "crs": "",
                "bbox": "",
                "queryable": 0 if is_group else 1,
                "styles": 0,
                "metadata_url": "",
                "props": compact(
                    {
                        "arcgis_id": l.get("id"),
                        "parent_id": l.get("parentLayerId")
                        if l.get("parentLayerId", -1) != -1
                        else "",
                        "min_scale": l.get("minScale") or "",
                        "max_scale": l.get("maxScale") or "",
                        "default_visibility": l.get("defaultVisibility"),
                        "geometry_type": l.get("geometryType", ""),
                    }
                ),
            }
        )
    return meta, layers


def parse_atom(root) -> Tuple[Dict, List[Dict]]:
    meta = {
        "version": "",
        "title": text_of(root, "title"),
        "abstract": text_of(root, "subtitle"),
        "keywords": "",
        "fees": "",
        "access_constraints": text_of(root, "rights"),
        "website": "",
        "provider_name": deep_text(child(root, "author"), "name")
        if child(root, "author") is not None
        else "",
        "contact_name": "",
        "contact_email": "",
        "provider_site": "",
    }
    layers = []
    for e in children(root, "entry"):
        layers.append(
            {
                "name": text_of(e, "id"),
                "title": text_of(e, "title"),
                "abstract": re.sub(r"<[^>]+>", " ", text_of(e, "summary"))[
                    :600
                ].strip(),
                "keywords": "",
                "path": "",
                "crs": "",
                "bbox": "",
                "queryable": 0,
                "styles": 0,
                "metadata_url": "",
                "props": compact(
                    {
                        "categories": [
                            c.get("label") or c.get("term") or ""
                            for c in children(e, "category")
                        ],
                        "updated": text_of(e, "updated"),
                        "rights": text_of(e, "rights"),
                        "links": [
                            f"{l.get('rel', '')}|{l.get('type', '')}"
                            for l in children(e, "link")
                        ][:6],
                        "polygon": deep_text(e, "polygon")[:120],
                        "lang": lang_of(e),
                    }
                ),
            }
        )
    return meta, layers


def guess_software(url: str, raw: bytes) -> str:
    u = url.lower()
    head = raw[:4000].decode("utf8", "replace").lower()
    if "geoserver" in head or "/geoserver" in u:
        return "GeoServer"
    if "mapserver" in head and "mapserv" in u or "xmlns:ms=" in head:
        return "MapServer"
    if "qgis" in head or "/ows/public/" in u:
        return "QGIS Server"
    if "arcgis" in u or "esri" in head:
        return "ArcGIS Server"
    if "mapcache" in u or "mapcache" in head:
        return "MapCache"
    return ""


def parse_service(fetcher: Fetcher, url: str, protocol_hint: str) -> Dict:
    """Fetch and parse one service; returns a dict with 'status', 'protocol',
    'meta', 'layers', 'software', 'cap_url' and, on failure, 'error'."""
    protocol = protocol_hint
    out = {
        "url": url,
        "protocol": protocol,
        "status": "error",
        "meta": {},
        "layers": [],
        "software": "",
        "error": "",
    }
    try:
        if protocol == "ARCGIS_REST":
            u = url if "f=json" in url else with_params(url, {"f": "json"})
            raw = fetcher.get(u)
            data = json.loads(raw)
            if isinstance(data, dict) and data.get("error"):
                raise RuntimeError(str(data["error"].get("message", "ArcGIS error")))
            meta, layers = parse_arcgis(data)
            out.update(
                status="ok",
                meta=meta,
                layers=layers,
                software="ArcGIS Server",
                cap_url=u,
            )
            return out
        if protocol == "ATOM":
            raw = fetcher.get(url)
            root = ET.fromstring(raw)
            meta, layers = parse_atom(root)
            out.update(status="ok", meta=meta, layers=layers, cap_url=url)
            return out
        order = (
            [protocol] if protocol in ("WMS", "WMTS", "WFS", "WCS", "CSW") else ["WMS"]
        )
        if protocol == "WMTS":
            order = ["WMTS", "WMS"]  # an undeclared service may be a plain WMS
        last = None
        for proto in order:
            cap = capabilities_url(url, proto)
            try:
                raw = fetcher.get(cap)
                root = ET.fromstring(raw)
            except Exception as e:  # noqa: BLE001
                last = e
                continue
            detected = detect_ogc(root)
            if detected in ("ERROR", "UNKNOWN") or (
                detected != proto and protocol != "WMTS"
            ):
                last = RuntimeError(f"answered {detected}, not {proto}")
                continue
            parse = {
                "WMS": parse_wms,
                "WMTS": parse_wmts,
                "WFS": parse_wfs,
                "WCS": parse_wcs,
                "CSW": parse_csw,
            }[detected]
            meta, layers = parse(root)
            out.update(
                status="ok",
                protocol=detected,
                meta=meta,
                layers=layers,
                software=guess_software(url, raw),
                cap_url=cap,
            )
            return out
        raise last or RuntimeError("no answer")
    except Exception as e:  # noqa: BLE001
        out["error"] = str(e).replace("\n", " ")[:200]
        return out
