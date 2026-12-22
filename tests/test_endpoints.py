"""Every endpoint: the exact request, the decoded answer and the 304."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import httpx
import pytest
from support import ETAG, RELEASE, Api, fixture, ok

from smitebrain_api import (
    AbilityKind,
    AspectStatsOrder,
    AttackRange,
    BuildResult,
    BuildSlot,
    CounterPickOrder,
    GodStatsSort,
    GodStatus,
    ItemSlot,
    ItemStatsKind,
    ItemStatsSort,
    ItemStatus,
    ItemType,
    MatchedOn,
    MatchupOrder,
    NotModified,
    PatchId,
    PatchTrendsOrder,
    Rank,
    RankBand,
    RankTrendsOrder,
    RecordType,
    Resource,
    Response,
    Role,
    RoleFilter,
    SearchNoteCode,
    StatsWindow,
    StatUnit,
)


@dataclass
class Case:
    method: str
    args: tuple[Any, ...]
    options: dict[str, Any]
    target: str
    body: str
    check: Callable[[Any], None]
    release: str = RELEASE
    id: str = field(init=False)

    def __post_init__(self) -> None:
        self.id = f"{self.method}-{self.body.split('.')[0]}-{len(self.options)}"

    def send(self, client: Any, **conditional: str | None) -> Any:
        return getattr(client, self.method)(*self.args, **self.options, **conditional)


def manifest(data: Any) -> None:
    assert data.release == RELEASE
    assert data.catalogue_patch == "ob50"
    assert data.catalogue.version.startswith("260049c9")
    assert [rank.id for rank in data.scopes.ranks] == ["obsidian", "master", "demigod"]
    assert data.scopes.ranks[1].min_sr == 4400
    assert data.scopes.samples["30d"]["master"].games == 150131
    assert data.scopes.windows[0].patch == "ob50"
    assert data.scopes.windows[-1].patch is None
    assert data.bulk.god_details["master"]["jungle"].endswith("&role=jungle")
    assert data.links["quickStart"].endswith("quick-start.md")
    assert data.license.attribution == "Stats by smitebrain"


def home(data: Any) -> None:
    assert data.name == "smitebrain API"
    assert data.links.quick_start == "https://api.smitebrain.com/docs/quick-start.md"


def gods(data: Any) -> None:
    assert [god.name for god in data] == ["Achilles", "Loki", "Thor"]


def god(data: Any) -> None:
    assert (data.id, data.slug, data.game_id) == ("god_18", "achilles", 239)
    assert data.status is GodStatus.ACTIVE
    assert data.range is AttackRange.MELEE
    assert data.resource is Resource.MANA
    assert data.recommended_roles == (Role.SOLO, Role.JUNGLE)
    assert data.ratings.offense.potential == 3
    assert AbilityKind.PASSIVE in {ability.kind for ability in data.abilities}
    assert data.aspects[0].id == "aspect_27"
    assert data.base_stats
    assert data.skins[0].id == "skin_1"


def items(data: Any) -> None:
    by_id = {item.id: item for item in data}
    assert by_id["item_4"].status is ItemStatus.REMOVED
    assert by_id["item_4"].name == "Bagua Mirror"
    assert by_id["aspect_14"].type is ItemType.ASPECT
    assert by_id["item_105"].type is ItemType.CURIO
    assert by_id["item_198"].god is not None


def item(data: Any) -> None:
    assert data.item.name == "Adamantine Sickle"
    assert data.item.type is ItemType.ITEM
    assert (data.item.tier, data.item.cost, data.item.combine_cost) == (2, 1200, 200)
    assert data.item.stats[1].unit is StatUnit.PERCENT
    assert data.item.builds_from == ("item_3", "item_57")
    assert data.names["item_57"] == "Scythe"
    assert data.requested is None


def patches(data: Any) -> None:
    assert len(data) == 51
    assert (data[0].id, data[0].ends_at, data[0].stats_window) == ("ob50", None, True)
    assert data[0].recent_builds is True


def ranks(data: Any) -> None:
    assert len(data) == 27
    assert (data[0].id, data[0].division, data[0].stats_rank) == ("clay", None, None)


def ranks_at_sr(data: Any) -> None:
    (rank,) = data
    assert (rank.id, rank.division, rank.max_sr) == ("master-3", 3, 4599)
    assert rank.stats_rank is Rank.MASTER


def names(data: Any) -> None:
    assert len(data) == 449
    assert (data[0].id, data[0].name, data[0].type) == ("god_1", "Ymir", RecordType.GOD)


def search(data: Any) -> None:
    (match,) = data.matches
    assert (match.id, match.type, match.matched_on) == (
        "god_18",
        RecordType.GOD,
        MatchedOn.NAME,
    )
    assert (data.count.matched, data.count.returned) == (1, 1)
    assert data.names == {"god_18": "Achilles"}
    assert data.notes == ()


def search_items(data: Any) -> None:
    assert len(data.matches) == 4
    assert data.matches[0].tier == 3


def search_nothing(data: Any) -> None:
    assert data.matches == ()
    assert data.count.matched == 0
    assert data.notes[0].code is SearchNoteCode.NO_ROWS
    assert "zzqxjvkwpy" in data.notes[0].message


def cohort(data: Any) -> None:
    assert data.computed_at == "2026-12-18T01:14:44Z"
    assert data.sample.games == 13744
    assert data.sample.players_per_match == 5.954


def god_stats(data: Any) -> None:
    cohort(data)
    top = data.gods[0]
    assert (top.god, top.games, top.wins, top.win_rate) == ("god_45", 463, 237, 0.5119)
    assert (top.win_rate_lower_bound, top.win_rate_upper_bound) == (0.4664, 0.5571)
    assert top.roles[0].role is Role.CARRY
    assert top.roles[0].share == 0.7063
    assert top.averages.damage_mitigated == 14739.6
    assert data.names["god_45"] == "Hachiman"
    assert data.count.matched == 98


def god_stats_jungle(data: Any) -> None:
    assert data.gods[0].god == "god_87"
    assert data.sample.games == 7781


def god_stats_detail(data: Any) -> None:
    cohort(data)
    assert (data.god.god, data.god.games, data.god.win_rate) == ("god_18", 89, 0.5169)
    assert data.god.aspects[0].aspect is None
    assert data.god.aspects[1].aspect == "aspect_27"
    assert data.god.starters
    assert data.god.core[0].type in ItemType
    assert len(data.god.matchups) == 10
    assert (data.count.core.matched, data.count.core.returned) == (64, 10)


def bulk_god_details(data: Any) -> None:
    cohort(data)
    assert data.gods[0].god == "god_45"
    assert data.gods[0].aspects[1].aspect == "aspect_73"
    assert data.count.returned == 98


def god_rank_stats(data: Any) -> None:
    assert data.god == "god_18"
    assert [band.band for band in data.bands] == [
        RankBand.OBSIDIAN_ONLY,
        RankBand.MASTER_ONLY,
        RankBand.DEMIGOD_PLUS,
    ]
    assert data.bands[2].max_sr is None
    assert data.band_delta is None
    assert data.floors[1].rank.id == "master"
    assert data.floors[1].pick_rate == 0.0386
    assert data.sample.for_rank(Rank.DEMIGOD).games == 6089
    assert data.sample.for_rank(Rank.MASTER) is data.sample.master
    assert data.sample.for_rank(Rank.OBSIDIAN) is data.sample.obsidian


def god_matchups(data: Any) -> None:
    assert (data.god, data.baseline.games, data.baseline.win_rate) == ("god_18", 697, 0.4749)
    worst = data.matchups[0]
    assert (worst.opponent, worst.delta, worst.opponent_role) == (
        "god_87",
        -0.0984,
        Role.JUNGLE,
    )
    assert (data.count.matched, data.count.returned) == (33, 5)
    assert data.names["god_87"] == "Thor"


def counter_picks(data: Any) -> None:
    assert len(data.picks) == 10
    assert (data.picks[0].god, data.picks[0].games) == ("god_76", 2266)
    assert (data.picks[0].against.games, data.picks[0].against.delta) == (49, 0.1771)
    assert data.opponents[0].god == "god_18"
    assert data.opponents[0].roles[0].role is Role.SOLO
    assert data.sample.games == 34243


def counter_picks_of_three(data: Any) -> None:
    assert [row.opponent for row in data.picks[0].matchups] == ["god_18", "god_76", "god_82"]
    assert [opponent.god for opponent in data.opponents] == ["god_18", "god_76", "god_82"]


def aspect_stats(data: Any) -> None:
    cohort(data)
    top = data.aspects[0]
    assert (top.aspect, top.god, top.use_rate) == ("aspect_54", "god_25", 0.7083)
    assert (top.without_aspect.games, top.delta) == (49, 0.054)
    assert data.min_games == 0


def item_stats(data: Any) -> None:
    cohort(data)
    top = data.items[0]
    assert (top.item, top.slot, top.type) == ("item_221", ItemSlot.CURIO, ItemType.CURIO)
    assert (top.tier, top.use_rate) == (None, 0.8207)
    assert len(data.items) == 164


def item_stats_components(data: Any) -> None:
    assert data.count.matched == 220


def item_stats_detail(data: Any) -> None:
    cohort(data)
    assert (data.item.item, data.item.kind) == ("item_2", ItemStatsKind.ITEM)
    (slot,) = data.item.slots
    assert (slot.slot, slot.games, slot.slot_rank, slot.slot_items) == (
        ItemSlot.CORE,
        30,
        170,
        197,
    )
    assert data.item.gods[0].god == "god_5"
    assert data.requested is None


def aspect_as_item(data: Any) -> None:
    assert data.item.kind is ItemStatsKind.ASPECT
    assert data.item.slots == ()
    assert data.item.aspects[0].god == "god_25"


def rank_trends(data: Any) -> None:
    top = data.gods[0]
    assert (top.god, top.band_delta) == ("god_55", 0.0335)
    assert top.bands[2].band is RankBand.DEMIGOD_PLUS
    assert top.floors[0].games == 7681
    assert data.samples.master.games == 150131
    assert (data.scope.min_games, data.scope.window.id) == (50, StatsWindow.DAYS_30)
    assert data.count.returned == 98


def patch_trends(data: Any) -> None:
    top = data.gods[0]
    assert (top.god, top.previous.patch, top.current.patch) == ("god_35", "ob49", "ob50")
    assert (top.win_rate_delta, top.pick_rate_delta) == (0.0688, 0.0044)
    assert data.scope.window.id is StatsWindow.CURRENT_PATCH
    assert data.scope.previous_window.patches == ("ob49",)
    assert data.scope.rank.id == "master"
    assert data.previous_sample.games == 66891


def bulk_recent_builds(data: Any) -> None:
    assert data.gods[0].god == "god_83"
    build = data.gods[0].builds[0]
    assert (build.played_on, build.role, build.result) == (
        "2026-12-18",
        Role.SOLO,
        BuildResult.WIN,
    )
    assert (data.count.matched, data.count.kept) == (14426, 50)


def god_recent_builds(data: Any) -> None:
    assert data.god == "god_18"
    build = data.builds[0]
    assert (build.aspect, build.aspect_known, build.patch) == (None, True, "ob50")
    assert build.equipment[0].slot is BuildSlot.STARTER
    assert build.equipment[0].position is None
    assert (build.equipment[2].position, build.equipment[2].item) == (1, "item_170")
    assert build.equipment[0].derived is False
    assert data.scope.window.id is StatsWindow.DAYS_30
    assert data.scope.window.patches == ("ob48", "ob49", "ob50")
    assert data.names["item_46"] == "Purification Beads"


R = f"release={RELEASE}"
PIN = {"release": RELEASE}
FILTERS = {"min_games": 0, "limit": 3, "release": RELEASE}
SENT = f"minGames=0&limit=3&{R}"

# Each endpoint is called with no options and with every option it takes.
CASES = [
    Case("manifest", (), {}, "/v1", "manifest.json", manifest),
    Case(
        "home",
        (),
        PIN,
        f"/?{R}",
        "home.r1797599548-5565b8c530ced61f.json",
        home,
        release="r1797599548-5565b8c530ced61f",
    ),
    Case(
        "home",
        (),
        {},
        "/",
        "home.r1797599548-5565b8c530ced61f.json",
        home,
        release="r1797599548-5565b8c530ced61f",
    ),
    Case("gods", (), {}, "/v1/gods", "gods.trimmed.json", gods),
    Case("gods", (), PIN, f"/v1/gods?{R}", "gods.trimmed.json", gods),
    Case("god", ("god_18",), {}, "/v1/gods/god_18", "god.god_18.json", god),
    Case("god", ("Hua Mulan",), PIN, f"/v1/gods/Hua%20Mulan?{R}", "god.god_18.json", god),
    Case("items", (), {}, "/v1/items", "items.trimmed.json", items),
    Case("items", (), PIN, f"/v1/items?{R}", "items.trimmed.json", items),
    Case("item", ("item_2",), {}, "/v1/items/item_2", "item.item_2.json", item),
    Case(
        "item",
        ("Archmage's Gem",),
        PIN,
        f"/v1/items/Archmage%27s%20Gem?{R}",
        "item.item_2.json",
        item,
    ),
    Case("patches", (), {}, "/v1/patches", "patches.json", patches),
    Case("patches", (), PIN, f"/v1/patches?{R}", "patches.json", patches),
    Case("ranks", (), {}, "/v1/ranks", "ranks.json", ranks),
    Case(
        "ranks",
        (),
        {"sr": 4500, **PIN},
        f"/v1/ranks?{R}&sr=4500",
        "ranks.sr-4500.json",
        ranks_at_sr,
    ),
    Case("names", (), {}, "/v1/names", "names.json", names),
    Case("names", (), PIN, f"/v1/names?{R}", "names.json", names),
    Case("search", ("ach",), {}, "/v1/search?q=ach", "search.q-ach.json", search),
    Case(
        "search",
        ("Genie's Lamp & more=100%?#+",),
        {"types": [RecordType.GOD, RecordType.GOD_ITEM], "limit": 3, **PIN},
        "/v1/search?q=Genie%27s+Lamp+%26+more%3D100%25%3F%23%2B&type=god%2Cgod-item"
        f"&limit=3&{R}",
        "search.q-blood.json",
        search_items,
    ),
    Case(
        "search",
        ("zzqxjvkwpy",),
        {"types": []},
        "/v1/search?q=zzqxjvkwpy",
        "search.q-zzqxjvkwpy.json",
        search_nothing,
    ),
    Case(
        "god_stats",
        (Rank.MASTER,),
        {},
        "/v1/stats/gods?rank=master",
        "stats-gods.rank-master.trimmed.json",
        god_stats,
    ),
    Case(
        "god_stats",
        (Rank.MASTER,),
        {
            "role": Role.JUNGLE,
            "window": StatsWindow.DAYS_7,
            "sort": GodStatsSort.WIN_RATE_LOWER_BOUND,
            **FILTERS,
        },
        f"/v1/stats/gods?rank=master&role=jungle&window=7d&sort=winRateLowerBound&{SENT}",
        "stats-gods.rank-master.role-jungle.window-7d.trimmed.json",
        god_stats_jungle,
    ),
    Case(
        "god_stats_detail",
        ("god_18", Rank.MASTER),
        {},
        "/v1/stats/gods/god_18?rank=master",
        "stats-god.god_18.rank-master.json",
        god_stats_detail,
    ),
    Case(
        "god_stats_detail",
        ("Hua Mulan", Rank.DEMIGOD),
        {
            "role": RoleFilter.MAIN,
            "window": PatchId("ob49"),
            "min_games": 0,
            "limit": 3,
            "include_components": True,
            **PIN,
        },
        "/v1/stats/gods/Hua%20Mulan?rank=demigod&role=main&window=ob49&minGames=0&limit=3"
        f"&includeComponents=true&{R}",
        "stats-god.god_18.rank-master.json",
        god_stats_detail,
    ),
    Case(
        "bulk_god_details",
        (Rank.MASTER,),
        {},
        "/v1/stats/god-details?rank=master",
        "stats-god-details.rank-master.trimmed.json",
        bulk_god_details,
    ),
    Case(
        "bulk_god_details",
        (Rank.OBSIDIAN,),
        {"role": Role.SUPPORT, "window": StatsWindow.PREVIOUS_PATCH, **FILTERS},
        f"/v1/stats/god-details?rank=obsidian&role=support&window=previous-patch&{SENT}",
        "stats-god-details.rank-master.trimmed.json",
        bulk_god_details,
    ),
    Case(
        "god_rank_stats",
        ("god_18",),
        {},
        "/v1/stats/gods/god_18/ranks",
        "stats-god-ranks.god_18.json",
        god_rank_stats,
    ),
    Case(
        "god_rank_stats",
        ("a/b?c#d%e",),
        {"role": Role.MID, "window": StatsWindow.DAYS_30, **PIN},
        f"/v1/stats/gods/a%2Fb%3Fc%23d%25e/ranks?role=mid&window=30d&{R}",
        "stats-god-ranks.god_18.json",
        god_rank_stats,
    ),
    Case(
        "god_matchups",
        ("god_18", Rank.MASTER),
        {},
        "/v1/stats/gods/god_18/matchups?rank=master",
        "stats-god-matchups.god_18.rank-master.json",
        god_matchups,
    ),
    Case(
        "god_matchups",
        ("god_18", Rank.MASTER),
        {
            "role": RoleFilter.MAIN,
            "window": StatsWindow.CURRENT_PATCH,
            "opponent": "Hua Mulan",
            "opponent_role": Role.JUNGLE,
            "min_games": 0,
            "limit": 3,
            "order": MatchupOrder.BEST,
            **PIN,
        },
        "/v1/stats/gods/god_18/matchups?rank=master&role=main&window=current-patch"
        f"&opponent=Hua+Mulan&opponentRole=jungle&minGames=0&limit=3&order=best&{R}",
        "stats-god-matchups.god_18.rank-master.json",
        god_matchups,
    ),
    Case(
        "counter_picks",
        (Rank.MASTER, Role.MID, ["god_18"]),
        {},
        "/v1/stats/matchups?rank=master&role=mid&opponent=god_18",
        "stats-matchups.opponent-god_18.rank-master.role-mid.json",
        counter_picks,
    ),
    Case(
        "counter_picks",
        (Rank.OBSIDIAN, Role.JUNGLE, ("Thor", "Anubis", "Ymir", "Morgan Le Fay", "god_18")),
        {"window": PatchId("ob50"), "order": CounterPickOrder.DELTA, **FILTERS},
        "/v1/stats/matchups?rank=obsidian&role=jungle"
        "&opponent=Thor%2CAnubis%2CYmir%2CMorgan+Le+Fay%2Cgod_18&window=ob50&order=delta"
        f"&{SENT}",
        "stats-matchups.opponent-god_18-god_76-god_82.rank-master.role-mid.json",
        counter_picks_of_three,
    ),
    Case(
        "aspect_stats",
        (Rank.MASTER,),
        {},
        "/v1/stats/aspects?rank=master",
        "stats-aspects.rank-master.json",
        aspect_stats,
    ),
    Case(
        "aspect_stats",
        (Rank.MASTER,),
        {
            "role": RoleFilter.MAIN,
            "window": StatsWindow.DAYS_14,
            "god": "Hua Mulan",
            "order": AspectStatsOrder.WORST,
            **FILTERS,
        },
        f"/v1/stats/aspects?rank=master&role=main&window=14d&god=Hua+Mulan&order=worst&{SENT}",
        "stats-aspects.rank-master.json",
        aspect_stats,
    ),
    Case(
        "item_stats",
        (Rank.MASTER,),
        {},
        "/v1/stats/items?rank=master",
        "stats-items.rank-master.json",
        item_stats,
    ),
    Case(
        "item_stats",
        (Rank.OBSIDIAN,),
        {
            "role": Role.CARRY,
            "window": StatsWindow.DAYS_30,
            "sort": ItemStatsSort.WIN_RATE,
            "slot": ItemSlot.CORE,
            "effect": "anti heal",
            "min_games": 0,
            "limit": 3,
            "include_components": False,
            **PIN,
        },
        "/v1/stats/items?rank=obsidian&role=carry&window=30d&sort=winRate&slot=core"
        f"&effect=anti+heal&minGames=0&limit=3&includeComponents=false&{R}",
        "stats-items.rank-obsidian.components.trimmed.json",
        item_stats_components,
        release="r1797599548-5565b8c530ced61f",
    ),
    Case(
        "item_stats_detail",
        ("item_2", Rank.MASTER),
        {},
        "/v1/stats/items/item_2?rank=master",
        "stats-item.item_2.rank-master.json",
        item_stats_detail,
    ),
    Case(
        "item_stats_detail",
        ("Aspect of Brísingamen", Rank.MASTER),
        {"role": Role.SOLO, "window": StatsWindow.DAYS_7, **PIN},
        f"/v1/stats/items/Aspect%20of%20Br%C3%ADsingamen?rank=master&role=solo&window=7d&{R}",
        "stats-item.aspect_54.rank-master.json",
        aspect_as_item,
    ),
    Case("rank_trends", (), {}, "/v1/stats/ranks", "stats-ranks.trimmed.json", rank_trends),
    Case(
        "rank_trends",
        (),
        {
            "role": Role.MID,
            "window": StatsWindow.DAYS_14,
            "min_games": 0,
            "limit": 3,
            "order": RankTrendsOrder.RISE,
            **PIN,
        },
        f"/v1/stats/ranks?role=mid&window=14d&minGames=0&limit=3&order=rise&{R}",
        "stats-ranks.trimmed.json",
        rank_trends,
    ),
    Case(
        "patch_trends",
        (Rank.MASTER,),
        {},
        "/v1/stats/patches?rank=master",
        "stats-patches.rank-master.json",
        patch_trends,
    ),
    Case(
        "patch_trends",
        (Rank.MASTER,),
        {
            "role": RoleFilter.MAIN,
            "god": "Hua Mulan",
            "min_games": 0,
            "limit": 3,
            "order": PatchTrendsOrder.FALL,
            **PIN,
        },
        "/v1/stats/patches?rank=master&role=main&god=Hua+Mulan&minGames=0&limit=3"
        f"&order=fall&{R}",
        "stats-patches.rank-master.json",
        patch_trends,
    ),
    Case(
        "bulk_recent_builds",
        (Rank.MASTER,),
        {},
        "/v1/recent-builds?rank=master",
        "recent-builds.rank-master.trimmed.json",
        bulk_recent_builds,
    ),
    Case(
        "bulk_recent_builds",
        (Rank.MASTER,),
        {"role": Role.SOLO, "window": StatsWindow.PREVIOUS_PATCH, **PIN},
        f"/v1/recent-builds?rank=master&role=solo&window=previous-patch&{R}",
        "recent-builds.rank-master.trimmed.json",
        bulk_recent_builds,
    ),
    Case(
        "god_recent_builds",
        ("god_18", Rank.MASTER),
        {},
        "/v1/recent-builds/god_18?rank=master",
        "recent-builds.god_18.rank-master.trimmed.json",
        god_recent_builds,
    ),
    Case(
        "god_recent_builds",
        ("Hua Mulan", Rank.MASTER),
        {
            "role": RoleFilter.MAIN,
            "window": StatsWindow.DAYS_7,
            "result": BuildResult.LOSS,
            "limit": 3,
            **PIN,
        },
        "/v1/recent-builds/Hua%20Mulan?rank=master&role=main&window=7d&result=loss&limit=3"
        f"&{R}",
        "recent-builds.god_18.rank-master.trimmed.json",
        god_recent_builds,
    ),
]

each_case = pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)


@each_case
def test_request_and_decoded_answer(api: Api, case: Case) -> None:
    api.answer(ok(fixture(case.body)))

    response = api.call(case.send)

    assert api.request.method == "GET"
    assert api.target == case.target
    assert "if-none-match" not in api.request.headers
    assert isinstance(response, Response)
    assert response.release == case.release
    assert response.etag == ETAG
    assert response.cache_lifetime == timedelta(minutes=5)
    assert response.rate_limit_policy == "120;w=60"
    case.check(response.data)


@each_case
def test_not_modified(api: Api, case: Case) -> None:
    headers = {"etag": ETAG, "cache-control": "max-age=60", "ratelimit-policy": "30;w=60"}
    api.answer(httpx.Response(304, headers=headers))

    response = api.call(lambda client: case.send(client, if_none_match=ETAG))

    assert api.target == case.target
    assert api.request.headers["if-none-match"] == ETAG
    assert response == NotModified(
        etag=ETAG, cache_lifetime=timedelta(minutes=1), rate_limit_policy="30;w=60"
    )


@each_case
def test_stale_etag_returns_fresh_data(api: Api, case: Case) -> None:
    api.answer(ok(fixture(case.body)))

    response = api.call(lambda client: case.send(client, if_none_match='W/"old"'))

    assert api.request.headers["if-none-match"] == 'W/"old"'
    assert isinstance(response, Response)
    case.check(response.data)


def test_every_endpoint_has_a_case() -> None:
    from smitebrain_api import Client

    methods = {name for name in vars(Client) if not name.startswith("_")}
    elsewhere = {"api_catalog", "feedback", "media", "close"}
    assert {case.method for case in CASES} == methods - elsewhere


def test_every_option_is_sent_by_some_case() -> None:
    import inspect

    from smitebrain_api import _requests

    for method in {case.method for case in CASES}:
        options = {
            name
            for name, parameter in inspect.signature(
                getattr(_requests, method)
            ).parameters.items()
            if parameter.kind is inspect.Parameter.KEYWORD_ONLY
        }
        used = {name for case in CASES if case.method == method for name in case.options}
        assert used == options, method


def test_api_catalog(api: Api) -> None:
    api.answer(ok(fixture("api-catalog.json"), content_type="application/linkset+json"))

    response = api.call(lambda client: client.api_catalog())

    assert api.target == "/.well-known/api-catalog"
    assert response.etag == ETAG
    assert response.cache_lifetime == timedelta(minutes=5)
    (entry,) = response.data.linkset
    assert entry.anchor == "https://api.smitebrain.com"
    assert entry.service_desc[0].href == "https://api.smitebrain.com/v1/openapi.json"
    assert entry.service_doc[0].type is None
    assert entry.describedby[0].type == "text/plain"


def test_api_catalog_not_modified(api: Api) -> None:
    api.answer(httpx.Response(304))

    response = api.call(lambda client: client.api_catalog(if_none_match=ETAG))

    assert response == NotModified()
    assert api.request.headers["if-none-match"] == ETAG
