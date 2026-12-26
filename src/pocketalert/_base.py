"""Transport-independent pieces shared by the sync and async clients."""

from __future__ import annotations

import json
import os
import random
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Generic, Protocol, TypeAlias, TypeVar

import httpx

from ._exceptions import (
    APIConnectionError,
    APIConnectionTimeoutError,
    APIError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    InternalServerError,
    NotFoundError,
    PermissionDeniedError,
    PocketAlertError,
    RateLimitError,
    UnprocessableEntityError,
)
from ._version import __version__

T = TypeVar("T")

Timeout: TypeAlias = float | httpx.Timeout

DEFAULT_BASE_URL = "https://api.pocketalert.app"
DEFAULT_TIMEOUT = 30.0
DEFAULT_MAX_RETRIES = 2
API_KEY_ENV = "POCKETALERT_API_KEY"
BASE_URL_ENV = "POCKETALERT_BASE_URL"
USER_AGENT = f"pocketalert-python/{__version__}"

RETRYABLE_STATUSES = frozenset({408, 500, 502, 503, 504})
# POST /v1/messages is not idempotent server-side yet: retrying it after a
# network error or 5xx could deliver the same push twice.
RETRYABLE_METHODS = frozenset({"GET", "PUT", "DELETE"})
MAX_RETRY_AFTER = 60.0
INITIAL_BACKOFF = 0.5
MAX_BACKOFF = 8.0
BACKOFF_JITTER = 0.25
RECORD_NOT_FOUND = "record not found"


@dataclass(frozen=True)
class ClientConfig:
    base_url: str
    headers: Mapping[str, str]
    timeout: Timeout
    max_retries: int


def resolve_config(
    *,
    api_key: str | None,
    bearer_token: str | None,
    base_url: str | None,
    timeout: Timeout,
    max_retries: int,
    default_headers: Mapping[str, str] | None,
) -> ClientConfig:
    if api_key and bearer_token:
        raise PocketAlertError("Pass either api_key or bearer_token, not both.")
    if max_retries < 0:
        raise PocketAlertError("max_retries must be >= 0.")

    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if bearer_token:
        headers["Authorization"] = f"Bearer {bearer_token}"
    else:
        key = api_key or os.environ.get(API_KEY_ENV)
        if not key:
            raise PocketAlertError(
                "No credential: pass api_key=... or bearer_token=..., "
                f"or set the {API_KEY_ENV} environment variable."
            )
        headers["Token"] = key
    if default_headers:
        headers.update(default_headers)

    resolved_base_url = (base_url or os.environ.get(BASE_URL_ENV) or DEFAULT_BASE_URL).rstrip("/")
    return ClientConfig(
        base_url=resolved_base_url,
        headers=headers,
        timeout=timeout,
        max_retries=max_retries,
    )


@dataclass(frozen=True)
class APIRequest(Generic[T]):
    """A fully described API call; the client decides how to send it."""

    method: str
    path: str
    parse: Callable[[httpx.Response], T]
    params: Mapping[str, str | int] | None = None
    json_body: Mapping[str, object] | None = None
    form: Mapping[str, str] | None = None
    files: Mapping[str, tuple[str, bytes, str]] | None = None
    headers: Mapping[str, str] | None = None
    timeout: Timeout | None = None


class SyncRequester(Protocol):
    def __call__(self, request: APIRequest[T], /) -> T: ...


class AsyncRequester(Protocol):
    def __call__(self, request: APIRequest[T], /) -> Awaitable[T]: ...


def build_http_request(
    http: httpx.Client | httpx.AsyncClient, config: ClientConfig, request: APIRequest[Any]
) -> httpx.Request:
    headers = dict(config.headers)
    if request.headers:
        headers.update(request.headers)
    return http.build_request(
        request.method,
        config.base_url + request.path,
        params=dict(request.params) if request.params else None,
        json=dict(request.json_body) if request.json_body is not None else None,
        data=dict(request.form) if request.form is not None else None,
        files=dict(request.files) if request.files else None,
        headers=headers,
        timeout=request.timeout if request.timeout is not None else config.timeout,
    )


def decode_json(response: httpx.Response) -> object:
    try:
        return json.loads(response.content)
    except ValueError as exc:
        raise PocketAlertError(
            f"Expected a JSON response from {response.request.method} {response.request.url}, "
            f"got: {response.text[:200]!r}"
        ) from exc


def _as_mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def model_parser(
    factory: Callable[[Mapping[str, Any]], T],
) -> Callable[[httpx.Response], T]:
    def parse(response: httpx.Response) -> T:
        return factory(_as_mapping(decode_json(response)))

    return parse


def list_parser(
    factory: Callable[[Mapping[str, Any]], T],
) -> Callable[[httpx.Response], list[T]]:
    def parse(response: httpx.Response) -> list[T]:
        data = decode_json(response)
        if not isinstance(data, list):
            return []
        return [factory(item) for item in data if isinstance(item, Mapping)]

    return parse


def ignore_body(response: httpx.Response) -> None:
    return None


def _body_of(response: httpx.Response) -> object:
    try:
        return json.loads(response.content)
    except ValueError:
        return response.text


def _error_field(body: object, key: str) -> str | None:
    if isinstance(body, Mapping):
        value = body.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _int_field(body: object, key: str) -> int | None:
    if isinstance(body, Mapping):
        value = body.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


def is_record_not_found(response: httpx.Response) -> bool:
    return response.status_code == 500 and _error_field(_body_of(response), "error") == (
        RECORD_NOT_FOUND
    )


_STATUS_ERRORS: Mapping[int, type[APIError]] = {
    400: BadRequestError,
    401: AuthenticationError,
    403: PermissionDeniedError,
    404: NotFoundError,
    409: ConflictError,
    422: UnprocessableEntityError,
}


def api_error_from_response(response: httpx.Response) -> APIError:
    status = response.status_code
    body = _body_of(response)
    error = _error_field(body, "error")
    details = _error_field(body, "details")
    text = response.text.strip()
    message = error or text or response.reason_phrase or f"HTTP {status}"
    common: dict[str, Any] = {
        "status_code": status,
        "body": body,
        "headers": response.headers,
        "details": details,
    }

    if status == 429:
        return RateLimitError(
            message,
            **common,
            limit=_int_field(body, "limit"),
            used=_int_field(body, "used"),
            resets_at=_error_field(body, "resets_at"),
            upgrade_url=_error_field(body, "upgrade_url"),
            retry_after=parse_retry_after(response.headers),
        )
    if status == 500 and error == RECORD_NOT_FOUND:
        return NotFoundError(message, **common)
    error_class = _STATUS_ERRORS.get(status)
    if error_class is None:
        error_class = InternalServerError if status >= 500 else APIError
    return error_class(message, **common)


def connection_error(exc: httpx.RequestError) -> APIConnectionError:
    if isinstance(exc, httpx.TimeoutException):
        return APIConnectionTimeoutError()
    return APIConnectionError(f"Connection error: {exc}" if str(exc) else "Connection error.")


def parse_retry_after(headers: httpx.Headers) -> float | None:
    raw = headers.get("retry-after")
    if raw is None:
        return None
    raw = raw.strip()
    try:
        return max(float(raw), 0.0)
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(raw)
    except (TypeError, ValueError, IndexError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max((when - datetime.now(timezone.utc)).total_seconds(), 0.0)


def backoff_delay(attempt: int) -> float:
    base = min(INITIAL_BACKOFF * 2.0**attempt, MAX_BACKOFF)
    return base * (1 + random.uniform(-BACKOFF_JITTER, BACKOFF_JITTER))


def retry_delay(
    *,
    method: str,
    attempt: int,
    max_retries: int,
    response: httpx.Response | None,
) -> float | None:
    """Seconds to wait before retrying, or ``None`` when the failure is final.

    ``response`` is ``None`` for network errors and timeouts.
    """
    if attempt >= max_retries:
        return None
    if response is None:
        return backoff_delay(attempt) if method in RETRYABLE_METHODS else None

    retry_after = parse_retry_after(response.headers)
    if retry_after is not None and retry_after > MAX_RETRY_AFTER:
        retry_after = None

    if response.status_code == 429:
        # A rejected request stored nothing, so every method may retry; but the daily
        # limit answers with hours, which must surface to the caller instead.
        return retry_after
    if (
        response.status_code in RETRYABLE_STATUSES
        and method in RETRYABLE_METHODS
        and not is_record_not_found(response)
    ):
        return retry_after if retry_after is not None else backoff_delay(attempt)
    return None
