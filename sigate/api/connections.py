"""
api.connections - browsing and managing the recorded connections.

A connection is one gateway of one source: "IGN France / WMTS+WMS public" is
one, "IGN France / WFS" another. The registry merges the connections that
ship with SIGate (read-only) with the ones the user added (stored under a
data directory the caller supplies; none means in memory only). It never
touches the network and never imports QGIS.
"""

import re
import unicodedata
from typing import Dict, Iterable, List, Optional, Tuple

from ..sources.countries import canonical_country
from ..sources.organisations import organisation_of
from ..sources.store import (
    AuthConfig,
    GatewayConfig,
    SourceConfig,
    load_user_overrides,
    save_user_overrides,
)
from .errors import ConnectionNotFound, ReadOnlyConnection, SigateError
from .models import Connection


def connection_id(source_key: str, gateway_type: str, index: int) -> str:
    return f"{source_key}:{gateway_type}:{index}"


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", _fold(text)).strip("-") or "connection"


class ConnectionRegistry:
    def __init__(
        self, data_dir=None, seed_sources: Optional[Iterable[SourceConfig]] = None
    ) -> None:
        if seed_sources is None:
            from ..sources.seed import all_seed_sources

            seed_sources = all_seed_sources()
        self._seed: List[SourceConfig] = list(seed_sources)
        self._data_dir = data_dir
        self._memory: List[SourceConfig] = []

    # ------------------------------------------------------------ storage

    def _user_sources(self) -> List[SourceConfig]:
        if self._data_dir is None:
            return list(self._memory)
        return load_user_overrides(self._data_dir)

    def _save_user_sources(self, sources: List[SourceConfig]) -> None:
        if self._data_dir is None:
            self._memory = list(sources)
        else:
            save_user_overrides(self._data_dir, sources)

    def sources(self) -> List[SourceConfig]:
        """Seed sources, with any user source of the same key replacing it."""
        user = self._user_sources()
        user_keys = {s.key for s in user}
        return [s for s in self._seed if s.key not in user_keys] + user

    # ------------------------------------------------------------- browse

    def _connections_of(self, source: SourceConfig, builtin: bool) -> List[Connection]:
        organisation = organisation_of(source)
        country = canonical_country(source.country) or source.country
        counters: Dict[str, int] = {}
        out = []
        for gateway in source.gateways:
            index = counters.get(gateway.gateway_type, 0)
            counters[gateway.gateway_type] = index + 1
            out.append(
                Connection(
                    id=connection_id(source.key, gateway.gateway_type, index),
                    source_key=source.key,
                    display_name=source.display_name,
                    country=country,
                    organisation=organisation,
                    protocol=gateway.gateway_type,
                    base_url=gateway.base_url,
                    role=gateway.extra.get("role", ""),
                    service=gateway.extra.get("service", ""),
                    auth_kind=gateway.auth.kind,
                    builtin=builtin,
                )
            )
        return out

    def all(self) -> List[Connection]:
        seed_keys = {s.key for s in self._seed}
        user_keys = {s.key for s in self._user_sources()}
        result = []
        for source in self.sources():
            builtin = source.key in seed_keys and source.key not in user_keys
            result.extend(self._connections_of(source, builtin))
        return result

    def countries(self) -> List[str]:
        return sorted({c.country for c in self.all()}, key=_fold)

    def organisations(self, country: Optional[str] = None) -> List[str]:
        wanted = canonical_country(country) if country else None
        return sorted(
            {c.organisation for c in self.all() if not wanted or c.country == wanted},
            key=_fold,
        )

    def find(
        self,
        *,
        protocol: Optional[str] = None,
        country: Optional[str] = None,
        organisation: Optional[str] = None,
        text: Optional[str] = None,
        builtin: Optional[bool] = None,
    ) -> List[Connection]:
        wanted_country = (canonical_country(country) or country) if country else None
        needle = _fold(text) if text else None
        out = []
        for c in self.all():
            if protocol and c.protocol != protocol:
                continue
            if wanted_country and c.country != wanted_country:
                continue
            if organisation and _fold(c.organisation) != _fold(organisation):
                continue
            if builtin is not None and c.builtin != builtin:
                continue
            if needle and needle not in _fold(
                f"{c.display_name} {c.organisation} {c.country} {c.base_url}"
            ):
                continue
            out.append(c)
        return out

    def get(self, connection_id_: str) -> Connection:
        for c in self.all():
            if c.id == connection_id_:
                return c
        raise ConnectionNotFound(connection_id_)

    def gateway_of(self, connection_id_: str) -> Tuple[SourceConfig, GatewayConfig]:
        connection = self.get(connection_id_)
        for source in self.sources():
            if source.key == connection.source_key:
                matching = source.gateways_of_type(connection.protocol)
                index = int(connection_id_.rsplit(":", 1)[1])
                return source, matching[index]
        raise ConnectionNotFound(connection_id_)

    # ------------------------------------------------------------- manage

    def add(
        self,
        *,
        display_name: str,
        country: str,
        protocol: str,
        base_url: str,
        organisation: str = "",
        auth: Optional[AuthConfig] = None,
        extra: Optional[Dict[str, str]] = None,
    ) -> Connection:
        if not display_name.strip() or not base_url.strip():
            raise SigateError("a connection needs a name and an address")
        taken = {s.key for s in self.sources()}
        key, n = f"user-{_slug(display_name)}", 2
        while key in taken:
            key, n = f"user-{_slug(display_name)}-{n}", n + 1
        source = SourceConfig(
            key=key,
            display_name=display_name.strip(),
            country=country,
            organisation=organisation,
            gateways=[
                GatewayConfig(
                    gateway_type=protocol,
                    base_url=base_url.strip(),
                    auth=auth or AuthConfig(),
                    extra=dict(extra or {}),
                )
            ],
        )
        self._save_user_sources(self._user_sources() + [source])
        return self.get(connection_id(key, protocol, 0))

    def remove(self, connection_id_: str) -> None:
        connection = self.get(connection_id_)
        if connection.builtin:
            raise ReadOnlyConnection(connection_id_)
        remaining = [s for s in self._user_sources() if s.key != connection.source_key]
        self._save_user_sources(remaining)
