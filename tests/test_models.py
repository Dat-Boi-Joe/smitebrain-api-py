"""Decoding: nothing the API sends is lost, and what it may add later is tolerated.

The recordings the fixtures were made from are decoded too when they are at hand: in
``../api-snapshots``, or where ``SMITEBRAIN_SNAPSHOTS`` points.
"""

import json
import os
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError
from support import FIXTURES, RELEASE, Api, enveloped, ok

from smitebrain_api import (
    BuildResult,
    BuildSlot,
    Client,
    GodStats,
    ItemSlot,
    ItemStatsKind,
    ItemType,
    Manifest,
    NameEntry,
    PatchId,
    Rank,
    RankBand,
    Response,
    Role,
    RoleFilter,
    StatsWindow,
    UnknownValue,
)

RECORDINGS = Path(
    os.environ.get("SMITEBRAIN_SNAPSHOTS")
    or Path(__file__).parents[2] / "api-snapshots" / "responses"
)

Call = Callable[[Client], Any]

# Which call reads which body, by the start of the file's name; the first match counts.
READERS: list[tuple[str, Call]] = [
    ("manifest", lambda c: c.manifest()),
    ("home", lambda c: c.home()),
    ("gods", lambda c: c.gods()),
    ("god_stats_detail", lambda c: c.god_stats_detail("x", Rank.MASTER)),
    ("god_stats", lambda c: c.god_stats(Rank.MASTER)),
    ("god_rank_stats", lambda c: c.god_rank_stats("x")),
    ("god_matchups", lambda c: c.god_matchups("x", Rank.MASTER)),
    ("god_recent_builds", lambda c: c.god_recent_builds("x", Rank.MASTER)),
    ("bulk_god_details", lambda c: c.bulk_god_details(Rank.MASTER)),
    ("bulk_recent_builds", lambda c: c.bulk_recent_builds(Rank.MASTER)),
    ("counter_picks", lambda c: c.counter_picks(Rank.MASTER, Role.MID, ["x"])),
    ("aspect_stats", lambda c: c.aspect_stats(Rank.MASTER)),
    ("item_stats_detail", lambda c: c.item_stats_detail("x", Rank.MASTER)),
    ("item_stats", lambda c: c.item_stats(Rank.MASTER)),
    ("rank_trends", lambda c: c.rank_trends()),
    ("patch_trends", lambda c: c.patch_trends(Rank.MASTER)),
    ("god", lambda c: c.god("x")),
    ("items", lambda c: c.items()),
    ("item", lambda c: c.item("x")),
    ("patches", lambda c: c.patches()),
    ("ranks", lambda c: c.ranks()),
    ("names", lambda c: c.names()),
    ("search", lambda c: c.search("x")),
    ("stats-gods", lambda c: c.god_stats(Rank.MASTER)),
    ("stats-god-details", lambda c: c.bulk_god_details(Rank.MASTER)),
    ("stats-god-ranks", lambda c: c.god_rank_stats("x")),
    ("stats-god-matchups", lambda c: c.god_matchups("x", Rank.MASTER)),
    ("stats-god.", lambda c: c.god_stats_detail("x", Rank.MASTER)),
    ("stats-matchups", lambda c: c.counter_picks(Rank.MASTER, Role.MID, ["x"])),
    ("stats-aspects", lambda c: c.aspect_stats(Rank.MASTER)),
    ("stats-items", lambda c: c.item_stats(Rank.MASTER)),
    ("stats-item.", lambda c: c.item_stats_detail("x", Rank.MASTER)),
    ("stats-ranks", lambda c: c.rank_trends()),
    ("stats-patches", lambda c: c.patch_trends(Rank.MASTER)),
    ("recent-builds.god", lambda c: c.god_recent_builds("x", Rank.MASTER)),
    ("recent-builds", lambda c: c.bulk_recent_builds(Rank.MASTER)),
]

# Where a result keeps ``data``, when it is not the result itself.
HOLDERS = ("gods", "items", "aspects", "picks", "matches", "god", "item")

# What the API sends and this package leaves out, as the Rust crate does. Every reader not
# named here loses nothing. The items on the right are the only paths that may be lost.
LEFT_OUT: list[tuple[tuple[str, ...], set[str]]] = [
    (("god.",), {"meta.cataloguePatch", "meta.names", "meta.requested"}),
    (("search",), {"meta.cataloguePatch", "meta.notes[].suggest"}),
    (("gods", "item.", "items", "names", "patches", "ranks"), {"meta.cataloguePatch"}),
    (
        ("stats-aspects", "aspect_stats"),
        {"meta.notes", "meta.scope.rank", "meta.scope.role", "meta.scope.window"},
    ),
    (("stats-ranks", "rank_trends"), {"meta.notes", "meta.scope.roleRequested"}),
    (("stats-patches", "patch_trends"), {"meta.notes", "meta.scope.roleRequested"}),
    (("recent-builds", "god_recent", "bulk_recent"), {"meta.notes", "meta.requested"}),
    (
        ("stats-", "god_", "bulk_god", "counter_picks", "item_stats"),
        {"meta.notes", "meta.scope", "meta.requested"},
    ),
]

# The fields the ``forward.*`` bodies make up, besides those named ``...FromTheFuture``.
MADE_UP = {
    "averages.healing",
    "baseStats[].curve",
    "count.consumables",
    "count.dropped",
    "count.skipped",
    "costs[].resource",
    "data.consumables",
    "data[].banRateDelta",
    "data[].tier",
    "aspects[].tier",
    "equipment[].new",
    "meta.anotherNewField",
    "abilities[].aNewAbilityField",
    "scalings[].aNewScalingField",
    "offense.peak",
    "rank.label",
    "ratings.utility",
    "recolors[].hue",
    "sample.deity",
    "scaling.luck",
    "skins[].voicePack",
    "terms[].cap",
    "values[].unit",
    "window.name",
}


def left_out(name: str) -> set[str]:
    return next((paths for starts, paths in LEFT_OUT if name.startswith(starts)), set())


def reader(name: str) -> Call:
    return next(call for start, call in READERS if name.startswith(start))


def missing(raw: Any, typed: Any, path: str) -> set[str]:
    """Paths of ``raw`` that ``typed`` has no field for. Every other value must match."""
    if isinstance(raw, dict) and isinstance(typed, BaseModel):
        names = {field.alias: name for name, field in type(typed).model_fields.items()}
        lost = set()
        for key, value in raw.items():
            where = f"{path}.{key}"
            if key in names:
                lost |= missing(value, getattr(typed, names[key]), where)
            else:
                lost.add(where)
        return lost
    if isinstance(raw, dict):
        assert isinstance(typed, Mapping), path
        assert list(raw) == list(typed), path
        return {lost for key in raw for lost in missing(raw[key], typed[key], f"{path}.*")}
    if isinstance(raw, list):
        assert isinstance(typed, tuple), path
        assert len(raw) == len(typed), path
        pairs = zip(raw, typed, strict=True)
        return {lost for one, other in pairs for lost in missing(one, other, f"{path}[]")}
    assert raw == typed, path
    assert isinstance(raw, bool) == isinstance(typed, bool), path
    return set()


def missing_from(body: Any, response: Response[Any]) -> set[str]:
    """What of a whole response body the client's result does not carry."""
    result = response.data
    data, meta = body["data"], dict(body["meta"])
    assert response.release == meta.pop("release")
    held = result
    if isinstance(result, BaseModel):
        fields = set(type(result).model_fields)
        # A result that merges ``data`` with parts of ``meta`` has the fields of both.
        merged = isinstance(data, dict) and isinstance(data.get("god"), str) and "god" in fields
        merged = merged and isinstance(getattr(result, "god"), str)  # noqa: B009
        if "names" in fields and not merged:
            held = getattr(result, next(name for name in HOLDERS if name in fields))
    lost = missing(data, held, "data")
    if isinstance(result, BaseModel) and "names" in type(result).model_fields:
        renamed = {"samples": "sample"}
        view = {
            renamed.get(name, field.alias or name): getattr(result, name)
            for name, field in type(result).model_fields.items()
        }
        for key, value in meta.items():
            if key == "notes" and "notes" in view:
                lost |= missing(value, view[key], "meta.notes")
            elif key == "scope" and "minGames" in view:
                assert value.get("minGames") == view["minGames"]
                lost |= {f"meta.scope.{name}" for name in value if name != "minGames"}
            elif key in view and key != "god":
                lost |= missing(value, view[key], f"meta.{key}")
            else:
                lost.add(f"meta.{key}")
    else:
        lost |= {f"meta.{key}" for key in meta}
    return lost


def success_bodies(folder: Path) -> list[Path]:
    skipped = ("error", "openapi", "forward", "api-catalog", "feedback")
    return sorted(path for path in folder.glob("*.json") if not path.name.startswith(skipped))


def check_nothing_is_lost(api: Api, path: Path) -> None:
    body = path.read_bytes()
    api.answer(ok(body))
    response = api.call(reader(path.name))
    assert missing_from(json.loads(body), response) <= left_out(path.name)


@pytest.mark.parametrize("path", success_bodies(FIXTURES), ids=lambda path: path.stem)
def test_no_field_of_a_fixture_is_lost(api: Api, path: Path) -> None:
    check_nothing_is_lost(api, path)


@pytest.mark.skipif(not RECORDINGS.is_dir(), reason="the full recordings are not here")
@pytest.mark.parametrize("path", success_bodies(RECORDINGS), ids=lambda path: path.stem)
def test_no_field_of_a_full_recording_is_lost(api: Api, path: Path) -> None:
    check_nothing_is_lost(api, path)


@pytest.mark.parametrize(
    "path", sorted(FIXTURES.glob("forward.*.json")), ids=lambda path: path.stem
)
def test_what_the_api_may_add_later_is_tolerated(api: Api, path: Path) -> None:
    body = json.loads(path.read_text(encoding="utf-8"))
    api.answer(ok(json.dumps(body)))
    response = api.call(reader(path.name.removeprefix("forward.")))
    # Every known field, unknown enum values and nulls included, has the value sent.
    lost = missing_from(body, response) - left_out(path.name.removeprefix("forward."))
    lost = {where for where in lost if not where.endswith("FromTheFuture")}
    assert {where for where in lost if not where.endswith(tuple(MADE_UP))} == set()


def test_every_reader_is_used() -> None:
    names = [path.name.removeprefix("forward.") for path in FIXTURES.glob("*.json")]
    used = {
        next((start for start, _ in READERS if name.startswith(start)), None) for name in names
    }
    assert {start for start, _ in READERS} <= used


def forward(api: Api, name: str) -> Any:
    api.answer(ok((FIXTURES / f"forward.{name}.synthetic.json").read_bytes()))
    return api.call(reader(name)).data


def test_unknown_values_in_recent_builds(api: Api) -> None:
    result = forward(api, "god_recent_builds")
    build = result.builds[0]
    assert (build.patch, build.aspect, build.aspect_known) == (None, None, False)
    assert build.role == UnknownValue("roamer")
    assert isinstance(build.role, UnknownValue)
    assert build.result == "draw"
    aspect, trinket, derived, mount, unidentified = build.equipment
    assert (aspect.slot, aspect.item, aspect.type) == (BuildSlot.ASPECT, None, None)
    assert isinstance(trinket.type, UnknownValue)
    assert (trinket.tier, trinket.derived, derived.derived) == (0, False, True)
    assert isinstance(mount.slot, UnknownValue)
    assert mount.type is ItemType.GOD_ITEM
    assert unidentified.slot is BuildSlot.UNIDENTIFIED
    assert result.builds[1].result is BuildResult.WIN
    assert result.scope.role is Role.MID
    assert result.scope.role_requested is RoleFilter.MAIN
    assert isinstance(result.scope.result, UnknownValue)


def test_unknown_values_in_trends(api: Api) -> None:
    result = forward(api, "rank_trends")
    assert isinstance(result.gods[0].bands[0].band, UnknownValue)
    assert result.gods[0].bands[0].win_rate is None
    assert isinstance(result.scope.role, UnknownValue)
    assert isinstance(result.scope.window.id, PatchId)
    assert result.scope.window.id == "ob51"


def test_unknown_values_in_item_stats(api: Api) -> None:
    result = forward(api, "item_stats_detail")
    assert (result.computed_at, result.sample, result.names) == (None, None, {})
    assert (result.requested.input, result.requested.id) == ("bumba ham", "item_157")
    assert (result.item.requested, result.item.gods) == ("item_157", None)
    starter, unknown, unrecorded = result.item.slots
    assert (starter.upgrades_to, starter.upgraded_games) == ("item_157", 1540)
    assert (unknown.type, unknown.slot) == ("trinket", "trinket-slot")
    assert isinstance(unknown.slot, UnknownValue)
    assert unrecorded.slot is ItemSlot.UNRECORDED

    aspect = forward(api, "item_stats_detail.aspect")
    assert aspect.item.kind == "blessing"
    assert not isinstance(aspect.item.kind, ItemStatsKind)
    assert aspect.item.aspects[0].delta is None


def test_a_meta_with_only_the_release_is_enough(api: Api) -> None:
    api.answer(enveloped([]))
    result = api.call(lambda client: client.rank_trends()).data
    assert (result.gods, result.computed_at, result.scope) == ((), None, None)
    assert (result.samples, result.count, result.names) == (None, None, {})
    aspects = api.call(lambda client: client.aspect_stats(Rank.MASTER)).data
    assert (aspects.min_games, aspects.sample) == (None, None)


def test_field_names_are_read_as_the_api_spells_them(api: Api) -> None:
    # A snake_case key is not a field of the API, so it must not be taken for one.
    api.answer(enveloped([], computed_at="x", computedAt="y"))
    assert api.call(lambda client: client.rank_trends()).data.computed_at == "y"
    api.answer(enveloped([], computed_at="x"))
    assert api.call(lambda client: client.rank_trends()).data.computed_at is None


def test_results_are_immutable(api: Api) -> None:
    result = forward(api, "god_stats")
    with pytest.raises(ValidationError, match="frozen"):
        result.gods[0].games = 1
    assert isinstance(result.gods, tuple)


def test_results_can_be_stored_and_read_back(api: Api) -> None:
    api.answer(ok((FIXTURES / "manifest.json").read_bytes()))
    response = api.call(lambda client: client.manifest())
    text = response.model_dump_json(by_alias=True)
    assert '"cataloguePatch"' in text
    assert Response[Manifest].model_validate_json(text) == response


def test_a_pending_window_has_no_samples(api: Api) -> None:
    """Synthetic: the spec says a window's samples are null while it is pending."""
    body = json.loads((FIXTURES / "manifest.json").read_bytes())
    body["data"]["scopes"]["samples"]["current-patch"] = None
    api.answer(ok(json.dumps(body)))
    samples = api.call(lambda client: client.manifest()).data.scopes.samples
    assert samples["current-patch"] is None
    assert samples["30d"] is not None


def test_unknown_values_survive_storage() -> None:
    text = '{"id":"x_1","slug":"x","name":"X","type":"rune"}'
    entry = NameEntry.model_validate_json(text)
    assert entry.type == UnknownValue("rune")
    assert repr(entry.type) == "UnknownValue('rune')"
    assert NameEntry.model_validate_json(entry.model_dump_json()) == entry
    assert json.loads(entry.model_dump_json(exclude_none=True)) == json.loads(text)


def test_models_can_be_built_by_field_name() -> None:
    stats = GodStats(god="god_1", games=2, wins=1, win_rate=0.5)
    assert stats.model_dump(by_alias=True, exclude_none=True)["winRate"] == 0.5


@pytest.mark.parametrize("window", list(StatsWindow))
def test_known_windows_are_members(api: Api, window: StatsWindow) -> None:
    scope = {
        "rank": {"id": "master", "minSr": 4400},
        "window": {"id": window.value, "startsAt": "a", "endsAt": "b"},
    }
    api.answer(enveloped([], scope=scope))
    result = api.call(lambda client: client.patch_trends(Rank.MASTER)).data
    assert result.scope is not None
    assert result.scope.window.id is window


def test_bands_match_the_recordings() -> None:
    assert [band.value for band in RankBand] == ["obsidian-only", "master-only", "demigod-plus"]
    assert RELEASE.startswith("r")
