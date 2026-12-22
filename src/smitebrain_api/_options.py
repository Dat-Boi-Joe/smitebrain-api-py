"""The optional arguments of each endpoint.

Client methods take these as keyword arguments. The types are public so that options
can be built up as a dictionary and passed on::

    options: GodStatsOptions = {"role": Role.JUNGLE, "min_games": 50}
    client.god_stats(Rank.MASTER, **options)

An option that is left out or ``None`` is not sent, so the API's own default applies.
"""

from collections.abc import Iterable
from typing import TypedDict

from ._base import PatchId
from ._enums import (
    AspectStatsOrder,
    BuildResult,
    CounterPickOrder,
    GodStatsSort,
    ItemSlot,
    ItemStatsSort,
    MatchupOrder,
    PatchTrendsOrder,
    RankTrendsOrder,
    RecordType,
    Role,
    RoleFilter,
    StatsWindow,
)


class ReleaseOptions(TypedDict, total=False):
    """The option every endpoint that serves release data takes."""

    release: str | None
    """Pin the request to this release ID, as read from the manifest, so that several
    requests return one consistent data set. Unpinned, the API answers from its
    current release. Once the API moves on, a pinned request fails with
    ``ErrorCode.RELEASE_EXPIRED`` (HTTP 410): read the manifest again.
    """


class RanksOptions(ReleaseOptions, total=False):
    """Options of ``ranks``."""

    sr: int | None
    """Return only the ladder ranks that contain this Skill Rating (SR). Unset, the API
    returns the whole ladder.
    """


class SearchOptions(ReleaseOptions, total=False):
    """Options of ``search``."""

    types: Iterable[RecordType] | None
    """Return only records of these kinds. The API default is every kind. An empty list
    is not sent, so it also means every kind.
    """

    limit: int | None
    """Return at most this many matches, from 1 to 500. The API default is 20."""


class GodStatsOptions(ReleaseOptions, total=False):
    """Options of ``god_stats``."""

    role: Role | None
    """Count only games played in this role. The API default is all roles."""

    window: StatsWindow | PatchId | None
    """The time window. The API default is the current patch."""

    sort: GodStatsSort | None
    """The field to sort by, descending. The API default is games."""

    min_games: int | None
    """Keep only gods with at least this many games, from 0 to 100,000. The API default
    is 0.
    """

    limit: int | None
    """Return at most this many gods, from 1 to 500. The API default is every god."""


class GodStatsDetailOptions(ReleaseOptions, total=False):
    """Options of ``god_stats_detail``."""

    role: Role | RoleFilter | None
    """Count only games played in this role, or in the god's main role. The API default
    is all roles.
    """

    window: StatsWindow | PatchId | None
    """The time window. The API default is the current patch."""

    min_games: int | None
    """Keep only rows with at least this many games in the aspect, item and matchup
    lists, from 0 to 100,000. The API default is 0.
    """

    limit: int | None
    """Return at most this many rows in each aspect, item and matchup list, from 1 to
    500. The API default is 10.
    """

    include_components: bool | None
    """Whether the core item list includes items below tier 3, which are components of
    finished items. The API default is ``False``.
    """


class BulkGodDetailsOptions(ReleaseOptions, total=False):
    """Options of ``bulk_god_details``."""

    role: Role | None
    """Count only games played in this role. The API default is all roles."""

    window: StatsWindow | PatchId | None
    """The time window. The API default is the current patch."""

    min_games: int | None
    """Keep only rows with at least this many games in each god's aspect, item and
    matchup lists, from 0 to 100,000. It does not remove gods. The API default is 0.
    """

    limit: int | None
    """Return at most this many rows in each aspect, item and matchup list of each god,
    from 1 to 500. It does not limit the number of gods. The API default is every
    row.
    """


class GodRankStatsOptions(ReleaseOptions, total=False):
    """Options of ``god_rank_stats``."""

    role: Role | RoleFilter | None
    """Count only games played in this role, or in the god's main role. The API default
    is all roles.
    """

    window: StatsWindow | PatchId | None
    """The time window. The API default is the current patch."""


class GodMatchupsOptions(ReleaseOptions, total=False):
    """Options of ``god_matchups``."""

    role: Role | RoleFilter | None
    """Count only games the god played in this role, or in its main role. The API
    default is all roles.
    """

    window: StatsWindow | PatchId | None
    """The time window. The API default is the last 30 days, not the current patch,
    because one patch gives few games per pair.
    """

    opponent: str | None
    """An enemy god, by ID, slug or name, whose pair is returned even if it has fewer
    games than ``min_games``.
    """

    opponent_role: Role | None
    """Keep only enemy gods whose most played role, at this rank and window, is this
    one. Each pair still counts every game against that god, in any role.
    """

    min_games: int | None
    """Keep only pairs with at least this many games, from 0 to 100,000. The API default
    is 30.
    """

    limit: int | None
    """Return at most this many matchups, from 1 to 500. The API default is 5."""

    order: MatchupOrder | None
    """Which matchups to return and in what order. The API default is
    ``MatchupOrder.WORST``.
    """


class AspectStatsOptions(ReleaseOptions, total=False):
    """Options of ``aspect_stats``."""

    role: Role | RoleFilter | None
    """Count only games played in this role. The API default is all roles.
    ``RoleFilter.MAIN`` means the main role of one god, so the API accepts it only
    together with ``god``.
    """

    window: StatsWindow | PatchId | None
    """The time window. The API default is the current patch."""

    god: str | None
    """Return only this god's aspect: a god ID, slug or name. The API default is every
    god.
    """

    order: AspectStatsOrder | None
    """The order of the list. The API default is most used first."""

    min_games: int | None
    """Keep only aspects with at least this many games, from 0 to 100,000. For the
    orders ``BEST`` and ``WORST`` the no-aspect side needs as many too. The API
    default is 0 for most used and 50 for best and worst;
    ``AspectStatsList.min_games`` reports the threshold it used.
    """

    limit: int | None
    """Return at most this many aspects, from 1 to 500. The API default is every aspect.
    """


class CounterPickOptions(ReleaseOptions, total=False):
    """Options of ``counter_picks``."""

    window: StatsWindow | PatchId | None
    """The time window. The API default for this endpoint is the last 30 days, not the
    current patch, because one patch gives few games per pair of gods.
    """

    order: CounterPickOrder | None
    """The order of the picks. The API default is best first."""

    min_games: int | None
    """Keep a pick only if it has at least this many games against each named opponent,
    from 0 to 100,000. The API default is 30. With 0, a pick can appear with games
    against only some of the opponents.
    """

    limit: int | None
    """Return at most this many picks, from 1 to 500. The API default is every pick."""


class ItemStatsOptions(ReleaseOptions, total=False):
    """Options of ``item_stats``."""

    role: Role | None
    """Count only games played in this role. The API default is all roles."""

    window: StatsWindow | PatchId | None
    """The time window. The API default is the current patch."""

    sort: ItemStatsSort | None
    """The field to sort by, descending. The API default is use rate."""

    slot: ItemSlot | None
    """Keep only this equipment slot. The API default is every item slot."""

    effect: str | None
    """Keep only items whose text matches these words, or a short form such as
    ``"cdr"``, ``"anti heal"``, ``"crit"`` or ``"stun"``; 1 to 128 characters.
    Matching is by words, so ``"slow"`` also finds slow immunity. Each matching row
    then carries an ``excerpt``.
    """

    min_games: int | None
    """Keep only rows with at least this many games, from 0 to 100,000. The API default
    is 0.
    """

    limit: int | None
    """Return at most this many rows, from 1 to 500. The API default is every row."""

    include_components: bool | None
    """Whether the core slot includes items below tier 3, which are components of
    finished items. The API default is ``False``.
    """


class ItemStatsDetailOptions(ReleaseOptions, total=False):
    """Options of ``item_stats_detail``."""

    role: Role | None
    """Count only games played in this role. The API default is all roles."""

    window: StatsWindow | PatchId | None
    """The time window. The API default is the current patch."""


class RankTrendsOptions(ReleaseOptions, total=False):
    """Options of ``rank_trends``."""

    role: Role | None
    """Count only games played in this role. The API default is all roles."""

    window: StatsWindow | PatchId | None
    """The time window. The API default for this endpoint is the last 30 days, not the
    current patch.
    """

    min_games: int | None
    """The games the Obsidian-only band and the Demigod+ band must each have for a god
    to get a ``band_delta``, from 0 to 100,000. The API default is 50.
    """

    limit: int | None
    """Return at most this many gods, from 1 to 500. The API default is every god."""

    order: RankTrendsOrder | None
    """The order of the gods. The API default is most games first."""


class PatchTrendsOptions(ReleaseOptions, total=False):
    """Options of ``patch_trends``."""

    role: Role | RoleFilter | None
    """Count only games played in this role, or in the god's main role. The API default
    is all roles. The API accepts ``RoleFilter.MAIN`` only together with ``god``.
    """

    god: str | None
    """Return only this god, by name, slug or ID, even when it has fewer games than the
    minimum. The API default is every god.
    """

    min_games: int | None
    """Keep only gods with at least this many games on each of the two patches, from 0
    to 100,000. The API default is 100. The API ignores it when ``god`` is set.
    """

    limit: int | None
    """Return at most this many gods, from 1 to 500. The API default is every god."""

    order: PatchTrendsOrder | None
    """The order of the gods. The API default is the biggest win-rate gains first."""


class BulkRecentBuildsOptions(ReleaseOptions, total=False):
    """Options of ``bulk_recent_builds``."""

    role: Role | None
    """Keep only builds played in this role. The API default is all roles."""

    window: StatsWindow | PatchId | None
    """The time window the matches were played in. The API default is the last 30 days,
    which is also the longest: builds are not kept longer. A patch ID works only for
    a patch that still has kept builds.
    """


class GodRecentBuildsOptions(ReleaseOptions, total=False):
    """Options of ``god_recent_builds``."""

    role: Role | RoleFilter | None
    """Keep only builds played in this role, or in the god's main role. The API default
    is all roles.
    """

    window: StatsWindow | PatchId | None
    """The time window the matches were played in. The API default is the last 30 days,
    which is also the longest: builds are not kept longer. A patch ID works only for
    a patch that still has kept builds.
    """

    result: BuildResult | None
    """Keep only builds from wins, or only from losses. The API default is both."""

    limit: int | None
    """Return at most this many builds, newest first, from 1 to 500. The API default is
    every build.
    """


class FeedbackOptions(TypedDict, total=False):
    """Options of ``feedback``."""

    tool: str | None
    """The MCP tool the report is about, in at most 100 characters."""

    route: str | None
    """The REST route the report is about, such as ``"/v1/gods"``, in at most 100
    characters.
    """

    details: str | None
    """What was sent and what came back, in at most 2000 characters."""
