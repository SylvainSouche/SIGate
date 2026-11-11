"""
python3 -m sigate.api - the SIGate API on the command line (also installed as
`sigate-api`). Every command prints JSON, except `uri` (the connection string)
and `reference` (Markdown). Errors go to stderr with exit code 1.

    countries
    organisations [--country France]
    connections [--protocol wfs] [--country France] [--organisation IGN] [--text alps]
    layers CONNECTION_ID [--text pente] [--limit 50]
    uri CONNECTION_ID LAYER_NAME [--filter EXPR]
    features CONNECTION_ID LAYER_NAME [--filter EXPR] [--start 0] [--page-size 200]
    export CONNECTION_ID LAYER_NAME FILE [--format geojson|csv] [--filter EXPR] [--max-pages N]
    coverage CONNECTION_ID COVERAGE_NAME
    download-coverage CONNECTION_ID COVERAGE_NAME FILE [--bbox MINX MINY MAXX MAXY] [--crs EPSG:3057] [--resolution R | --size W H] [--format GeoTIFF] [--max-pixels N]
    browse CONNECTION_ID [--url URL] [--page 1]
    reference

Global options: --data-dir DIR (your own connections), --lang fr.
"""

import argparse
import json
import sys
from pathlib import Path

from . import SigateError, SigateApi


EXAMPLES = """\
examples:
  python3 -m sigate.api countries
  python3 -m sigate.api connections --country France --protocol wfs
  python3 -m sigate.api layers ign_fr:wfs:0 --text lidar --limit 5
  python3 -m sigate.api features ign_fr:wfs:0 IGNF_LIDAR-HD_METADONNEE:metadata --page-size 3
  python3 -m sigate.api export ign_fr:wfs:0 BDTOPO_V3:commune communes.geojson --max-pages 2
  python3 -m sigate.api uri ign_fr:wmts_wms:0 ORTHOIMAGERY.ORTHOPHOTOS
  python3 -m sigate.api connections --protocol wcs
  python3 -m sigate.api coverage lmi_is:wcs:0 LMI_raster:ISL_air-density_50m_3057
  python3 -m sigate.api download-coverage lmi_is:wcs:0 LMI_raster:ISL_air-density_50m_3057 air.tif --bbox 300000 350000 400000 450000 --resolution 500
  python3 -m sigate.api browse ign_fr:atom:0
  python3 -m sigate.api reference | less

In Python: `import sigate.api; help(sigate.api)`. The guide is docs/api.md.
"""


def _print(value) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def main(argv=None) -> int:
    """Runs the command line and returns its exit code: 0 on success, 1 when the API raised an error (the message goes to stderr)."""
    ap = argparse.ArgumentParser(
        prog="python3 -m sigate.api",
        description="The SIGate API on the command line. Every command prints JSON "
        "(except uri and reference). Connection ids look like ign_fr:wfs:0: list them "
        "with the connections command.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "--data-dir", help="folder keeping your own connections between runs"
    )
    ap.add_argument(
        "--lang", help="ask services for their text in this language (fr, de...)"
    )
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="command")
    sub.add_parser("countries", help="the countries that have a connection")
    o = sub.add_parser("organisations", help="the organisations that have a connection")
    o.add_argument("--country", help="only this country")
    c = sub.add_parser(
        "connections",
        help="the recorded connections, with id, protocol and address",
        description="List the connections. Protocols: wmts_wms, wfs, wcs, arcgis_rest, atom, stac, geonorge_catalog, csw.",
    )
    for name, text in (
        ("protocol", "e.g. wfs"),
        ("country", "e.g. France"),
        ("organisation", "e.g. IGN"),
        ("text", "words looked for in name, organisation, country and address"),
    ):
        c.add_argument(f"--{name}", help=text)
    layers = sub.add_parser(
        "layers",
        help="the layers of a WMTS/WMS, WFS, WCS, ArcGIS or Atom connection",
        description="Connect and list the layers (the service is asked once).",
    )
    layers.add_argument("connection_id")
    layers.add_argument(
        "--text", help="only layers whose name or title has these words"
    )
    layers.add_argument("--limit", type=int, default=0, help="at most this many")
    uri = sub.add_parser(
        "uri",
        help="the string QGIS opens a layer with (provider connection string)",
        description="Print the connection string of a layer: what a QGIS layer is created from.",
    )
    uri.add_argument("connection_id")
    uri.add_argument("layer_name")
    uri.add_argument(
        "--filter", help="server-side filter (QGIS expression for WFS, SQL for ArcGIS)"
    )
    feats = sub.add_parser(
        "features",
        help="one page of attribute rows of a WFS or ArcGIS layer",
        description="Print one page of rows (attributes, no geometry) as JSON.",
    )
    feats.add_argument("connection_id")
    feats.add_argument("layer_name")
    feats.add_argument("--filter", help="CQL for WFS, SQL where clause for ArcGIS")
    feats.add_argument("--start", type=int, default=0, help="index of the first row")
    feats.add_argument("--page-size", type=int, default=200, help="rows per request")
    exp = sub.add_parser(
        "export",
        help="write every feature of a WFS or ArcGIS layer to a file",
        description="Walk the layer page by page and write GeoJSON (with geometry) or CSV (attributes).",
    )
    exp.add_argument("connection_id")
    exp.add_argument("layer_name")
    exp.add_argument("file")
    exp.add_argument("--format", choices=("geojson", "csv"), default="geojson")
    exp.add_argument("--filter", help="CQL for WFS, SQL where clause for ArcGIS")
    exp.add_argument("--max-pages", type=int, help="stop after this many pages")
    cov = sub.add_parser(
        "coverage",
        help="the description of a WCS coverage: CRS, extent, pixel size, bands, formats",
        description="Print what a WCS coverage says about itself (one request).",
    )
    cov.add_argument("connection_id")
    cov.add_argument("coverage_name")
    dl = sub.add_parser(
        "download-coverage",
        help="download a piece of a WCS coverage as a raster file (GeoTIFF)",
        description="Cut the coverage to an area at a pixel size and write the raster. "
        "Without --bbox the whole coverage is asked for, which is refused above --max-pixels.",
    )
    dl.add_argument("connection_id")
    dl.add_argument("coverage_name")
    dl.add_argument("file")
    dl.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        metavar=("MINX", "MINY", "MAXX", "MAXY"),
        help="the area, in --crs (default: the coverage's own CRS)",
    )
    dl.add_argument("--crs", help="the CRS of --bbox, one the coverage offers")
    dl.add_argument(
        "--resolution", type=float, help="pixel size in CRS units (e.g. metres)"
    )
    dl.add_argument(
        "--size",
        nargs=2,
        type=int,
        metavar=("W", "H"),
        help="width and height in pixels",
    )
    dl.add_argument("--format", help="a format the coverage offers (default GeoTIFF)")
    dl.add_argument(
        "--max-pixels",
        type=int,
        default=25_000_000,
        help="refuse a request with more pixels than this (default 25 million)",
    )
    br = sub.add_parser(
        "browse",
        help="one page of a file listing (Atom, STAC, Geonorge)",
        description="Print a page of a file catalog: folders (open with --url) and files.",
    )
    br.add_argument("connection_id")
    br.add_argument("--url", help="a folder's address (default: the starting listing)")
    br.add_argument("--page", type=int, default=1)
    sub.add_parser(
        "reference",
        help="print the API reference: every public name with signature and documentation",
    )
    args = ap.parse_args(argv)
    if args.cmd == "reference":
        print(
            Path(__file__).with_name("reference.md").read_text(encoding="utf8"), end=""
        )
        return 0

    api = SigateApi(args.data_dir, lang=args.lang)
    try:
        if args.cmd == "countries":
            _print(api.countries())
        elif args.cmd == "organisations":
            _print(api.organisations(args.country))
        elif args.cmd == "connections":
            filters = {
                k: getattr(args, k)
                for k in ("protocol", "country", "organisation", "text")
                if getattr(args, k)
            }
            _print([c.to_dict() for c in api.connections(**filters)])
        elif args.cmd == "layers":
            session = api.connect(args.connection_id)
            found = session.find(args.text) if args.text else session.layers()
            if args.limit:
                found = found[: args.limit]
            _print(
                {
                    "info": session.info().to_dict(),
                    "layers": [entry.to_dict() for entry in found],
                }
            )
        elif args.cmd == "uri":
            session = api.connect(args.connection_id)
            source = session.layer_source(
                session.layer(args.layer_name), filter=args.filter
            )
            print(source.uri)
        elif args.cmd == "features":
            session = api.connect(args.connection_id)
            _print(
                session.features(
                    args.layer_name, args.filter, args.start, args.page_size
                ).to_dict()
            )
        elif args.cmd == "export":
            session = api.connect(args.connection_id)
            _print(
                session.export(
                    args.layer_name,
                    args.file,
                    args.format,
                    args.filter,
                    max_pages=args.max_pages,
                ).to_dict()
            )
        elif args.cmd == "coverage":
            session = api.connect(args.connection_id)
            _print(session.describe_coverage(args.coverage_name).to_dict())
        elif args.cmd == "download-coverage":
            if args.resolution is not None and args.size is not None:
                ap.error("give --resolution or --size, not both")
            session = api.connect(args.connection_id)
            _print(
                session.download_coverage(
                    args.coverage_name,
                    args.file,
                    bbox=args.bbox,
                    crs=args.crs,
                    resolution=args.resolution,
                    size=args.size,
                    format=args.format,
                    max_pixels=args.max_pixels,
                ).to_dict()
            )
        elif args.cmd == "browse":
            _print(
                api.connect(args.connection_id).browse(args.url, args.page).to_dict()
            )
    except SigateError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyError as e:
        print(f"error: no layer named {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
