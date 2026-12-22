"""What the sync and the async client share: everything but the I/O."""

from collections.abc import Iterator
from contextlib import contextmanager
from http import HTTPStatus
from typing import TypeVar

import httpx

from ._errors import SmiteBrainError, TransportError, api_error
from ._requests import Request
from ._response import NotModified, cache_info
from ._retry import RetryPolicy
from ._version import __version__

T = TypeVar("T")

DEFAULT_BASE_URL = "https://api.smitebrain.com"
"""The production API, used unless a client is given another ``base_url``."""

DEFAULT_USER_AGENT = (
    f"smitebrain-api/{__version__} (+https://github.com/Dat-Boi-Joe/smitebrain-api-py)"
)
"""The ``User-Agent`` sent with every request, so the API operators can identify the
package. A client's ``user_agent_suffix`` appends an application's own name.
"""

MAX_REDIRECTS = 10


class ClientCore:
    """A client's settings, how it writes a request and how it reads an answer."""

    def __init__(
        self, *, base_url: str, user_agent_suffix: str | None, retry: RetryPolicy | None
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._retry = retry
        # A header can carry printable ASCII only.
        suffix = "".join(c for c in user_agent_suffix or "" if " " <= c <= "~").strip()
        self._user_agent = f"{DEFAULT_USER_AGENT} {suffix}" if suffix else DEFAULT_USER_AGENT

    def _prepare(
        self, http: httpx.Client | httpx.AsyncClient, request: Request[T], etag: str | None
    ) -> httpx.Request:
        """The HTTP request to send, with the defaults ``http`` adds to it."""
        url = httpx.URL(request.target if request.absolute else self._base_url + request.target)
        if url.scheme not in ("http", "https") or not url.host:
            raise TransportError(f"not an absolute HTTP URL: {str(url)!r}")
        headers = {"User-Agent": self._user_agent}
        if etag is not None:
            if not all(" " <= c <= "~" or c == "\t" for c in etag):
                raise TransportError(f"not a valid ETag: {etag!r}")
            headers["If-None-Match"] = etag
        if request.json_body is None:
            return http.build_request("GET", url, headers=headers)
        headers["Content-Type"] = "application/json"
        return http.build_request("POST", url, headers=headers, content=request.json_body)

    def _wait_after(
        self, request: Request[T], error: SmiteBrainError, retries_so_far: int
    ) -> float | None:
        """Seconds to wait before sending ``request`` again, or ``None`` to give up."""
        if self._retry is None or request.json_body is not None:
            return None
        return self._retry.wait_after(error, retries_so_far)


def interpret(
    request: Request[T], response: httpx.Response, body: bytes, *, conditional: bool
) -> T | NotModified:
    """Turn an HTTP response into the call's result, or raise its error."""
    if conditional and response.status_code == HTTPStatus.NOT_MODIFIED:
        info = cache_info(response.headers)
        return NotModified(
            etag=info.etag,
            cache_lifetime=info.cache_lifetime,
            rate_limit_policy=info.rate_limit_policy,
        )
    if not response.is_success:
        raise api_error(response.status_code, response.headers, body)
    return request.read(response.headers, body)


@contextmanager
def transport_errors() -> Iterator[None]:
    """Report the HTTP client's own errors as a ``TransportError``."""
    try:
        yield
    except (httpx.RequestError, httpx.InvalidURL) as error:
        # What is left out would fail the same way again: a URL that cannot be used, a
        # redirect loop, a body that cannot be decompressed.
        retryable = isinstance(
            error,
            httpx.TimeoutException
            | httpx.NetworkError
            | httpx.RemoteProtocolError
            | httpx.ProxyError,
        )
        reason = str(error) or type(error).__name__
        raise TransportError(
            f"request to the SmiteBrain API failed: {reason}", retryable=retryable
        ) from error
