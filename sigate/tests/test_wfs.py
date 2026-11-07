def test_wfs_parse_csv_accepts_a_geometry_field_larger_than_pythons_default_limit():
    """A detailed polygon is one WKT field of hundreds of KB (GURS
    municipalities: 9.6 MB for 200 rows); csv's default limit is 128 KB."""
    from sigate.gateways.wfs import wfs_parse_csv

    ring = ", ".join(f"{i} {i}" for i in range(40000))
    assert len(ring) > 131072
    text = f'WKT,NAME\n"POLYGON (({ring}))",Big\n'
    fieldnames, rows = wfs_parse_csv(text)
    assert fieldnames == ["WKT", "NAME"]
    assert rows[0]["NAME"] == "Big"
    assert len(rows[0]["WKT"]) > 131072
