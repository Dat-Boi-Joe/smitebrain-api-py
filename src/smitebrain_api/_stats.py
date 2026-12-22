"""God, item, aspect, matchup, rank and patch stats."""

from collections.abc import Mapping

from pydantic import Field

from ._base import U32, U64, Model, Open
from ._catalogue import RequestedItem
from ._enums import ItemSlot, ItemStatsKind, ItemType, Rank, RankBand, Role
from ._scope import BoundedWinRecord, RankFloor, RowCount, StatsSample, WindowScope, WinRecord


class GodRoleStats(BoundedWinRecord):
    """A god's results in one role.

    ``games`` counts player-games in this role.
    """

    role: Open[Role]
    """The role."""

    share: float | None = None
    """This role's share of the god's games with a known role, from 0 to 1."""


class StatAverages(Model):
    """Averages per player-game that reports the metric. A ``None`` field means no game
    reported it.
    """

    kills: float | None = None
    """Kills."""

    deaths: float | None = None
    """Deaths."""

    assists: float | None = None
    """Assists."""

    damage: float | None = None
    """Damage dealt to players."""

    damage_mitigated: float | None = None
    """Damage mitigated."""

    damage_taken: float | None = None
    """Damage taken."""


class GodStats(BoundedWinRecord):
    """How one god performs in a stats cohort."""

    god: str
    """God ID, such as ``"god_87"``."""

    pick_rate: float | None = None
    """Estimated share of matches in which a qualifying player picked the god, from 0 to
    1.
    """

    roles: tuple[GodRoleStats, ...] = ()
    """The god's results in each role it was played in, most played first. The role
    filter does not narrow this list.
    """

    averages: StatAverages = Field(default_factory=StatAverages)
    """Per-game averages."""


class GodStatsList(Model):
    """God stats for one ranked Conquest cohort, as returned by ``GET /v1/stats/gods``."""

    gods: tuple[GodStats, ...]
    """One entry per god with games in scope, in the requested sort order."""

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    sample: StatsSample | None = None
    """The whole cohort the gods are drawn from."""

    count: RowCount | None = None
    """How many gods passed the filters and how many were returned."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the god IDs in this response, keyed by ID."""


class GodAspectStats(BoundedWinRecord):
    """A god's results with one aspect, or with confirmed no aspect."""

    aspect: str | None = None
    """Aspect ID, such as ``"aspect_27"``. ``None`` is the row for games played with
    confirmed no aspect.
    """

    use_rate: float | None = None
    """Share of the god's games played with this aspect, from 0 to 1."""


class GodStarterStats(BoundedWinRecord):
    """A god's results with one starter item. The starter's upgrade is folded into the
    same row, because an upgrade only shows up in longer games.
    """

    item: str
    """Item ID of the base starter, such as ``"item_153"``."""

    use_rate: float | None = None
    """Share of the god's games with this starter, from 0 to 1."""

    upgrades_to: str | None = None
    """Item ID of the upgraded starter, or ``None`` if it has no upgrade."""

    upgraded_games: U64 = 0
    """How many of the games ended holding the upgraded starter."""


class GodItemStats(BoundedWinRecord):
    """A god's results with one relic or curio."""

    item: str
    """Item ID, such as ``"item_101"``."""

    use_rate: float | None = None
    """Share of the god's games with this item in the slot, from 0 to 1."""


class GodCoreItemStats(BoundedWinRecord):
    """A god's results with one item in its main inventory."""

    item: str
    """Item ID, such as ``"item_110"``."""

    use_rate: float | None = None
    """Share of the god's games with this item in the main inventory, from 0 to 1."""

    type: Open[ItemType]
    """What the catalogue says the item is."""

    tier: U32 | None = None
    """Shop tier. Tier 3 items are finished; lower tiers are components. ``None`` means
    the shop assigns the item no tier.
    """


class MatchupStats(BoundedWinRecord):
    """A god's results against one enemy god.

    ``games`` counts player-games with that god on the enemy team, whatever the
    enemy's own rank or role.
    """

    opponent: str
    """God ID of the enemy, such as ``"god_83"``."""

    delta: float | None = None
    """The matchup's win rate minus the god's own win rate in the same scope, from -1 to
    1. ``None`` with no games.
    """

    opponent_role: Open[Role] | None = None
    """The enemy god's most played role at this rank and window, across all its games.
    ``None`` if no role is known.
    """


class GodDetail(GodStats):
    """A god's totals with its aspect, item and matchup lists. Each list is sorted by
    games, most first.

    A known god without games in scope has zero counts, ``None`` rates and empty
    lists.
    """

    aspects: tuple[GodAspectStats, ...] = ()
    """Results with each aspect, and with confirmed no aspect."""

    unknown_aspect_games: U64 = 0
    """Games in which the player's aspect choice is unknown. They are in no row of
    ``aspects``.
    """

    starters: tuple[GodStarterStats, ...] = ()
    """Starter items. A starter and its upgrade share one row."""

    relics: tuple[GodItemStats, ...] = ()
    """Relics."""

    curios: tuple[GodItemStats, ...] = ()
    """Curios."""

    core: tuple[GodCoreItemStats, ...] = ()
    """Items held in the six main inventory slots at match end. Relic upgrades count as
    core items.

    For one god the API leaves out items below tier 3 unless
    ``GodStatsDetailOptions.include_components`` asks for them. The bulk details keep
    every tier.
    """

    matchups: tuple[MatchupStats, ...] = ()
    """Results against enemy gods, most played first. Each row's ``delta`` is measured
    against ``win_rate``.
    """


class GodDetailCounts(Model):
    """Row counts for each list of a ``GodDetail``."""

    aspects: RowCount
    """Rows of ``GodDetail.aspects``."""

    starters: RowCount
    """Rows of ``GodDetail.starters``."""

    relics: RowCount
    """Rows of ``GodDetail.relics``."""

    curios: RowCount
    """Rows of ``GodDetail.curios``."""

    core: RowCount
    """Rows of ``GodDetail.core``."""

    matchups: RowCount
    """Rows of ``GodDetail.matchups``."""


class GodStatsDetail(Model):
    """One god's detailed stats, as returned by ``GET /v1/stats/gods/{god}``."""

    god: GodDetail
    """The god's totals and its aspect, item and matchup lists."""

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    sample: StatsSample | None = None
    """The whole cohort the god's games are drawn from."""

    count: GodDetailCounts | None = None
    """For each list, how many rows passed the filters and how many were returned."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the god, item and aspect IDs in this response, keyed by ID."""


class GodDetailsList(Model):
    """Detailed stats for every god of one ranked Conquest cohort, as returned by ``GET
    /v1/stats/god-details``.
    """

    gods: tuple[GodDetail, ...]
    """One entry per god with games in scope, most played first."""

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    sample: StatsSample | None = None
    """The whole cohort the gods are drawn from."""

    count: RowCount | None = None
    """How many gods have games in scope and how many were returned."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the god, item and aspect IDs in this response, keyed by ID."""


class RankBandStats(BoundedWinRecord):
    """A god's results in one exclusive SR band.

    ``games`` counts player-games in the band.
    """

    band: Open[RankBand]
    """Which band this is."""

    min_sr: U32
    """Lowest SR in the band."""

    max_sr: U32 | None = None
    """Highest SR in the band. ``None`` for the top band, which has no upper limit."""


class RankFloorStats(BoundedWinRecord):
    """A god's results at one rank floor, which includes every higher rank.

    ``games`` counts player-games at this rank and above.
    """

    rank: RankFloor
    """The rank floor."""

    pick_rate: float | None = None
    """Estimated share of matches in which a player at or above the floor picked the
    god, from 0 to 1.
    """


class RankFloorSamples(Model):
    """The whole cohort at each rank floor: every god's games, not only one god's."""

    obsidian: StatsSample
    """Obsidian and above."""

    master: StatsSample
    """Master and above."""

    demigod: StatsSample
    """Demigod and above."""

    def for_rank(self, rank: Rank) -> StatsSample:
        """The cohort at ``rank`` and above."""
        match rank:
            case Rank.OBSIDIAN:
                return self.obsidian
            case Rank.MASTER:
                return self.master
            case Rank.DEMIGOD:
                return self.demigod


class GodRankStats(Model):
    """One god's results by rank, as returned by ``GET /v1/stats/gods/{god}/ranks``.

    ``bands`` splits the god's games into SR ranges that do not overlap, so it shows
    how the god performs at each level of play. ``floors`` gives the same games as
    the rank floors the other stats endpoints filter by, where each floor includes
    every higher rank.
    """

    god: str
    """God ID of the god that answered, such as ``"god_18"``."""

    bands: tuple[RankBandStats, ...] = ()
    """The god's results in each exclusive SR band, lowest band first."""

    band_delta: float | None = None
    """The win rate in the Demigod-and-above band minus the win rate in the
    Obsidian-only band, from -1 to 1: positive when the god does better at higher
    ranks. ``None`` if either band has no win rate or fewer than 50 games.
    """

    floors: tuple[RankFloorStats, ...] = ()
    """The god's results at each rank floor, lowest floor first."""

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    sample: RankFloorSamples | None = None
    """The whole cohort at each rank floor."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the god IDs in this response, keyed by ID."""


class MatchupBaseline(WinRecord):
    """A god's overall record in the scope its matchups are measured in.

    ``games`` counts the god's player-games in scope, against any enemy.
    """


class GodMatchups(Model):
    """One god's matchups, as returned by ``GET /v1/stats/gods/{god}/matchups``."""

    god: str
    """God ID of the god that answered, such as ``"god_18"``."""

    baseline: MatchupBaseline
    """The god's own record in the same rank, role and window. Each matchup's ``delta``
    is measured against its win rate.
    """

    matchups: tuple[MatchupStats, ...] = ()
    """The god's results against enemy gods, in the requested order."""

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    sample: StatsSample | None = None
    """The whole cohort the god's games are drawn from."""

    count: RowCount | None = None
    """How many matchups passed the filters and how many were returned."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the god IDs in this response, keyed by ID."""


class NoAspectStats(BoundedWinRecord):
    """A god's results in games played with confirmed no aspect: the baseline an
    ``AspectStats`` row is compared with.

    ``games`` counts player-games without an aspect that pass the filters.
    """


class AspectStats(BoundedWinRecord):
    """How a god performs with an aspect, next to how the same god performs in games
    with confirmed no aspect.

    ``GET /v1/stats/aspects`` lists these rows, and ``ItemUsageStats.aspects`` holds
    them for one aspect.

    ``games`` counts player-games with the aspect that pass the filters.
    """

    aspect: str
    """Aspect ID, such as ``"aspect_27"``."""

    god: str
    """God ID of the god the aspect belongs to, such as ``"god_18"``."""

    use_rate: float | None = None
    """Share of the god's games played with the aspect, from 0 to 1."""

    without_aspect: NoAspectStats
    """The same god's results in games played with confirmed no aspect."""

    delta: float | None = None
    """The win rate with the aspect minus the win rate without it, from -1 to 1:
    positive when the aspect does better. ``None`` if either side has no games.
    """

    excerpt: str | None = None
    """The line of the aspect's text that matched an effect filter. The API sends it
    only for such a filter, which no endpoint that returns this row offers yet, so
    expect ``None``.
    """


class AspectStatsList(Model):
    """Aspect stats for one ranked Conquest cohort, as returned by ``GET
    /v1/stats/aspects``.
    """

    aspects: tuple[AspectStats, ...]
    """One entry per aspect with games in scope, in the requested order."""

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    sample: StatsSample | None = None
    """The whole cohort the aspects are drawn from."""

    count: RowCount | None = None
    """How many aspects passed the filters and how many were returned."""

    min_games: U32 | None = None
    """The games threshold the API applied: the one asked for, or its default for the
    order.
    """

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the aspect and god IDs in this response, keyed by ID."""


class CounterPickRecord(BoundedWinRecord):
    """A pick's record against the named opponents: the matchup with the fewest games
    among them, so with one opponent simply that matchup.

    ``games`` counts player-games in that matchup: the sample size behind the win
    rate.
    """

    delta: float | None = None
    """The matchup's win rate minus the pick's own win rate, from -1 to 1: positive when
    the pick does better against these opponents than it usually does.
    """


class CounterPick(BoundedWinRecord):
    """One god to pick against the named opponents.

    ``games`` counts the pick's player-games in the role, against any opponent.
    """

    god: str
    """God ID of the pick, such as ``"god_76"``."""

    against: CounterPickRecord
    """The figures the pick is ranked by: its record in the matchup with the fewest
    games among the named opponents. Read the win rate and sample size of a pick
    here.
    """

    matchups: tuple[MatchupStats, ...] = ()
    """The pick's record against each named opponent it has games against. The API fills
    in no ``opponent_role`` here.
    """


class CounterPickOpponent(Model):
    """One of the named opponents, as the API resolved it."""

    god: str
    """God ID of the opponent, such as ``"god_18"``, whatever ID, slug or name the
    request used.
    """

    roles: tuple[GodRoleStats, ...] = ()
    """The opponent's results in the roles it is played in most, most played first: at
    most two.
    """


class CounterPickList(Model):
    """The picks for one role against the named opponents, as returned by ``GET
    /v1/stats/matchups``.
    """

    picks: tuple[CounterPick, ...]
    """The picks, in the requested order: best first by default."""

    opponents: tuple[CounterPickOpponent, ...] = ()
    """Each named opponent once, as the API resolved it, with the roles it is played in
    most.
    """

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    sample: StatsSample | None = None
    """The whole cohort the picks are drawn from: every game in the picked role, whoever
    the opponents were.
    """

    count: RowCount | None = None
    """How many picks passed the filters and how many were returned."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the god IDs in this response, keyed by ID."""


class ItemSlotStats(BoundedWinRecord):
    """How one item performs in one equipment slot.

    Item win rates favour long, won games, so compare items within a slot rather than
    across slots.
    """

    item: str
    """Item ID, such as ``"item_32"``. In the starter slot this is the base starter: a
    starter and its upgrade share one row.
    """

    use_rate: float | None = None
    """Share of all player-games in scope with this item in this slot, from 0 to 1."""

    type: Open[ItemType]
    """What the catalogue says the item is."""

    tier: U32 | None = None
    """Shop tier. Tier 3 items are finished; lower tiers are components. ``None`` means
    the shop assigns the item no tier.
    """

    slot: Open[ItemSlot]
    """The slot the item was held in."""

    upgrades_to: str | None = None
    """Item ID of the upgraded starter. ``None`` for a starter without an upgrade, and
    outside the starter slot.
    """

    upgraded_games: U64 | None = None
    """How many of the games ended holding the upgraded starter. ``None`` outside the
    starter slot.
    """

    excerpt: str | None = None
    """The line of the item's text that matched the effect filter. ``None`` when the
    request had no ``effect``.
    """


class ItemStatsList(Model):
    """Item stats for one ranked Conquest cohort, as returned by ``GET
    /v1/stats/items``.
    """

    items: tuple[ItemSlotStats, ...]
    """One row per item and slot with games in scope, in the requested sort order. An
    item held in more than one slot has a row for each.
    """

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    sample: StatsSample | None = None
    """The whole cohort the rows are drawn from."""

    count: RowCount | None = None
    """How many rows passed the filters and how many were returned."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the item IDs in this response, keyed by ID."""


class ItemSlotRank(ItemSlotStats):
    """An item's record in one slot, with its place among that slot's items."""

    slot_rank: U32
    """The item's place in this slot by use rate, starting at 1."""

    slot_items: U32
    """How many items the slot has rows for."""


class ItemGodStats(WinRecord):
    """How one of an item's most frequent holders fares with it.

    ``games`` counts the god's player-games holding the item that pass the filters.
    """

    god: str
    """God ID, such as ``"god_5"``."""

    use_rate: float | None = None
    """Share of this god's games that ended with the item, from 0 to 1."""


class ItemUsageStats(Model):
    """Where one item stands in the slots it is held in, and who holds it.

    An ordinary item fills ``slots``. An aspect is not held in a slot: it fills
    ``aspects`` instead, and ``kind`` says which of the two this is.
    """

    item: str
    """Item ID, such as ``"item_148"``, or aspect ID, such as ``"aspect_54"``. For a
    starter upgrade this is its base starter, whose row the upgrade shares.
    """

    kind: Open[ItemStatsKind]
    """Whether these are an item's slot stats or an aspect's comparison."""

    summary: str | None = None
    """The catalogue's one-line description of the item, if it has one."""

    requested: str | None = None
    """Item ID the request named, when it differs from ``item``: a starter upgrade,
    answered with its base starter's stats.
    """

    slots: tuple[ItemSlotRank, ...] = ()
    """The item's own record in each slot it is held in, with its place among that
    slot's items. Read the item's win rate from here. Empty for an aspect.
    """

    aspects: tuple[AspectStats, ...] = ()
    """For an aspect: one row per god that played it, next to the same god's games
    without an aspect. Empty for an ordinary item.
    """

    gods: tuple[ItemGodStats, ...] | None = None
    """Up to ten gods with the most games holding the item, most first. For an item held
    in several slots, each god counts in the slot where it held the item most.
    ``None`` when the API does not publish the list.
    """


class ItemStatsDetail(Model):
    """One item's stats, as returned by ``GET /v1/stats/items/{item}``."""

    item: ItemUsageStats
    """The item's record in each slot and the gods that hold it most."""

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    sample: StatsSample | None = None
    """The whole cohort the item's games are drawn from."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the item, aspect and god IDs in this response, keyed by ID."""

    requested: RequestedItem | None = None
    """What the request asked for and what it matched. Present only when the item was
    found by a partial name.
    """


class RankTrendsScope(Model):
    """What a rank trends response covers."""

    role: Open[Role] | None = None
    """The role counted, or ``None`` for all roles."""

    window: WindowScope
    """The time window."""

    min_games: U32
    """The games each end band needed for a ``band_delta``: the request's ``min_games``,
    or the API's default.
    """


class RankTrend(Model):
    """One god's results by SR band and by rank floor."""

    god: str
    """God ID, such as ``"god_87"``."""

    bands: tuple[RankBandStats, ...] = ()
    """The god's results in each SR band, lowest band first. Bands do not overlap: a
    game counts in exactly one.
    """

    band_delta: float | None = None
    """The Demigod+ band's win rate minus the Obsidian-only band's, from -1 to 1:
    positive when the god wins more at the top. ``None`` unless both bands have a win
    rate and the minimum number of games.
    """

    floors: tuple[RankFloorStats, ...] = ()
    """The god's results at each rank floor, from Obsidian and above to Demigod and
    above. Each floor includes every higher rank.
    """


class RankTrends(Model):
    """How each god's results move up the ranks, as returned by ``GET /v1/stats/ranks``."""

    gods: tuple[RankTrend, ...]
    """One entry per god with games in scope, in the requested order."""

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    scope: RankTrendsScope | None = None
    """The role, window and minimum games the API applied."""

    samples: RankFloorSamples | None = None
    """The whole cohort at each rank floor."""

    count: RowCount | None = None
    """How many gods passed the filters and how many were returned."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the god IDs in this response, keyed by ID."""


class PatchTrendRecord(BoundedWinRecord):
    """One god's record on one patch."""

    patch: str
    """The patch's ID, such as ``"ob50"``."""

    pick_rate: float | None = None
    """Estimated share of matches in which a qualifying player picked the god, from 0 to
    1.
    """


class PatchTrend(Model):
    """One god's results on the previous and the current patch."""

    god: str
    """God ID, such as ``"god_87"``."""

    previous: PatchTrendRecord
    """The god's record on the previous patch."""

    current: PatchTrendRecord
    """The god's record on the current patch."""

    win_rate_delta: float | None = None
    """The current win rate minus the previous one, from -1 to 1. ``None`` if either
    patch has no games.
    """

    pick_rate_delta: float | None = None
    """The current pick rate minus the previous one, from -1 to 1. ``None`` if either
    patch has no games.
    """


class PatchTrendsScope(Model):
    """What a patch trends response covers."""

    rank: RankFloor
    """The rank floor."""

    role: Open[Role] | None = None
    """The role counted, or ``None`` for all roles. After a request for the god's main
    role, this is the role that resolved to.
    """

    window: WindowScope
    """The current patch's window."""

    previous_window: WindowScope | None = None
    """The previous patch's window. ``None`` when that patch has no stats."""


class PatchTrends(Model):
    """How each god's results changed from the previous patch to the current one, as
    returned by ``GET /v1/stats/patches``.

    A change is not a patch note: it can come from the patch, from who plays the god,
    or from chance.
    """

    gods: tuple[PatchTrend, ...]
    """One entry per god that passed the filters, in the requested order. Empty when the
    previous patch has no stats.
    """

    computed_at: str | None = None
    """When these stats were computed, as an RFC 3339 timestamp."""

    scope: PatchTrendsScope | None = None
    """The rank, role and two patch windows the API compared."""

    sample: StatsSample | None = None
    """The whole cohort on the current patch."""

    previous_sample: StatsSample | None = None
    """The whole cohort on the previous patch. ``None`` when that patch has no stats."""

    count: RowCount | None = None
    """How many gods passed the filters and how many were returned."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the god IDs in this response, keyed by ID."""
