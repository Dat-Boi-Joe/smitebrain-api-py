"""What each endpoint method sends and how its answer is read.

Nothing here does any I/O, so the sync and the async client share all of it.
"""

import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Generic, Literal, TypeVar
from urllib.parse import quote, urlencode

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ._base import U32, Model, PatchId
from ._builds import BuildCount, BuildScope, GodBuilds, GodRecentBuilds, RecentBuildsList
from ._catalogue import (
    God,
    Item,
    ItemDetail,
    LadderRank,
    NameEntry,
    Patch,
    RequestedItem,
    SearchMatch,
    SearchNote,
    SearchResults,
)
from ._discovery import ApiCatalog, ApiHome, Manifest
from ._enums import (
    AspectStatsOrder,
    BuildResult,
    CounterPickOrder,
    FeedbackCategory,
    GodStatsSort,
    ItemSlot,
    ItemStatsSort,
    MatchupOrder,
    PatchTrendsOrder,
    Rank,
    RankTrendsOrder,
    RecordType,
    Role,
    RoleFilter,
    StatsWindow,
)
from ._errors import DecodeError, InvalidFeedbackError, InvalidOpponentsError
from ._response import (
    ApiCatalogResponse,
    FeedbackReceipt,
    Media,
    Response,
    cache_info,
    first,
)
from ._scope import RowCount, StatsSample
from ._stats import (
    AspectStats,
    AspectStatsList,
    CounterPick,
    CounterPickList,
    CounterPickOpponent,
    GodDetail,
    GodDetailCounts,
    GodDetailsList,
    GodMatchups,
    GodRankStats,
    GodStats,
    GodStatsDetail,
    GodStatsList,
    ItemSlotStats,
    ItemStatsDetail,
    ItemStatsList,
    ItemUsageStats,
    MatchupBaseline,
    MatchupStats,
    PatchTrend,
    PatchTrends,
    PatchTrendsScope,
    RankBandStats,
    RankFloorSamples,
    RankFloorStats,
    RankTrend,
    RankTrends,
    RankTrendsScope,
)

T = TypeVar("T")
D = TypeVar("D")
M = TypeVar("M", bound="_Meta")
ModelT = TypeVar("ModelT", bound=BaseModel)

MAX_OPPONENTS = 5
FEEDBACK_LIMITS: Mapping[Literal["summary", "tool", "route", "details"], int] = {
    "summary": 1000,
    "tool": 100,
    "route": 100,
    "details": 2000,
}


@dataclass(frozen=True, slots=True)
class Request(Generic[T]):
    """One HTTP request and how to read its success response."""

    target: str
    """The path and query, or the absolute URL of an image."""

    read: Callable[[httpx.Headers, bytes], T]
    absolute: bool = False
    json_body: bytes | None = None
    """Makes the request a POST. A POST is never retried."""


# --- Reading responses ----------------------------------------------------------------


class _Meta(Model):
    """``meta`` always names the release; the rest depends on the endpoint."""

    release: str


class _NamedMeta(_Meta):
    names: Mapping[str, str] = Field(default_factory=dict)


class _ItemMeta(_NamedMeta):
    requested: RequestedItem | None = None


class _SearchMeta(_NamedMeta):
    count: RowCount | None = None
    notes: tuple[SearchNote, ...] = ()


class _StatsMeta(_NamedMeta):
    computed_at: str | None = None
    sample: StatsSample | None = None


class _CountedMeta(_StatsMeta):
    count: RowCount | None = None


class _GodDetailMeta(_StatsMeta):
    count: GodDetailCounts | None = None


class _ItemStatsMeta(_StatsMeta):
    requested: RequestedItem | None = None


class _AspectScope(Model):
    min_games: U32 | None = None


class _AspectMeta(_CountedMeta):
    scope: _AspectScope | None = None


class _CounterPickMeta(_CountedMeta):
    opponents: tuple[CounterPickOpponent, ...] = ()


class _GodRanksMeta(_NamedMeta):
    computed_at: str | None = None
    sample: RankFloorSamples | None = None


class _RankTrendsMeta(_GodRanksMeta):
    scope: RankTrendsScope | None = None
    count: RowCount | None = None


class _PatchTrendsMeta(_CountedMeta):
    scope: PatchTrendsScope | None = None
    previous_sample: StatsSample | None = None


class _BuildsMeta(_NamedMeta):
    computed_at: str | None = None
    scope: BuildScope | None = None
    count: BuildCount | None = None


class _GodRanksData(Model):
    god: str
    bands: tuple[RankBandStats, ...] = ()
    band_delta: float | None = None
    floors: tuple[RankFloorStats, ...] = ()


class _GodMatchupsData(Model):
    god: str
    baseline: MatchupBaseline
    matchups: tuple[MatchupStats, ...] = ()


class _Envelope(Model, Generic[D, M]):
    """Every success body is wrapped as ``{"data": ..., "meta": {...}}``."""

    # Built on first use, so that importing the package stays quick.
    model_config = ConfigDict(defer_build=True)

    data: D
    meta: M


class _FeedbackBody(Model):
    accepted: bool


def _parse(model: type[ModelT], body: bytes) -> ModelT:
    try:
        return model.model_validate_json(body, by_alias=True, by_name=False)
    except ValidationError as error:
        problem = error.errors(include_url=False, include_context=False, include_input=False)[0]
        where = ".".join(str(part) for part in problem["loc"]) or "body"
        raise DecodeError(
            f"could not decode the SmiteBrain API response: {where}: {problem['msg']}"
        ) from error


def _enveloped(
    envelope: type[_Envelope[D, M]], combine: Callable[[D, M], T]
) -> Callable[[httpx.Headers, bytes], Response[T]]:
    """Read ``data`` together with the ``meta`` fields that belong to it."""

    def read(headers: httpx.Headers, body: bytes) -> Response[T]:
        parsed = _parse(envelope, body)
        info = cache_info(headers)
        return Response(
            data=combine(parsed.data, parsed.meta),
            release=parsed.meta.release,
            etag=info.etag,
            cache_lifetime=info.cache_lifetime,
            rate_limit_policy=info.rate_limit_policy,
        )

    return read


def _data_only(data: D, _meta: _Meta) -> D:
    return data


def _read_api_catalog(headers: httpx.Headers, body: bytes) -> ApiCatalogResponse:
    info = cache_info(headers)
    return ApiCatalogResponse(
        data=_parse(ApiCatalog, body),
        etag=info.etag,
        cache_lifetime=info.cache_lifetime,
        rate_limit_policy=info.rate_limit_policy,
    )


def _read_media(headers: httpx.Headers, body: bytes) -> Media:
    info = cache_info(headers)
    return Media(
        content=body,
        content_type=first(headers, "content-type"),
        etag=info.etag,
        cache_lifetime=info.cache_lifetime,
        rate_limit_policy=info.rate_limit_policy,
    )


def _read_feedback(headers: httpx.Headers, body: bytes) -> FeedbackReceipt:
    return FeedbackReceipt(
        accepted=_parse(_FeedbackBody, body).accepted,
        rate_limit_policy=first(headers, "ratelimit-policy"),
    )


# --- Writing requests -----------------------------------------------------------------


def _segment(identifier: str) -> str:
    """``identifier`` as one percent-encoded URL path segment."""
    return quote(identifier, safe="")


def _target(path: str, *params: tuple[str, str | None]) -> str:
    """``path`` with the parameters that are set as its query."""
    query = urlencode([(name, value) for name, value in params if value is not None])
    return f"{path}?{query}" if query else path


def _choice(kind: type[StrEnum], value: str | None) -> str | None:
    """A closed filter's value. Anything the enum does not hold is a ``ValueError``."""
    return None if value is None else kind(value).value


def _role_filter(value: Role | RoleFilter | None) -> str | None:
    if value is None or value == RoleFilter.MAIN:
        return value
    return Role(value).value


def _window(value: StatsWindow | PatchId | None) -> str | None:
    return None if value is None else str(value)


def _whole(name: str, value: int | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, not {type(value).__name__}")
    if not 0 <= value < 2**32:
        raise ValueError(f"{name} must be from 0 to {2**32 - 1}, not {value}")
    return str(value)


def _flag(value: bool | None) -> str | None:
    return None if value is None else "true" if value else "false"


def _opponents(gods: Iterable[str]) -> str:
    """One to five opponents, separated by commas."""
    if isinstance(gods, str):
        raise TypeError("opponents must be a list of gods, not one string")
    names = list(gods)
    if not names:
        raise InvalidOpponentsError("no opponent was named, but the API needs at least one")
    if len(names) > MAX_OPPONENTS:
        raise InvalidOpponentsError(
            f"{len(names)} opponents were named, but the API accepts at most {MAX_OPPONENTS}",
            reason="too_many",
            count=len(names),
        )
    for name in names:
        if not name.strip() or "," in name:
            raise InvalidOpponentsError(
                f"{name!r} cannot name an opponent: it is blank or holds a comma",
                reason="invalid_name",
                count=len(names),
                name=name,
            )
    return ",".join(names)


# --- Endpoints ------------------------------------------------------------------------


_MANIFEST = _enveloped(_Envelope[Manifest, _Meta], _data_only)


def manifest() -> Request[Response[Manifest]]:
    return Request("/v1", _MANIFEST)


_HOME = _enveloped(_Envelope[ApiHome, _Meta], _data_only)


def home(*, release: str | None = None) -> Request[Response[ApiHome]]:
    return Request(_target("/", ("release", release)), _HOME)


def api_catalog() -> Request[ApiCatalogResponse]:
    return Request("/.well-known/api-catalog", _read_api_catalog)


def media(url: str) -> Request[Media]:
    return Request(url, _read_media, absolute=True)


def feedback(
    category: FeedbackCategory,
    summary: str,
    *,
    tool: str | None = None,
    route: str | None = None,
    details: str | None = None,
) -> Request[FeedbackReceipt]:
    report = {"summary": summary, "category": FeedbackCategory(category).value}
    if not summary:
        raise InvalidFeedbackError(
            "the feedback report was not sent: the summary is empty, but the API needs at "
            "least one character",
            max_length=FEEDBACK_LIMITS["summary"],
        )
    optional = {"tool": tool, "route": route, "details": details}
    report |= {name: text for name, text in optional.items() if text is not None}
    for field, limit in FEEDBACK_LIMITS.items():
        length = len(report.get(field, ""))
        if length > limit:
            raise InvalidFeedbackError(
                f"the feedback report was not sent: the {field} holds {length} characters, "
                f"but the API accepts at most {limit}",
                field=field,
                max_length=limit,
                length=length,
            )
    return Request(
        "/v1/feedback",
        _read_feedback,
        json_body=json.dumps(report, ensure_ascii=False).encode(),
    )


_GODS = _enveloped(_Envelope[tuple[God, ...], _Meta], _data_only)


def gods(*, release: str | None = None) -> Request[Response[tuple[God, ...]]]:
    return Request(_target("/v1/gods", ("release", release)), _GODS)


_GOD = _enveloped(_Envelope[God, _Meta], _data_only)


def god(god: str, *, release: str | None = None) -> Request[Response[God]]:
    return Request(_target(f"/v1/gods/{_segment(god)}", ("release", release)), _GOD)


_ITEMS = _enveloped(_Envelope[tuple[Item, ...], _Meta], _data_only)


def items(*, release: str | None = None) -> Request[Response[tuple[Item, ...]]]:
    return Request(_target("/v1/items", ("release", release)), _ITEMS)


_ITEM = _enveloped(
    _Envelope[Item, _ItemMeta],
    lambda data, meta: ItemDetail(item=data, names=meta.names, requested=meta.requested),
)


def item(item: str, *, release: str | None = None) -> Request[Response[ItemDetail]]:
    return Request(_target(f"/v1/items/{_segment(item)}", ("release", release)), _ITEM)


_PATCHES = _enveloped(_Envelope[tuple[Patch, ...], _Meta], _data_only)


def patches(*, release: str | None = None) -> Request[Response[tuple[Patch, ...]]]:
    return Request(_target("/v1/patches", ("release", release)), _PATCHES)


_RANKS = _enveloped(_Envelope[tuple[LadderRank, ...], _Meta], _data_only)


def ranks(
    *, sr: int | None = None, release: str | None = None
) -> Request[Response[tuple[LadderRank, ...]]]:
    return Request(_target("/v1/ranks", ("release", release), ("sr", _whole("sr", sr))), _RANKS)


_SEARCH = _enveloped(
    _Envelope[tuple[SearchMatch, ...], _SearchMeta],
    lambda data, meta: SearchResults(
        matches=data, count=meta.count, names=meta.names, notes=meta.notes
    ),
)


def search(
    query: str,
    *,
    types: Iterable[RecordType] | None = None,
    limit: int | None = None,
    release: str | None = None,
) -> Request[Response[SearchResults]]:
    if isinstance(types, str):
        raise TypeError("types must be a list of record types, not one string")
    kinds = ",".join(RecordType(kind).value for kind in types or ())
    target = _target(
        "/v1/search",
        ("q", query),
        ("type", kinds or None),
        ("limit", _whole("limit", limit)),
        ("release", release),
    )
    return Request(target, _SEARCH)


_NAMES = _enveloped(_Envelope[tuple[NameEntry, ...], _Meta], _data_only)


def names(*, release: str | None = None) -> Request[Response[tuple[NameEntry, ...]]]:
    return Request(_target("/v1/names", ("release", release)), _NAMES)


_GOD_STATS = _enveloped(
    _Envelope[tuple[GodStats, ...], _CountedMeta],
    lambda data, meta: GodStatsList(
        gods=data,
        computed_at=meta.computed_at,
        sample=meta.sample,
        count=meta.count,
        names=meta.names,
    ),
)


def god_stats(
    rank: Rank,
    *,
    role: Role | None = None,
    window: StatsWindow | PatchId | None = None,
    sort: GodStatsSort | None = None,
    min_games: int | None = None,
    limit: int | None = None,
    release: str | None = None,
) -> Request[Response[GodStatsList]]:
    target = _target(
        "/v1/stats/gods",
        ("rank", Rank(rank).value),
        ("role", _choice(Role, role)),
        ("window", _window(window)),
        ("sort", _choice(GodStatsSort, sort)),
        ("minGames", _whole("min_games", min_games)),
        ("limit", _whole("limit", limit)),
        ("release", release),
    )
    return Request(target, _GOD_STATS)


_GOD_STATS_DETAIL = _enveloped(
    _Envelope[GodDetail, _GodDetailMeta],
    lambda data, meta: GodStatsDetail(
        god=data,
        computed_at=meta.computed_at,
        sample=meta.sample,
        count=meta.count,
        names=meta.names,
    ),
)


def god_stats_detail(
    god: str,
    rank: Rank,
    *,
    role: Role | RoleFilter | None = None,
    window: StatsWindow | PatchId | None = None,
    min_games: int | None = None,
    limit: int | None = None,
    include_components: bool | None = None,
    release: str | None = None,
) -> Request[Response[GodStatsDetail]]:
    target = _target(
        f"/v1/stats/gods/{_segment(god)}",
        ("rank", Rank(rank).value),
        ("role", _role_filter(role)),
        ("window", _window(window)),
        ("minGames", _whole("min_games", min_games)),
        ("limit", _whole("limit", limit)),
        ("includeComponents", _flag(include_components)),
        ("release", release),
    )
    return Request(target, _GOD_STATS_DETAIL)


_BULK_GOD_DETAILS = _enveloped(
    _Envelope[tuple[GodDetail, ...], _CountedMeta],
    lambda data, meta: GodDetailsList(
        gods=data,
        computed_at=meta.computed_at,
        sample=meta.sample,
        count=meta.count,
        names=meta.names,
    ),
)


def bulk_god_details(
    rank: Rank,
    *,
    role: Role | None = None,
    window: StatsWindow | PatchId | None = None,
    min_games: int | None = None,
    limit: int | None = None,
    release: str | None = None,
) -> Request[Response[GodDetailsList]]:
    target = _target(
        "/v1/stats/god-details",
        ("rank", Rank(rank).value),
        ("role", _choice(Role, role)),
        ("window", _window(window)),
        ("minGames", _whole("min_games", min_games)),
        ("limit", _whole("limit", limit)),
        ("release", release),
    )
    return Request(target, _BULK_GOD_DETAILS)


_GOD_RANK_STATS = _enveloped(
    _Envelope[_GodRanksData, _GodRanksMeta],
    lambda data, meta: GodRankStats(
        god=data.god,
        bands=data.bands,
        band_delta=data.band_delta,
        floors=data.floors,
        computed_at=meta.computed_at,
        sample=meta.sample,
        names=meta.names,
    ),
)


def god_rank_stats(
    god: str,
    *,
    role: Role | RoleFilter | None = None,
    window: StatsWindow | PatchId | None = None,
    release: str | None = None,
) -> Request[Response[GodRankStats]]:
    target = _target(
        f"/v1/stats/gods/{_segment(god)}/ranks",
        ("role", _role_filter(role)),
        ("window", _window(window)),
        ("release", release),
    )
    return Request(target, _GOD_RANK_STATS)


_GOD_MATCHUPS = _enveloped(
    _Envelope[_GodMatchupsData, _CountedMeta],
    lambda data, meta: GodMatchups(
        god=data.god,
        baseline=data.baseline,
        matchups=data.matchups,
        computed_at=meta.computed_at,
        sample=meta.sample,
        count=meta.count,
        names=meta.names,
    ),
)


def god_matchups(
    god: str,
    rank: Rank,
    *,
    role: Role | RoleFilter | None = None,
    window: StatsWindow | PatchId | None = None,
    opponent: str | None = None,
    opponent_role: Role | None = None,
    min_games: int | None = None,
    limit: int | None = None,
    order: MatchupOrder | None = None,
    release: str | None = None,
) -> Request[Response[GodMatchups]]:
    target = _target(
        f"/v1/stats/gods/{_segment(god)}/matchups",
        ("rank", Rank(rank).value),
        ("role", _role_filter(role)),
        ("window", _window(window)),
        ("opponent", opponent),
        ("opponentRole", _choice(Role, opponent_role)),
        ("minGames", _whole("min_games", min_games)),
        ("limit", _whole("limit", limit)),
        ("order", _choice(MatchupOrder, order)),
        ("release", release),
    )
    return Request(target, _GOD_MATCHUPS)


_COUNTER_PICKS = _enveloped(
    _Envelope[tuple[CounterPick, ...], _CounterPickMeta],
    lambda data, meta: CounterPickList(
        picks=data,
        opponents=meta.opponents,
        computed_at=meta.computed_at,
        sample=meta.sample,
        count=meta.count,
        names=meta.names,
    ),
)


def counter_picks(
    rank: Rank,
    role: Role,
    opponents: Iterable[str],
    *,
    window: StatsWindow | PatchId | None = None,
    order: CounterPickOrder | None = None,
    min_games: int | None = None,
    limit: int | None = None,
    release: str | None = None,
) -> Request[Response[CounterPickList]]:
    target = _target(
        "/v1/stats/matchups",
        ("rank", Rank(rank).value),
        ("role", Role(role).value),
        ("opponent", _opponents(opponents)),
        ("window", _window(window)),
        ("order", _choice(CounterPickOrder, order)),
        ("minGames", _whole("min_games", min_games)),
        ("limit", _whole("limit", limit)),
        ("release", release),
    )
    return Request(target, _COUNTER_PICKS)


_ASPECT_STATS = _enveloped(
    _Envelope[tuple[AspectStats, ...], _AspectMeta],
    lambda data, meta: AspectStatsList(
        aspects=data,
        computed_at=meta.computed_at,
        sample=meta.sample,
        count=meta.count,
        min_games=meta.scope.min_games if meta.scope else None,
        names=meta.names,
    ),
)


def aspect_stats(
    rank: Rank,
    *,
    role: Role | RoleFilter | None = None,
    window: StatsWindow | PatchId | None = None,
    god: str | None = None,
    order: AspectStatsOrder | None = None,
    min_games: int | None = None,
    limit: int | None = None,
    release: str | None = None,
) -> Request[Response[AspectStatsList]]:
    target = _target(
        "/v1/stats/aspects",
        ("rank", Rank(rank).value),
        ("role", _role_filter(role)),
        ("window", _window(window)),
        ("god", god),
        ("order", _choice(AspectStatsOrder, order)),
        ("minGames", _whole("min_games", min_games)),
        ("limit", _whole("limit", limit)),
        ("release", release),
    )
    return Request(target, _ASPECT_STATS)


_ITEM_STATS = _enveloped(
    _Envelope[tuple[ItemSlotStats, ...], _CountedMeta],
    lambda data, meta: ItemStatsList(
        items=data,
        computed_at=meta.computed_at,
        sample=meta.sample,
        count=meta.count,
        names=meta.names,
    ),
)


def item_stats(
    rank: Rank,
    *,
    role: Role | None = None,
    window: StatsWindow | PatchId | None = None,
    sort: ItemStatsSort | None = None,
    slot: ItemSlot | None = None,
    effect: str | None = None,
    min_games: int | None = None,
    limit: int | None = None,
    include_components: bool | None = None,
    release: str | None = None,
) -> Request[Response[ItemStatsList]]:
    target = _target(
        "/v1/stats/items",
        ("rank", Rank(rank).value),
        ("role", _choice(Role, role)),
        ("window", _window(window)),
        ("sort", _choice(ItemStatsSort, sort)),
        ("slot", _choice(ItemSlot, slot)),
        ("effect", effect),
        ("minGames", _whole("min_games", min_games)),
        ("limit", _whole("limit", limit)),
        ("includeComponents", _flag(include_components)),
        ("release", release),
    )
    return Request(target, _ITEM_STATS)


_ITEM_STATS_DETAIL = _enveloped(
    _Envelope[ItemUsageStats, _ItemStatsMeta],
    lambda data, meta: ItemStatsDetail(
        item=data,
        computed_at=meta.computed_at,
        sample=meta.sample,
        names=meta.names,
        requested=meta.requested,
    ),
)


def item_stats_detail(
    item: str,
    rank: Rank,
    *,
    role: Role | None = None,
    window: StatsWindow | PatchId | None = None,
    release: str | None = None,
) -> Request[Response[ItemStatsDetail]]:
    target = _target(
        f"/v1/stats/items/{_segment(item)}",
        ("rank", Rank(rank).value),
        ("role", _choice(Role, role)),
        ("window", _window(window)),
        ("release", release),
    )
    return Request(target, _ITEM_STATS_DETAIL)


_RANK_TRENDS = _enveloped(
    _Envelope[tuple[RankTrend, ...], _RankTrendsMeta],
    lambda data, meta: RankTrends(
        gods=data,
        computed_at=meta.computed_at,
        scope=meta.scope,
        samples=meta.sample,
        count=meta.count,
        names=meta.names,
    ),
)


def rank_trends(
    *,
    role: Role | None = None,
    window: StatsWindow | PatchId | None = None,
    min_games: int | None = None,
    limit: int | None = None,
    order: RankTrendsOrder | None = None,
    release: str | None = None,
) -> Request[Response[RankTrends]]:
    target = _target(
        "/v1/stats/ranks",
        ("role", _choice(Role, role)),
        ("window", _window(window)),
        ("minGames", _whole("min_games", min_games)),
        ("limit", _whole("limit", limit)),
        ("order", _choice(RankTrendsOrder, order)),
        ("release", release),
    )
    return Request(target, _RANK_TRENDS)


_PATCH_TRENDS = _enveloped(
    _Envelope[tuple[PatchTrend, ...], _PatchTrendsMeta],
    lambda data, meta: PatchTrends(
        gods=data,
        computed_at=meta.computed_at,
        scope=meta.scope,
        sample=meta.sample,
        previous_sample=meta.previous_sample,
        count=meta.count,
        names=meta.names,
    ),
)


def patch_trends(
    rank: Rank,
    *,
    role: Role | RoleFilter | None = None,
    god: str | None = None,
    min_games: int | None = None,
    limit: int | None = None,
    order: PatchTrendsOrder | None = None,
    release: str | None = None,
) -> Request[Response[PatchTrends]]:
    target = _target(
        "/v1/stats/patches",
        ("rank", Rank(rank).value),
        ("role", _role_filter(role)),
        ("god", god),
        ("minGames", _whole("min_games", min_games)),
        ("limit", _whole("limit", limit)),
        ("order", _choice(PatchTrendsOrder, order)),
        ("release", release),
    )
    return Request(target, _PATCH_TRENDS)


_BULK_RECENT_BUILDS = _enveloped(
    _Envelope[tuple[GodBuilds, ...], _BuildsMeta],
    lambda data, meta: RecentBuildsList(
        gods=data,
        computed_at=meta.computed_at,
        scope=meta.scope,
        count=meta.count,
        names=meta.names,
    ),
)


def bulk_recent_builds(
    rank: Rank,
    *,
    role: Role | None = None,
    window: StatsWindow | PatchId | None = None,
    release: str | None = None,
) -> Request[Response[RecentBuildsList]]:
    target = _target(
        "/v1/recent-builds",
        ("rank", Rank(rank).value),
        ("role", _choice(Role, role)),
        ("window", _window(window)),
        ("release", release),
    )
    return Request(target, _BULK_RECENT_BUILDS)


_GOD_RECENT_BUILDS = _enveloped(
    _Envelope[GodBuilds, _BuildsMeta],
    lambda data, meta: GodRecentBuilds(
        god=data.god,
        builds=data.builds,
        computed_at=meta.computed_at,
        scope=meta.scope,
        count=meta.count,
        names=meta.names,
    ),
)


def god_recent_builds(
    god: str,
    rank: Rank,
    *,
    role: Role | RoleFilter | None = None,
    window: StatsWindow | PatchId | None = None,
    result: BuildResult | None = None,
    limit: int | None = None,
    release: str | None = None,
) -> Request[Response[GodRecentBuilds]]:
    target = _target(
        f"/v1/recent-builds/{_segment(god)}",
        ("rank", Rank(rank).value),
        ("role", _role_filter(role)),
        ("window", _window(window)),
        ("result", _choice(BuildResult, result)),
        ("limit", _whole("limit", limit)),
        ("release", release),
    )
    return Request(target, _GOD_RECENT_BUILDS)
