"""Recent builds: what players ended real ranked matches holding."""

from collections.abc import Mapping

from pydantic import Field

from ._base import U32, U64, Model, Open, RequestedRole
from ._enums import BuildResult, BuildSlot, ItemType, Role
from ._scope import RankFloor, WindowScope


class BuildEquipment(Model):
    """One equipment slot of a ``RecentBuild`` and the item in it."""

    slot: Open[BuildSlot]
    """The slot the equipment was held in."""

    position: U32 | None = None
    """Display position within the inventory: main items start at 1; Vulcan mods and
    curios follow at 7, or after the last main item. ``None`` for the starter, relic
    and aspect slots, for unknown slots and for derived equipment. It is not the
    purchase order.
    """

    item: str | None = None
    """Item ID (``"item_110"``) or aspect ID (``"aspect_27"``). ``None`` means the slot
    was reported but the item in it was not identified.
    """

    type: Open[ItemType] | None = None
    """What the catalogue says the item is, or ``None`` if it is not known."""

    tier: U32 | None = None
    """Shop tier. ``None`` if the shop assigns the item no tier or the item is unknown.
    """

    derived: bool = False
    """``True`` for equipment the god granted rather than the player bought, such as
    Genie's Lamp. The API leaves the field out otherwise.
    """


class RecentBuild(Model):
    """What one player ended one finished ranked Conquest match holding, and who they
    played against.

    Builds carry no player name, match ID, exact time or SR.
    """

    played_on: str
    """The UTC date the match started, such as ``"2026-12-17"``."""

    patch: str | None = None
    """ID of the patch the match was played on, such as ``"ob50"``. ``None`` outside
    known patch dates.
    """

    role: Open[Role]
    """The role the god was played in."""

    result: Open[BuildResult]
    """Whether the god's team won."""

    aspect: str | None = None
    """Aspect ID, such as ``"aspect_27"``. ``None`` means no aspect when
    ``aspect_known`` is ``True``, and an unknown one when it is ``False``.
    """

    aspect_known: bool
    """``False`` when the aspect was not reported or could not be identified."""

    equipment: tuple[BuildEquipment, ...] = ()
    """The equipment held at the end of the match, in display order: the aspect if one
    was played, the starter, the relic, the main inventory by position, then curios.
    Unknown slots come last. This is not the order the items were bought in, which
    the API does not know.
    """

    opponents: tuple[str, ...] = ()
    """God IDs of the known enemy gods, lowest ID number first."""


class BuildScope(Model):
    """The rank, role, window and result recent builds were selected by."""

    rank: RankFloor
    """The rank floor."""

    role: Open[Role] | None = None
    """The role the builds were narrowed to, or ``None`` for all roles. When the request
    asked for the god's main role, this is the role that resolved to.
    """

    role_requested: RequestedRole | None = None
    """``RoleFilter.MAIN`` when the request asked for the god's main role."""

    window: WindowScope
    """The time window."""

    result: Open[BuildResult] | None = None
    """The result filter the request set, if any."""


class BuildCount(Model):
    """How many builds a recent-builds response matched and returned. The counts are of
    builds, not of gods.
    """

    matched: U64
    """Kept builds that passed the filters, before the limit."""

    returned: U64
    """Builds returned after the limit, across all gods in the response."""

    kept: U64
    """The most builds the API keeps per god, rank floor and role."""


class GodRecentBuilds(Model):
    """One god's recent builds, as returned by ``GET /v1/recent-builds/{god}``."""

    god: str
    """God ID, such as ``"god_18"``."""

    builds: tuple[RecentBuild, ...]
    """The god's builds, newest first. With a role filter they are that role's builds;
    without one, every role's.
    """

    computed_at: str | None = None
    """When the builds were computed, as an RFC 3339 timestamp."""

    scope: BuildScope | None = None
    """The rank, role, window and result the builds were selected by."""

    count: BuildCount | None = None
    """How many builds matched the filters and how many were returned."""

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the god, item and aspect IDs in this response, keyed by ID."""


class GodBuilds(Model):
    """The recent builds of one god within a ``RecentBuildsList``."""

    god: str
    """God ID, such as ``"god_83"``."""

    builds: tuple[RecentBuild, ...]
    """The god's builds."""


class RecentBuildsList(Model):
    """Recent builds of every god, as returned by ``GET /v1/recent-builds``."""

    gods: tuple[GodBuilds, ...]
    """One entry per god with kept builds."""

    computed_at: str | None = None
    """When the builds were computed, as an RFC 3339 timestamp."""

    scope: BuildScope | None = None
    """The rank, role and window the builds were selected by."""

    count: BuildCount | None = None
    """How many builds matched the filters and how many were returned. The counts are of
    builds across all gods, not of gods.
    """

    names: Mapping[str, str] = Field(default_factory=dict)
    """Display names of the god, item and aspect IDs in this response, keyed by ID."""
