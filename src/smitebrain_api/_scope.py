"""What a response was computed over, and the records it is made of."""

from ._base import U32, U64, Model, WindowId


class RankFloor(Model):
    """A rank floor, as stats and recent-builds responses name it: the rank and every
    rank above it.

    The manifest lists the floors with a display label, as ``RankScope``.
    """

    id: str
    """Rank ID, such as ``"master"``: the value of a ``Rank`` this version
    of the package knows, or of a newer one.
    """

    min_sr: U32
    """Lowest SR included."""


class WindowScope(Model):
    """The time window a response was computed over, with its dates and patches."""

    id: WindowId
    """The window the request selected, as a request would name it. A window this
    version of the package does not know decodes as a ``PatchId`` that keeps its
    ID.
    """

    patch: str | None = None
    """The patch the window selects, such as ``"ob50"``. ``None`` for a window of days,
    which can span several patches.
    """

    starts_at: str
    """The inclusive start of the window, as an RFC 3339 timestamp in UTC."""

    ends_at: str
    """The exclusive end of the window, as an RFC 3339 timestamp in UTC. For a stats
    window that is still open, this is when the stats were computed. A recent-builds
    window ends at the publication cutoff or the end of the patch, whichever came
    first.
    """

    patches: tuple[str, ...] = ()
    """The IDs of the patches the window covers, oldest first."""


class StatsSample(Model):
    """The size and overall result of a stats cohort."""

    matches: U64
    """Matches with at least one qualifying player."""

    games: U64
    """Qualifying player-games."""

    wins: U64
    """How many of those games were won."""

    win_rate: float | None = None
    """The cohort's win rate, from 0 to 1. It tends to sit above one half, because
    players at or above the rank floor also beat players below it.
    """

    players_per_match: float
    """Estimated qualifying players per match. Pick rates are scaled by it."""


class RowCount(Model):
    """How many rows a list matched and how many it returned."""

    matched: U64
    """Rows that passed the filters, before the limit."""

    returned: U64
    """Rows returned, after the limit."""


class WinRecord(Model):
    """A number of games and how many of them were won."""

    games: U64
    """Player-games that pass the filters."""

    wins: U64
    """How many of those games were won."""

    win_rate: float | None = None
    """Wins divided by games, from 0 to 1. ``None`` with no games."""


class BoundedWinRecord(WinRecord):
    """A win record with the 95% Wilson interval of its win rate."""

    win_rate_lower_bound: float | None = None
    """Lower end of the win rate's 95% Wilson interval. It discounts small samples, so
    rank a tier list by it. ``None`` with no games.
    """

    win_rate_upper_bound: float | None = None
    """Upper end of the win rate's 95% Wilson interval. ``None`` with no games."""
