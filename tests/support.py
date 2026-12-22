"""Runs one test body against the sync and the async client, on a mock transport."""

import json
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any, Literal, TypeVar, cast

import anyio
import httpx
import pytest

from smitebrain_api import AsyncClient, Client, RetryPolicy

T = TypeVar("T")
E = TypeVar("E", bound=Exception)

FIXTURES = Path(__file__).parent / "fixtures"
BASE_URL = "http://api.test"
RELEASE = "r1797556484-e85ff0bde96f4bb4"
ETAG = '"69ecaf8616630e842f971f86fc1daa09816e49872e6cbccf50a8245c914a3733"'
PROBLEM = "application/problem+json; charset=utf-8"

Kind = Literal["sync", "async"]
Handler = Callable[[httpx.Request], httpx.Response]


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def ok(body: bytes | str, **headers: str) -> httpx.Response:
    """A success response with the headers the API sends."""
    sent = {
        "content-type": "application/json; charset=utf-8",
        "cache-control": "public, max-age=300",
        "etag": ETAG,
        "ratelimit-policy": "120;w=60",
    }
    sent |= {name.replace("_", "-"): value for name, value in headers.items()}
    return httpx.Response(200, headers=sent, content=body)


def enveloped(data: object, **meta: object) -> httpx.Response:
    """A success response with a hand-written body."""
    return ok(json.dumps({"data": data, "meta": {"release": RELEASE, **meta}}))


def problem(status: int, body: bytes | str, **headers: str) -> httpx.Response:
    """An error response as the API sends it."""
    sent = {"content-type": PROBLEM, "cache-control": "no-store"}
    sent |= {name.replace("_", "-"): value for name, value in headers.items()}
    return httpx.Response(status, headers=sent, content=body)


class Api:
    """A mock API and a client of one kind that talks to it.

    ``answers`` are given in turn and the last one repeats. An exception is raised in
    place of an answer.
    """

    def __init__(self, kind: Kind, waits: list[float]) -> None:
        self.kind = kind
        self.requests: list[httpx.Request] = []
        self.waits = waits
        """The waits between attempts, which the tests do not really sit through."""
        self.settings: dict[str, Any] = {}
        self._answers: list[httpx.Response | Exception] = []

    def answer(self, *answers: httpx.Response | Exception) -> None:
        self._answers = list(answers)

    def configure(
        self,
        *,
        base_url: str = BASE_URL,
        user_agent_suffix: str | None = None,
        retry: RetryPolicy | None = None,
    ) -> None:
        self.settings = {
            "base_url": base_url,
            "user_agent_suffix": user_agent_suffix,
            "retry": retry,
        }

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
        if isinstance(answer, Exception):
            raise answer
        # A response object is used up by the client that reads it.
        return httpx.Response(
            answer.status_code, headers=answer.headers, content=answer.content
        )

    @property
    def request(self) -> httpx.Request:
        """The only request that was sent."""
        assert len(self.requests) == 1
        return self.requests[0]

    @property
    def target(self) -> str:
        """The path and query of the only request, exactly as sent."""
        return self.request.url.raw_path.decode()

    def call(self, use: Callable[[Client], T]) -> T:
        """Run ``use`` with a client on the mock transport."""
        transport = httpx.MockTransport(self._handle)
        settings: dict[str, Any] = {"base_url": BASE_URL, **self.settings}
        if self.kind == "sync":
            with httpx.Client(transport=transport) as http:
                return use(Client(http_client=http, **settings))

        async def run() -> T:
            async with httpx.AsyncClient(transport=transport) as http:
                return await as_async(use)(AsyncClient(http_client=http, **settings))

        return anyio.run(run)

    def error(self, kind: type[E], use: Callable[[Client], object]) -> E:
        """Run ``use`` and return the error it raises."""
        with pytest.raises(kind) as caught:
            self.call(use)
        return caught.value


def as_async(use: Callable[[Client], T]) -> Callable[[AsyncClient], Coroutine[Any, Any, T]]:
    """The same call on the async client. ``test_parity`` checks the methods agree."""
    return cast("Callable[[AsyncClient], Coroutine[Any, Any, T]]", use)


def run_owned(kind: Kind, use: Callable[[Client], T], **settings: Any) -> T:
    """Run ``use`` with a client that makes its own HTTP client."""
    if kind == "sync":
        with Client(**settings) as client:
            return use(client)

    async def run() -> T:
        async with AsyncClient(**settings) as client:
            return await as_async(use)(client)

    return anyio.run(run)
