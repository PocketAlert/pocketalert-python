from __future__ import annotations

import builtins

from .. import _operations as ops
from .._base import Timeout
from ..models import ApiKey, ApiKeyCreated
from ._resource import AsyncAPIResource, SyncAPIResource

__all__ = ["ApiKeys", "AsyncApiKeys"]


class ApiKeys(SyncAPIResource):
    def list(self, *, timeout: Timeout | None = None) -> builtins.list[ApiKey]:
        return self._request(ops.list_api_keys(timeout=timeout))

    def create(self, *, name: str, timeout: Timeout | None = None) -> ApiKeyCreated:
        """Create an API key. The response carries the plaintext key in ``token``."""
        return self._request(ops.create_api_key(name=name, timeout=timeout))

    def delete(self, tid: str, *, timeout: Timeout | None = None) -> None:
        """Revoke an API key."""
        self._request(ops.delete_api_key(tid, timeout=timeout))


class AsyncApiKeys(AsyncAPIResource):
    async def list(self, *, timeout: Timeout | None = None) -> builtins.list[ApiKey]:
        return await self._request(ops.list_api_keys(timeout=timeout))

    async def create(self, *, name: str, timeout: Timeout | None = None) -> ApiKeyCreated:
        """Create an API key. The response carries the plaintext key in ``token``."""
        return await self._request(ops.create_api_key(name=name, timeout=timeout))

    async def delete(self, tid: str, *, timeout: Timeout | None = None) -> None:
        """Revoke an API key."""
        await self._request(ops.delete_api_key(tid, timeout=timeout))
