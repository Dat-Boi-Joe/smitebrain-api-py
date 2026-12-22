"""When a failed request is sent again."""

from dataclasses import dataclass
from datetime import timedelta

from ._enums import ErrorCode
from ._errors import ApiError, SmiteBrainError, TransportError


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """When and how often a client sends a failed request again.

    Give one to a client to switch automatic retry on; without it the client never
    retries. After the last attempt the caller gets that attempt's error exactly as if
    retry were off.

    What is retried:

    - An ``ApiError`` that is rate limiting (HTTP 429) or that the API flagged
      ``retryable`` in its problem body.
    - An ``ApiError`` without a problem body and with status 429, 502, 503 or 504.
    - A ``TransportError`` where no complete answer arrived: the connection could not
      be made or was dropped, the request timed out, or the body broke off.

    Nothing else is, and a feedback report never is, so that it cannot be filed twice.

    Before a retry the client waits exactly as long as the response's ``Retry-After``
    asks. Without that header it waits ``backoff``, doubled before each later retry.
    There is no jitter.

    Every attempt counts toward the API's rate limits. Some retryable problems do not
    clear in seconds: ``stats_pending`` can last for hours.
    """

    max_attempts: int
    """The most times one request is sent, the first included. Less than 1 is treated
    as 1, which means no retries.
    """

    max_wait: timedelta = timedelta(seconds=60)
    """The longest single wait. A backoff is shortened to it. A longer ``Retry-After``
    is not waited for at all: the error is raised without another attempt.
    """

    backoff: timedelta = timedelta(milliseconds=500)
    """The wait before the first retry of a failure without a ``Retry-After``."""

    def __post_init__(self) -> None:
        if self.max_wait < timedelta(0) or self.backoff < timedelta(0):
            raise ValueError("max_wait and backoff must not be negative")

    def wait_after(self, error: SmiteBrainError, retries_so_far: int) -> float | None:
        """Seconds to wait before sending again after ``error``.

        ``None`` means the error is final.
        """
        if retries_so_far + 1 >= self.max_attempts:
            return None
        longest = self.max_wait.total_seconds()
        if isinstance(error, ApiError):
            if not error.retryable and error.code != ErrorCode.RATE_LIMITED:
                return None
            if error.retry_after is not None:
                asked = error.retry_after.total_seconds()
                return asked if asked <= longest else None
        elif not (isinstance(error, TransportError) and error.retryable):
            return None
        return min(self.backoff.total_seconds() * 2.0 ** min(retries_so_far, 32), longest)
