"""The manifest, the API home and the API catalogue."""

from collections.abc import Mapping

from pydantic import Field

from ._base import U32, U64, Model


class VersionTag(Model):
    """An opaque content version; it changes when the content does."""

    version: str
    """The version."""


class RankScope(Model):
    """A rank floor stats can be filtered to."""

    id: str
    """Rank ID, such as ``"master"``."""

    min_sr: U32
    """Lowest SR included."""

    label: str
    """Display label, such as ``"Master and above"``."""


class SampleSize(Model):
    """How much data backs a window at a rank."""

    matches: U64
    """Matches with at least one qualifying player."""

    games: U64
    """Qualifying player-games."""


class Window(Model):
    """A time window stats are available for."""

    id: str
    """Window ID: ``"current-patch"``, ``"previous-patch"``, a patch ID such as
    ``"ob50"``, or a rolling window such as ``"7d"``.
    """

    patch: str | None = None
    """The patch this window covers; absent for rolling windows."""

    name: str | None = None
    """Display name of the patch; absent for rolling windows."""

    status: str
    """Availability, ``"ready"`` when stats can be queried."""

    starts_at: str | None = None
    """Start of the window, as an RFC 3339 timestamp."""

    ends_at: str | None = None
    """End of the window, as an RFC 3339 timestamp."""

    version: str | None = None
    """Content version of the window's stats."""


class Scopes(Model):
    """What stats can be scoped to."""

    ranks: tuple[RankScope, ...]
    """Rank floors. Each rank includes all higher ranks."""

    roles: tuple[str, ...]
    """Role IDs, such as ``"jungle"``."""

    samples: Mapping[str, Mapping[str, SampleSize] | None] = Field(default_factory=dict)
    """Sample sizes, keyed by window ID and then by rank ID.

    ``None`` while a window is pending.
    """

    windows: tuple[Window, ...]
    """Time windows stats are available for."""


class BulkUrls(Model):
    """URLs of the bulk downloads for the current release."""

    gods: str
    """The full god catalogue."""

    items: str
    """The full item catalogue."""

    god_details: Mapping[str, Mapping[str, str]] = Field(default_factory=dict)
    """God detail stats, keyed by rank ID and then by role ID (or ``"all"``)."""

    recent_builds: Mapping[str, str] = Field(default_factory=dict)
    """Recent builds, keyed by rank ID."""


class License(Model):
    """Licence terms for the data the API serves."""

    stats: str
    """Terms for the stats, including how to credit them."""

    attribution: str
    """The credit line to show, such as ``"Stats by smitebrain"``."""

    game_content: str
    """Ownership notice for game names, text and art."""


class Manifest(Model):
    """The API manifest returned by ``GET /v1``."""

    stability: str
    """API stability level, ``"beta"`` at the time of writing."""

    release: str
    """ID of the data release every other response is computed from."""

    catalogue_patch: str
    """Patch the god and item catalogue describes."""

    catalogue: VersionTag
    """Content version of the catalogue."""

    current_patch: str
    """Patch the ``current-patch`` window refers to."""

    stats_computed_at: str
    """When the stats were last recomputed, as an RFC 3339 timestamp."""

    recent_builds: VersionTag
    """Content version of the recent-builds data."""

    scopes: Scopes
    """The ranks, roles and time windows stats can be scoped to."""

    bulk: BulkUrls
    """URLs of the bulk downloads for this release."""

    links: Mapping[str, str] = Field(default_factory=dict)
    """Documentation and related links, keyed by name."""

    notes: tuple[str, ...] = ()
    """Free-text notes about the data."""

    license: License
    """Licence terms for the data."""


class HomeLinks(Model):
    """The links the API home names."""

    manifest: str
    """The manifest: the current release and the available scopes."""

    docs: str
    """The HTML API reference."""

    quick_start: str
    """The Markdown quick start."""

    openapi: str
    """The OpenAPI JSON document."""

    llms: str
    """The plain-text guide for agents."""

    mcp: str
    """The MCP Streamable HTTP endpoint."""

    skill: str
    """The agent guide with REST and MCP examples."""


class ApiHome(Model):
    """The API home, as returned by ``GET /``: what the API is and where its
    documentation lives.
    """

    name: str
    """The API's name, ``"smitebrain API"`` at the time of writing."""

    stability: str
    """API stability level, ``"beta"`` at the time of writing."""

    start: str
    """Where an agent should start reading."""

    links: HomeLinks
    """Where the API's documentation and endpoints live."""


class ApiCatalogLink(Model):
    """A link in an ``ApiCatalogEntry``."""

    href: str
    """The document's URL."""

    type: str | None = None
    """The document's media type, such as ``"text/plain"``, if the API gave one."""


class ApiCatalogEntry(Model):
    """One API in an ``ApiCatalog`` and its links."""

    anchor: str
    """The API's base URL."""

    service_desc: tuple[ApiCatalogLink, ...] = Field(default=(), alias="service-desc")
    """Machine-readable descriptions of the API, such as its OpenAPI document."""

    service_doc: tuple[ApiCatalogLink, ...] = Field(default=(), alias="service-doc")
    """Human-readable documentation."""

    describedby: tuple[ApiCatalogLink, ...] = ()
    """Other documents that describe the API, such as a plain-text guide."""


class ApiCatalog(Model):
    """The API catalogue, as returned by ``GET /.well-known/api-catalog`` (RFC
    9727): links to the API's description
    and documentation, grouped by API.
    """

    linkset: tuple[ApiCatalogEntry, ...]
    """One entry per API the catalogue lists."""
