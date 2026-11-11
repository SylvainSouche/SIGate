"""The Norwegian sources generated from Geonorge's catalogue (sources/seed_geonorge.py,
data in geonorge_services.py, produced by catalog/geonorge_seed.py)."""

import re
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from sigate.sources.geonorge_services import GEONORGE_SERVICES
from sigate.sources.seed import all_seed_sources
from sigate.sources.seed_geonorge import (
    ORGANISATION_LABELS,
    geonorge_sources,
    organisation_slug,
)

DOC = Path(__file__).resolve().parents[1] / "docs" / "sources_norway_geonorge.md"
REQUEST_WORDS = {
    "service",
    "request",
    "version",
    "acceptversions",
    "typename",
    "typenames",
}


def test_the_generated_data_is_well_formed():
    assert len(GEONORGE_SERVICES) > 100
    for organisation, title, protocol, address, record in GEONORGE_SERVICES:
        assert organisation and title and record
        assert protocol in ("wfs", "arcgis_rest", "atom")
        assert address.startswith(("https://", "http://"))
        assert re.fullmatch(r"[0-9a-f-]{36}", record), record


def test_no_address_is_listed_twice_and_none_carries_request_parameters():
    seen = set()
    for _o, title, protocol, address, _r in GEONORGE_SERVICES:
        assert (protocol, address) not in seen, (title, address)
        seen.add((protocol, address))
        if protocol == "wfs":
            keys = {k.lower() for k, _ in parse_qsl(urlsplit(address).query)}
            assert not keys & REQUEST_WORDS, address
            assert all(
                re.match(r"^[a-z_]", k) and "." not in k.rstrip("0123456789.")
                for k in keys
            ), address
    assert not any(
        "geonorge.no" in a and a.startswith("http://")
        for *_x, a, _r in GEONORGE_SERVICES
    )


def test_one_source_per_organisation_with_stable_keys():
    sources = geonorge_sources()
    keys = [s.key for s in sources]
    assert len(keys) == len(set(keys)) and all(
        re.fullmatch(r"gn_[a-z0-9_]+_no", k) for k in keys
    )
    assert all(s.country == "Norway" and s.organisation and s.gateways for s in sources)
    assert sum(len(s.gateways) for s in sources) == len(GEONORGE_SERVICES)
    organisations = [s.organisation for s in sources]
    assert len(organisations) == len(set(organisations))


def test_each_gateway_says_what_it_is_and_where_its_record_is():
    for source in geonorge_sources():
        for gateway in source.gateways:
            assert gateway.gateway_type in ("wfs", "arcgis_rest", "atom")
            assert gateway.auth.kind == "none"
            assert gateway.extra["role"]
            assert gateway.extra["metadata_url"].startswith(
                "https://kartkatalog.geonorge.no/metadata/"
            )


def test_nve_joins_the_organisation_the_seed_already_has():
    by_key = {s.key: s for s in geonorge_sources()}
    assert ORGANISATION_LABELS["Norges vassdrags- og energidirektorat"] == "NVE"
    assert by_key["gn_nve_no"].organisation == "NVE"
    hand = {s.key: s for s in all_seed_sources()}
    assert (
        hand["nve_no"].organisation in ("NVE", "")
        or "NVE" in hand["nve_no"].display_name
    )


def test_norwegian_letters_become_plain_keys():
    assert organisation_slug("Statistisk sentralbyrå") == "statistisk_sentralbyra"
    assert organisation_slug("Miljødirektoratet") == "miljodirektoratet"
    assert organisation_slug("Bane NOR SF") == "bane_nor_sf"
    assert (
        organisation_slug("Klima- og miljødepartementet")
        == "klima_og_miljodepartementet"
    )


def test_the_seed_has_them_and_no_gateway_is_in_it_twice():
    sources = all_seed_sources()
    keys = [s.key for s in sources]
    assert len(keys) == len(set(keys))
    assert {s.key for s in geonorge_sources()} <= set(keys)
    seen = {}
    for source in sources:
        for gateway in source.gateways:
            if gateway.gateway_type in ("wfs", "arcgis_rest", "atom"):
                key = (gateway.gateway_type, gateway.base_url.rstrip("/"))
                assert key not in seen, f"{key} in {source.key} and {seen[key]}"
                seen[key] = source.key


def test_the_api_lists_them_by_protocol():
    from sigate.api import SigateApi

    api = SigateApi()
    wfs = api.connections(country="Norway", protocol="wfs")
    atom = api.connections(country="Norway", protocol="atom")
    rest = api.connections(country="Norway", protocol="arcgis_rest")
    assert len(wfs) > 140 and len(atom) >= 6
    assert any(c.source_key == "gn_kartverket_no" for c in wfs)
    assert len(rest) >= 7  # NVE's four and three from Geonorge's list
    organisations = api.organisations("Norway")
    assert (
        "Kartverket" in organisations
        and "NVE" in organisations
        and "Statistisk sentralbyrå" in organisations
    )
    assert (
        len([o for o in organisations if o in ("NVE", "Kartverket")]) == 2
    )  # grouped, not doubled


def test_the_generated_doc_lists_every_source_key_and_address():
    text = DOC.read_text(encoding="utf8")
    for source in geonorge_sources():
        assert f"`{source.key}`" in text, source.key
        for gateway in source.gateways:
            assert gateway.base_url in text, gateway.base_url
    assert "## Not added" in text
