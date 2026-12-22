"""Every closed set of values the API documents, as string enums."""

from enum import StrEnum


class Rank(StrEnum):
    """A rank floor for stats. Each rank includes all higher ranks; the API has no data
    below Obsidian.
    """

    OBSIDIAN = "obsidian"
    """Obsidian and above (3,800 SR)."""

    MASTER = "master"
    """Master and above (4,400 SR)."""

    DEMIGOD = "demigod"
    """Demigod and above (5,000 SR)."""


class Role(StrEnum):
    """A Conquest role.

    The same type describes roles in responses and filters requests by role.
    """

    SOLO = "solo"
    """The solo lane."""

    JUNGLE = "jungle"
    """The jungle."""

    MID = "mid"
    """The middle lane."""

    CARRY = "carry"
    """The carry in the duo lane."""

    SUPPORT = "support"
    """The support in the duo lane."""


class RoleFilter(StrEnum):
    """Which role's games to count for one god: a named role, or whichever role the god
    is played in most.

    Options that take a role filter accept a ``Role`` or ``RoleFilter.MAIN``.
    """

    MAIN = "main"
    """The god's main role: the one it was played in most at Obsidian and above over the
    last 30 days. If no main role is recorded, the API answers for all roles.
    """


class StatsWindow(StrEnum):
    """The time window stats are computed over.

    The manifest lists the windows and patch IDs the API currently serves.
    """

    CURRENT_PATCH = "current-patch"
    """The patch that is live now."""

    PREVIOUS_PATCH = "previous-patch"
    """The last completed patch."""

    DAYS_7 = "7d"
    """The last 7 days."""

    DAYS_14 = "14d"
    """The last 14 days."""

    DAYS_30 = "30d"
    """The last 30 days."""


class KitStat(StrEnum):
    """A game stat that a god's kit refers to: the stat a ``BaseStat`` curve describes,
    or the stat an ability scales with.

    These are the game's own keys, and new ones may appear.
    """

    HEALTH = "health"
    """Maximum health."""

    MANA = "mana"
    """Maximum mana."""

    HEALTH_REGEN = "healthRegen"
    """Health regenerated over time."""

    MANA_REGEN = "manaRegen"
    """Mana regenerated over time."""

    PHYSICAL_PROTECTION = "physicalProtection"
    """Protection against physical damage."""

    MAGICAL_PROTECTION = "magicalProtection"
    """Protection against magical damage."""

    MOVEMENT_SPEED = "movementSpeed"
    """Movement speed."""

    BASE_ATTACK_SPEED = "baseAttackSpeed"
    """Basic attacks per second before attack speed bonuses."""

    ATTACK_DAMAGE = "attackDamage"
    """Basic attack damage."""

    ATTACK_SPEED = "attackSpeed"
    """Attack speed bonus, in percent."""

    STRENGTH = "strength"
    """Strength. Abilities scale with it; it is not a base stat."""

    INTELLIGENCE = "intelligence"
    """Intelligence. Abilities scale with it; it is not a base stat."""

    LEVEL = "level"
    """The god's level. Some abilities scale with it."""

    PHYSICAL_PROTECTION_ITEM = "physicalProtectionItem"
    """Physical protection gained from items. Some abilities scale with it."""

    MAGICAL_PROTECTION_ITEM = "magicalProtectionItem"
    """Magical protection gained from items. Some abilities scale with it."""


class AbilityKind(StrEnum):
    """Whether an ability is a passive, a standard ability or an ultimate."""

    PASSIVE = "passive"
    """The passive, at slot 0."""

    ABILITY = "ability"
    """A standard ability, at slots 1 to 3."""

    ULTIMATE = "ultimate"
    """An ultimate, at slot 4 and up."""


class GodStatus(StrEnum):
    """Whether a god is in the game catalogue."""

    ACTIVE = "active"
    """Present in the game catalogue."""

    REMOVED = "removed"
    """Removed from the game; only the reserved identity remains."""


class AttackRange(StrEnum):
    """A god's basic attack range category."""

    MELEE = "melee"
    """Melee basic attacks."""

    RANGED = "ranged"
    """Ranged basic attacks."""


class DamageType(StrEnum):
    """A damage type."""

    PHYSICAL = "physical"
    """Physical damage."""

    MAGICAL = "magical"
    """Magical damage."""


class Resource(StrEnum):
    """The primary resource a god spends on abilities."""

    MANA = "mana"
    """Mana, the usual resource."""

    SPIRIT = "spirit"
    """Spirit."""

    RAGE = "rage"
    """Rage."""

    HEALTH = "health"
    """Health."""

    OMI = "omi"
    """Omi."""


class ItemStatus(StrEnum):
    """Whether an item is in the game catalogue."""

    ACTIVE = "active"
    """Present in the game catalogue."""

    REMOVED = "removed"
    """Removed from the game; only the reserved identity remains."""


class ItemType(StrEnum):
    """The kind of equipment an ``Item`` is."""

    ITEM = "item"
    """An ordinary shop item."""

    STARTER = "starter"
    """A starter item, or an upgrade of one."""

    RELIC = "relic"
    """A relic, or an upgrade of one."""

    CURIO = "curio"
    """An item for the ward slot."""

    CONSUMABLE = "consumable"
    """A consumable, such as a potion or a ward."""

    GOD_ITEM = "god-item"
    """An item only one god can use (``"god-item"`` in the API)."""

    ASPECT = "aspect"
    """A god's aspect. Its ID starts with ``aspect_``."""


class StatUnit(StrEnum):
    """The unit of an ``ItemStat`` value."""

    FLAT = "flat"
    """A raw point value."""

    PERCENT = "percent"
    """A percentage: ``20`` means 20%, not ``0.20``."""


class MatchedOn(StrEnum):
    """How a search found a ``SearchMatch``."""

    NAME = "name"
    """The query matched the record's name, slug or ID."""

    EFFECT = "effect"
    """The query matched tooltip, keyword or stat text."""

    SPELLING = "spelling"
    """Nothing matched as typed; the query is close to the name's spelling."""

    INITIALS = "initials"
    """Nothing matched as typed; the query is the name's initials."""


class SearchNoteCode(StrEnum):
    """What a ``SearchNote`` is about."""

    NO_ROWS = "no_rows"
    """Nothing matched the query (``"no_rows"`` in the API)."""


class GodStatsSort(StrEnum):
    """The field ``GET /v1/stats/gods`` sorts by, always descending."""

    GAMES = "games"
    """Most games first. The API's default."""

    WIN_RATE = "winRate"
    """Highest win rate first."""

    WIN_RATE_LOWER_BOUND = "winRateLowerBound"
    """Highest lower bound of the win rate's 95% Wilson interval first. It discounts
    small samples, which makes it the sort for a tier list.
    """

    PICK_RATE = "pickRate"
    """Highest pick rate first."""


class RankBand(StrEnum):
    """An exclusive SR band: one rank's range of SR without the ranks above it, so that
    it overlaps no other band.
    """

    OBSIDIAN_ONLY = "obsidian-only"
    """Obsidian, below Master."""

    MASTER_ONLY = "master-only"
    """Master, below Demigod."""

    DEMIGOD_PLUS = "demigod-plus"
    """Demigod and everything above it, Deity included."""


class MatchupOrder(StrEnum):
    """How ``GET /v1/stats/gods/{god}/matchups`` picks and orders its rows."""

    WORST = "worst"
    """Only enemies the god does worse against than usual, with the lowest upper bound
    of the win rate's 95% Wilson interval first: the god's counters. The raw win
    rates need not be in order. The API's default.
    """

    BEST = "best"
    """Only enemies the god does better against than usual, with the highest lower bound
    of the win rate's 95% Wilson interval first.
    """

    MOST_PLAYED = "most-played"
    """Every enemy, most games first."""


class AspectStatsOrder(StrEnum):
    """The order ``GET /v1/stats/aspects`` lists aspects in."""

    MOST_USED = "most-used"
    """Highest use rate first. The API's default."""

    BEST = "best"
    """The aspects that gain the most over the god's no-aspect win rate first. Both
    sides of the comparison need at least 50 games unless
    ``AspectStatsOptions.min_games`` says otherwise.
    """

    WORST = "worst"
    """The aspects that lose the most against the god's no-aspect win rate first, with
    the same games threshold as ``BEST``.
    """


class CounterPickOrder(StrEnum):
    """The order ``GET /v1/stats/matchups`` ranks picks in."""

    BEST = "best"
    """Highest lower bound of the matchup win rate first: the picks that most reliably
    win against the opponents. The API's default.
    """

    DELTA = "delta"
    """Largest gain over the pick's own win rate first: the picks that do better against
    these opponents than they usually do.
    """


class ItemStatsSort(StrEnum):
    """The field ``GET /v1/stats/items`` sorts by, always descending."""

    USE_RATE = "useRate"
    """Highest use rate first. The API's default."""

    WIN_RATE_LOWER_BOUND = "winRateLowerBound"
    """Highest lower bound of the win rate's 95% Wilson interval first. It discounts
    small samples.
    """

    WIN_RATE = "winRate"
    """Highest win rate first."""

    GAMES = "games"
    """Most games first."""


class ItemSlot(StrEnum):
    """The equipment slot an item was held in, as item stats report it."""

    STARTER = "starter"
    """The starter slot."""

    RELIC = "relic"
    """The relic slot."""

    CURIO = "curio"
    """The curio (ward) slot."""

    CORE = "core"
    """The six main inventory slots."""

    UNRECORDED = "unknown"
    """The match data did not record which slot held the item. The API calls this slot
    ``"unknown"``.
    """


class ItemStatsKind(StrEnum):
    """Which shape an ``ItemUsageStats`` has."""

    ITEM = "item"
    """An item or starter family, with its slot ranks."""

    ASPECT = "aspect"
    """An aspect, with its comparison against no-aspect games."""


class RankTrendsOrder(StrEnum):
    """The order ``GET /v1/stats/ranks`` returns gods in."""

    GAMES = "games"
    """Most games at Obsidian and above first. The API's default."""

    RISE = "rise"
    """Largest ``band_delta`` first: the gods that win more the higher the rank. Gods
    without a band delta are left out.
    """

    FALL = "fall"
    """Smallest ``band_delta`` first: the gods that win less the higher the rank. Gods
    without a band delta are left out.
    """


class PatchTrendsOrder(StrEnum):
    """The order ``GET /v1/stats/patches`` returns gods in."""

    RISE = "rise"
    """Largest ``win_rate_delta`` first: the biggest gains. The API's default."""

    FALL = "fall"
    """Smallest ``win_rate_delta`` first: the biggest drops."""

    MOST_PLAYED = "most-played"
    """Most games on the current patch first."""


class BuildSlot(StrEnum):
    """The slot a ``BuildEquipment`` was held in."""

    STARTER = "starter"
    """The starter slot."""

    RELIC = "relic"
    """The relic slot."""

    ASPECT = "aspect"
    """The god's aspect."""

    CORE = "core"
    """The main inventory."""

    CURIO = "curio"
    """The curio slot."""

    UNIDENTIFIED = "unknown"
    """A slot the match report did not identify (``"unknown"`` in the API)."""


class BuildResult(StrEnum):
    """How a match ended for the god's team."""

    WIN = "win"
    """The god's team won."""

    LOSS = "loss"
    """The god's team lost."""


class ErrorCode(StrEnum):
    """The stable code the API gives each kind of problem."""

    MISSING_PARAMETER = "missing_parameter"
    """``missing_parameter`` (400): a required parameter was not sent."""

    INVALID_PARAMETER = "invalid_parameter"
    """``invalid_parameter`` (400): a parameter had a value the API does not accept, or
    was sent more than once. A malformed release ID is reported this way too.
    """

    UNKNOWN_PARAMETER = "unknown_parameter"
    """``unknown_parameter`` (400): the route does not take a parameter that was sent.
    """

    NOT_FOUND = "not_found"
    """``not_found`` (404): no matching route, record, document or image."""

    UNKNOWN_RELEASE = "unknown_release"
    """``unknown_release`` (404): the pinned release ID is newer than the current
    release. Read the manifest for the current one.
    """

    METHOD_NOT_ALLOWED = "method_not_allowed"
    """``method_not_allowed`` (405): the route exists but does not accept the HTTP
    method.
    """

    RELEASE_EXPIRED = "release_expired"
    """``release_expired`` (410): the pinned release is no longer served. Read the
    manifest for the current one.
    """

    RATE_LIMITED = "rate_limited"
    """``rate_limited`` (429): too many requests. Wait for ``ApiError.retry_after``
    before trying again.
    """

    INTERNAL = "internal"
    """``internal`` (500): the API could not complete the request."""

    STATS_PENDING = "stats_pending"
    """``stats_pending`` (503): the stats window has not been published yet. Choose
    another window or wait and try again.
    """

    BUILDS_PENDING = "builds_pending"
    """``builds_pending`` (503): recent builds have not been published yet."""


class InvalidParamReason(StrEnum):
    """Why the API rejected a request parameter."""

    MISSING = "missing"
    """A required parameter was not sent."""

    INVALID = "invalid"
    """The value is not one the API accepts."""

    UNKNOWN = "unknown"
    """The route does not take this parameter."""

    REPEATED = "repeated"
    """The parameter was sent more than once."""


class RecordType(StrEnum):
    """The kind of catalogue record a ``Suggestion`` points at."""

    GOD = "god"
    """A god."""

    ITEM = "item"
    """A shop item."""

    STARTER = "starter"
    """A starter item."""

    RELIC = "relic"
    """A relic."""

    CURIO = "curio"
    """A curio."""

    CONSUMABLE = "consumable"
    """A consumable."""

    GOD_ITEM = "god-item"
    """An item that belongs to one god."""

    ASPECT = "aspect"
    """A god's aspect."""


class FeedbackCategory(StrEnum):
    """The kind of problem a feedback report is about."""

    WRONG_DATA = "wrong_data"
    """Data the API returned is wrong."""

    MISSING_DATA = "missing_data"
    """Data the API should have is missing."""

    ERROR = "error"
    """A request failed with an error."""

    CONFUSING_DOCS = "confusing_docs"
    """The documentation is confusing or wrong."""

    FEATURE_REQUEST = "feature_request"
    """A feature the API does not have yet."""

    OTHER = "other"
    """Anything else."""
