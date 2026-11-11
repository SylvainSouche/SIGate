"""
api.browse - walking a listing of files: an Atom feed, a STAC collection or
Geonorge's catalog. Each listing is a tree of folders (an entry that opens
another listing) and files (an entry with downloadable links), shown page by
page.

# @impl 0f87-6af0-cebb-e0c5
"""

from dataclasses import asdict, dataclass, field
from typing import Callable, List, Optional, Tuple

from ..download import pipeline
from ..download.integrity import parse_md5_checksum_file
from ..gateways import atom, geonorge_catalog, stac
from ..sources.store import GatewayConfig
from .errors import ProtocolNotSupported, ServiceError, SigateError
from .models import Connection

# One module per listing protocol; all three answer the same calls
# (fetch_page, fetch_all_pages, resolve_downloadable_files, LargeListing).
MODULES = {"atom": atom, "stac": stac, "geonorge_catalog": geonorge_catalog}


class ListingTooLarge(ServiceError):
    """The listing reports so many entries that fetching all of them needs an
    explicit go-ahead (call again with force=True)."""

    def __init__(self, total):
        super().__init__(f"the listing reports {total} entries")
        self.total = total


@dataclass(frozen=True)
class FileEntry:
    """A folder or a file of a listing."""

    title: str
    is_dir: bool
    href: str  # where a folder opens, or where the file is
    size: Optional[int] = None  # bytes, when the listing says
    summary: str = ""
    # the gateway's own entry, kept so the files behind it can be resolved
    _raw: object = field(default=None, repr=False, compare=False)

    def to_dict(self):
        """A JSON-ready dict of the entry (without the internal gateway handle)."""
        d = asdict(self)
        d.pop("_raw", None)
        return d

    # the shape the gateways' own entries have, so callers can treat both alike
    def primary_href(self) -> str:
        """The entry's address (the same as `href`)."""
        return self.href


@dataclass(frozen=True)
class Listing:
    """One page of a file listing (Atom, STAC or Geonorge): its entries, and where this page stands among the others (page, page_count, total are None when the service does not say)."""

    url: str
    title: str
    entries: Tuple[FileEntry, ...]
    page: int = 1
    page_count: Optional[int] = None
    total: Optional[int] = None

    @property
    def has_next(self) -> bool:
        """True when another page may follow this one."""
        return self.page_count is None or self.page < self.page_count

    def to_dict(self):
        """A JSON-ready dict of the page and its entries."""
        d = asdict(self)
        d["entries"] = [e.to_dict() for e in self.entries]
        return d


@dataclass(frozen=True)
class FileLink:
    """A downloadable file behind an entry."""

    url: str
    filename: str
    size: Optional[int] = None  # as the listing declares it
    expected_hash: Optional[Tuple[str, str]] = None  # (algorithm, hex digest)


def _module(connection: Connection):
    try:
        return MODULES[connection.protocol]
    except KeyError:
        raise ProtocolNotSupported(
            f"{connection.protocol!r} connections have no file listing"
        ) from None


def entry_url(connection: Connection, gateway: GatewayConfig) -> str:
    """Where browsing starts: the gateway's address, except for STAC, where
    that is the API root and the collection to browse is named separately."""
    if connection.protocol == "stac":
        return stac.items_url_for_collection(
            gateway.base_url, gateway.extra.get("collection_id", "")
        )
    return gateway.base_url


def _wrap(connection: Connection, error: Exception) -> SigateError:
    if isinstance(error, SigateError):
        return error
    return ServiceError(f"{connection.base_url}: {error}")


def _entry(raw) -> FileEntry:
    link = getattr(raw, "file_link", None)
    length = getattr(link, "length", None)
    return FileEntry(
        title=raw.title,
        is_dir=bool(raw.is_dir),
        href=raw.primary_href() or "",
        size=int(length) if length and str(length).isdigit() else None,
        summary=getattr(raw, "summary", "") or "",
        _raw=raw,
    )


def browse(
    connection: Connection,
    gateway: GatewayConfig,
    fetch: Optional[Callable],
    url: Optional[str] = None,
    page: int = 1,
) -> Listing:
    """One page of a file listing; Session.browse is the call to use."""
    module = _module(connection)
    url = url or entry_url(connection, gateway)
    try:
        entries, title, info = module.fetch_page(url, page=page, fetch=fetch)
    except Exception as e:
        raise _wrap(connection, e) from e
    return Listing(
        url=url,
        title=title or "",
        entries=tuple(_entry(e) for e in entries),
        page=page,
        page_count=info.get("pagecount"),
        total=info.get("totalentries"),
    )


def browse_all(
    connection: Connection,
    gateway: GatewayConfig,
    fetch: Optional[Callable],
    url: Optional[str] = None,
    force: bool = False,
) -> List[FileEntry]:
    """Every entry of a listing, page by page. Raises ListingTooLarge when
    the listing is very large and force is not set."""
    module = _module(connection)
    url = url or entry_url(connection, gateway)
    try:
        entries, _ = module.fetch_all_pages(url, fetch=fetch, force=force)
    except module.LargeListing as e:
        raise ListingTooLarge(e.total) from e
    except Exception as e:
        raise _wrap(connection, e) from e
    return [_entry(e) for e in entries]


def _expected_hash(checksum_ref, fetch: Optional[Callable]):
    """(algorithm, digest) from what the gateway handed back: STAC gives the
    pair inline; Atom gives a link to a sidecar .md5 file. None for any
    failure: a download without integrity verification beats one refused
    because its optional checksum was unreachable."""
    if checksum_ref is None:
        return None
    if isinstance(checksum_ref, tuple):
        return checksum_ref
    try:
        content = (fetch or atom.http_get)(checksum_ref.href)
        if isinstance(content, bytes):
            content = content.decode("utf-8", errors="replace")
        digest = parse_md5_checksum_file(content)
        return ("md5", digest) if digest else None
    except Exception:
        return None


def file_links(
    connection: Connection,
    gateway: GatewayConfig,
    fetch: Optional[Callable],
    entry: FileEntry,
) -> List[FileLink]:
    """The downloadable files behind an entry; Session.files is the call to use."""
    module = _module(connection)
    try:
        resolved = module.resolve_downloadable_files(entry._raw, fetch=fetch)
    except Exception as e:
        raise _wrap(connection, e) from e
    out = []
    for link, checksum_ref in resolved:
        length = link.length
        out.append(
            FileLink(
                url=link.href,
                filename=link.href.rsplit("/", 1)[-1],
                size=int(length) if length and str(length).isdigit() else None,
                expected_hash=_expected_hash(checksum_ref, fetch),
            )
        )
    return out


def download_plan(
    connection: Connection,
    gateway: GatewayConfig,
    fetch: Optional[Callable],
    entries,
) -> List["pipeline.DownloadItem"]:
    """The download items for these entries (folder layout: connection
    name, then the entry's title as the layer)."""
    items = []
    for entry in entries:
        for link in file_links(connection, gateway, fetch, entry):
            items.append(
                pipeline.DownloadItem(
                    url=link.url,
                    filename=link.filename,
                    declared_size=link.size,
                    subdirectory=pipeline.build_download_subdirectory(
                        connection.display_name, link.filename, layer_name=entry.title
                    ),
                    expected_hash=link.expected_hash,
                )
            )
    return items
