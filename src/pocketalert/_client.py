from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Awaitable, Callable, Mapping
from datetime import timedelta
from types import TracebackType
from typing import TypeVar

import httpx

from . import _ask
from ._base import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT,
    APIRequest,
    Timeout,
    api_error_from_response,
    build_http_request,
    connection_error,
    resolve_config,
    retry_delay,
)
from ._exceptions import PocketAlertError
from ._operations import QuestionOptionsInput
from .models import Question
from .resources import (
    ApiKeys,
    Applications,
    AsyncApiKeys,
    AsyncApplications,
    AsyncDevices,
    AsyncMessages,
    AsyncQuestions,
    AsyncScheduledMessages,
    AsyncWebhooks,
    Devices,
    Messages,
    Questions,
    ScheduledMessages,
    Webhooks,
)
from .types import Level, Seconds

__all__ = ["AsyncPocketAlert", "PocketAlert"]

T = TypeVar("T")


class PocketAlert:
    """Synchronous Pocket Alert client.

    Args:
        api_key: API key, sent as the ``Token`` header. Defaults to ``POCKETALERT_API_KEY``.
        bearer_token: JWT sent as ``Authorization: Bearer``; alternative to ``api_key``.
        base_url: Defaults to ``POCKETALERT_BASE_URL``, else ``https://api.pocketalert.app``.
        timeout: Per-attempt timeout in seconds (or an ``httpx.Timeout``).
        max_retries: Extra attempts for retryable failures.
        http_client: Custom ``httpx.Client``; the caller keeps ownership and closes it.
        default_headers: Extra headers sent with every request.
    """

    messages: Messages
    scheduled_messages: ScheduledMessages
    applications: Applications
    devices: Devices
    webhooks: Webhooks
    api_keys: ApiKeys
    questions: Questions

    def __init__(
        self,
        api_key: str | None = None,
        *,
        bearer_token: str | None = None,
        base_url: str | None = None,
        timeout: Timeout = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: httpx.Client | None = None,
        default_headers: Mapping[str, str] | None = None,
    ) -> None:
        self._config = resolve_config(
            api_key=api_key,
            bearer_token=bearer_token,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            default_headers=default_headers,
        )
        self._owns_http_client = http_client is None
        self._http = http_client if http_client is not None else httpx.Client()
        self._sleep: Callable[[float], None] = time.sleep
        self._clock: Callable[[], float] = time.monotonic
        self._ask_wait_slice = _ask.WAIT_SLICE
        self._ask_poll_interval = _ask.MIN_POLL_INTERVAL

        self.messages = Messages(self._request)
        self.scheduled_messages = ScheduledMessages(self._request)
        self.applications = Applications(self._request)
        self.devices = Devices(self._request)
        self.webhooks = Webhooks(self._request)
        self.api_keys = ApiKeys(self._request)
        self.questions = Questions(self._request)

    @property
    def base_url(self) -> str:
        return self._config.base_url

    @property
    def max_retries(self) -> int:
        return self._config.max_retries

    def _request(self, request: APIRequest[T], /) -> T:
        attempt = 0
        while True:
            http_request = build_http_request(self._http, self._config, request)
            try:
                response = self._http.send(http_request)
            except httpx.RequestError as exc:
                delay = retry_delay(
                    method=request.method,
                    attempt=attempt,
                    max_retries=self._config.max_retries,
                    response=None,
                )
                if delay is None:
                    raise connection_error(exc) from exc
            else:
                if response.is_success:
                    return request.parse(response)
                delay = retry_delay(
                    method=request.method,
                    attempt=attempt,
                    max_retries=self._config.max_retries,
                    response=response,
                )
                if delay is None:
                    raise api_error_from_response(response)
            self._sleep(delay)
            attempt += 1

    def ask(
        self,
        question: str,
        *,
        title: str | None = None,
        details: str | None = None,
        options: QuestionOptionsInput | None = None,
        allow_text: bool | None = None,
        text_placeholder: str | None = None,
        default_answer: str | None = None,
        timeout: Seconds | None = None,
        application_id: str | None = None,
        device_id: str | None = None,
        level: Level | None = None,
        callback_url: str | None = None,
        max_wait: float | timedelta | None = None,
    ) -> Question:
        """Ask a question on the phone and block until it is answered.

        Takes the parameters of ``questions.create`` (except ``wait``). Long-polls in
        25-second slices until the question closes, its ``timeout`` plus 30 s passes, or
        ``max_wait`` (seconds or a timedelta, a local deadline) runs out.

        Returns the answered question (``answer.option`` / ``answer.text``), or the expired
        one when ``default_answer`` was applied (``answer.default`` is true). Raises
        ``QuestionTimeoutError`` when it expires unanswered or the deadline passes, and
        ``QuestionCancelledError`` when it is cancelled. On the local deadline and on
        Ctrl+C the question is cancelled (best effort) so the push disappears.
        """
        deadline = _ask.ask_deadline(self._clock(), timeout, max_wait)
        created = self.questions.create(
            question=question,
            title=title,
            details=details,
            options=options,
            allow_text=allow_text,
            text_placeholder=text_placeholder,
            default_answer=default_answer,
            timeout=timeout,
            wait=0,
            application_id=application_id,
            device_id=device_id,
            level=level,
            callback_url=callback_url,
        )
        try:
            return self._poll_question(created, deadline)
        except KeyboardInterrupt:
            self._cancel_question_quietly(created.tid)
            raise

    def _poll_question(self, question: Question, deadline: float) -> Question:
        current = question
        next_poll_at = self._clock() + self._ask_poll_interval
        while current.status == _ask.PENDING:
            now = self._clock()
            if now >= deadline:
                closed = self._cancel_question_quietly(current.tid)
                return _ask.give_up(current, closed)
            if now < next_poll_at:
                self._sleep(min(next_poll_at, deadline) - now)
                continue
            next_poll_at = now + self._ask_poll_interval
            try:
                current = self.questions.get(
                    current.tid, wait=_ask.wait_slice(deadline - now, self._ask_wait_slice)
                )
            except PocketAlertError as exc:
                if not _ask.is_transient(exc):
                    raise
                next_poll_at = max(next_poll_at, now + _ask.poll_backoff(exc))
        return _ask.finish(current)

    def _cancel_question_quietly(self, tid: str) -> Question | None:
        try:
            return self.questions.cancel(tid, timeout=_ask.CANCEL_TIMEOUT)
        except Exception:
            return None

    def close(self) -> None:
        """Close the underlying HTTP client unless it was passed in by the caller."""
        if self._owns_http_client:
            self._http.close()

    def __enter__(self) -> PocketAlert:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


class AsyncPocketAlert:
    """Asynchronous Pocket Alert client with the same surface as ``PocketAlert``.

    Args:
        api_key: API key, sent as the ``Token`` header. Defaults to ``POCKETALERT_API_KEY``.
        bearer_token: JWT sent as ``Authorization: Bearer``; alternative to ``api_key``.
        base_url: Defaults to ``POCKETALERT_BASE_URL``, else ``https://api.pocketalert.app``.
        timeout: Per-attempt timeout in seconds (or an ``httpx.Timeout``).
        max_retries: Extra attempts for retryable failures.
        http_client: Custom ``httpx.AsyncClient``; the caller keeps ownership and closes it.
        default_headers: Extra headers sent with every request.
    """

    messages: AsyncMessages
    scheduled_messages: AsyncScheduledMessages
    applications: AsyncApplications
    devices: AsyncDevices
    webhooks: AsyncWebhooks
    api_keys: AsyncApiKeys
    questions: AsyncQuestions

    def __init__(
        self,
        api_key: str | None = None,
        *,
        bearer_token: str | None = None,
        base_url: str | None = None,
        timeout: Timeout = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: httpx.AsyncClient | None = None,
        default_headers: Mapping[str, str] | None = None,
    ) -> None:
        self._config = resolve_config(
            api_key=api_key,
            bearer_token=bearer_token,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            default_headers=default_headers,
        )
        self._owns_http_client = http_client is None
        self._http = http_client if http_client is not None else httpx.AsyncClient()
        self._sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
        self._clock: Callable[[], float] = time.monotonic
        self._ask_wait_slice = _ask.WAIT_SLICE
        self._ask_poll_interval = _ask.MIN_POLL_INTERVAL

        self.messages = AsyncMessages(self._request)
        self.scheduled_messages = AsyncScheduledMessages(self._request)
        self.applications = AsyncApplications(self._request)
        self.devices = AsyncDevices(self._request)
        self.webhooks = AsyncWebhooks(self._request)
        self.api_keys = AsyncApiKeys(self._request)
        self.questions = AsyncQuestions(self._request)

    @property
    def base_url(self) -> str:
        return self._config.base_url

    @property
    def max_retries(self) -> int:
        return self._config.max_retries

    async def _request(self, request: APIRequest[T], /) -> T:
        attempt = 0
        while True:
            http_request = build_http_request(self._http, self._config, request)
            try:
                response = await self._http.send(http_request)
            except httpx.RequestError as exc:
                delay = retry_delay(
                    method=request.method,
                    attempt=attempt,
                    max_retries=self._config.max_retries,
                    response=None,
                )
                if delay is None:
                    raise connection_error(exc) from exc
            else:
                if response.is_success:
                    return request.parse(response)
                delay = retry_delay(
                    method=request.method,
                    attempt=attempt,
                    max_retries=self._config.max_retries,
                    response=response,
                )
                if delay is None:
                    raise api_error_from_response(response)
            await self._sleep(delay)
            attempt += 1

    async def ask(
        self,
        question: str,
        *,
        title: str | None = None,
        details: str | None = None,
        options: QuestionOptionsInput | None = None,
        allow_text: bool | None = None,
        text_placeholder: str | None = None,
        default_answer: str | None = None,
        timeout: Seconds | None = None,
        application_id: str | None = None,
        device_id: str | None = None,
        level: Level | None = None,
        callback_url: str | None = None,
        max_wait: float | timedelta | None = None,
    ) -> Question:
        """Ask a question on the phone and block until it is answered.

        Takes the parameters of ``questions.create`` (except ``wait``). Long-polls in
        25-second slices until the question closes, its ``timeout`` plus 30 s passes, or
        ``max_wait`` (seconds or a timedelta, a local deadline) runs out.

        Returns the answered question (``answer.option`` / ``answer.text``), or the expired
        one when ``default_answer`` was applied (``answer.default`` is true). Raises
        ``QuestionTimeoutError`` when it expires unanswered or the deadline passes, and
        ``QuestionCancelledError`` when it is cancelled. On the local deadline and on
        task cancellation the question is cancelled (best effort) so the push disappears.
        """
        deadline = _ask.ask_deadline(self._clock(), timeout, max_wait)
        # Shielded: a task cancelled while the create is in flight would leave
        # a question on the phone whose id we never learn.
        create = asyncio.ensure_future(
            self.questions.create(
                question=question,
                title=title,
                details=details,
                options=options,
                allow_text=allow_text,
                text_placeholder=text_placeholder,
                default_answer=default_answer,
                timeout=timeout,
                wait=0,
                application_id=application_id,
                device_id=device_id,
                level=level,
                callback_url=callback_url,
            )
        )
        try:
            created = await asyncio.shield(create)
        except asyncio.CancelledError:
            with contextlib.suppress(Exception):
                orphan = await create
                await self._cancel_question_quietly(orphan.tid)
            raise
        try:
            return await self._poll_question(created, deadline)
        except asyncio.CancelledError:
            await self._cancel_question_quietly(created.tid)
            raise

    async def _poll_question(self, question: Question, deadline: float) -> Question:
        current = question
        next_poll_at = self._clock() + self._ask_poll_interval
        while current.status == _ask.PENDING:
            now = self._clock()
            if now >= deadline:
                closed = await self._cancel_question_quietly(current.tid)
                return _ask.give_up(current, closed)
            if now < next_poll_at:
                await self._sleep(min(next_poll_at, deadline) - now)
                continue
            next_poll_at = now + self._ask_poll_interval
            try:
                current = await self.questions.get(
                    current.tid, wait=_ask.wait_slice(deadline - now, self._ask_wait_slice)
                )
            except PocketAlertError as exc:
                if not _ask.is_transient(exc):
                    raise
                next_poll_at = max(next_poll_at, now + _ask.poll_backoff(exc))
        return _ask.finish(current)

    async def _cancel_question_quietly(self, tid: str) -> Question | None:
        try:
            return await self.questions.cancel(tid, timeout=_ask.CANCEL_TIMEOUT)
        except Exception:
            return None

    async def close(self) -> None:
        """Close the underlying HTTP client unless it was passed in by the caller."""
        if self._owns_http_client:
            await self._http.aclose()

    async def __aenter__(self) -> AsyncPocketAlert:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()
