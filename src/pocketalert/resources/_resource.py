from __future__ import annotations

from .._base import AsyncRequester, SyncRequester


class SyncAPIResource:
    def __init__(self, request: SyncRequester) -> None:
        self._request = request


class AsyncAPIResource:
    def __init__(self, request: AsyncRequester) -> None:
        self._request = request
