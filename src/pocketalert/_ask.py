"""Polling rules of ``ask()``, shared by the sync and async clients."""

from __future__ import annotations

from datetime import timedelta

from ._encoding import encode_seconds
from ._exceptions import (
    APIConnectionError,
    APIError,
    NotFoundError,
    PocketAlertError,
    QuestionCancelledError,
    QuestionTimeoutError,
    RateLimitError,
)
from .models import Question
from .types import Seconds

# Proxies in front of the API cut requests held open much longer than this.
WAIT_SLICE = 25
MIN_POLL_INTERVAL = 1.0
# The server expires a question at its timeout; the grace covers clock skew and the
# expiry job running a little late.
EXPIRY_GRACE = 30.0
DEFAULT_QUESTION_TIMEOUT = 3600
CANCEL_TIMEOUT = 5.0

PENDING = "pending"


def ask_deadline(
    now: float, question_timeout: Seconds | None, max_wait: float | timedelta | None
) -> float:
    lifetime = encode_seconds("timeout", question_timeout) or DEFAULT_QUESTION_TIMEOUT
    deadline = now + lifetime + EXPIRY_GRACE
    if max_wait is not None:
        limit = max_wait.total_seconds() if isinstance(max_wait, timedelta) else float(max_wait)
        deadline = min(deadline, now + limit)
    return deadline


def wait_slice(remaining: float, slice_seconds: int) -> int:
    return max(0, min(slice_seconds, int(remaining)))


def is_transient(exc: PocketAlertError) -> bool:
    if isinstance(exc, (APIConnectionError, RateLimitError)):
        return True
    return (
        isinstance(exc, APIError) and exc.status_code >= 500 and not isinstance(exc, NotFoundError)
    )


def poll_backoff(exc: PocketAlertError) -> float:
    if isinstance(exc, RateLimitError) and exc.retry_after is not None:
        return exc.retry_after
    return 0.0


def finish(question: Question) -> Question:
    """Return a closed question that carries an answer, or raise for one that does not."""
    if question.status == "cancelled":
        raise QuestionCancelledError(f"Question {question.tid} was cancelled", question=question)
    if question.status == "expired" and question.answer is None:
        raise QuestionTimeoutError(
            f"Question {question.tid} expired without an answer", question=question
        )
    return question


def give_up(last: Question, closed: Question | None) -> Question:
    """Resolve ``ask()`` after its deadline, given the result of the best-effort cancel."""
    # Someone may have answered between the last poll and the cancel.
    if closed is not None and closed.answer is not None and closed.status != PENDING:
        return closed
    raise QuestionTimeoutError(
        f"No answer to question {last.tid} before the deadline", question=closed or last
    )
