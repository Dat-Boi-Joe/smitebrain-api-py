"""What a failed call raises."""

import copy
import json
import pickle
from datetime import timedelta

import httpx
import pytest
from support import ETAG, Api, fixture, ok, problem

from smitebrain_api import (
    ApiError,
    Client,
    DecodeError,
    ErrorCode,
    InvalidParamReason,
    Rank,
    RecordType,
    SmiteBrainError,
    TransportError,
    UnknownValue,
)

DOCS = "https://api.smitebrain.com/docs/errors.md"

# Not recorded: the API cannot be made to answer these without breaking or flooding it. The
# bodies are the examples in its OpenAPI document and errors page.
RATE_LIMITED = (
    '{"title":"Rate limit reached","status":429,"code":"rate_limited","detail":"Too many '
    f'requests. Retry in 60 seconds.","retryable":true,"type":"{DOCS}#rate-limited"}}'
)
STATS_PENDING = (
    '{"title":"Stats are not ready","status":503,"code":"stats_pending","detail":"Next patch '
    'stats aren\'t ready.","invalidParams":[{"name":"window","reason":"invalid","allowed":'
    '["previous-patch","7d","14d","30d"]}],"retryable":true,'
    f'"type":"{DOCS}#stats-pending"}}'
)
BUILDS_PENDING = (
    '{"title":"Recent builds are not ready","status":503,"code":"builds_pending","detail":'
    f'"Not published yet.","retryable":true,"type":"{DOCS}#builds-pending"}}'
)
INTERNAL = (
    '{"title":"Internal error","status":500,"code":"internal","detail":"The API couldn\'t '
    f'read the publication.","retryable":false,"type":"{DOCS}#internal"}}'
)
METHOD_NOT_ALLOWED = (
    '{"title":"Method not allowed","status":405,"code":"method_not_allowed","detail":"Use '
    f'GET, HEAD, OPTIONS.","retryable":false,"type":"{DOCS}#method-not-allowed"}}'
)


def ask(client: Client) -> object:
    return client.god_stats(Rank.MASTER)


@pytest.mark.parametrize(
    ("status", "body", "code", "retryable"),
    [
        (400, fixture("error.missing-parameter.json"), ErrorCode.MISSING_PARAMETER, False),
        (400, fixture("error.matchups-400.json"), ErrorCode.MISSING_PARAMETER, False),
        (400, fixture("error.invalid-parameter.json"), ErrorCode.INVALID_PARAMETER, False),
        (400, fixture("error.unknown-parameter.json"), ErrorCode.UNKNOWN_PARAMETER, False),
        (404, fixture("error.not-found.json"), ErrorCode.NOT_FOUND, False),
        (404, fixture("error.unknown-release.json"), ErrorCode.UNKNOWN_RELEASE, False),
        (410, fixture("error.release-expired.json"), ErrorCode.RELEASE_EXPIRED, False),
        (405, METHOD_NOT_ALLOWED, ErrorCode.METHOD_NOT_ALLOWED, False),
        (429, RATE_LIMITED, ErrorCode.RATE_LIMITED, True),
        (500, INTERNAL, ErrorCode.INTERNAL, False),
        (503, STATS_PENDING, ErrorCode.STATS_PENDING, True),
        (503, BUILDS_PENDING, ErrorCode.BUILDS_PENDING, True),
    ],
)
def test_every_documented_code(
    api: Api, status: int, body: bytes | str, code: ErrorCode, *, retryable: bool
) -> None:
    api.answer(problem(status, body))
    sent = json.loads(body)

    error = api.error(ApiError, ask)

    assert error.code is code
    assert error.status == status
    assert error.retryable is retryable
    assert (error.title, error.detail) == (sent["title"], sent["detail"])
    assert error.problem_type == sent["type"]
    assert error.retry_after is None
    assert len(api.requests) == 1


def test_the_table_above_covers_every_code() -> None:
    marks = test_every_documented_code.pytestmark  # type: ignore[attr-defined]
    assert {row[2] for row in marks[0].args[1]} == set(ErrorCode)


def test_invalid_parameters(api: Api) -> None:
    api.answer(problem(400, fixture("error.invalid-parameter.json")))
    (param,) = api.error(ApiError, ask).invalid_params
    assert (param.name, param.reason) == ("rank", InvalidParamReason.INVALID)
    assert param.allowed == ("obsidian", "master", "demigod")
    assert (param.expected, param.accepted) == (None, None)


def test_unknown_parameter_lists_the_accepted_ones(api: Api) -> None:
    api.answer(problem(400, fixture("error.unknown-parameter.json")))
    (param,) = api.error(ApiError, ask).invalid_params
    assert (param.name, param.reason) == ("bogus", InvalidParamReason.UNKNOWN)
    assert param.accepted == ("rank", "role", "window", "release", "sort", "minGames", "limit")


def test_invalid_parameter_with_a_format_and_an_unknown_reason(api: Api) -> None:
    # Hand-written after the example on the API's errors page.
    body = {
        "title": "Invalid parameter",
        "code": "invalid_parameter",
        "invalidParams": [
            {"name": "minGames", "reason": "repeated", "expected": "a whole number"},
            {"name": "limit", "reason": "deprecated"},
        ],
    }
    api.answer(problem(400, json.dumps(body)))
    first, second = api.error(ApiError, ask).invalid_params
    assert (first.reason, first.expected) == (InvalidParamReason.REPEATED, "a whole number")
    assert second.reason == UnknownValue("deprecated")


def test_suggestions(api: Api) -> None:
    api.answer(problem(404, fixture("error.not-found-suggestions.json")))
    error = api.error(ApiError, lambda client: client.god("achiles"))
    (suggestion,) = error.suggestions
    assert (suggestion.id, suggestion.slug) == ("god_18", "achilles")
    assert suggestion.name == "Achilles"
    assert suggestion.type is None


def test_ambiguous_suggestions_say_more(api: Api) -> None:
    # Hand-written after the documented schema: no such answer was recorded.
    body = {
        "code": "not_found",
        "suggestions": [
            {
                "id": "item_2",
                "slug": "a",
                "name": "A",
                "type": "item",
                "tier": 3,
                "summary": "S",
            },
            {"id": "aspect_7", "slug": "b", "name": "B", "type": "aspect", "god": "god_18"},
            {"id": "item_9", "slug": "c", "name": "C", "type": "rune", "tier": None},
        ],
    }
    api.answer(problem(404, json.dumps(body)))
    item, aspect, rune = api.error(ApiError, ask).suggestions
    assert (item.type, item.tier, item.summary) == (RecordType.ITEM, 3, "S")
    assert (aspect.type, aspect.god) == (RecordType.ASPECT, "god_18")
    assert rune.type == UnknownValue("rune")


def test_an_unknown_code_is_preserved(api: Api) -> None:
    body = (
        '{"title":"Ambiguous name","code":"ambiguous_name","detail":"3 match.","new":{"a":1}}'
    )
    api.answer(problem(400, body))
    error = api.error(ApiError, ask)
    assert isinstance(error.code, UnknownValue)
    assert error.code == "ambiguous_name"
    assert error.detail == "3 match."


@pytest.mark.parametrize("status", [429, 503])
def test_retry_after(api: Api, status: int) -> None:
    body = RATE_LIMITED if status == 429 else STATS_PENDING
    api.answer(problem(status, body, retry_after="37"))
    assert api.error(ApiError, ask).retry_after == timedelta(seconds=37)


@pytest.mark.parametrize("value", ["Wed, 21 Oct 2026 07:28:00 GMT", "-5", "1.5", "soon", ""])
def test_retry_after_that_is_not_whole_seconds(api: Api, value: str) -> None:
    api.answer(problem(429, RATE_LIMITED, retry_after=value))
    error = api.error(ApiError, ask)
    assert error.code is ErrorCode.RATE_LIMITED
    assert error.retry_after is None


@pytest.mark.parametrize(
    ("status", "body", "code", "title", "retryable"),
    [
        (500, "", "", "Internal Server Error", False),
        (502, "<html>Bad gateway</html>", "", "Bad Gateway", True),
        (503, "", "", "Service Unavailable", True),
        (504, "", "", "Gateway Timeout", True),
        (403, '{"error":"forbidden","status":"nope"}', "", "Forbidden", False),
        (404, "[]", "", "Not Found", False),
        (400, '{"code":7}', "", "Bad Request", False),
        (400, b"\xff\xfe", "", "Bad Request", False),
        (429, "error code: 1015", ErrorCode.RATE_LIMITED, "Too Many Requests", True),
        (304, "", "", "Not Modified", False),
        (599, "", "", "HTTP error", False),
    ],
)
def test_a_failure_without_a_problem_body_keeps_its_status(  # noqa: PLR0917
    api: Api, status: int, body: bytes | str, code: str, title: str, retryable: bool
) -> None:
    api.answer(httpx.Response(status, content=body, headers={"retry-after": "12"}))
    error = api.error(ApiError, ask)
    assert (error.status, error.code, error.title) == (status, code, title)
    assert error.retryable is retryable
    assert error.detail == ""
    assert error.invalid_params == ()
    assert error.suggestions == ()
    assert error.problem_type is None
    assert error.retry_after == timedelta(seconds=12)


def test_the_http_status_wins_over_the_one_in_the_body(api: Api) -> None:
    api.answer(problem(503, INTERNAL))
    assert api.error(ApiError, ask).status == 503


def test_an_error_on_a_conditional_request(api: Api) -> None:
    api.answer(problem(410, fixture("error.release-expired.json")))
    error = api.error(
        ApiError, lambda client: client.gods(release="r1700000000-0", if_none_match=ETAG)
    )
    assert error.code is ErrorCode.RELEASE_EXPIRED


@pytest.mark.parametrize(
    "body",
    [
        "",
        "null",
        "[]",
        "<html>maintenance</html>",
        '{"data":[]',
        '{"data":[]}',
        '{"data":[],"meta":{}}',
        '{"data":[],"meta":{"release":7}}',
        '{"data":{"unexpected":true},"meta":{"release":"r1"}}',
        '{"data":[{"id":"god_1"}],"meta":{"release":"r1"}}',
        b'{"data":[],"meta":{"release":"\xff"}}',
    ],
)
def test_a_success_body_of_the_wrong_shape_is_a_decode_error(
    api: Api, body: bytes | str
) -> None:
    api.answer(ok(body))
    error = api.error(DecodeError, lambda client: client.gods())
    assert "could not decode" in str(error)
    assert error.__cause__ is not None


@pytest.mark.parametrize(
    "value",
    ['"13744"', "13744.5", "13744.0", "true", "-1", "null", "[]", "18446744073709551616"],
)
def test_values_are_not_coerced(api: Api, value: str) -> None:
    body = fixture("stats-gods.rank-master.trimmed.json").decode()
    assert '"games":13744' in body
    api.answer(ok(body.replace('"games":13744', f'"games":{value}')))
    error = api.error(DecodeError, ask)
    assert "meta.sample.games" in str(error)


@pytest.mark.parametrize("value", ["NaN", "Infinity", '"0.52"', "false"])
def test_rates_must_be_numbers(api: Api, value: str) -> None:
    body = fixture("stats-gods.rank-master.trimmed.json").decode()
    assert '"winRate":0.52,' in body
    api.answer(ok(body.replace('"winRate":0.52,', f'"winRate":{value},')))
    api.error(DecodeError, ask)


def test_errors_say_what_happened(api: Api) -> None:
    api.answer(problem(400, fixture("error.invalid-parameter.json")))
    shown = str(api.error(ApiError, ask))
    assert shown.startswith(
        "Invalid parameter (HTTP 400, invalid_parameter): Invalid rank. Use obsidian"
    )
    api.answer(httpx.Response(502))
    assert str(api.error(ApiError, ask)) == "Bad Gateway (HTTP 502)"


def test_errors_share_a_base_and_can_be_copied(api: Api) -> None:
    api.answer(problem(404, fixture("error.not-found-suggestions.json"), retry_after="3"))
    error = api.error(SmiteBrainError, ask)
    assert isinstance(error, ApiError)
    for twin in (pickle.loads(pickle.dumps(error)), copy.deepcopy(error)):  # noqa: S301
        assert vars(twin) == vars(error)
        assert str(twin) == str(error)
    assert issubclass(TransportError, SmiteBrainError)
    assert issubclass(DecodeError, SmiteBrainError)
