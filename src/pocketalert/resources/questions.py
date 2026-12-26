from __future__ import annotations

import builtins

from .. import _operations as ops
from .._base import Timeout
from ..models import Question
from ..types import Level, QuestionStatus, Seconds
from ._resource import AsyncAPIResource, SyncAPIResource

__all__ = ["AsyncQuestions", "Questions"]


class Questions(SyncAPIResource):
    def create(
        self,
        *,
        question: str,
        title: str | None = None,
        details: str | None = None,
        options: ops.QuestionOptionsInput | None = None,
        allow_text: bool | None = None,
        text_placeholder: str | None = None,
        default_answer: str | None = None,
        timeout: Seconds | None = None,
        wait: Seconds | None = None,
        application_id: str | None = None,
        device_id: str | None = None,
        level: Level | None = None,
        callback_url: str | None = None,
        request_timeout: Timeout | None = None,
    ) -> Question:
        """Ask a question on the phone; the push buttons answer it.

        ``options`` holds up to three labels or ``{"id", "label", "auth", "destructive"}``
        dicts; without options and ``allow_text`` the buttons are Approve (``approve``) and
        Deny (``deny``). ``timeout`` is the question's lifetime (30..86400 s, server default
        3600) and ``wait`` holds the request open up to that many seconds for the answer.
        ``request_timeout`` is the HTTP timeout; it defaults to ``wait`` + 15 s when
        ``wait`` is set. Never retried on network errors or 5xx: a retry sends another push.
        """
        return self._request(
            ops.create_question(
                question=question,
                title=title,
                details=details,
                options=options,
                allow_text=allow_text,
                text_placeholder=text_placeholder,
                default_answer=default_answer,
                timeout=timeout,
                wait=wait,
                application_id=application_id,
                device_id=device_id,
                level=level,
                callback_url=callback_url,
                request_timeout=request_timeout,
            )
        )

    def get(
        self, tid: str, *, wait: Seconds | None = None, timeout: Timeout | None = None
    ) -> Question:
        """Get a question. ``wait`` (0..900 s) holds the request open while it is pending."""
        return self._request(ops.get_question(tid, wait=wait, timeout=timeout))

    def list(
        self, *, status: QuestionStatus | None = None, timeout: Timeout | None = None
    ) -> builtins.list[Question]:
        """List the newest 50 questions, optionally filtered by ``status``."""
        return self._request(ops.list_questions(status=status, timeout=timeout))

    def cancel(self, tid: str, *, timeout: Timeout | None = None) -> Question:
        """Cancel a pending question and remove its push. Closed questions come back as-is."""
        return self._request(ops.cancel_question(tid, timeout=timeout))


class AsyncQuestions(AsyncAPIResource):
    async def create(
        self,
        *,
        question: str,
        title: str | None = None,
        details: str | None = None,
        options: ops.QuestionOptionsInput | None = None,
        allow_text: bool | None = None,
        text_placeholder: str | None = None,
        default_answer: str | None = None,
        timeout: Seconds | None = None,
        wait: Seconds | None = None,
        application_id: str | None = None,
        device_id: str | None = None,
        level: Level | None = None,
        callback_url: str | None = None,
        request_timeout: Timeout | None = None,
    ) -> Question:
        """Ask a question on the phone; the push buttons answer it.

        ``options`` holds up to three labels or ``{"id", "label", "auth", "destructive"}``
        dicts; without options and ``allow_text`` the buttons are Approve (``approve``) and
        Deny (``deny``). ``timeout`` is the question's lifetime (30..86400 s, server default
        3600) and ``wait`` holds the request open up to that many seconds for the answer.
        ``request_timeout`` is the HTTP timeout; it defaults to ``wait`` + 15 s when
        ``wait`` is set. Never retried on network errors or 5xx: a retry sends another push.
        """
        return await self._request(
            ops.create_question(
                question=question,
                title=title,
                details=details,
                options=options,
                allow_text=allow_text,
                text_placeholder=text_placeholder,
                default_answer=default_answer,
                timeout=timeout,
                wait=wait,
                application_id=application_id,
                device_id=device_id,
                level=level,
                callback_url=callback_url,
                request_timeout=request_timeout,
            )
        )

    async def get(
        self, tid: str, *, wait: Seconds | None = None, timeout: Timeout | None = None
    ) -> Question:
        """Get a question. ``wait`` (0..900 s) holds the request open while it is pending."""
        return await self._request(ops.get_question(tid, wait=wait, timeout=timeout))

    async def list(
        self, *, status: QuestionStatus | None = None, timeout: Timeout | None = None
    ) -> builtins.list[Question]:
        """List the newest 50 questions, optionally filtered by ``status``."""
        return await self._request(ops.list_questions(status=status, timeout=timeout))

    async def cancel(self, tid: str, *, timeout: Timeout | None = None) -> Question:
        """Cancel a pending question and remove its push. Closed questions come back as-is."""
        return await self._request(ops.cancel_question(tid, timeout=timeout))
