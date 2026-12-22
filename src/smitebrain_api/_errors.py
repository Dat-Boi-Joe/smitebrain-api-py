"""Everything a call can raise."""

from collections.abc import Callable, Sequence
from datetime import timedelta
from functools import partial
from http import HTTPStatus
from typing import Literal

import httpx
from pydantic import Field, ValidationError

from ._base import U32, Model, Open, UnknownValue
from ._enums import ErrorCode, InvalidParamReason, RecordType
from ._response import first, whole_seconds


class InvalidParam(Model):
    """One request parameter the API rejected, from ``ApiError.invalid_params``."""

    name: str
    """The parameter's name as it appears in the query string, such as
    ``"minGames"``.
    """

    reason: Open[InvalidParamReason]
    """Why the parameter was rejected."""

    allowed: tuple[str, ...] | None = None
    """The values the parameter accepts, when they are a closed list."""

    expected: str | None = None
    """The format or range the value must have, such as
    ``"a whole number from 1 to 500"``.
    """

    accepted: tuple[str, ...] | None = None
    """For an unknown parameter, the parameter names the route does accept. Empty means
    the route takes no query parameters.
    """


class Suggestion(Model):
    """A catalogue record the API suggests for a name that matched nothing, from
    ``ApiError.suggestions``.
    """

    id: str
    """The record's ID, such as ``"god_18"``, ``"item_2"`` or ``"aspect_7"``."""

    slug: str
    """The record's current URL slug, such as ``"achilles"``."""

    name: str
    """The record's display name."""

    type: Open[RecordType] | None = None
    """What kind of record it is. Only sent when the name was ambiguous."""

    tier: U32 | None = None
    """The record's shop tier, if it has one. Only sent when the name was ambiguous."""

    summary: str | None = None
    """Short catalogue text for the record. Only sent when the name was ambiguous."""

    god: str | None = None
    """For an aspect, the ID of the god it belongs to. Only sent when the name was
    ambiguous.
    """


class SmiteBrainError(Exception):
    """The base of every error this package defines.

    - ``ApiError``: the API answered with a non-success status.
    - ``TransportError``: no usable answer arrived at all.
    - ``DecodeError``: a success answer arrived but was not the JSON this package
      expects.
    - ``InvalidFeedbackError`` and ``InvalidOpponentsError``: an argument broke one of
      the API's limits, so nothing was sent.

    A ``304 Not Modified`` is not an error: see ``NotModified``. An argument that is
    not one of its enum's values, or a number out of range, raises the built-in
    ``ValueError`` or ``TypeError``.
    """


class ApiError(SmiteBrainError):
    """A non-success answer from the API.

    Branch on ``code`` and show ``detail``, which says what went wrong and what to try
    next.

    A non-success response without the API's problem body, for example an HTML page
    from a gateway in front of the API, is reported too: ``status`` and
    ``retry_after`` are set from the response, ``title`` is the standard name of the
    status, ``problem_type`` is ``None``, and ``code`` is an empty ``UnknownValue``,
    except that a 429 is always ``ErrorCode.RATE_LIMITED``. ``retryable`` is then true
    for 429, 502, 503 and 504 only.
    """

    code: ErrorCode | UnknownValue
    """Which problem this is. Branch on this."""

    title: str
    """A short title for the problem, such as ``"Invalid parameter"``."""

    status: int
    """The HTTP status of the response, such as ``400``."""

    detail: str
    """What went wrong and what to try next, in a sentence or two."""

    retryable: bool
    """Whether waiting and sending the same request again can help."""

    invalid_params: tuple[InvalidParam, ...]
    """The request parameters the API rejected, if the problem was with parameters. A
    stats-pending error can name ``window`` here, with the windows that are ready in
    ``InvalidParam.allowed``.
    """

    suggestions: tuple[Suggestion, ...]
    """Catalogue records with names close to one that matched nothing."""

    problem_type: str | None
    """The URI identifying the kind of problem, which is a link to its documentation, or
    ``None`` if the response had no problem body.
    """

    retry_after: timedelta | None
    """How long the API asked the caller to wait before trying again: the
    ``Retry-After`` header, which the API sends as whole seconds. ``None`` if the
    header was absent or was not a whole number of seconds (the HTTP-date form is not
    read).
    """

    def __init__(
        self,
        *,
        code: ErrorCode | UnknownValue,
        title: str,
        status: int,
        detail: str = "",
        retryable: bool = False,
        invalid_params: Sequence[InvalidParam] = (),
        suggestions: Sequence[Suggestion] = (),
        problem_type: str | None = None,
        retry_after: timedelta | None = None,
    ) -> None:
        shown_code = f", {code}" if code else ""
        shown_detail = f": {detail}" if detail else ""
        super().__init__(f"{title} (HTTP {status}{shown_code}){shown_detail}")
        self.code = code
        self.title = title
        self.status = status
        self.detail = detail
        self.retryable = retryable
        self.invalid_params = tuple(invalid_params)
        self.suggestions = tuple(suggestions)
        self.problem_type = problem_type
        self.retry_after = retry_after

    def __reduce__(self) -> tuple[Callable[[], "ApiError"], tuple[()]]:
        # Exceptions pickle by position; these fields are keyword-only.
        fields = {name: getattr(self, name) for name in ApiError.__annotations__}
        return partial(type(self), **fields), ()


class TransportError(SmiteBrainError):
    """The request could not be sent or the response could not be read.

    ``__cause__`` is the ``httpx`` exception behind it, if there is one.
    """

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable
        """Whether sending the same request again can help: true if the connection
        failed or was dropped or the request timed out, false for a URL that cannot be
        used or a redirect loop.
        """


class DecodeError(SmiteBrainError):
    """A success response arrived but was not the JSON this package expects.

    ``__cause__`` is the ``pydantic`` error that says where it differs.
    """


class InvalidFeedbackError(SmiteBrainError, ValueError):
    """A problem report broke one of the API's limits, so it was not sent."""

    def __init__(
        self,
        message: str,
        *,
        field: Literal["summary", "tool", "route", "details"] = "summary",
        max_length: int = 0,
        length: int = 0,
    ) -> None:
        super().__init__(message)
        self.field = field
        """The field that breaks a limit."""
        self.max_length = max_length
        """The most characters the field may hold."""
        self.length = length
        """How many characters it holds: 0 for an empty summary."""


class InvalidOpponentsError(SmiteBrainError, ValueError):
    """The opponents of a counter-pick request cannot be sent, so nothing was."""

    def __init__(
        self,
        message: str,
        *,
        reason: Literal["empty", "too_many", "invalid_name"] = "empty",
        count: int = 0,
        name: str | None = None,
    ) -> None:
        super().__init__(message)
        self.reason = reason
        """``"empty"`` for no opponent, ``"too_many"`` for more than five, and
        ``"invalid_name"`` for a name that is blank or holds a comma, the character
        that separates opponents in the request.
        """
        self.count = count
        """How many opponents were named."""
        self.name = name
        """The invalid name, if that is the reason."""


class _Problem(Model):
    """The API's ``application/problem+json`` body.

    ``code`` is what marks a body as one. The HTTP status is read from the response,
    not from here.
    """

    code: Open[ErrorCode]
    title: str = ""
    detail: str = ""
    retryable: bool = False
    invalid_params: tuple[InvalidParam, ...] = ()
    suggestions: tuple[Suggestion, ...] = ()
    problem_type: str | None = Field(default=None, alias="type")


_RETRYABLE_STATUSES = (
    HTTPStatus.TOO_MANY_REQUESTS,
    HTTPStatus.BAD_GATEWAY,
    HTTPStatus.SERVICE_UNAVAILABLE,
    HTTPStatus.GATEWAY_TIMEOUT,
)


def api_error(status: int, headers: httpx.Headers, body: bytes) -> ApiError:
    """Describe a non-success response."""
    asked = first(headers, "retry-after")
    retry_after = None if asked is None else whole_seconds(asked.strip())
    try:
        problem = _Problem.model_validate_json(body, by_alias=True, by_name=False)
    except ValidationError:
        # Not the API's problem shape, but the status still says something.
        return ApiError(
            code=ErrorCode.RATE_LIMITED
            if status == HTTPStatus.TOO_MANY_REQUESTS
            else UnknownValue(""),
            title=_status_name(status),
            status=status,
            retryable=status in _RETRYABLE_STATUSES,
            retry_after=retry_after,
        )
    return ApiError(
        code=problem.code,
        title=problem.title,
        status=status,
        detail=problem.detail,
        retryable=problem.retryable,
        invalid_params=problem.invalid_params,
        suggestions=problem.suggestions,
        problem_type=problem.problem_type,
        retry_after=retry_after,
    )


def _status_name(status: int) -> str:
    try:
        return HTTPStatus(status).phrase
    except ValueError:
        return "HTTP error"
