"""What a call returns around its data: the release and the caching headers."""

import re
from datetime import timedelta
from typing import Generic, TypeVar

import httpx
from pydantic import ConfigDict, Field

from ._base import Model
from ._discovery import ApiCatalog

T = TypeVar("T")


class CacheInfo(Model):
    """The response headers a caller needs to cache and revalidate a result.

    The package itself caches nothing and does not throttle itself.
    """

    etag: str | None = None
    """The ``ETag`` header, verbatim (quotes included), or ``None`` if the server sent
    none. Pass it as ``if_none_match`` to the same call later.
    """

    cache_lifetime: timedelta | None = None
    """How long the result may be reused without asking the API again, from the
    ``Cache-Control`` header.

    Zero means revalidate on every use (the server sent ``no-cache`` or ``no-store``,
    as it does for the manifest). ``None`` means the server gave no lifetime.
    """

    rate_limit_policy: str | None = None
    """The ``RateLimit-Policy`` header, verbatim (for example ``"120;w=60"``), or
    ``None`` if the server sent none. It names the request limit that applied.
    """


class Response(CacheInfo, Generic[T]):
    """A successful API response: the typed data plus what is needed to cache it.

    It can be stored with ``model_dump_json()`` and read back with, for example,
    ``Response[Manifest].model_validate_json(text)``.
    """

    data: T
    """The typed response data."""

    release: str
    """ID of the data release the response was computed from, such as
    ``"r1797556484-e85ff0bde96f4bb4"``. It changes when the data does.
    """


class NotModified(CacheInfo):
    """The answer to a conditional request when nothing changed (HTTP status 304).

    There is no data, only the headers: keep using the data you hold. The API repeats
    the ``ETag`` and ``Cache-Control`` headers on a 304, so the cache lifetime starts
    again.
    """


class ApiCatalogResponse(CacheInfo):
    """A fetched ``ApiCatalog``.

    The catalogue is not computed from a data release, so unlike a ``Response`` it
    names none.
    """

    data: ApiCatalog
    """The catalogue."""


class Media(CacheInfo):
    """A downloaded image. It belongs to no release, so it is not a ``Response``."""

    model_config = ConfigDict(ser_json_bytes="base64", val_json_bytes="base64")

    content: bytes = Field(repr=False)
    """The image, exactly as the server sent it."""

    content_type: str | None = None
    """The ``Content-Type`` header, verbatim, such as ``"image/png"``, or ``None`` if
    the server sent none.
    """


class FeedbackReceipt(Model):
    """The API's answer to a problem report: it was received."""

    accepted: bool
    """Whether the report was accepted. The API sends ``true``."""

    rate_limit_policy: str | None = None
    """The ``RateLimit-Policy`` header, verbatim, or ``None`` if the server sent none."""


def cache_info(headers: httpx.Headers) -> CacheInfo:
    """Read the headers every result carries."""
    return CacheInfo(
        etag=first(headers, "etag"),
        cache_lifetime=_cache_lifetime(headers),
        rate_limit_policy=first(headers, "ratelimit-policy"),
    )


def first(headers: httpx.Headers, name: str) -> str | None:
    """The first value of a header, verbatim."""
    values = headers.get_list(name)
    return values[0] if values else None


def whole_seconds(text: str) -> timedelta | None:
    """``text`` as a duration if it is a whole number of seconds."""
    if not re.fullmatch(r"\+?[0-9]{1,20}", text):
        return None
    # A duration cannot hold every number a server could send.
    return timedelta(seconds=min(int(text), int(timedelta.max.total_seconds()) - 1))


def _cache_lifetime(headers: httpx.Headers) -> timedelta | None:
    """The freshness lifetime ``Cache-Control`` grants a private cache."""
    max_age = None
    for directive in headers.get_list("cache-control", split_commas=True):
        name, _, argument = directive.partition("=")
        name = name.strip().lower()
        if name in ("no-cache", "no-store"):
            return timedelta(0)
        if name == "max-age":
            seconds = whole_seconds(argument.strip().strip('"'))
            max_age = max_age if seconds is None else seconds
    return max_age
