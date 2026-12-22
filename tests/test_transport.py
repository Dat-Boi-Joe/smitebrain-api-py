"""The clients on real connections, to a server on this machine."""

import asyncio
import gzip
import socket
import threading
from collections.abc import Callable, Iterator
from datetime import timedelta

import httpx
import pytest
from support import Kind, fixture, ok, run_owned

from smitebrain_api import (
    DEFAULT_USER_AGENT,
    ApiError,
    AsyncClient,
    Client,
    DecodeError,
    RetryPolicy,
    TransportError,
)

MANIFEST = fixture("manifest.json")


def raw(status: str, body: bytes = b"", *headers: str, length: int | None = None) -> bytes:
    lines = [
        f"HTTP/1.1 {status}",
        f"Content-Length: {len(body) if length is None else length}",
        "Connection: close",
        *headers,
    ]
    return "\r\n".join([*lines, "", ""]).encode() + body


class Server:
    """Sends the given bytes, one entry per connection, then hangs up."""

    def __init__(self) -> None:
        self.answers: list[bytes] = []
        self.received: list[str] = []
        self.release = threading.Event()
        self._closing = False
        self._socket = socket.create_server(("127.0.0.1", 0))
        self.url = f"http://127.0.0.1:{self._socket.getsockname()[1]}"
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        while True:
            connection, _ = self._socket.accept()
            with connection:
                if self._closing:
                    return
                request = b""
                while b"\r\n\r\n" not in request:
                    request += connection.recv(65536)
                self.received.append(request.decode())
                answer = self.answers.pop(0)
                if answer == b"wait":
                    self.release.wait(10)
                else:
                    connection.sendall(answer)

    def close(self) -> None:
        self.release.set()
        # Only a connection ends a waiting accept() on every operating system.
        self._closing = True
        socket.create_connection(self._socket.getsockname()).close()
        self._thread.join(10)
        self._socket.close()


@pytest.fixture
def server() -> Iterator[Server]:
    server = Server()
    yield server
    server.close()


def ask(client: Client) -> object:
    return client.manifest()


def once_more(attempts: int = 2) -> RetryPolicy:
    return RetryPolicy(attempts, backoff=timedelta(milliseconds=1))


def fails(
    kind: Kind, use: Callable[[Client], object], url: str, retry: RetryPolicy | None
) -> Exception:
    with pytest.raises((ApiError, TransportError)) as caught:
        run_owned(kind, use, base_url=url, retry=retry)
    return caught.value


def test_the_default_client(kind: Kind, server: Server) -> None:
    server.answers = [raw("200 OK", gzip.compress(MANIFEST), "Content-Encoding: gzip")]
    response = run_owned(kind, lambda client: client.manifest(), base_url=server.url)
    assert response.data.catalogue_patch == "ob50"
    (request,) = server.received
    assert request.startswith("GET /v1 HTTP/1.1\r\n")
    assert f"user-agent: {DEFAULT_USER_AGENT}\r\n".lower() in request.lower()
    assert "if-none-match" not in request.lower()


def test_encoding_survives_the_http_client(kind: Kind, server: Server) -> None:
    server.answers = [raw("200 OK", fixture("god.god_18.json"))]
    run_owned(kind, lambda client: client.god("a/b?c#d%e'\u00ed"), base_url=server.url)
    assert server.received[0].startswith("GET /v1/gods/a%2Fb%3Fc%23d%25e%27%C3%AD HTTP/1.1")


def test_redirects_are_followed(kind: Kind, server: Server) -> None:
    server.answers = [
        raw("307 Temporary Redirect", b"", "Location: /moved"),
        raw("200 OK", MANIFEST),
    ]
    run_owned(kind, ask, base_url=server.url)
    assert server.received[1].startswith("GET /moved ")


def test_a_redirect_loop_is_not_retried(kind: Kind, server: Server) -> None:
    server.answers = [raw("302 Found", b"", "Location: /v1")] * 20
    error = fails(kind, ask, server.url, once_more())
    assert isinstance(error, TransportError)
    assert not error.retryable
    assert len(server.received) == 11


def test_a_refused_connection(kind: Kind) -> None:
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]
    error = fails(kind, ask, f"http://127.0.0.1:{port}", None)
    assert isinstance(error, TransportError)
    assert error.retryable
    assert isinstance(error.__cause__, httpx.ConnectError)


def test_a_dropped_connection_is_retried(kind: Kind, server: Server) -> None:
    server.answers = [b"", raw("200 OK", MANIFEST)]
    run_owned(kind, ask, base_url=server.url, retry=once_more())
    assert len(server.received) == 2


CHUNKED = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"

# A success whose body stops before its end, by either way of marking the end.
broken_off = pytest.mark.parametrize(
    "answer",
    [
        raw("200 OK", MANIFEST[:500], length=5000),
        CHUNKED + b"1f4\r\n" + MANIFEST[:500] + b"\r\n",
        # What arrived is complete JSON, but the server had more to send.
        raw("200 OK", MANIFEST, length=len(MANIFEST) + 1),
    ],
    ids=["length", "chunked", "whole-json"],
)


def ask_for(what: str, server: Server) -> Callable[[Client], object]:
    if what == "media":
        return lambda client: client.media(f"{server.url}/v1")
    return ask


@broken_off
@pytest.mark.parametrize("what", ["json", "media"])
def test_a_body_that_breaks_off_is_retried(
    kind: Kind, server: Server, what: str, answer: bytes
) -> None:
    server.answers = [answer, raw("200 OK", MANIFEST)]
    run_owned(kind, ask_for(what, server), base_url=server.url, retry=once_more())
    assert len(server.received) == 2


@broken_off
@pytest.mark.parametrize("what", ["json", "media"])
def test_a_body_that_breaks_off_is_a_transport_error(
    kind: Kind, server: Server, what: str, answer: bytes
) -> None:
    server.answers = [answer] * 3
    error = fails(kind, ask_for(what, server), server.url, None)
    assert isinstance(error, TransportError)
    assert error.retryable
    assert len(server.received) == 1

    # With a policy it is still that error once the attempts run out.
    error = fails(kind, ask_for(what, server), server.url, once_more())
    assert isinstance(error, TransportError)
    assert len(server.received) == 3


@pytest.mark.parametrize("body", [MANIFEST[:500], b"", b"{}", b'{"data":[],"meta":{}}'])
def test_a_complete_body_that_is_wrong_is_not_retried(
    kind: Kind, server: Server, body: bytes
) -> None:
    server.answers = [raw("200 OK", body), raw("200 OK", MANIFEST)]
    with pytest.raises(DecodeError):
        run_owned(kind, ask, base_url=server.url, retry=once_more(3))
    assert len(server.received) == 1


def test_an_error_body_that_breaks_off_keeps_its_status(kind: Kind, server: Server) -> None:
    server.answers = [raw("404 Not Found", b'{"code":', "Retry-After: 4", length=5000)]
    error = fails(kind, ask, server.url, once_more())
    assert isinstance(error, ApiError)
    assert (error.status, error.title) == (404, "Not Found")
    assert error.retry_after == timedelta(seconds=4)


def test_a_body_that_cannot_be_decompressed_is_not_retried(kind: Kind, server: Server) -> None:
    server.answers = [raw("200 OK", b"not gzip", "Content-Encoding: gzip")]
    error = fails(kind, ask, server.url, once_more())
    assert isinstance(error, TransportError)
    assert not error.retryable


def test_a_timeout_of_the_supplied_client_applies(server: Server) -> None:
    server.answers = [b"wait"]
    with (
        httpx.Client(timeout=0.05) as http,
        pytest.raises(TransportError) as caught,
    ):
        Client(base_url=server.url, http_client=http).manifest()
    assert caught.value.retryable
    assert isinstance(caught.value.__cause__, httpx.TimeoutException)


def test_a_supplied_client_is_used_and_not_closed() -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return ok(MANIFEST)

    with httpx.Client(
        transport=httpx.MockTransport(handle),
        base_url="https://elsewhere.test/x",
        headers={"user-agent": "mine", "x-app": "1"},
    ) as http:
        with Client(http_client=http) as client:
            client.manifest()
        client.close()
        assert not http.is_closed
    assert str(seen[0].url) == "https://api.smitebrain.com/v1"
    assert seen[0].headers["user-agent"] == DEFAULT_USER_AGENT
    assert seen[0].headers["x-app"] == "1"


def test_a_supplied_async_client_is_used_and_not_closed() -> None:
    async def run() -> None:
        transport = httpx.MockTransport(lambda _: ok(MANIFEST))
        async with httpx.AsyncClient(transport=transport) as http:
            async with AsyncClient(http_client=http) as client:
                await client.manifest()
            await client.aclose()
            assert not http.is_closed

    asyncio.run(run())


def test_an_owned_client_is_closed() -> None:
    with Client() as client:
        pass
    assert client._http.is_closed  # noqa: SLF001

    async def run() -> bool:
        async with AsyncClient() as client:
            pass
        return client._http.is_closed  # noqa: SLF001

    assert asyncio.run(run())


@pytest.mark.parametrize("sleeping", [False, True], ids=["request", "backoff"])
def test_cancellation_is_passed_on_and_not_retried(*, sleeping: bool) -> None:
    async def run() -> int:
        sent = 0
        started = asyncio.Event()

        async def handle(_: httpx.Request) -> httpx.Response:
            nonlocal sent
            sent += 1
            started.set()
            if not sleeping:
                await asyncio.sleep(60)
            return httpx.Response(503)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
            client = AsyncClient(
                http_client=http, retry=RetryPolicy(5, backoff=timedelta(seconds=30))
            )
            task = asyncio.create_task(client.manifest())
            await started.wait()
            await asyncio.sleep(0.01)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert task.cancelled()
        return sent

    assert asyncio.run(run()) == 1


def test_calls_can_run_at_the_same_time() -> None:
    async def run() -> None:
        transport = httpx.MockTransport(lambda _: ok(MANIFEST))
        async with httpx.AsyncClient(transport=transport) as http:
            client = AsyncClient(http_client=http)
            answers = await asyncio.gather(*(client.manifest() for _ in range(5)))
        assert len({answer.release for answer in answers}) == 1

    asyncio.run(run())
