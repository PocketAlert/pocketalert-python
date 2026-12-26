from __future__ import annotations

import builtins

from .. import _operations as ops
from .._base import Timeout
from ..models import Device
from ._resource import AsyncAPIResource, SyncAPIResource

__all__ = ["AsyncDevices", "Devices"]


class Devices(SyncAPIResource):
    def list(self, *, timeout: Timeout | None = None) -> builtins.list[Device]:
        return self._request(ops.list_devices(timeout=timeout))

    def get(self, tid: str, *, timeout: Timeout | None = None) -> Device:
        return self._request(ops.get_device(tid, timeout=timeout))

    def update(self, tid: str, *, name: str, timeout: Timeout | None = None) -> None:
        """Rename a device. An empty ``name`` is ignored by the server."""
        self._request(ops.update_device(tid, name=name, timeout=timeout))

    def delete(self, tid: str, *, timeout: Timeout | None = None) -> None:
        self._request(ops.delete_device(tid, timeout=timeout))


class AsyncDevices(AsyncAPIResource):
    async def list(self, *, timeout: Timeout | None = None) -> builtins.list[Device]:
        return await self._request(ops.list_devices(timeout=timeout))

    async def get(self, tid: str, *, timeout: Timeout | None = None) -> Device:
        return await self._request(ops.get_device(tid, timeout=timeout))

    async def update(self, tid: str, *, name: str, timeout: Timeout | None = None) -> None:
        """Rename a device. An empty ``name`` is ignored by the server."""
        await self._request(ops.update_device(tid, name=name, timeout=timeout))

    async def delete(self, tid: str, *, timeout: Timeout | None = None) -> None:
        await self._request(ops.delete_device(tid, timeout=timeout))
