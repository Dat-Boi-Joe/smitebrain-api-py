"""The async client. ``scripts/generate_sync.py`` derives the sync one from this file."""

from collections.abc import Iterable
from types import TracebackType
from typing import Self, TypeVar, Unpack, overload

import anyio
import httpx

from . import _requests as requests
from ._builds import GodRecentBuilds, RecentBuildsList
from ._catalogue import God, Item, ItemDetail, LadderRank, NameEntry, Patch, SearchResults
from ._core import DEFAULT_BASE_URL, MAX_REDIRECTS, ClientCore, interpret, transport_errors
from ._discovery import ApiHome, Manifest
from ._enums import FeedbackCategory, Rank, Role
from ._errors import SmiteBrainError
from ._options import (
    AspectStatsOptions,
    BulkGodDetailsOptions,
    BulkRecentBuildsOptions,
    CounterPickOptions,
    FeedbackOptions,
    GodMatchupsOptions,
    GodRankStatsOptions,
    GodRecentBuildsOptions,
    GodStatsDetailOptions,
    GodStatsOptions,
    ItemStatsDetailOptions,
    ItemStatsOptions,
    PatchTrendsOptions,
    RanksOptions,
    RankTrendsOptions,
    ReleaseOptions,
    SearchOptions,
)
from ._response import ApiCatalogResponse, FeedbackReceipt, Media, NotModified, Response
from ._retry import RetryPolicy
from ._stats import (
    AspectStatsList,
    CounterPickList,
    GodDetailsList,
    GodMatchups,
    GodRankStats,
    GodStatsDetail,
    GodStatsList,
    ItemStatsDetail,
    ItemStatsList,
    PatchTrends,
    RankTrends,
)

T = TypeVar("T")


class AsyncClient(ClientCore):
    """An async client for the SmiteBrain API. No credentials are needed.

    ::

        async with AsyncClient() as client:
            gods = await client.gods()
            print(gods.release, len(gods.data))

    Every endpoint method sends one request and returns its typed result, or raises a
    ``SmiteBrainError``.

    Any of them except ``feedback`` can be made conditional: pass the ``etag`` of a
    result you kept as ``if_none_match``, with the same arguments it came from. The call
    then returns either fresh data or ``NotModified``, which a type checker makes you
    tell apart::

        newer = await client.gods(if_none_match=gods.etag)
        if not isinstance(newer, NotModified):
            gods = newer

    An ``if_none_match`` of ``None`` sends an ordinary request.
    """

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        http_client: httpx.AsyncClient | None = None,
        user_agent_suffix: str | None = None,
        retry: RetryPolicy | None = None,
    ) -> None:
        """Configure a client.

        ``base_url`` sends requests to a different server, such as a local mock. A
        trailing slash is ignored.

        ``http_client`` controls proxies, timeouts, TLS and anything else ``httpx`` can
        configure. Everything set on it applies except its ``User-Agent``. You keep
        ownership: closing this client does not close it. Without one, the client makes
        its own, which follows up to 10 redirects and sets no timeout.

        ``user_agent_suffix`` names your application, usually as ``name/version``, after
        the package's own ``User-Agent``. Characters a header cannot carry are dropped.

        ``retry`` switches automatic retry on.
        """
        super().__init__(base_url=base_url, user_agent_suffix=user_agent_suffix, retry=retry)
        self._owns_http = http_client is None
        self._http = http_client or httpx.AsyncClient(
            follow_redirects=True, max_redirects=MAX_REDIRECTS, timeout=None
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Close the connections, unless they belong to an ``http_client`` you supplied."""
        if self._owns_http:
            await self._http.aclose()

    @overload
    async def manifest(self) -> Response[Manifest]: ...

    @overload
    async def manifest(
        self, *, if_none_match: str | None
    ) -> Response[Manifest] | NotModified: ...

    async def manifest(
        self, *, if_none_match: str | None = None
    ) -> Response[Manifest] | NotModified:
        """Fetch the manifest: the current release, its windows, bulk URLs and licence terms.

        The API serves it ``no-cache``, so its ``cache_lifetime`` is zero: read it again
        (about once a minute is suggested) to notice a new release. ``if_none_match`` keeps
        that cheap.
        """
        return await self._send(requests.manifest(), if_none_match)

    @overload
    async def home(self, **options: Unpack[ReleaseOptions]) -> Response[ApiHome]: ...

    @overload
    async def home(
        self, *, if_none_match: str | None, **options: Unpack[ReleaseOptions]
    ) -> Response[ApiHome] | NotModified: ...

    async def home(
        self, *, if_none_match: str | None = None, **options: Unpack[ReleaseOptions]
    ) -> Response[ApiHome] | NotModified:
        """Fetch the API home: its name and stability level and the links to its documentation.

        The manifest is the better place to learn the current release.

        The options are described in ``ReleaseOptions``.
        """
        return await self._send(requests.home(**options), if_none_match)

    @overload
    async def api_catalog(self) -> ApiCatalogResponse: ...

    @overload
    async def api_catalog(
        self, *, if_none_match: str | None
    ) -> ApiCatalogResponse | NotModified: ...

    async def api_catalog(
        self, *, if_none_match: str | None = None
    ) -> ApiCatalogResponse | NotModified:
        """Fetch the API catalogue (RFC 9727): links to the API's description and documentation.

        It is not tied to a data release, so it cannot be pinned and the result names none.
        """
        return await self._send(requests.api_catalog(), if_none_match)

    @overload
    async def media(self, url: str) -> Media: ...

    @overload
    async def media(self, url: str, *, if_none_match: str | None) -> Media | NotModified: ...

    async def media(self, url: str, *, if_none_match: str | None = None) -> Media | NotModified:
        """Download an image by its URL, such as a god's ``icon``.

        Pass an absolute URL exactly as an API response gave it. It is requested as it is,
        whatever the client's ``base_url``. The API asks clients to follow these URLs rather
        than to construct ``/v1/media`` paths.

        The API lets images be cached for a day, so keep what you download.
        """
        return await self._send(requests.media(url), if_none_match)

    async def feedback(
        self, category: FeedbackCategory, summary: str, **options: Unpack[FeedbackOptions]
    ) -> FeedbackReceipt:
        """Send a problem report to the API operators.

        ``summary`` holds 1 to 1000 characters. A report that breaks one of the API's
        limits raises ``InvalidFeedbackError`` and is not sent.

        Unlike every other call, a report is never retried, even when a ``RetryPolicy``
        is set: sending it again could file it twice. Do not put credentials or personal
        information in it.

        The options are described in ``FeedbackOptions``.
        """
        return await self._send(requests.feedback(category, summary, **options), None)

    @overload
    async def gods(self, **options: Unpack[ReleaseOptions]) -> Response[tuple[God, ...]]: ...

    @overload
    async def gods(
        self, *, if_none_match: str | None, **options: Unpack[ReleaseOptions]
    ) -> Response[tuple[God, ...]] | NotModified: ...

    async def gods(
        self, *, if_none_match: str | None = None, **options: Unpack[ReleaseOptions]
    ) -> Response[tuple[God, ...]] | NotModified:
        """Fetch the full god catalogue in one call.

        This is a large response (close to 1 MB) and counts toward the bulk limit of 30
        requests per minute, so keep the result and revalidate it with ``if_none_match``.

        The options are described in ``ReleaseOptions``.
        """
        return await self._send(requests.gods(**options), if_none_match)

    @overload
    async def god(self, god: str, **options: Unpack[ReleaseOptions]) -> Response[God]: ...

    @overload
    async def god(
        self, god: str, *, if_none_match: str | None, **options: Unpack[ReleaseOptions]
    ) -> Response[God] | NotModified: ...

    async def god(
        self, god: str, *, if_none_match: str | None = None, **options: Unpack[ReleaseOptions]
    ) -> Response[God] | NotModified:
        """Fetch one god's full profile: identity, kit, base stats, aspects and skins.

        ``god`` is a god ID such as ``"god_18"``, a slug, the display name (``"Achilles"``)
        or a part of a name that matches one god only. IDs are the stable choice. It is
        percent-encoded for you and must not be empty; one that matches nothing raises an
        ``ApiError`` with ``ErrorCode.NOT_FOUND``.

        It is the same ``God`` that ``gods`` lists, so fetch the catalogue once if you need
        many.

        The options are described in ``ReleaseOptions``.
        """
        return await self._send(requests.god(god, **options), if_none_match)

    @overload
    async def items(self, **options: Unpack[ReleaseOptions]) -> Response[tuple[Item, ...]]: ...

    @overload
    async def items(
        self, *, if_none_match: str | None, **options: Unpack[ReleaseOptions]
    ) -> Response[tuple[Item, ...]] | NotModified: ...

    async def items(
        self, *, if_none_match: str | None = None, **options: Unpack[ReleaseOptions]
    ) -> Response[tuple[Item, ...]] | NotModified:
        """Fetch the full item catalogue in one call.

        It holds every shop item, starter, relic, curio, consumable, god item and aspect,
        plus the reserved identity of items removed from the game.

        This is a large response (about 300 kB) and counts toward the bulk limit of 30
        requests per minute, so keep the result and revalidate it with ``if_none_match``.

        The options are described in ``ReleaseOptions``.
        """
        return await self._send(requests.items(**options), if_none_match)

    @overload
    async def item(
        self, item: str, **options: Unpack[ReleaseOptions]
    ) -> Response[ItemDetail]: ...

    @overload
    async def item(
        self, item: str, *, if_none_match: str | None, **options: Unpack[ReleaseOptions]
    ) -> Response[ItemDetail] | NotModified: ...

    async def item(
        self, item: str, *, if_none_match: str | None = None, **options: Unpack[ReleaseOptions]
    ) -> Response[ItemDetail] | NotModified:
        """Fetch one item, with the names of the items its recipe refers to.

        ``item`` is an item or aspect ID such as ``"item_2"``, a slug, the display name
        (``"Adamantine Sickle"``) or a part of a name that matches one item only. IDs are
        the stable choice. It is percent-encoded for you and must not be empty; one that
        matches nothing raises an ``ApiError`` with ``ErrorCode.NOT_FOUND``.

        When a partial name was matched, ``ItemDetail.requested`` says what it resolved to.

        The options are described in ``ReleaseOptions``.
        """
        return await self._send(requests.item(item, **options), if_none_match)

    @overload
    async def patches(
        self, **options: Unpack[ReleaseOptions]
    ) -> Response[tuple[Patch, ...]]: ...

    @overload
    async def patches(
        self, *, if_none_match: str | None, **options: Unpack[ReleaseOptions]
    ) -> Response[tuple[Patch, ...]] | NotModified: ...

    async def patches(
        self, *, if_none_match: str | None = None, **options: Unpack[ReleaseOptions]
    ) -> Response[tuple[Patch, ...]] | NotModified:
        """List the game's patches, newest first.

        A patch with ``stats_window`` set can be used as a stats window; one with
        ``recent_builds`` set has kept builds. The live patch is the one without an
        ``ends_at``.

        The options are described in ``ReleaseOptions``.
        """
        return await self._send(requests.patches(**options), if_none_match)

    @overload
    async def ranks(
        self, **options: Unpack[RanksOptions]
    ) -> Response[tuple[LadderRank, ...]]: ...

    @overload
    async def ranks(
        self, *, if_none_match: str | None, **options: Unpack[RanksOptions]
    ) -> Response[tuple[LadderRank, ...]] | NotModified: ...

    async def ranks(
        self, *, if_none_match: str | None = None, **options: Unpack[RanksOptions]
    ) -> Response[tuple[LadderRank, ...]] | NotModified:
        """Read the ranked ladder from the lowest rank to the highest.

        With ``sr`` set, only the ranks whose SR range contains that value are returned.
        That is usually one, but Demigod and Deity share a range.

        ``LadderRank.stats_rank`` names the ``Rank`` to ask stats for.

        The options are described in ``RanksOptions``.
        """
        return await self._send(requests.ranks(**options), if_none_match)

    @overload
    async def search(
        self, query: str, **options: Unpack[SearchOptions]
    ) -> Response[SearchResults]: ...

    @overload
    async def search(
        self, query: str, *, if_none_match: str | None, **options: Unpack[SearchOptions]
    ) -> Response[SearchResults] | NotModified: ...

    async def search(
        self, query: str, *, if_none_match: str | None = None, **options: Unpack[SearchOptions]
    ) -> Response[SearchResults] | NotModified:
        """Search the catalogue for gods, items and aspects by name, slug, ID or effect text.

        ``query`` is 1 to 128 characters. Names, slugs and IDs match first, then tooltip,
        keyword and stat text (``"anti heal"``). When nothing matches as typed, the API
        tries the spelling and then initials; ``SearchMatch.matched_on`` says which one
        found a match.

        A search that matches nothing is not an error: ``matches`` is empty and ``notes``
        says why.

        The options are described in ``SearchOptions``.
        """
        return await self._send(requests.search(query, **options), if_none_match)

    @overload
    async def names(
        self, **options: Unpack[ReleaseOptions]
    ) -> Response[tuple[NameEntry, ...]]: ...

    @overload
    async def names(
        self, *, if_none_match: str | None, **options: Unpack[ReleaseOptions]
    ) -> Response[tuple[NameEntry, ...]] | NotModified: ...

    async def names(
        self, *, if_none_match: str | None = None, **options: Unpack[ReleaseOptions]
    ) -> Response[tuple[NameEntry, ...]] | NotModified:
        """Fetch the name index: the ID, kind, slug and name of every god, item and aspect.

        Keep it to resolve names to IDs offline instead of calling ``search`` for each one.

        The options are described in ``ReleaseOptions``.
        """
        return await self._send(requests.names(**options), if_none_match)

    @overload
    async def god_stats(
        self, rank: Rank, **options: Unpack[GodStatsOptions]
    ) -> Response[GodStatsList]: ...

    @overload
    async def god_stats(
        self, rank: Rank, *, if_none_match: str | None, **options: Unpack[GodStatsOptions]
    ) -> Response[GodStatsList] | NotModified: ...

    async def god_stats(
        self,
        rank: Rank,
        *,
        if_none_match: str | None = None,
        **options: Unpack[GodStatsOptions],
    ) -> Response[GodStatsList] | NotModified:
        """Fetch the stats of every god with ranked Conquest games at ``rank`` and above.

        The API assigns no tier or grade. For a tier list it suggests
        ``sort=GodStatsSort.WIN_RATE_LOWER_BOUND`` with ``min_games=50``.

        The options are described in ``GodStatsOptions``.
        """
        return await self._send(requests.god_stats(rank, **options), if_none_match)

    @overload
    async def god_stats_detail(
        self, god: str, rank: Rank, **options: Unpack[GodStatsDetailOptions]
    ) -> Response[GodStatsDetail]: ...

    @overload
    async def god_stats_detail(
        self,
        god: str,
        rank: Rank,
        *,
        if_none_match: str | None,
        **options: Unpack[GodStatsDetailOptions],
    ) -> Response[GodStatsDetail] | NotModified: ...

    async def god_stats_detail(
        self,
        god: str,
        rank: Rank,
        *,
        if_none_match: str | None = None,
        **options: Unpack[GodStatsDetailOptions],
    ) -> Response[GodStatsDetail] | NotModified:
        """Fetch one god's detailed stats: totals, roles, aspects, items and matchups.

        ``god`` is a god ID such as ``"god_18"``, a slug, the display name (``"Achilles"``)
        or a part of a name that matches one god only. IDs are the stable choice. It is
        percent-encoded for you and must not be empty; one that matches nothing raises an
        ``ApiError`` with ``ErrorCode.NOT_FOUND``.

        The API returns the 10 most played rows of each list by default, and only finished
        core items. The matchups are the most played enemies, not the best or worst ones. A
        god without games in scope has zero counts and ``None`` rates; it is not an error.

        The options are described in ``GodStatsDetailOptions``.
        """
        return await self._send(requests.god_stats_detail(god, rank, **options), if_none_match)

    @overload
    async def bulk_god_details(
        self, rank: Rank, **options: Unpack[BulkGodDetailsOptions]
    ) -> Response[GodDetailsList]: ...

    @overload
    async def bulk_god_details(
        self, rank: Rank, *, if_none_match: str | None, **options: Unpack[BulkGodDetailsOptions]
    ) -> Response[GodDetailsList] | NotModified: ...

    async def bulk_god_details(
        self,
        rank: Rank,
        *,
        if_none_match: str | None = None,
        **options: Unpack[BulkGodDetailsOptions],
    ) -> Response[GodDetailsList] | NotModified:
        """Fetch the detailed stats of every god in one call.

        This is a large response (several megabytes) and counts toward the bulk limit of 30
        requests per minute, so keep the result and revalidate it with ``if_none_match``.

        Unlike ``god_stats_detail``, every row of every list is returned by default and the
        core item lists keep items of every tier.

        The options are described in ``BulkGodDetailsOptions``.
        """
        return await self._send(requests.bulk_god_details(rank, **options), if_none_match)

    @overload
    async def god_rank_stats(
        self, god: str, **options: Unpack[GodRankStatsOptions]
    ) -> Response[GodRankStats]: ...

    @overload
    async def god_rank_stats(
        self, god: str, *, if_none_match: str | None, **options: Unpack[GodRankStatsOptions]
    ) -> Response[GodRankStats] | NotModified: ...

    async def god_rank_stats(
        self,
        god: str,
        *,
        if_none_match: str | None = None,
        **options: Unpack[GodRankStatsOptions],
    ) -> Response[GodRankStats] | NotModified:
        """Fetch one god's results by rank: in each exclusive SR band and at each rank floor.

        ``god`` is a god ID such as ``"god_18"``, a slug, the display name (``"Achilles"``)
        or a part of a name that matches one god only. IDs are the stable choice. It is
        percent-encoded for you and must not be empty; one that matches nothing raises an
        ``ApiError`` with ``ErrorCode.NOT_FOUND``.

        This endpoint takes no rank, because it answers for all of them. One patch can hold
        few games per band, so consider ``window=StatsWindow.DAYS_30``.

        The options are described in ``GodRankStatsOptions``.
        """
        return await self._send(requests.god_rank_stats(god, **options), if_none_match)

    @overload
    async def god_matchups(
        self, god: str, rank: Rank, **options: Unpack[GodMatchupsOptions]
    ) -> Response[GodMatchups]: ...

    @overload
    async def god_matchups(
        self,
        god: str,
        rank: Rank,
        *,
        if_none_match: str | None,
        **options: Unpack[GodMatchupsOptions],
    ) -> Response[GodMatchups] | NotModified: ...

    async def god_matchups(
        self,
        god: str,
        rank: Rank,
        *,
        if_none_match: str | None = None,
        **options: Unpack[GodMatchupsOptions],
    ) -> Response[GodMatchups] | NotModified:
        """Fetch one god's results against enemy gods, measured against its own win rate.

        ``god`` is a god ID such as ``"god_18"``, a slug, the display name (``"Achilles"``)
        or a part of a name that matches one god only. IDs are the stable choice. It is
        percent-encoded for you and must not be empty; one that matches nothing raises an
        ``ApiError`` with ``ErrorCode.NOT_FOUND``.

        The API returns the 5 worst matchups of the last 30 days with at least 30 games by
        default. ``opponent`` asks for one pair even when it has fewer games, so check its
        game count before quoting its win rate.

        The options are described in ``GodMatchupsOptions``.
        """
        return await self._send(requests.god_matchups(god, rank, **options), if_none_match)

    @overload
    async def counter_picks(
        self,
        rank: Rank,
        role: Role,
        opponents: Iterable[str],
        **options: Unpack[CounterPickOptions],
    ) -> Response[CounterPickList]: ...

    @overload
    async def counter_picks(
        self,
        rank: Rank,
        role: Role,
        opponents: Iterable[str],
        *,
        if_none_match: str | None,
        **options: Unpack[CounterPickOptions],
    ) -> Response[CounterPickList] | NotModified: ...

    async def counter_picks(
        self,
        rank: Rank,
        role: Role,
        opponents: Iterable[str],
        *,
        if_none_match: str | None = None,
        **options: Unpack[CounterPickOptions],
    ) -> Response[CounterPickList] | NotModified:
        """Find the best picks for ``role`` against one to five named opponents.

        Each opponent is a god ID, slug or name. None, more than five, or a name that is
        blank or holds a comma raises ``InvalidOpponentsError`` before anything is sent.

        An opponent counts whatever role it is played in. By default the API answers for the
        last 30 days, best first, with at least 30 games against each opponent.

        The options are described in ``CounterPickOptions``.
        """
        return await self._send(
            requests.counter_picks(rank, role, opponents, **options), if_none_match
        )

    @overload
    async def aspect_stats(
        self, rank: Rank, **options: Unpack[AspectStatsOptions]
    ) -> Response[AspectStatsList]: ...

    @overload
    async def aspect_stats(
        self, rank: Rank, *, if_none_match: str | None, **options: Unpack[AspectStatsOptions]
    ) -> Response[AspectStatsList] | NotModified: ...

    async def aspect_stats(
        self,
        rank: Rank,
        *,
        if_none_match: str | None = None,
        **options: Unpack[AspectStatsOptions],
    ) -> Response[AspectStatsList] | NotModified:
        """Fetch how each god performs with its aspect, next to how it performs without it.

        Check the games on both sides before quoting a ``delta``: an aspect few players take
        makes for a small sample.

        The options are described in ``AspectStatsOptions``.
        """
        return await self._send(requests.aspect_stats(rank, **options), if_none_match)

    @overload
    async def item_stats(
        self, rank: Rank, **options: Unpack[ItemStatsOptions]
    ) -> Response[ItemStatsList]: ...

    @overload
    async def item_stats(
        self, rank: Rank, *, if_none_match: str | None, **options: Unpack[ItemStatsOptions]
    ) -> Response[ItemStatsList] | NotModified: ...

    async def item_stats(
        self,
        rank: Rank,
        *,
        if_none_match: str | None = None,
        **options: Unpack[ItemStatsOptions],
    ) -> Response[ItemStatsList] | NotModified:
        """Fetch how often each item is held in each equipment slot and how its holders fare.

        A starter and its upgrade share one row, under the base starter. Aspects are not
        items here. Item win rates favour long, won games, so compare items within a slot.

        ``effect`` finds equipment by what it does, such as ``"anti heal"``; each row then
        carries an ``excerpt`` of the matching text.

        The options are described in ``ItemStatsOptions``.
        """
        return await self._send(requests.item_stats(rank, **options), if_none_match)

    @overload
    async def item_stats_detail(
        self, item: str, rank: Rank, **options: Unpack[ItemStatsDetailOptions]
    ) -> Response[ItemStatsDetail]: ...

    @overload
    async def item_stats_detail(
        self,
        item: str,
        rank: Rank,
        *,
        if_none_match: str | None,
        **options: Unpack[ItemStatsDetailOptions],
    ) -> Response[ItemStatsDetail] | NotModified: ...

    async def item_stats_detail(
        self,
        item: str,
        rank: Rank,
        *,
        if_none_match: str | None = None,
        **options: Unpack[ItemStatsDetailOptions],
    ) -> Response[ItemStatsDetail] | NotModified:
        """Fetch one item's record in each slot it is held in and the gods that hold it most.

        ``item`` is an item or aspect ID such as ``"item_2"``, a slug, the display name
        (``"Adamantine Sickle"``) or a part of a name that matches one item only. IDs are
        the stable choice. It is percent-encoded for you and must not be empty; one that
        matches nothing raises an ``ApiError`` with ``ErrorCode.NOT_FOUND``.

        A starter upgrade is answered with its base starter's stats, and
        ``ItemUsageStats.requested`` names the upgrade. An aspect has no slots: its answer
        fills ``ItemUsageStats.aspects`` instead.

        The options are described in ``ItemStatsDetailOptions``.
        """
        return await self._send(
            requests.item_stats_detail(item, rank, **options), if_none_match
        )

    @overload
    async def rank_trends(
        self, **options: Unpack[RankTrendsOptions]
    ) -> Response[RankTrends]: ...

    @overload
    async def rank_trends(
        self, *, if_none_match: str | None, **options: Unpack[RankTrendsOptions]
    ) -> Response[RankTrends] | NotModified: ...

    async def rank_trends(
        self, *, if_none_match: str | None = None, **options: Unpack[RankTrendsOptions]
    ) -> Response[RankTrends] | NotModified:
        """Fetch how each god's results change from the lowest SR band to the highest.

        The endpoint takes no rank. By default the API answers for the last 30 days, most
        games first. Ordering by ``RISE`` or ``FALL`` leaves out gods without a
        ``band_delta``.

        The options are described in ``RankTrendsOptions``.
        """
        return await self._send(requests.rank_trends(**options), if_none_match)

    @overload
    async def patch_trends(
        self, rank: Rank, **options: Unpack[PatchTrendsOptions]
    ) -> Response[PatchTrends]: ...

    @overload
    async def patch_trends(
        self, rank: Rank, *, if_none_match: str | None, **options: Unpack[PatchTrendsOptions]
    ) -> Response[PatchTrends] | NotModified: ...

    async def patch_trends(
        self,
        rank: Rank,
        *,
        if_none_match: str | None = None,
        **options: Unpack[PatchTrendsOptions],
    ) -> Response[PatchTrends] | NotModified:
        """Fetch how each god's win rate and pick rate changed from the previous patch.

        A change is not a patch note: it can come from the patch, from who plays the god, or
        from chance.

        The list is empty when the previous patch has no stats. While the current patch's
        stats are not computed yet, the call raises an ``ApiError`` with
        ``ErrorCode.STATS_PENDING``.

        The options are described in ``PatchTrendsOptions``.
        """
        return await self._send(requests.patch_trends(rank, **options), if_none_match)

    @overload
    async def bulk_recent_builds(
        self, rank: Rank, **options: Unpack[BulkRecentBuildsOptions]
    ) -> Response[RecentBuildsList]: ...

    @overload
    async def bulk_recent_builds(
        self,
        rank: Rank,
        *,
        if_none_match: str | None,
        **options: Unpack[BulkRecentBuildsOptions],
    ) -> Response[RecentBuildsList] | NotModified: ...

    async def bulk_recent_builds(
        self,
        rank: Rank,
        *,
        if_none_match: str | None = None,
        **options: Unpack[BulkRecentBuildsOptions],
    ) -> Response[RecentBuildsList] | NotModified:
        """Fetch the recent builds of every god in one call.

        This is a large response (about 12 MB at Master and above) and counts toward the
        bulk limit of 30 requests per minute, so keep the result and revalidate it with
        ``if_none_match``.

        The API keeps only the newest builds per god, rank and role, and none older than 30
        days. Before a release's builds are published the call raises an ``ApiError`` with
        ``ErrorCode.BUILDS_PENDING``.

        The options are described in ``BulkRecentBuildsOptions``.
        """
        return await self._send(requests.bulk_recent_builds(rank, **options), if_none_match)

    @overload
    async def god_recent_builds(
        self, god: str, rank: Rank, **options: Unpack[GodRecentBuildsOptions]
    ) -> Response[GodRecentBuilds]: ...

    @overload
    async def god_recent_builds(
        self,
        god: str,
        rank: Rank,
        *,
        if_none_match: str | None,
        **options: Unpack[GodRecentBuildsOptions],
    ) -> Response[GodRecentBuilds] | NotModified: ...

    async def god_recent_builds(
        self,
        god: str,
        rank: Rank,
        *,
        if_none_match: str | None = None,
        **options: Unpack[GodRecentBuildsOptions],
    ) -> Response[GodRecentBuilds] | NotModified:
        """Fetch what players ended real ranked matches holding on one god, newest first.

        ``god`` is a god ID such as ``"god_18"``, a slug, the display name (``"Achilles"``)
        or a part of a name that matches one god only. IDs are the stable choice. It is
        percent-encoded for you and must not be empty; one that matches nothing raises an
        ``ApiError`` with ``ErrorCode.NOT_FOUND``.

        Equipment is in display order, not in the order it was bought, which the API does
        not know. Before a release's builds are published the call raises an ``ApiError``
        with ``ErrorCode.BUILDS_PENDING``.

        The options are described in ``GodRecentBuildsOptions``.
        """
        return await self._send(requests.god_recent_builds(god, rank, **options), if_none_match)

    @overload
    async def _send(self, request: requests.Request[T], etag: None) -> T: ...

    @overload
    async def _send(
        self, request: requests.Request[T], etag: str | None
    ) -> T | NotModified: ...

    async def _send(self, request: requests.Request[T], etag: str | None) -> T | NotModified:
        """Send ``request`` until it succeeds or the retry policy gives up."""
        retries = 0
        while True:
            try:
                return await self._send_once(request, etag)
            except SmiteBrainError as error:
                wait = self._wait_after(request, error, retries)
                if wait is None:
                    raise
            await anyio.sleep(wait)
            retries += 1

    async def _send_once(
        self, request: requests.Request[T], etag: str | None
    ) -> T | NotModified:
        with transport_errors():
            response = await self._http.send(
                self._prepare(self._http, request, etag), stream=True
            )
            try:
                body = await response.aread()
            except httpx.RequestError:
                if response.is_success:
                    raise
                body = b""  # The status is still worth reporting.
            finally:
                await response.aclose()
        return interpret(request, response, body, conditional=etag is not None)
