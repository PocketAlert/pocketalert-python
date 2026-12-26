from __future__ import annotations

import builtins
from collections.abc import AsyncIterator, Iterator

from .. import _operations as ops
from .._base import Timeout
from .._operations import ActionsInput
from ..models import Message, MessagePage, MessageStat, MessageUsage, SendResult
from ..types import Delay, ImageInput, Level, SendAt, SortOrder
from ._resource import AsyncAPIResource, SyncAPIResource

__all__ = ["AsyncMessages", "Messages"]


class Messages(SyncAPIResource):
    def send(
        self,
        *,
        title: str,
        message: str,
        application_id: str | None = None,
        device_id: str | None = None,
        level: Level | None = None,
        actions: ActionsInput | None = None,
        send_at: SendAt | None = None,
        delay: Delay | None = None,
        image: ImageInput | None = None,
        image_filename: str | None = None,
        idempotency_key: str | None = None,
        timeout: Timeout | None = None,
    ) -> SendResult:
        """Send a push notification (``POST /v1/messages``).

        Returns a ``SentMessage``, or a ``ScheduledMessageCreated`` when ``send_at`` or
        ``delay`` puts delivery in the future.

        Args:
            title: Notification title.
            message: Notification body.
            application_id: Application TID.
            device_id: Device TID, or ``"all"``. Omit to reach every device.
            level: ``"silent"``, ``"low"``, ``"default"``, ``"high"``, ``"critical"`` or -2..2.
            actions: Up to 3 action buttons, as dicts or ``Action`` objects.
            send_at: Aware ``datetime`` (RFC 3339), naive ``datetime`` (account timezone),
                a string passed through, or Unix seconds. Mutually exclusive with ``delay``.
            delay: A Go-style duration (``"30m"``, ``"2h"``, ``"1h30m"``; no day unit),
                integer seconds or a ``timedelta``.
            image: ``str`` (http(s) URL, data URL or base64) is sent as JSON; ``bytes``, a
                path or a binary file object is uploaded as ``multipart/form-data``.
            image_filename: File name for a binary upload.
            idempotency_key: Sent as ``Idempotency-Key``; a UUID is generated when omitted
                and reused across retries.
            timeout: Per-attempt timeout override in seconds.
        """
        return self._request(
            ops.send_message(
                title=title,
                message=message,
                application_id=application_id,
                device_id=device_id,
                level=level,
                actions=actions,
                send_at=send_at,
                delay=delay,
                image=image,
                image_filename=image_filename,
                idempotency_key=idempotency_key,
                timeout=timeout,
            )
        )

    def list(
        self,
        *,
        offset: int | None = None,
        size: int | None = None,
        sort: SortOrder | None = None,
        device_id: str | None = None,
        timeout: Timeout | None = None,
    ) -> MessagePage:
        """Fetch one page of messages (``GET /v2/messages``). ``device_id`` filters by device."""
        return self._request(
            ops.list_messages(
                offset=offset, size=size, sort=sort, device_id=device_id, timeout=timeout
            )
        )

    def iterate(
        self,
        *,
        size: int | None = None,
        sort: SortOrder | None = None,
        device_id: str | None = None,
        offset: int = 0,
        timeout: Timeout | None = None,
    ) -> Iterator[Message]:
        """Yield every message, fetching further pages while ``meta.has_more`` is true."""
        current = offset
        while True:
            page = self.list(
                offset=current, size=size, sort=sort, device_id=device_id, timeout=timeout
            )
            yield from page.data
            following = ops.next_offset(page, current)
            if following is None:
                return
            current = following

    def get(self, tid: str, *, timeout: Timeout | None = None) -> Message:
        """Fetch one message. The server marks it as read."""
        return self._request(ops.get_message(tid, timeout=timeout))

    def delete(self, tid: str, *, timeout: Timeout | None = None) -> None:
        """Delete a message and its attachment."""
        self._request(ops.delete_message(tid, timeout=timeout))

    def mark_read(self, tid: str, *, timeout: Timeout | None = None) -> None:
        self._request(ops.mark_message_read(tid, timeout=timeout))

    def mark_all_read(self, *, timeout: Timeout | None = None) -> None:
        self._request(ops.mark_all_messages_read(timeout=timeout))

    def stats(self, *, timeout: Timeout | None = None) -> builtins.list[MessageStat]:
        """Message counts per day in the account timezone."""
        return self._request(ops.message_stats(timeout=timeout))

    def usage(self, *, timeout: Timeout | None = None) -> MessageUsage:
        """Today's usage against the daily message limit."""
        return self._request(ops.message_usage(timeout=timeout))


class AsyncMessages(AsyncAPIResource):
    async def send(
        self,
        *,
        title: str,
        message: str,
        application_id: str | None = None,
        device_id: str | None = None,
        level: Level | None = None,
        actions: ActionsInput | None = None,
        send_at: SendAt | None = None,
        delay: Delay | None = None,
        image: ImageInput | None = None,
        image_filename: str | None = None,
        idempotency_key: str | None = None,
        timeout: Timeout | None = None,
    ) -> SendResult:
        """Send a push notification (``POST /v1/messages``).

        Returns a ``SentMessage``, or a ``ScheduledMessageCreated`` when ``send_at`` or
        ``delay`` puts delivery in the future.

        Args:
            title: Notification title.
            message: Notification body.
            application_id: Application TID.
            device_id: Device TID, or ``"all"``. Omit to reach every device.
            level: ``"silent"``, ``"low"``, ``"default"``, ``"high"``, ``"critical"`` or -2..2.
            actions: Up to 3 action buttons, as dicts or ``Action`` objects.
            send_at: Aware ``datetime`` (RFC 3339), naive ``datetime`` (account timezone),
                a string passed through, or Unix seconds. Mutually exclusive with ``delay``.
            delay: A Go-style duration (``"30m"``, ``"2h"``, ``"1h30m"``; no day unit),
                integer seconds or a ``timedelta``.
            image: ``str`` (http(s) URL, data URL or base64) is sent as JSON; ``bytes``, a
                path or a binary file object is uploaded as ``multipart/form-data``.
            image_filename: File name for a binary upload.
            idempotency_key: Sent as ``Idempotency-Key``; a UUID is generated when omitted
                and reused across retries.
            timeout: Per-attempt timeout override in seconds.
        """
        return await self._request(
            ops.send_message(
                title=title,
                message=message,
                application_id=application_id,
                device_id=device_id,
                level=level,
                actions=actions,
                send_at=send_at,
                delay=delay,
                image=image,
                image_filename=image_filename,
                idempotency_key=idempotency_key,
                timeout=timeout,
            )
        )

    async def list(
        self,
        *,
        offset: int | None = None,
        size: int | None = None,
        sort: SortOrder | None = None,
        device_id: str | None = None,
        timeout: Timeout | None = None,
    ) -> MessagePage:
        """Fetch one page of messages (``GET /v2/messages``). ``device_id`` filters by device."""
        return await self._request(
            ops.list_messages(
                offset=offset, size=size, sort=sort, device_id=device_id, timeout=timeout
            )
        )

    async def iterate(
        self,
        *,
        size: int | None = None,
        sort: SortOrder | None = None,
        device_id: str | None = None,
        offset: int = 0,
        timeout: Timeout | None = None,
    ) -> AsyncIterator[Message]:
        """Yield every message, fetching further pages while ``meta.has_more`` is true."""
        current = offset
        while True:
            page = await self.list(
                offset=current, size=size, sort=sort, device_id=device_id, timeout=timeout
            )
            for message in page.data:
                yield message
            following = ops.next_offset(page, current)
            if following is None:
                return
            current = following

    async def get(self, tid: str, *, timeout: Timeout | None = None) -> Message:
        """Fetch one message. The server marks it as read."""
        return await self._request(ops.get_message(tid, timeout=timeout))

    async def delete(self, tid: str, *, timeout: Timeout | None = None) -> None:
        """Delete a message and its attachment."""
        await self._request(ops.delete_message(tid, timeout=timeout))

    async def mark_read(self, tid: str, *, timeout: Timeout | None = None) -> None:
        await self._request(ops.mark_message_read(tid, timeout=timeout))

    async def mark_all_read(self, *, timeout: Timeout | None = None) -> None:
        await self._request(ops.mark_all_messages_read(timeout=timeout))

    async def stats(self, *, timeout: Timeout | None = None) -> builtins.list[MessageStat]:
        """Message counts per day in the account timezone."""
        return await self._request(ops.message_stats(timeout=timeout))

    async def usage(self, *, timeout: Timeout | None = None) -> MessageUsage:
        """Today's usage against the daily message limit."""
        return await self._request(ops.message_usage(timeout=timeout))
