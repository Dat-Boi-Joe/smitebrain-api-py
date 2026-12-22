"""The god and item catalogues, patches, the rank ladder and search."""

from collections.abc import Mapping
from typing import NamedTuple

from pydantic import Field

from ._base import U32, U64, Model, Open
from ._enums import (
    AbilityKind,
    AttackRange,
    DamageType,
    GodStatus,
    ItemStatus,
    ItemType,
    KitStat,
    MatchedOn,
    Rank,
    RecordType,
    Resource,
    Role,
    SearchNoteCode,
    StatUnit,
)
from ._scope import RowCount


class Rating(Model):
    """One of a god's ratings: where the god starts a match and what it can grow into."""

    start: float | None = None
    """The starting rating, or ``None`` if the game files do not say."""

    potential: float | None = None
    """The potential rating, or ``None`` if the game files do not say."""


class GodRatings(Model):
    """The game's ratings of a god's offense, defense and abilities, usually from 1 to
    5.
    """

    offense: Rating
    """How much damage the god deals."""

    defense: Rating
    """How much damage the god withstands."""

    ability: Rating
    """How much the god relies on abilities."""


class GodScaling(Model):
    """The game's ratings of how well a god uses Strength and Intelligence, usually from
    1 to 5. These are not ability coefficients; for those see ``AbilityScaling``.
    """

    strength: float | None = None
    """The Strength rating, or ``None`` if the game files do not say."""

    intelligence: float | None = None
    """The Intelligence rating, or ``None`` if the game files do not say."""


class StatPoint(NamedTuple):
    """A point on a ``BaseStat`` curve: the stat's value at one level.

    The API sends it as a ``[level, value]`` pair, and it serializes as one.
    """

    level: U32
    """The god's level, from 1."""

    value: float
    """The stat's value at that level."""


class BaseStat(Model):
    """How one of a god's base stats grows with level."""

    stat: Open[KitStat]
    """The stat the curve describes."""

    points: tuple[StatPoint, ...] = ()
    """Points on the curve, by ascending level. Interpolate linearly between them for
    the levels in between.
    """


class XpThreshold(NamedTuple):
    """The total in-match XP a god needs to reach a level.

    The API sends it as a ``[level, cumulativeXp]`` pair, and it serializes as one.
    """

    level: U32
    """The level reached."""

    xp: U64
    """The cumulative XP needed to reach it. Level 1 needs none."""


class AbilityCost(Model):
    """One cost of using an ``Ability``."""

    label: str
    """The game's label for the cost, usually ``"Cost"``. What is spent is the god's
    primary ``resource``.
    """

    by_rank: tuple[float, ...] = ()
    """The cost at each rank."""


class AbilityValue(Model):
    """One named number of an ``Ability``, such as its damage."""

    name: str
    """The game's label for the value, such as ``"Damage"``."""

    by_rank: tuple[float, ...] = ()
    """The value at each rank."""


class ScalingTerm(Model):
    """One stat's contribution to an ``AbilityScaling``."""

    stat: Open[KitStat] | None = None
    """The stat scaled with, or ``None`` if the game files do not name it."""

    by_rank: tuple[float, ...] = ()
    """The raw coefficient at each rank: ``0.25`` means 25% of the stat."""


class AbilityScaling(Model):
    """How one value of an ``Ability`` grows with the god's stats."""

    name: str
    """The game's internal name for the scaling, such as ``"Damage_Scaling"``."""

    terms: tuple[ScalingTerm, ...] = ()
    """The stats that contribute, each with its coefficient."""


class Ability(Model):
    """One ability of a god's kit.

    The same type describes the default kit (``God.abilities``) and the abilities a
    stance or form swaps in (``God.alternate_abilities``); only the latter have a
    ``stance``.

    Lists named ``by_rank`` hold one number per ability rank, or a single number when
    the value is the same at every rank.
    """

    slot: U32
    """Index in game order: 0 is the passive, 1 to 3 the standard abilities, 4 and up
    the ultimates. An alternate ability replaces the default ability in the same
    slot.
    """

    kind: Open[AbilityKind]
    """Whether this is a passive, a standard ability or an ultimate."""

    effect: str | None = None
    """The game's short effect label, such as ``"Stun"``. The labels are free text from
    the game files.
    """

    name: str
    """Display name, such as ``"Tectonic Rift"``."""

    description: str | None = None
    """The tooltip, with its rank values written out, when known."""

    cooldown: tuple[float, ...] | None = None
    """Cooldown in seconds: one number per rank when it varies, a single number when it
    does not, ``None`` when the ability has none.
    """

    costs: tuple[AbilityCost, ...] = ()
    """What the ability costs to use. Empty when it is free."""

    values: tuple[AbilityValue, ...] = ()
    """The numbers behind the tooltip, such as damage by rank."""

    scalings: tuple[AbilityScaling, ...] = ()
    """How the ability's values grow with the god's stats."""

    icon: str | None = None
    """URL of the ability's icon, or ``None`` if no image was published, which is common
    for alternate abilities. Use it verbatim; do not build media URLs yourself.
    """

    stance: str | None = None
    """The stance or form in which this ability is available, such as ``"Light
    Stance"``. ``None`` for abilities of the default kit.
    """


class GodAspect(Model):
    """An aspect a god can take: an alternative way to play the god.

    Its ``id`` is also the aspect's ID in the item catalogue.
    """

    id: str
    """Aspect ID, such as ``"aspect_31"``."""

    game_id: U64 | None = None
    """The game's own numeric ID (its LegacyId), if one is known."""

    slug: str
    """Current URL slug, such as ``"aspect-of-thunderstruck"``."""

    name: str
    """Display name, such as ``"Aspect of Thunderstruck"``."""

    description: str | None = None
    """What the aspect changes, if the game files say."""

    icon: str | None = None
    """URL of the aspect's icon, or ``None`` if no image was published. Use it verbatim;
    do not build media URLs yourself.
    """


class SkinRecolor(Model):
    """A recolor of a ``Skin``."""

    id: str
    """Skin ID of the recolor, such as ``"skin_3"``."""

    game_id: U64 | None = None
    """The game's own numeric ID (its LegacyId), if one is known."""

    name: str
    """Display name, such as ``"Soul Piercer - Frigid Warden"``."""


class Skin(Model):
    """A skin of a god, with its recolors."""

    id: str
    """Skin ID, such as ``"skin_642"``."""

    game_id: U64 | None = None
    """The game's own numeric ID (its LegacyId), if one is known."""

    name: str
    """Display name, such as ``"Frosted Fury"``."""

    rarity: U32 | None = None
    """The game's numeric collection tier, or ``None`` if the game files do not say. The
    tiers have no published names.
    """

    source: str | None = None
    """How the skin was tagged as acquired, such as ``"cross gen"``, or ``None`` if
    untagged. It does not say whether the skin is still available.
    """

    recolors: tuple[SkinRecolor, ...] = ()
    """The skin's recolors. Empty when it has none."""

    image: str | None = None
    """URL of the skin's card art, or ``None`` if no image was published. Use it
    verbatim; do not build media URLs yourself.
    """


class God(Model):
    """A god's full profile, as returned by ``GET /v1/gods`` for every god and by ``GET
    /v1/gods/{god}`` for one: identity, classification and the kit (abilities, base
    stats, aspects and skins).

    A god that was removed from the game keeps only its reserved identity: ``id``,
    ``name``, ``slug``, ``game_id``, ``status`` and ``last_seen_patch``. Its other
    fields are absent or empty.
    """

    id: str
    """God ID, such as ``"god_87"``. Use this to refer to the god elsewhere in the API.
    """

    name: str
    """Display name, such as ``"Thor"``."""

    slug: str
    """Current URL slug, such as ``"thor"``."""

    game_id: U64 | None = None
    """The game's own numeric ID (its LegacyId), if one is known."""

    status: Open[GodStatus]
    """Whether the god is in the game catalogue."""

    last_seen_patch: str | None = None
    """Last patch the god was in the catalogue. Present only for removed gods."""

    title: str | None = None
    """Title shown in the game, such as ``"God of Thunder"``."""

    pantheon: str | None = None
    """Display name of the pantheon, such as ``"Norse"``."""

    summary: str | None = None
    """The game's one-line tagline."""

    bio: str | None = None
    """The game's short biography."""

    lore: str | None = None
    """The game's longer story."""

    recommended_roles: tuple[Open[Role], ...] = ()
    """Roles the game recommends, strongest first."""

    range: Open[AttackRange] | None = None
    """Basic attack range category."""

    basic_attack: Open[DamageType] | None = None
    """Basic attack damage type."""

    resource: Open[Resource] | None = None
    """The god's primary resource."""

    classes: tuple[str, ...] | None = None
    """Character archetypes assigned by the game, such as ``"warrior"``. ``None`` if the
    game files do not say.
    """

    descriptors: tuple[str, ...] = ()
    """Gameplay tags from the game files, such as ``"lockdown"``."""

    default_skin: str | None = None
    """ID of the base skin, such as ``"skin_726"``, if the catalogue identifies it."""

    icon: str | None = None
    """URL of the god's icon, or ``None`` if no image was published. Use it verbatim; do
    not build media URLs yourself.
    """

    url: str | None = None
    """The god's page on smitebrain.com."""

    ratings: GodRatings | None = None
    """The game's ratings of the god's offense, defense and abilities. ``None`` for a
    removed god.
    """

    scaling: GodScaling | None = None
    """The game's ratings of how well the god uses Strength and Intelligence. ``None``
    for a removed god.
    """

    base_stats: tuple[BaseStat, ...] = ()
    """How each base stat grows with level, one curve per stat."""

    xp_to_reach: tuple[XpThreshold, ...] = ()
    """The total in-match XP needed to reach each level, by ascending level."""

    abilities: tuple[Ability, ...] = ()
    """The default kit, in slot order: the passive first, then the standard abilities,
    then the ultimate.
    """

    alternate_abilities: tuple[Ability, ...] = ()
    """Abilities that a stance or form swaps in for default ones. Each names its
    ``stance`` and replaces the default ability in the same ``slot``. Empty for most
    gods.
    """

    aspects: tuple[GodAspect, ...] = ()
    """The aspects the god can take. Empty if it has none."""

    skins: tuple[Skin, ...] = ()
    """The god's skins. ``default_skin`` names the base one."""


class ItemStat(Model):
    """One stat bonus an ``Item`` grants."""

    stat: str
    """Stat key, such as ``"lifesteal"``. The same keys appear in shop filters and
    ability scaling. New keys can appear.
    """

    label: str
    """Display label, such as ``"Lifesteal"``."""

    value: float
    """Size of the bonus, in ``unit``."""

    unit: Open[StatUnit]
    """Whether ``value`` is in points or percent. Flat and percent penetration share one
    stat key, so check this before adding values.
    """


class ItemShop(Model):
    """The in-game shop filters an ``Item`` is listed under.

    All three lists are empty for equipment the shop does not sell, such as aspects,
    and for removed items.
    """

    categories: tuple[str, ...] = ()
    """Shop categories, such as ``"tier3"``, ``"offensive"`` or ``"relic"``. New
    category names can appear.
    """

    roles: tuple[Open[Role], ...] = ()
    """The lanes whose shop filter shows the item."""

    stats: tuple[str, ...] = ()
    """Stat keys of the shop's stat filters that show the item. An item can match a
    filter without granting that stat directly, so this is not the list of its
    bonuses: see ``Item.stats`` for those.
    """


class Item(Model):
    """A piece of equipment from the catalogue, as returned by ``GET /v1/items`` and
    ``GET /v1/items/{item}``.

    The catalogue holds more than shop items: starters, relics, curios, consumables,
    god-specific items and aspects are all here, told apart by ``type``. Builds
    refer to all of them by ``id``.

    An item that was removed from the game keeps only its reserved identity: ``id``,
    ``name``, ``slug``, ``game_id``, ``status``, ``last_seen_patch`` and
    ``type``. Its other fields are absent or empty.
    """

    id: str
    """Item ID, such as ``"item_11"``, or aspect ID, such as ``"aspect_14"``. Use this
    to refer to the item elsewhere in the API.
    """

    name: str
    """Display name, such as ``"Bloodforge"``."""

    slug: str
    """Current URL slug, such as ``"bloodforge"``."""

    game_id: U64 | None = None
    """The game's own numeric ID (its LegacyId), if one is known."""

    status: Open[ItemStatus]
    """Whether the item is in the game catalogue."""

    last_seen_patch: str | None = None
    """Last patch the item was in the catalogue. Present only for removed items."""

    type: Open[ItemType]
    """The kind of equipment: shop item, starter, relic, aspect and so on. For a removed
    item, the last known kind.
    """

    god: str | None = None
    """ID of the god that owns an aspect or a god-specific item, such as ``"god_5"``.
    ``None`` for equipment any god can use, or if no owner is known.
    """

    tier: U32 | None = None
    """Numeric shop tier, 1 to 3 in the current catalogue. ``None`` if the game assigns
    no tier, as for starters, relics and aspects.
    """

    cost: U32 | None = None
    """Total cost in gold. ``None`` if the item is not bought with gold."""

    combine_cost: U32 | None = None
    """The extra gold needed to finish the recipe once its direct ingredients
    (``builds_from``) are owned.
    """

    level_required: U32 | None = None
    """Minimum in-match god level the recipe needs. ``None`` if it has no level gate."""

    has_active_effect: bool = False
    """Whether the item has an effect the player triggers."""

    cooldown: float | None = None
    """Cooldown in seconds. ``None`` if the description states no numeric cooldown."""

    stats: tuple[ItemStat, ...] = ()
    """The stat bonuses the item grants."""

    primary_stat: str | None = None
    """Key of the stat the item's primary shop tag names, such as ``"lifesteal"``, if it
    names one.
    """

    summary: str | None = None
    """The game's short tooltip."""

    description: str | None = None
    """The item's effect text. It can span several lines."""

    keywords: tuple[str, ...] = ()
    """Effect tags from the game files, such as ``"active items"``."""

    shop: ItemShop = Field(default_factory=ItemShop)
    """The filters the in-game shop lists the item under."""

    builds_from: tuple[str, ...] = ()
    """IDs of the direct recipe ingredients. An ingredient needed twice is listed twice.
    """

    builds_into: tuple[str, ...] = ()
    """IDs of the direct upgrades that use this item as an ingredient."""

    upgrade_of: str | None = None
    """For an upgraded starter or relic, the ID of its base starter or relic."""

    icon: str | None = None
    """URL of the item's icon, or ``None`` if no image was published. Use it verbatim;
    do not build media URLs yourself.
    """

    url: str | None = None
    """The item's page on smitebrain.com."""


class RequestedItem(Model):
    """How a partial name in a request was resolved to an item."""

    input: str
    """The identifier the request used."""

    id: str
    """ID of the item it matched."""

    name: str
    """Display name of the item it matched."""


class ItemDetail(Model):
    """One item with the display names of everything its recipe refers to, as returned
    by ``Client.item``.
    """

    item: Item
    """The item."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the IDs in this response, keyed by ID: the item itself, its
    recipe ingredients and upgrades, and its god if it has one.
    """

    requested: RequestedItem | None = None
    """What the request asked for and what it matched. Present only when the item was
    found by a partial name.
    """


class Patch(Model):
    """A game patch, as returned by ``GET /v1/patches``: its dates, and whether the
    release holds stats and kept builds for it.
    """

    id: str
    """Patch ID, such as ``"ob50"``. Use this wherever the API takes a patch."""

    name: str
    """Display name, such as ``"Open Beta 50"``."""

    starts_at: str
    """UTC time the patch started, as the API wrote it (RFC 3339), such as
    ``"2026-12-15T11:30:00Z"``.
    """

    ends_at: str | None = None
    """UTC time the next patch started, or ``None`` if none is scheduled, which is the
    case for the live patch.
    """

    stats_window: bool
    """Whether stats for this patch are published in the release, so that the patch can
    be used as a stats window.
    """

    recent_builds: bool
    """Whether the release keeps recent builds for this patch."""


class LadderRank(Model):
    """One rank of the ranked ladder, as returned by ``GET /v1/ranks``: a division such
    as Gold 2, or an undivided tier such as Demigod.

    This describes the game's ladder. It is not the rank floor a stats request takes,
    which is ``Rank``; ``stats_rank`` links the two.
    """

    id: str
    """Ladder rank ID, such as ``"gold-2"`` or ``"demigod"``."""

    name: str
    """Display name, such as ``"Gold 2"``."""

    tier: str
    """The tier that contains this rank, such as ``"gold"``."""

    division: U32 | None = None
    """Division number within the tier, or ``None`` for an undivided rank."""

    order: U32
    """Position on the ladder counted from the lowest SR, starting at 1."""

    min_sr: U32
    """Lowest Skill Rating (SR) of this rank."""

    max_sr: U32 | None = None
    """Highest SR of this rank, or ``None`` if it has no upper bound."""

    top_players: U32 | None = None
    """The lowest leaderboard place that still qualifies for a rank with such a rule, as
    Deity has, or ``None`` otherwise.
    """

    stats_rank: Open[Rank] | None = None
    """The narrowest stats rank floor that includes this ladder rank, or ``None`` below
    Obsidian, where the API has no stats.
    """

    description: str | None = None
    """An explanation for ranks that overlap, where SR alone does not decide placement.
    Absent for the others.
    """


class SearchMatch(Model):
    """One catalogue record a search found, and what matched the query."""

    id: str
    """The record's ID, such as ``"god_18"``, ``"item_2"`` or ``"aspect_1"``."""

    slug: str
    """The record's current URL slug, such as ``"achilles"``."""

    name: str
    """The record's display name."""

    type: Open[RecordType]
    """What kind of record it is: a god, an aspect, or a kind of item."""

    matched_on: Open[MatchedOn]
    """How the search found this record."""

    god: str | None = None
    """For an aspect, the ID of the god it belongs to, when known."""

    tier: U32 | None = None
    """Shop tier of an item. ``None`` for gods and aspects, and for an item the shop
    assigns no tier.
    """

    upgrade_of: str | None = None
    """The base item's ID when this item is an upgrade of another."""

    excerpt: str | None = None
    """The tooltip, keyword or stat text that matched, for a record found by its effect.
    """


class SearchNote(Model):
    """Guidance the API attaches to a search, such as why it found nothing."""

    code: Open[SearchNoteCode]
    """What the note is about."""

    message: str
    """The explanation or next step, as text for people."""


class SearchResults(Model):
    """What a catalogue search found, as returned by ``GET /v1/search``.

    A search that matches nothing is not an error: ``matches`` is empty and ``notes``
    says why.
    """

    matches: tuple[SearchMatch, ...]
    """The matches, best first: names before effect text."""

    count: RowCount | None = None
    """How many records matched and how many were returned."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the IDs in this response, keyed by ID."""

    notes: tuple[SearchNote, ...] = ()
    """Guidance from the API, sent when the search found nothing."""


class NameEntry(Model):
    """One row of the name index returned by ``GET /v1/names``: a catalogue record's ID,
    kind, slug and display name.
    """

    id: str
    """The record's ID, such as ``"god_18"``, ``"item_2"`` or ``"aspect_1"``."""

    slug: str
    """The record's current URL slug, such as ``"achilles"``."""

    name: str
    """The record's display name."""

    type: Open[RecordType]
    """What kind of record it is: a god, an aspect, or a kind of item."""

    god: str | None = None
    """For an aspect, the ID of the god it belongs to, when known."""
