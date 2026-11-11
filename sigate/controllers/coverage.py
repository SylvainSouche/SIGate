"""
controllers.coverage - what the WCS tab shows that is not a service call: a
readable size for the cut it is about to download. No Qt, no QGIS.

# @impl 0f87-6af2-0912-664f
"""


def human_size(pixels: int, bytes_per_pixel: int = 4) -> str:
    """A rough size for an uncompressed raster of `pixels` pixels (4 bytes each by default, a 32-bit value): '800 B', '160.0 kB', '100.0 MB', '1.2 GB'. Pass bytes_per_pixel=1 to format a byte count."""
    size = pixels * bytes_per_pixel
    for unit in ("B", "kB", "MB"):
        if size < 1000:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1000
    return f"{size:.1f} GB"
