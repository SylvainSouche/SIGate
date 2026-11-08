"""
python3 -m sigate.api - the SIGate API on the command line. Prints JSON.

    countries
    organisations [--country France]
    connections [--protocol wfs] [--country France] [--organisation IGN] [--text alps]
    layers CONNECTION_ID [--text pente] [--limit 50]
    uri CONNECTION_ID LAYER_NAME

Global options: --data-dir DIR (user connections), --lang fr.
"""

import argparse
import json
import sys

from . import SigateError, SigateApi


def _print(value) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m sigate.api", description=__doc__)
    ap.add_argument("--data-dir")
    ap.add_argument("--lang")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("countries")
    o = sub.add_parser("organisations")
    o.add_argument("--country")
    c = sub.add_parser("connections")
    for name in ("protocol", "country", "organisation", "text"):
        c.add_argument(f"--{name}")
    layers = sub.add_parser("layers")
    layers.add_argument("connection_id")
    layers.add_argument("--text")
    layers.add_argument("--limit", type=int, default=0)
    uri = sub.add_parser("uri")
    uri.add_argument("connection_id")
    uri.add_argument("layer_name")
    args = ap.parse_args(argv)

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
            print(session.data_source_uri(session.layer(args.layer_name)))
    except SigateError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyError as e:
        print(f"error: no layer named {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
