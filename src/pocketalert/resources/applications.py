from __future__ import annotations

import builtins

from .. import _operations as ops
from .._base import Timeout
from ..models import Application
from ..types import Level
from ._resource import AsyncAPIResource, SyncAPIResource

__all__ = ["Applications", "AsyncApplications"]


class Applications(SyncAPIResource):
    def list(self, *, timeout: Timeout | None = None) -> builtins.list[Application]:
        return self._request(ops.list_applications(timeout=timeout))

    def get(self, tid: str, *, timeout: Timeout | None = None) -> Application:
        return self._request(ops.get_application(tid, timeout=timeout))

    def create(
        self,
        *,
        name: str,
        description: str | None = None,
        color: str | None = None,
        icon: str | None = None,
        default_level: Level | None = None,
        is_active: bool | None = None,
        timeout: Timeout | None = None,
    ) -> Application:
        """Create an application (channel).

        ``color`` is a hex color such as ``"#FF5733"``. ``default_level`` is the level used
        when a message sets none: a level name or -2..2 (sent as an integer).
        """
        return self._request(
            ops.create_application(
                name=name,
                description=description,
                color=color,
                icon=icon,
                default_level=default_level,
                is_active=is_active,
                timeout=timeout,
            )
        )

    def update(
        self,
        tid: str,
        *,
        name: str | None = None,
        description: str | None = None,
        color: str | None = None,
        icon: str | None = None,
        default_level: Level | None = None,
        is_active: bool | None = None,
        timeout: Timeout | None = None,
    ) -> None:
        """Update an application. Only the fields you pass are changed.

        The server skips zero values: ``is_active=False`` and empty strings leave the
        current value unchanged.
        """
        self._request(
            ops.update_application(
                tid,
                name=name,
                description=description,
                color=color,
                icon=icon,
                default_level=default_level,
                is_active=is_active,
                timeout=timeout,
            )
        )

    def delete(self, tid: str, *, timeout: Timeout | None = None) -> None:
        self._request(ops.delete_application(tid, timeout=timeout))


class AsyncApplications(AsyncAPIResource):
    async def list(self, *, timeout: Timeout | None = None) -> builtins.list[Application]:
        return await self._request(ops.list_applications(timeout=timeout))

    async def get(self, tid: str, *, timeout: Timeout | None = None) -> Application:
        return await self._request(ops.get_application(tid, timeout=timeout))

    async def create(
        self,
        *,
        name: str,
        description: str | None = None,
        color: str | None = None,
        icon: str | None = None,
        default_level: Level | None = None,
        is_active: bool | None = None,
        timeout: Timeout | None = None,
    ) -> Application:
        """Create an application (channel).

        ``color`` is a hex color such as ``"#FF5733"``. ``default_level`` is the level used
        when a message sets none: a level name or -2..2 (sent as an integer).
        """
        return await self._request(
            ops.create_application(
                name=name,
                description=description,
                color=color,
                icon=icon,
                default_level=default_level,
                is_active=is_active,
                timeout=timeout,
            )
        )

    async def update(
        self,
        tid: str,
        *,
        name: str | None = None,
        description: str | None = None,
        color: str | None = None,
        icon: str | None = None,
        default_level: Level | None = None,
        is_active: bool | None = None,
        timeout: Timeout | None = None,
    ) -> None:
        """Update an application. Only the fields you pass are changed.

        The server skips zero values: ``is_active=False`` and empty strings leave the
        current value unchanged.
        """
        await self._request(
            ops.update_application(
                tid,
                name=name,
                description=description,
                color=color,
                icon=icon,
                default_level=default_level,
                is_active=is_active,
                timeout=timeout,
            )
        )

    async def delete(self, tid: str, *, timeout: Timeout | None = None) -> None:
        await self._request(ops.delete_application(tid, timeout=timeout))
