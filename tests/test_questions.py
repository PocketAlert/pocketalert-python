from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterator
from datetime import timedelta
from typing import Any

import httpx
import pytest
import respx

from pocketalert import (
    AsyncPocketAlert,
    BadRequestError,
    InternalServerError,
    PocketAlert,
    Question,
    QuestionCancelledError,
    QuestionTimeoutError,
)

from .helpers import API_KEY, BASE_URL, json_body
from .payloads import question

TID = "q_8f2k"


class FakeClock:
    """Monotonic time that only moves when the code under test sleeps."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, delay: float) -> None:
        self.sleeps.append(delay)
        self.now += delay

    async def async_sleep(self, delay: float) -> None:
        self.sleep(delay)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def pa(clock: FakeClock) -> Iterator[PocketAlert]:
    # No inner retries, so the tests exercise the polling loop's own error handling.
    client = PocketAlert(API_KEY, base_url=BASE_URL, max_retries=0)
    client._sleep = clock.sleep
    client._clock = clock
    yield client
    client.close()


@pytest.fixture
async def apa(clock: FakeClock) -> AsyncIterator[AsyncPocketAlert]:
    client = AsyncPocketAlert(API_KEY, base_url=BASE_URL, max_retries=0)
    client._sleep = clock.async_sleep
    client._clock = clock
    yield client
    await client.close()


def ok(body: dict[str, Any], status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=body)


# resource


def test_create_maps_params(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.post("/v1/ask").respond(201, json=question("pending"))

    result = client.questions.create(
        question="Deploy v1.4.2?",
        title="Deploy",
        details="3 commits",
        options=["Ship", {"id": "no", "label": "Abort", "destructive": True, "auth": False}],
        allow_text=True,
        text_placeholder="Why?",
        default_answer="no",
        timeout=timedelta(minutes=10),
        wait=5,
        application_id="app1",
        device_id="all",
        level="high",
        callback_url="https://example.com/cb",
    )

    assert isinstance(result, Question)
    assert result.status == "pending"
    request = route.calls.last.request
    assert json_body(request) == {
        "question": "Deploy v1.4.2?",
        "title": "Deploy",
        "details": "3 commits",
        "options": ["Ship", {"id": "no", "label": "Abort", "auth": False, "destructive": True}],
        "allow_text": True,
        "text_placeholder": "Why?",
        "default_answer": "no",
        "timeout": 600,
        "wait": 5,
        "application_id": "app1",
        "device_id": "all",
        "level": "high",
        "callback_url": "https://example.com/cb",
    }
    assert request.extensions["timeout"]["read"] == 20.0


def test_create_without_wait_keeps_default_timeout(
    api: respx.MockRouter, client: PocketAlert
) -> None:
    route = api.post("/v1/ask").respond(201, json=question("pending"))

    client.questions.create(question="Go?")

    request = route.calls.last.request
    assert json_body(request) == {"question": "Go?"}
    assert request.extensions["timeout"]["read"] == 30.0


def test_get_list_cancel(api: respx.MockRouter, client: PocketAlert) -> None:
    get = api.get(f"/v1/ask/{TID}").respond(200, json=question("answered"))
    listing = api.get("/v1/ask").respond(200, json=[question("pending"), question("expired")])
    cancel = api.post(f"/v1/ask/{TID}/cancel").respond(200, json=question("cancelled"))

    got = client.questions.get(TID, wait=25)
    items = client.questions.list(status="pending")
    cancelled = client.questions.cancel(TID)

    assert got.answer is not None
    assert got.answer.option == "approve"
    assert got.options[0].id == "approve"
    assert get.calls.last.request.url.params["wait"] == "25"
    assert get.calls.last.request.extensions["timeout"]["read"] == 40.0
    assert [q.status for q in items] == ["pending", "expired"]
    assert listing.calls.last.request.url.params["status"] == "pending"
    assert cancelled.status == "cancelled"
    assert cancel.call_count == 1


def test_get_without_wait_sends_no_query(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.get(f"/v1/ask/{TID}").respond(200, json=question("pending"))

    client.questions.get(TID)

    assert "wait" not in route.calls.last.request.url.params


def test_create_not_retried_on_503(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.post("/v1/ask").respond(503, json={"error": "unavailable"})

    with pytest.raises(InternalServerError):
        client.questions.create(question="Go?")

    assert route.call_count == 1
    assert sleeps == []


def test_create_rejects_bool_timeout(client: PocketAlert) -> None:
    with pytest.raises(TypeError):
        client.questions.create(question="Go?", timeout=True)


# ask


def test_ask_answered_on_create(api: respx.MockRouter, pa: PocketAlert, clock: FakeClock) -> None:
    create = api.post("/v1/ask").respond(201, json=question("answered"))
    poll = api.get(f"/v1/ask/{TID}")

    result = pa.ask("Deploy v1.4.2?", options=["Approve", "Deny"], timeout=600)

    assert result.answer is not None
    assert result.answer.option == "approve"
    body = json_body(create.calls.last.request)
    assert body["wait"] == 0
    assert body["timeout"] == 600
    assert create.calls.last.request.extensions["timeout"]["read"] == 30.0
    assert poll.call_count == 0
    assert clock.sleeps == []


def test_ask_polls_until_answered(api: respx.MockRouter, pa: PocketAlert, clock: FakeClock) -> None:
    api.post("/v1/ask").respond(201, json=question("pending"))
    poll = api.get(f"/v1/ask/{TID}").mock(
        side_effect=[ok(question("pending")), ok(question("pending")), ok(question("answered"))]
    )

    result = pa.ask("Deploy?")

    assert result.status == "answered"
    assert poll.call_count == 3
    assert all(call.request.url.params["wait"] == "25" for call in poll.calls)
    # The server answered each poll at once, so the client spaced them by the minimum gap.
    assert clock.sleeps == [1.0, 1.0, 1.0]


def test_ask_expired_with_default_answer(api: respx.MockRouter, pa: PocketAlert) -> None:
    expired = question(
        "expired", answer={"option": "deny", "label": "Deny", "text": None, "default": True}
    )
    api.post("/v1/ask").respond(201, json=question("pending"))
    api.get(f"/v1/ask/{TID}").respond(200, json=expired)

    result = pa.ask("Deploy?", default_answer="deny")

    assert result.status == "expired"
    assert result.answer is not None
    assert result.answer.default is True
    assert result.answer.option == "deny"


def test_ask_expired_without_answer_raises(api: respx.MockRouter, pa: PocketAlert) -> None:
    api.post("/v1/ask").respond(201, json=question("pending"))
    api.get(f"/v1/ask/{TID}").respond(200, json=question("expired", answer=None))

    with pytest.raises(QuestionTimeoutError) as info:
        pa.ask("Deploy?")

    assert info.value.question.status == "expired"


def test_ask_cancelled_raises(api: respx.MockRouter, pa: PocketAlert) -> None:
    api.post("/v1/ask").respond(201, json=question("cancelled", answer=None))

    with pytest.raises(QuestionCancelledError) as info:
        pa.ask("Deploy?")

    assert info.value.question.tid == TID


def test_ask_keeps_polling_through_transient_errors(api: respx.MockRouter, pa: PocketAlert) -> None:
    api.post("/v1/ask").respond(201, json=question("pending"))
    poll = api.get(f"/v1/ask/{TID}").mock(
        side_effect=[
            httpx.Response(503, json={"error": "unavailable"}),
            httpx.ConnectError("reset"),
            httpx.Response(429, json={"error": "slow down"}, headers={"Retry-After": "5"}),
            ok(question("answered")),
        ]
    )

    result = pa.ask("Deploy?")

    assert result.status == "answered"
    assert poll.call_count == 4


def test_ask_rate_limit_backs_off(api: respx.MockRouter, pa: PocketAlert, clock: FakeClock) -> None:
    api.post("/v1/ask").respond(201, json=question("pending"))
    api.get(f"/v1/ask/{TID}").mock(
        side_effect=[
            httpx.Response(429, json={"error": "slow down"}, headers={"Retry-After": "5"}),
            ok(question("answered")),
        ]
    )

    pa.ask("Deploy?")

    assert clock.sleeps == [1.0, 5.0]


def test_ask_propagates_non_transient_errors(api: respx.MockRouter, pa: PocketAlert) -> None:
    api.post("/v1/ask").respond(201, json=question("pending"))
    api.get(f"/v1/ask/{TID}").respond(400, json={"error": "bad wait"})

    with pytest.raises(BadRequestError):
        pa.ask("Deploy?")


def test_ask_create_not_retried_on_5xx(api: respx.MockRouter, pa: PocketAlert) -> None:
    create = api.post("/v1/ask").respond(502, json={"error": "bad gateway"})

    with pytest.raises(InternalServerError):
        pa.ask("Deploy?")

    assert create.call_count == 1


def test_ask_max_wait_cancels_and_raises(
    api: respx.MockRouter, pa: PocketAlert, clock: FakeClock
) -> None:
    pa._ask_wait_slice = 0
    api.post("/v1/ask").respond(201, json=question("pending"))
    poll = api.get(f"/v1/ask/{TID}").respond(200, json=question("pending"))
    cancel = api.post(f"/v1/ask/{TID}/cancel").respond(200, json=question("cancelled", answer=None))

    with pytest.raises(QuestionTimeoutError) as info:
        pa.ask("Deploy?", max_wait=3)

    assert poll.call_count == 2
    assert cancel.call_count == 1
    assert cancel.calls.last.request.extensions["timeout"]["read"] == 5.0
    assert info.value.question.status == "cancelled"
    assert clock.now == 1003.0


def test_ask_deadline_returns_answer_that_beat_the_cancel(
    api: respx.MockRouter, pa: PocketAlert
) -> None:
    api.post("/v1/ask").respond(201, json=question("pending"))
    api.get(f"/v1/ask/{TID}").respond(200, json=question("pending"))
    api.post(f"/v1/ask/{TID}/cancel").respond(200, json=question("answered"))

    result = pa.ask("Deploy?", max_wait=timedelta(seconds=2))

    assert result.status == "answered"


def test_ask_gives_up_after_timeout_plus_grace(
    api: respx.MockRouter, pa: PocketAlert, clock: FakeClock
) -> None:
    pa._ask_poll_interval = 10.0
    api.post("/v1/ask").respond(201, json=question("pending"))
    api.get(f"/v1/ask/{TID}").respond(200, json=question("pending"))
    api.post(f"/v1/ask/{TID}/cancel").respond(500, json={"error": "boom"})

    with pytest.raises(QuestionTimeoutError) as info:
        pa.ask("Deploy?", timeout=60)

    assert clock.now == 1090.0
    assert info.value.question.status == "pending"


def test_ask_cancels_on_keyboard_interrupt(api: respx.MockRouter, pa: PocketAlert) -> None:
    def interrupt(delay: float) -> None:
        raise KeyboardInterrupt

    pa._sleep = interrupt
    api.post("/v1/ask").respond(201, json=question("pending"))
    cancel = api.post(f"/v1/ask/{TID}/cancel").respond(200, json=question("cancelled"))

    with pytest.raises(KeyboardInterrupt):
        pa.ask("Deploy?")

    assert cancel.call_count == 1


# async


async def test_async_resource(api: respx.MockRouter, async_client: AsyncPocketAlert) -> None:
    api.post("/v1/ask").respond(201, json=question("pending"))
    api.get(f"/v1/ask/{TID}").respond(200, json=question("answered"))
    api.get("/v1/ask").respond(200, json=[question("pending")])
    api.post(f"/v1/ask/{TID}/cancel").respond(200, json=question("cancelled"))

    created = await async_client.questions.create(question="Go?", options=["Yes"])
    got = await async_client.questions.get(TID, wait=1)
    items = await async_client.questions.list()
    cancelled = await async_client.questions.cancel(TID)

    assert (created.status, got.status, cancelled.status) == ("pending", "answered", "cancelled")
    assert len(items) == 1


async def test_async_ask_polls_until_answered(
    api: respx.MockRouter, apa: AsyncPocketAlert, clock: FakeClock
) -> None:
    api.post("/v1/ask").respond(201, json=question("pending"))
    poll = api.get(f"/v1/ask/{TID}").mock(
        side_effect=[
            httpx.Response(500, json={"error": "boom"}),
            ok(question("pending")),
            ok(question("answered")),
        ]
    )

    result = await apa.ask("Deploy?")

    assert result.status == "answered"
    assert poll.call_count == 3
    assert clock.sleeps == [1.0, 1.0, 1.0]


async def test_async_ask_expired_and_cancelled(
    api: respx.MockRouter, apa: AsyncPocketAlert
) -> None:
    api.post("/v1/ask").mock(
        side_effect=[ok(question("expired", answer=None)), ok(question("cancelled"))]
    )

    with pytest.raises(QuestionTimeoutError):
        await apa.ask("Deploy?")
    with pytest.raises(QuestionCancelledError):
        await apa.ask("Deploy?")


async def test_async_ask_cancelled_task_cancels_question(
    api: respx.MockRouter, apa: AsyncPocketAlert
) -> None:
    api.post("/v1/ask").respond(201, json=question("pending"))
    polling = asyncio.Event()

    async def hang(request: httpx.Request) -> httpx.Response:
        polling.set()
        await asyncio.sleep(3600)
        raise AssertionError("unreachable")

    api.get(f"/v1/ask/{TID}").mock(side_effect=hang)
    cancel = api.post(f"/v1/ask/{TID}/cancel").respond(200, json=question("cancelled"))

    task = asyncio.create_task(apa.ask("Deploy?"))
    await polling.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert cancel.call_count == 1


async def test_async_ask_cancelled_during_create_takes_question_back(
    api: respx.MockRouter, apa: AsyncPocketAlert
) -> None:
    creating = asyncio.Event()

    async def slow_create(request: httpx.Request) -> httpx.Response:
        creating.set()
        await asyncio.sleep(0.05)
        return httpx.Response(201, json=question("pending"))

    api.post("/v1/ask").mock(side_effect=slow_create)
    cancel = api.post(f"/v1/ask/{TID}/cancel").respond(200, json=question("cancelled"))

    task = asyncio.create_task(apa.ask("Deploy?"))
    await creating.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert cancel.call_count == 1
