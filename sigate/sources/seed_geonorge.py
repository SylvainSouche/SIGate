"""
sources.seed_geonorge - Norway's WFS services, ArcGIS REST services and Atom
feeds as sources, one per publishing organisation, built from the data in
geonorge_services.py (which catalog/geonorge_seed.py generates from Geonorge's
own catalogue; see docs/sources_norway_geonorge.md).

Pure Python (no Qt). The hand-written Norwegian sources (geonorge_no,
kartverket_no, nve_no) stay in seed.py; these add the services they do not
list. An organisation that already has a source there keeps its label so the
connection manager groups them (NVE).
"""

import re
import unicodedata
from typing import List

from .geonorge_services import GEONORGE_SERVICES
from .store import GatewayConfig, SourceConfig

COUNTRY = "Norway"
RECORD_URL = "https://kartkatalog.geonorge.no/metadata/"

# Geonorge's name for an organisation -> the label SIGate already uses.
ORGANISATION_LABELS = {
    "Norges vassdrags- og energidirektorat": "NVE",
}

# the protocol in the data -> the gateway type
GATEWAY_TYPES = {"wfs": "wfs", "arcgis_rest": "arcgis_rest", "atom": "atom"}

_LETTERS = str.maketrans({"æ": "ae", "ø": "o", "å": "a", "Æ": "ae", "Ø": "o", "Å": "a"})


def organisation_slug(name: str) -> str:
    """'Statistisk sentralbyrå' -> 'statistisk_sentralbyra'."""
    text = name.translate(_LETTERS)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def geonorge_sources() -> List[SourceConfig]:
    """One source per organisation (`gn_<organisation>_no`), its gateways in
    the order of the data: WFS, ArcGIS REST, Atom, each by title."""
    grouped = {}
    for organisation, title, protocol, address, record in GEONORGE_SERVICES:
        label = ORGANISATION_LABELS.get(organisation, organisation)
        grouped.setdefault(label, []).append(
            GatewayConfig(
                gateway_type=GATEWAY_TYPES[protocol],
                base_url=address,
                extra={"role": title, "metadata_url": RECORD_URL + record},
            )
        )
    sources = []
    for label, gateways in sorted(grouped.items(), key=lambda kv: kv[0].casefold()):
        sources.append(
            SourceConfig(
                key=f"gn_{organisation_slug(label)}_no",
                display_name=f"{label} - Geonorge catalogue services ({COUNTRY})",
                country=COUNTRY,
                organisation=label,
                gateways=gateways,
            )
        )
    return sources
