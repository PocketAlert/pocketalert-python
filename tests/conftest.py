from __future__ import annotations

from collections.abc import AsyncIterator, Iterator

import pytest
import respx

from pocketalert import AsyncPocketAlert, PocketAlert

from .helpers import API_KEY, BASE_URL


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("POCKETALERT_API_KEY", raising=False)
    monkeypatch.delenv("POCKETALERT_BASE_URL", raising=False)


@pytest.fixture
def sleeps() -> list[float]:
    return []


@pytest.fixture
def api() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=BASE_URL, assert_all_called=False) as router:
        yield router


@pytest.fixture
def client(sleeps: list[float]) -> Iterator[PocketAlert]:
    pa = PocketAlert(API_KEY, base_url=BASE_URL)
    pa._sleep = sleeps.append
    yield pa
    pa.close()


@pytest.fixture
async def async_client(sleeps: list[float]) -> AsyncIterator[AsyncPocketAlert]:
    async def record_sleep(delay: float) -> None:
        sleeps.append(delay)

    pa = AsyncPocketAlert(API_KEY, base_url=BASE_URL)
    pa._sleep = record_sleep
    yield pa
    await pa.close()
