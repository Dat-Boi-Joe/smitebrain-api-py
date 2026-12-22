"""Automatic retry: what is sent again, and after how long."""

from datetime import timedelta

import httpx
import pytest
from support import ETAG, Api, fixture, ok, problem
from test_errors import INTERNAL, RATE_LIMITED, STATS_PENDING

from smitebrain_api import (
    ApiError,
    Client,
    DecodeError,
    ErrorCode,
    FeedbackCategory,
    NotModified,
    RetryPolicy,
    TransportError,
)

MANIFEST = ok(fixture("manifest.json"))
ICON = "https://cdn.test/icon.png"


def ask(client: Client) -> object:
    return client.manifest()


def policy(attempts: int, *, wait: float = 60, backoff: float = 1) -> RetryPolicy:
    return RetryPolicy(
        attempts, max_wait=timedelta(seconds=wait), backoff=timedelta(seconds=backoff)
    )


def limited(retry_after: str) -> httpx.Response:
    return problem(429, RATE_LIMITED, retry_after=retry_after)


def test_defaults() -> None:
    assert RetryPolicy(3) == policy(3, wait=60, backoff=0.5)


def test_off_by_default(api: Api) -> None:
    api.answer(limited("2"), MANIFEST)
    api.error(ApiError, ask)
    assert (len(api.requests), api.waits) == (1, [])


def test_waits_exactly_the_retry_after(api: Api) -> None:
    api.configure(retry=policy(3))
    api.answer(limited("2"), limited("0"), MANIFEST)
    api.call(ask)
    assert (len(api.requests), api.waits) == (3, [2, 0])


def test_raises_the_last_error_when_the_attempts_run_out(api: Api) -> None:
    api.configure(retry=policy(3))
    api.answer(limited("1"), limited("2"), limited("3"), MANIFEST)
    error = api.error(ApiError, ask)
    assert error.retry_after == timedelta(seconds=3)
    assert (len(api.requests), api.waits) == (3, [1, 2])


def test_backoff_doubles(api: Api) -> None:
    api.configure(retry=policy(4))
    api.answer(problem(503, STATS_PENDING))
    api.error(ApiError, ask)
    assert (len(api.requests), api.waits) == (4, [1, 2, 4])


def test_backoff_is_shortened_to_the_longest_wait(api: Api) -> None:
    api.configure(retry=policy(4, wait=1.5))
    api.answer(problem(503, STATS_PENDING))
    api.error(ApiError, ask)
    assert api.waits == [1, 1.5, 1.5]


def test_backoff_never_overflows(api: Api) -> None:
    api.configure(retry=policy(2000, wait=5))
    api.answer(problem(503, STATS_PENDING))
    api.error(ApiError, ask)
    assert len(api.requests) == 2000
    assert max(api.waits) == 5


@pytest.mark.parametrize(("longest", "sent"), [(30, 1), (59.9, 1), (60, 2)])
def test_a_longer_retry_after_is_not_waited_for(api: Api, longest: float, sent: int) -> None:
    api.configure(retry=policy(2, wait=longest))
    api.answer(limited("60"))
    error = api.error(ApiError, ask)
    assert error.retry_after == timedelta(seconds=60)
    assert len(api.requests) == sent


@pytest.mark.parametrize("attempts", [-1, 0, 1])
def test_a_policy_of_one_attempt_or_less_sends_once(api: Api, attempts: int) -> None:
    api.configure(retry=policy(attempts))
    api.answer(limited("0"))
    api.error(ApiError, ask)
    assert len(api.requests) == 1


@pytest.mark.parametrize("status", [429, 502, 503, 504])
def test_gateway_failures_are_retried(api: Api, status: int) -> None:
    api.configure(retry=policy(2))
    api.answer(httpx.Response(status), MANIFEST)
    api.call(ask)
    assert api.waits == [1]


def test_rate_limiting_is_retried_even_if_not_flagged(api: Api) -> None:
    api.configure(retry=policy(2))
    api.answer(problem(429, '{"code":"rate_limited","retryable":false}'), MANIFEST)
    api.call(ask)
    assert len(api.requests) == 2


@pytest.mark.parametrize(
    "answer",
    [
        problem(404, fixture("error.not-found.json"), retry_after="1"),
        problem(400, fixture("error.invalid-parameter.json")),
        problem(410, fixture("error.release-expired.json")),
        problem(500, INTERNAL),
        # The API says no, whatever the status.
        problem(503, INTERNAL),
        httpx.Response(500),
        httpx.Response(501),
    ],
)
def test_other_answers_are_not_retried(api: Api, answer: httpx.Response) -> None:
    api.configure(retry=policy(3))
    api.answer(answer, MANIFEST)
    api.error(ApiError, ask)
    assert (len(api.requests), api.waits) == (1, [])


def test_a_decode_error_is_not_retried(api: Api) -> None:
    api.configure(retry=policy(3))
    api.answer(ok("{}"), MANIFEST)
    api.error(DecodeError, ask)
    assert len(api.requests) == 1


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ConnectError("refused"),
        httpx.ConnectTimeout("slow"),
        httpx.ReadTimeout("slow"),
        httpx.PoolTimeout("busy"),
        httpx.ReadError("reset"),
        httpx.WriteError("reset"),
        httpx.RemoteProtocolError("Server disconnected without sending a response."),
        httpx.ProxyError("no"),
    ],
)
def test_broken_connections_are_retried(api: Api, failure: Exception) -> None:
    api.configure(retry=policy(3))
    api.answer(failure, failure, MANIFEST)
    api.call(ask)
    assert (len(api.requests), api.waits) == (3, [1, 2])

    api.requests.clear()
    api.answer(failure)
    error = api.error(TransportError, ask)
    assert error.retryable
    assert error.__cause__ is failure
    assert len(api.requests) == 3


@pytest.mark.parametrize(
    "failure",
    [
        httpx.TooManyRedirects("loop"),
        httpx.UnsupportedProtocol("gopher"),
        httpx.LocalProtocolError("bad header"),
        httpx.DecodingError("not gzip"),
    ],
)
def test_failures_that_would_repeat_are_not_retried(api: Api, failure: Exception) -> None:
    api.configure(retry=policy(3))
    api.answer(failure, MANIFEST)
    error = api.error(TransportError, ask)
    assert not error.retryable
    assert (len(api.requests), api.waits) == (1, [])


def test_a_conditional_request_keeps_its_etag(api: Api) -> None:
    api.configure(retry=policy(3))
    api.answer(limited("1"), httpx.ConnectError("refused"), httpx.Response(304))
    outcome = api.call(lambda client: client.manifest(if_none_match=ETAG))
    assert isinstance(outcome, NotModified)
    assert [r.headers["if-none-match"] for r in api.requests] == [ETAG] * 3


def test_a_media_download_is_retried(api: Api) -> None:
    api.configure(retry=policy(2))
    api.answer(httpx.Response(503), httpx.Response(200, content=b"png"))
    assert api.call(lambda client: client.media(ICON)).content == b"png"
    assert [str(request.url) for request in api.requests] == [ICON, ICON]


@pytest.mark.parametrize("failure", [limited("0"), httpx.ConnectError("refused")])
def test_feedback_is_never_retried(api: Api, failure: httpx.Response | Exception) -> None:
    api.configure(retry=policy(5))
    api.answer(failure, ok('{"accepted":true}'))
    with pytest.raises((ApiError, TransportError)) as caught:
        api.call(lambda client: client.feedback(FeedbackCategory.OTHER, "x"))
    if isinstance(caught.value, ApiError):
        assert caught.value.code is ErrorCode.RATE_LIMITED
    assert (len(api.requests), api.waits) == (1, [])


def test_negative_waits_are_refused() -> None:
    with pytest.raises(ValueError, match="negative"):
        policy(2, wait=-1)
    with pytest.raises(ValueError, match="negative"):
        policy(2, backoff=-1)
