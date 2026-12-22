"""The sync and the async client cannot drift apart."""

import builtins
import inspect
import re
import runpy
from collections.abc import Callable
from pathlib import Path
from typing import Any, get_overloads, get_type_hints

import pytest

import smitebrain_api
from smitebrain_api import AsyncClient, Client

ROOT = Path(__file__).parents[1]
METHODS = sorted(name for name in vars(Client) if not name.startswith("_") and name != "close")


def test_the_sync_client_is_up_to_date() -> None:
    script = runpy.run_path(str(ROOT / "scripts" / "generate_sync.py"))
    written = (ROOT / "src" / "smitebrain_api" / "_client.py").read_text(encoding="utf-8")
    assert written == script["generate"](), "run scripts/generate_sync.py"


def test_both_have_the_same_methods() -> None:
    own = {name for name in vars(AsyncClient) if not name.startswith("_")}
    assert own == {*METHODS, "aclose"}
    assert len(METHODS) == 26


@pytest.mark.parametrize("name", METHODS)
def test_signatures_match(name: str) -> None:
    sync: Callable[..., Any] = vars(Client)[name]
    other: Callable[..., Any] = vars(AsyncClient)[name]
    assert inspect.iscoroutinefunction(other)
    assert not inspect.iscoroutinefunction(sync)
    assert inspect.signature(sync) == inspect.signature(other)
    assert get_type_hints(sync) == get_type_hints(other)
    mine, theirs = get_overloads(sync), get_overloads(other)
    assert len(mine) == (0 if name == "feedback" else 2)
    assert [inspect.signature(one) for one in mine] == [
        inspect.signature(one) for one in theirs
    ]


def test_constructors_match() -> None:
    sync, other = inspect.signature(Client), inspect.signature(AsyncClient)
    assert list(sync.parameters) == list(other.parameters)
    for name in set(sync.parameters) - {"http_client"}:
        assert sync.parameters[name] == other.parameters[name]


@pytest.mark.parametrize("name", [name for name in METHODS if name != "feedback"])
def test_options_match_what_the_request_takes(name: str) -> None:
    """The public option types list exactly what is sent, with the same types."""
    build = getattr(smitebrain_api._requests, name)  # noqa: SLF001
    taken = {
        option: get_type_hints(build)[option]
        for option, parameter in inspect.signature(build).parameters.items()
        if parameter.kind is inspect.Parameter.KEYWORD_ONLY
    }
    hint = get_type_hints(vars(Client)[name]).get("options")
    declared = {} if hint is None else get_type_hints(hint.__args__[0])
    assert declared == taken


def test_everything_public_is_documented() -> None:
    for name in smitebrain_api.__all__:
        value = getattr(smitebrain_api, name)
        if inspect.isclass(value):
            assert value.__doc__, name
    for name in METHODS:
        assert vars(Client)[name].__doc__, name


def test_the_docs_mention_only_names_that_exist() -> None:
    """Every ``Name`` or ``Name.member`` in the docs is something the package exports."""
    for path in (ROOT / "src" / "smitebrain_api").glob("*.py"):
        for name, member in re.findall(
            r"``([A-Z][a-z]+[A-Z][A-Za-z]*|Rank|Role|Client)(?:\.(\w+))?``",
            path.read_text("utf-8"),
        ):
            value = getattr(smitebrain_api, name, None) or getattr(builtins, name, None)
            assert value is not None, (path.name, name)
            if member:
                fields = {**getattr(value, "model_fields", {}), **get_type_hints(value)}
                assert member in fields or hasattr(value, member), (path.name, name, member)
