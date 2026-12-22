"""Arguments, headers, feedback and media: what is sent and what is refused."""

import json
import re
from datetime import timedelta
from typing import Any

import httpx
import pytest
from support import ETAG, Api, fixture, ok, problem

from smitebrain_api import (
    DEFAULT_BASE_URL,
    DEFAULT_USER_AGENT,
    ApiError,
    Client,
    FeedbackCategory,
    InvalidFeedbackError,
    InvalidOpponentsError,
    NotModified,
    Rank,
    Role,
    StatsWindow,
    TransportError,
    __version__,
)

REPOSITORY = "https://github.com/Dat-Boi-Joe/smitebrain-api-py"
ICON = "https://api.smitebrain.com/v1/media/gods/icons/achilles.png?v=1&w=%2F"


def manifest(client: Client) -> object:
    return client.manifest()


# --- Identification and base URL ---


def test_user_agent_names_package_version_and_repository(api: Api) -> None:
    api.answer(ok(fixture("manifest.json")))
    api.call(manifest)
    assert api.request.headers["user-agent"] == DEFAULT_USER_AGENT
    assert f"smitebrain-api/{__version__} (+{REPOSITORY})" == DEFAULT_USER_AGENT


@pytest.mark.parametrize(
    ("suffix", "appended"),
    [
        ("my-app/1.0", " my-app/1.0"),
        ("  my-app/1.0\r\nX-Evil: 1  ", " my-app/1.0X-Evil: 1"),
        ("caf\u00e9-app", " caf-app"),
        ("", ""),
        ("\n\u00e9 ", ""),
        (None, ""),
    ],
)
def test_user_agent_suffix(api: Api, suffix: str | None, appended: str) -> None:
    api.configure(user_agent_suffix=suffix)
    api.answer(ok(fixture("manifest.json")))
    api.call(manifest)
    assert api.request.headers["user-agent"] == DEFAULT_USER_AGENT + appended
    assert "x-evil" not in api.request.headers


@pytest.mark.parametrize(
    ("base_url", "sent"),
    [
        (DEFAULT_BASE_URL, "https://api.smitebrain.com/v1"),
        ("http://localhost:8080/", "http://localhost:8080/v1"),
        ("http://localhost:8080//", "http://localhost:8080/v1"),
        ("http://localhost/proxy/api/", "http://localhost/proxy/api/v1"),
    ],
)
def test_base_url(api: Api, base_url: str, sent: str) -> None:
    api.configure(base_url=base_url)
    api.answer(ok(fixture("manifest.json")))
    api.call(manifest)
    assert str(api.request.url) == sent


@pytest.mark.parametrize("base_url", ["", "api.smitebrain.com", "ftp://x", "http://"])
def test_an_unusable_base_url_is_a_transport_error(api: Api, base_url: str) -> None:
    api.configure(base_url=base_url)
    error = api.error(TransportError, manifest)
    assert not error.retryable
    assert api.requests == []


# --- Response headers ---


@pytest.mark.parametrize(
    ("header", "seconds"),
    [
        ("public, max-age=300", 300),
        ("max-age=0", 0),
        ("Public, MAX-AGE=60, no-transform", 60),
        ('max-age="30"', 30),
        ("no-cache", 0),
        ("max-age=300, no-store", 0),
        ("public", None),
        ("max-age=soon", None),
        ("max-age=-1", None),
        ("s-maxage=300", None),
    ],
)
def test_cache_lifetime(api: Api, header: str, seconds: int | None) -> None:
    api.answer(ok(fixture("manifest.json"), cache_control=header))
    lifetime = api.call(lambda client: client.manifest()).cache_lifetime
    assert lifetime == (None if seconds is None else timedelta(seconds=seconds))


def test_headers_are_optional(api: Api) -> None:
    api.answer(httpx.Response(200, content=fixture("manifest.json")))
    response = api.call(lambda client: client.manifest())
    assert (response.etag, response.cache_lifetime, response.rate_limit_policy) == (
        None,
        None,
        None,
    )


def test_the_rate_limit_policy_is_verbatim(api: Api) -> None:
    api.answer(ok(fixture("gods.trimmed.json"), ratelimit_policy="120;w=60, 30;w=60"))
    response = api.call(lambda client: client.gods())
    assert response.rate_limit_policy == "120;w=60, 30;w=60"


# --- Conditional requests ---


def test_a_kept_etag_can_be_passed_as_it_is(api: Api) -> None:
    api.answer(ok(fixture("manifest.json")), httpx.Response(304))
    first = api.call(lambda client: client.manifest())
    again = api.call(lambda client: client.manifest(if_none_match=first.etag))
    assert isinstance(again, NotModified)
    assert api.requests[1].headers["if-none-match"] == first.etag


def test_no_etag_means_an_ordinary_request(api: Api) -> None:
    api.answer(ok(fixture("manifest.json")))
    api.call(lambda client: client.manifest(if_none_match=None))
    assert "if-none-match" not in api.request.headers


@pytest.mark.parametrize("etag", ['"caf\u00e9"', '"a"\r\nX-Evil: 1'])
def test_an_etag_no_header_can_carry(api: Api, etag: str) -> None:
    error = api.error(TransportError, lambda client: client.manifest(if_none_match=etag))
    assert not error.retryable
    assert api.requests == []


# --- Arguments ---


@pytest.mark.parametrize(
    ("identifier", "path"),
    [
        ("adamantine-sickle", "/v1/items/adamantine-sickle"),
        ("Adamantine Sickle", "/v1/items/Adamantine%20Sickle"),
        ("Archmage's Gem", "/v1/items/Archmage%27s%20Gem"),
        ("a/b?c#d%e", "/v1/items/a%2Fb%3Fc%23d%25e"),
        ("Br\u00edsingamen", "/v1/items/Br%C3%ADsingamen"),
        ("a+b&c=d", "/v1/items/a%2Bb%26c%3Dd"),
    ],
)
def test_an_identifier_is_one_encoded_path_segment(
    api: Api, identifier: str, path: str
) -> None:
    api.answer(ok(fixture("item.item_2.json")))
    api.call(lambda client: client.item(identifier))
    assert api.target == path


def test_options_set_to_none_are_not_sent(api: Api) -> None:
    api.answer(ok(fixture("stats-gods.rank-master.trimmed.json")))
    api.call(lambda client: client.god_stats(Rank.MASTER, role=None, limit=None, release=None))
    assert api.target == "/v1/stats/gods?rank=master"


@pytest.mark.parametrize(
    ("options", "error"),
    [
        ({"role": "roamer"}, ValueError),
        ({"role": "main"}, ValueError),
        ({"sort": "tier"}, ValueError),
        ({"limit": -1}, ValueError),
        ({"limit": 2**32}, ValueError),
        ({"limit": "5"}, TypeError),
        ({"min_games": 1.5}, TypeError),
        ({"min_games": True}, TypeError),
        ({"minGames": 5}, TypeError),
    ],
)
def test_invalid_options_are_refused(
    api: Api, options: dict[str, Any], error: type[Exception]
) -> None:
    api.error(error, lambda client: client.god_stats(Rank.MASTER, **options))
    assert api.requests == []


def test_an_invalid_rank_is_refused(api: Api) -> None:
    api.error(ValueError, lambda client: client.god_stats("bronze"))  # type: ignore[call-overload]
    assert api.requests == []


def test_types_must_be_a_list(api: Api) -> None:
    api.error(TypeError, lambda client: client.search("x", types="god"))  # type: ignore[arg-type]
    assert api.requests == []


def test_a_window_from_a_response_can_be_sent_back(api: Api) -> None:
    api.answer(ok(fixture("recent-builds.god_18.rank-master.trimmed.json")))
    builds = api.call(lambda client: client.god_recent_builds("god_18", Rank.MASTER)).data
    assert builds.scope is not None
    window = builds.scope.window.id
    assert window is StatsWindow.DAYS_30
    api.answer(ok(fixture("stats-god-ranks.god_18.json")))
    api.call(lambda client: client.god_rank_stats("god_18", window=window))
    assert api.requests[-1].url.query == b"window=30d"


@pytest.mark.parametrize(
    ("opponents", "reason", "count", "name", "message"),
    [
        ([], "empty", 0, None, "no opponent was named"),
        (["a", "b", "c", "d", "e", "f"], "too_many", 6, None, "6 opponents were named"),
        (["Thor", " "], "invalid_name", 2, " ", "blank or holds a comma"),
        (["Thor,Ymir"], "invalid_name", 1, "Thor,Ymir", "'Thor,Ymir' cannot name"),
    ],
)
def test_opponents_are_checked_before_sending(  # noqa: PLR0917
    api: Api, opponents: list[str], reason: str, count: int, name: str | None, message: str
) -> None:
    error = api.error(
        InvalidOpponentsError,
        lambda client: client.counter_picks(Rank.MASTER, Role.MID, opponents),
    )
    assert (error.reason, error.count, error.name) == (reason, count, name)
    assert message in str(error)
    assert isinstance(error, ValueError)
    assert api.requests == []


def test_opponents_must_be_a_list(api: Api) -> None:
    api.error(TypeError, lambda client: client.counter_picks(Rank.MASTER, Role.MID, "Thor"))
    assert api.requests == []


# --- Feedback ---


RECEIPT = ok(fixture("feedback-receipt.synthetic.json"), ratelimit_policy="5;w=60")


def test_a_minimal_report(api: Api) -> None:
    api.answer(RECEIPT)
    receipt = api.call(
        lambda client: client.feedback(FeedbackCategory.WRONG_DATA, "Wrong cost")
    )
    assert receipt.accepted is True
    assert receipt.rate_limit_policy == "5;w=60"
    assert (api.request.method, api.target) == ("POST", "/v1/feedback")
    assert api.request.headers["content-type"] == "application/json"
    assert api.request.headers["user-agent"] == DEFAULT_USER_AGENT
    assert json.loads(api.request.content) == {
        "summary": "Wrong cost",
        "category": FeedbackCategory.WRONG_DATA.value,
    }


def test_a_full_report(api: Api) -> None:
    api.answer(RECEIPT)
    api.call(
        lambda client: client.feedback(
            FeedbackCategory.OTHER, "Bri\u0301 \U0001f600", tool="t", route="/v1", details="d"
        )
    )
    assert json.loads(api.request.content) == {
        "summary": "Bri\u0301 \U0001f600",
        "category": "other",
        "tool": "t",
        "route": "/v1",
        "details": "d",
    }


@pytest.mark.parametrize("category", list(FeedbackCategory))
def test_each_category_is_sent(api: Api, category: FeedbackCategory) -> None:
    api.answer(RECEIPT)
    api.call(lambda client: client.feedback(category, "x"))
    assert json.loads(api.request.content)["category"] == category.value


def test_limits_count_characters_and_are_inclusive(api: Api) -> None:
    api.answer(RECEIPT)
    api.call(
        lambda client: client.feedback(
            FeedbackCategory.OTHER,
            "\u00e9" * 1000,
            tool="\u00e9" * 100,
            route="r" * 100,
            details="\U0001f600" * 2000,
        )
    )
    assert len(json.loads(api.request.content)["details"]) == 2000


@pytest.mark.parametrize(
    ("summary", "options", "field", "limit", "length"),
    [
        ("", {}, "summary", 1000, 0),
        ("x" * 1001, {}, "summary", 1000, 1001),
        ("x", {"tool": "t" * 101}, "tool", 100, 101),
        ("x", {"route": "r" * 101}, "route", 100, 101),
        ("x", {"details": "d" * 2001}, "details", 2000, 2001),
    ],
)
def test_a_report_that_breaks_a_limit_is_not_sent(  # noqa: PLR0917
    api: Api, summary: str, options: dict[str, Any], field: str, limit: int, length: int
) -> None:
    error = api.error(
        InvalidFeedbackError,
        lambda client: client.feedback(FeedbackCategory.OTHER, summary, **options),
    )
    assert (error.field, error.max_length, error.length) == (field, limit, length)
    assert api.requests == []


def test_a_rejected_report_is_an_api_error(api: Api) -> None:
    api.answer(problem(400, fixture("error.missing-parameter.json")))
    error = api.error(ApiError, lambda client: client.feedback(FeedbackCategory.OTHER, "x"))
    assert error.invalid_params[0].name == "rank"


# --- Media ---


def test_media_is_fetched_from_the_url_as_given(api: Api) -> None:
    image = fixture("media-icon.synthetic.png")
    api.answer(ok(image, content_type="image/png", cache_control="public, max-age=86400"))
    media = api.call(lambda client: client.media(ICON))
    assert str(api.request.url) == ICON
    assert api.request.headers["user-agent"] == DEFAULT_USER_AGENT
    assert (media.content, media.content_type, media.etag) == (image, "image/png", ETAG)
    assert media.cache_lifetime == timedelta(days=1)
    assert media.rate_limit_policy == "120;w=60"
    assert type(media).model_validate_json(media.model_dump_json()) == media


def test_media_not_modified(api: Api) -> None:
    api.answer(httpx.Response(304, headers={"etag": ETAG}))
    outcome = api.call(lambda client: client.media(ICON, if_none_match=ETAG))
    assert outcome == NotModified(etag=ETAG)
    assert api.request.headers["if-none-match"] == ETAG


def test_media_not_found(api: Api) -> None:
    api.answer(httpx.Response(404, text="not found"))
    assert api.error(ApiError, lambda client: client.media(ICON)).status == 404


@pytest.mark.parametrize("url", ["", "/v1/media/x.png", "not a url", "file:///etc/passwd"])
def test_media_needs_an_absolute_url(api: Api, url: str) -> None:
    error = api.error(TransportError, lambda client: client.media(url))
    assert re.search("absolute|failed", str(error))
    assert api.requests == []
