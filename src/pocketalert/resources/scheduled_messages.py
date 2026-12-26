from __future__ import annotations

import builtins

from .. import _operations as ops
from .._base import Timeout
from ..models import ScheduledMessage
from ..types import ScheduledStatusFilter
from ._resource import AsyncAPIResource, SyncAPIResource

__all__ = ["AsyncScheduledMessages", "ScheduledMessages"]


class ScheduledMessages(SyncAPIResource):
    def list(
        self, *, status: ScheduledStatusFilter | None = None, timeout: Timeout | None = None
    ) -> builtins.list[ScheduledMessage]:
        """List scheduled messages, soonest first. The server defaults ``status`` to ``pending``."""
        return self._request(ops.list_scheduled_messages(status=status, timeout=timeout))

    def cancel(self, tid: str, *, timeout: Timeout | None = None) -> None:
        """Cancel a pending scheduled message. Raises ``ConflictError`` when it is not pending."""
        self._request(ops.cancel_scheduled_message(tid, timeout=timeout))


class AsyncScheduledMessages(AsyncAPIResource):
    async def list(
        self, *, status: ScheduledStatusFilter | None = None, timeout: Timeout | None = None
    ) -> builtins.list[ScheduledMessage]:
        """List scheduled messages, soonest first. The server defaults ``status`` to ``pending``."""
        return await self._request(ops.list_scheduled_messages(status=status, timeout=timeout))

    async def cancel(self, tid: str, *, timeout: Timeout | None = None) -> None:
        """Cancel a pending scheduled message. Raises ``ConflictError`` when it is not pending."""
        await self._request(ops.cancel_scheduled_message(tid, timeout=timeout))
