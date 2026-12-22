"""What a type checker sees. mypy checks this file; running it checks the narrowing."""

from typing import assert_type

import httpx
from support import fixture, ok

from smitebrain_api import (
    ApiCatalogResponse,
    AsyncClient,
    Client,
    FeedbackCategory,
    FeedbackReceipt,
    God,
    GodStatsList,
    GodStatsOptions,
    GodStatus,
    Media,
    NotModified,
    Rank,
    Response,
    Role,
    UnknownValue,
)


def gods_or_none(client: Client) -> tuple[God, ...] | None:
    response = client.gods(if_none_match='"x"')
    assert_type(response, Response[tuple[God, ...]] | NotModified)
    if isinstance(response, NotModified):
        return None
    assert_type(response, Response[tuple[God, ...]])
    return response.data


def test_a_conditional_result_is_narrowed() -> None:
    answers = [ok(fixture("gods.trimmed.json")), httpx.Response(304)]
    transport = httpx.MockTransport(lambda _: answers.pop(0))
    with httpx.Client(transport=transport) as http:
        client = Client(http_client=http)
        gods = gods_or_none(client)
        assert gods is not None
        assert len(gods) == 3
        assert gods_or_none(client) is None


def check_sync(client: Client) -> None:
    """Never run."""
    assert_type(client.gods(), Response[tuple[God, ...]])
    assert_type(client.god_stats(Rank.MASTER, role=Role.MID), Response[GodStatsList])
    assert_type(client.media("https://x"), Media)
    assert_type(client.media("https://x", if_none_match=None), Media | NotModified)
    assert_type(client.api_catalog(), ApiCatalogResponse)
    assert_type(client.feedback(FeedbackCategory.OTHER, "x"), FeedbackReceipt)
    options: GodStatsOptions = {"role": Role.MID, "min_games": 5}
    assert_type(client.god_stats(Rank.MASTER, **options), Response[GodStatsList])

    client.god_stats(Rank.MASTER, role="mid")  # type: ignore[call-overload]
    client.god_stats(Rank.MASTER, minGames=5)  # type: ignore[call-overload]
    client.god_stats()  # type: ignore[call-overload]
    _ = client.gods(if_none_match="x").data  # type: ignore[union-attr]
    client.god_stats(Rank.MASTER, role=UnknownValue("x"))  # type: ignore[call-overload]


async def check_async(client: AsyncClient) -> None:
    """Never run."""
    assert_type(await client.gods(), Response[tuple[God, ...]])
    assert_type(await client.gods(if_none_match="x"), Response[tuple[God, ...]] | NotModified)
    assert_type(await client.media("https://x"), Media)


def check_enums_are_exhaustive(god: God) -> str:
    """Never run."""
    match god.status:
        case GodStatus.ACTIVE:
            return "active"
        case GodStatus.REMOVED:
            return "removed"
        case UnknownValue() as status:
            return status
