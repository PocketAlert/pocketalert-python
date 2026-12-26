from __future__ import annotations

from typing import TYPE_CHECKING

import httpx

if TYPE_CHECKING:
    from .models import Question

__all__ = [
    "APIConnectionError",
    "APIConnectionTimeoutError",
    "APIError",
    "AuthenticationError",
    "BadRequestError",
    "ConflictError",
    "InternalServerError",
    "NotFoundError",
    "PermissionDeniedError",
    "PocketAlertError",
    "QuestionCancelledError",
    "QuestionError",
    "QuestionTimeoutError",
    "RateLimitError",
    "UnprocessableEntityError",
]


class PocketAlertError(Exception):
    """Base class for every error raised by the SDK, including bad client configuration."""


class APIError(PocketAlertError):
    """The API answered with a non-2xx status.

    ``message`` is the ``error`` field of the JSON body when present, otherwise the raw
    body or the HTTP reason phrase. ``body`` is the decoded JSON body, or the raw text
    when the body is not JSON.
    """

    message: str
    status_code: int
    body: object
    headers: httpx.Headers
    details: str | None

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        body: object,
        headers: httpx.Headers,
        details: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.body = body
        self.headers = headers
        self.details = details

    @property
    def status(self) -> int:
        """Alias of ``status_code``."""
        return self.status_code

    def __str__(self) -> str:
        return f"{self.status_code}: {self.message}"


class BadRequestError(APIError):
    """HTTP 400."""


class AuthenticationError(APIError):
    """HTTP 401: missing, malformed or revoked credential."""


class PermissionDeniedError(APIError):
    """HTTP 403: not available on the current plan, or a plan limit was reached."""


class NotFoundError(APIError):
    """HTTP 404, or HTTP 500 whose error is exactly ``record not found``."""


class ConflictError(APIError):
    """HTTP 409."""


class UnprocessableEntityError(APIError):
    """HTTP 422."""


class RateLimitError(APIError):
    """HTTP 429. For the daily message limit ``limit``, ``used`` and ``resets_at`` are set."""

    limit: int | None
    used: int | None
    resets_at: str | None
    upgrade_url: str | None
    retry_after: float | None

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        body: object,
        headers: httpx.Headers,
        details: str | None = None,
        limit: int | None = None,
        used: int | None = None,
        resets_at: str | None = None,
        upgrade_url: str | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(
            message, status_code=status_code, body=body, headers=headers, details=details
        )
        self.limit = limit
        self.used = used
        self.resets_at = resets_at
        self.upgrade_url = upgrade_url
        self.retry_after = retry_after


class InternalServerError(APIError):
    """HTTP 5xx."""


class APIConnectionError(PocketAlertError):
    """The request never produced an HTTP response (DNS, TCP, TLS, protocol failure)."""

    def __init__(self, message: str = "Connection error.") -> None:
        super().__init__(message)
        self.message = message


class APIConnectionTimeoutError(APIConnectionError):
    """The request timed out."""

    def __init__(self, message: str = "Request timed out.") -> None:
        super().__init__(message)


class QuestionError(PocketAlertError):
    """``ask()`` ended without an answer. ``question`` is the last state seen."""

    question: Question

    def __init__(self, message: str, *, question: Question) -> None:
        super().__init__(message)
        self.message = message
        self.question = question


class QuestionTimeoutError(QuestionError):
    """The question expired without an answer, or ``ask()`` gave up waiting."""


class QuestionCancelledError(QuestionError):
    """The question was cancelled before anyone answered it."""
