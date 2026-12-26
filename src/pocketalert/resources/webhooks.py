from __future__ import annotations

import builtins

from .. import _operations as ops
from .._base import Timeout
from .._operations import ActionsInput
from ..models import Webhook, WebhookHistory
from ..types import Level, WebhookRequestStatus
from ._resource import AsyncAPIResource, SyncAPIResource

__all__ = ["AsyncWebhooks", "Webhooks"]


class Webhooks(SyncAPIResource):
    def list(self, *, timeout: Timeout | None = None) -> builtins.list[Webhook]:
        return self._request(ops.list_webhooks(timeout=timeout))

    def get(self, tid: str, *, timeout: Timeout | None = None) -> Webhook:
        return self._request(ops.get_webhook(tid, timeout=timeout))

    def create(
        self,
        *,
        name: str,
        message: str,
        url: str | None = None,
        application_id: str | None = None,
        device_id: str | None = None,
        default_level: Level | None = None,
        actions: str | ActionsInput | None = None,
        timeout: Timeout | None = None,
    ) -> Webhook:
        """Create a webhook receiver at ``https://p4a.me/wh/{url}``.

        ``message`` is the template rendered from the incoming JSON (``*`` forwards the whole
        payload, ``%field.path%`` extracts a value). ``url`` is a custom slug, generated when
        omitted. ``actions`` is a list of actions (JSON-encoded for you) or a pre-encoded
        JSON string; ``label``/``value`` may contain ``%field.path%``.
        """
        return self._request(
            ops.create_webhook(
                name=name,
                message=message,
                url=url,
                application_id=application_id,
                device_id=device_id,
                default_level=default_level,
                actions=actions,
                timeout=timeout,
            )
        )

    def update(
        self,
        tid: str,
        *,
        name: str,
        message: str,
        url: str | None = None,
        application_id: str | None = None,
        device_id: str | None = None,
        actions: str | ActionsInput | None = None,
        is_active: bool | None = None,
        timeout: Timeout | None = None,
    ) -> None:
        """Update a webhook.

        ``name`` and ``message`` are always sent; other fields you omit keep their current
        values. Pass an empty string to clear ``application_id`` or ``device_id``.
        """
        self._request(
            ops.update_webhook(
                tid,
                name=name,
                message=message,
                url=url,
                application_id=application_id,
                device_id=device_id,
                actions=actions,
                is_active=is_active,
                timeout=timeout,
            )
        )

    def delete(self, tid: str, *, timeout: Timeout | None = None) -> None:
        """Delete a webhook and its history."""
        self._request(ops.delete_webhook(tid, timeout=timeout))

    def history(
        self,
        tid: str,
        *,
        page: int | None = None,
        per: int | None = None,
        status: WebhookRequestStatus | None = None,
        timeout: Timeout | None = None,
    ) -> WebhookHistory:
        """Recorded inbound requests for a webhook. ``per`` is 1..200 (server default 50)."""
        return self._request(
            ops.webhook_history(tid, page=page, per=per, status=status, timeout=timeout)
        )


class AsyncWebhooks(AsyncAPIResource):
    async def list(self, *, timeout: Timeout | None = None) -> builtins.list[Webhook]:
        return await self._request(ops.list_webhooks(timeout=timeout))

    async def get(self, tid: str, *, timeout: Timeout | None = None) -> Webhook:
        return await self._request(ops.get_webhook(tid, timeout=timeout))

    async def create(
        self,
        *,
        name: str,
        message: str,
        url: str | None = None,
        application_id: str | None = None,
        device_id: str | None = None,
        default_level: Level | None = None,
        actions: str | ActionsInput | None = None,
        timeout: Timeout | None = None,
    ) -> Webhook:
        """Create a webhook receiver at ``https://p4a.me/wh/{url}``.

        ``message`` is the template rendered from the incoming JSON (``*`` forwards the whole
        payload, ``%field.path%`` extracts a value). ``url`` is a custom slug, generated when
        omitted. ``actions`` is a list of actions (JSON-encoded for you) or a pre-encoded
        JSON string; ``label``/``value`` may contain ``%field.path%``.
        """
        return await self._request(
            ops.create_webhook(
                name=name,
                message=message,
                url=url,
                application_id=application_id,
                device_id=device_id,
                default_level=default_level,
                actions=actions,
                timeout=timeout,
            )
        )

    async def update(
        self,
        tid: str,
        *,
        name: str,
        message: str,
        url: str | None = None,
        application_id: str | None = None,
        device_id: str | None = None,
        actions: str | ActionsInput | None = None,
        is_active: bool | None = None,
        timeout: Timeout | None = None,
    ) -> None:
        """Update a webhook.

        ``name`` and ``message`` are always sent; other fields you omit keep their current
        values. Pass an empty string to clear ``application_id`` or ``device_id``.
        """
        await self._request(
            ops.update_webhook(
                tid,
                name=name,
                message=message,
                url=url,
                application_id=application_id,
                device_id=device_id,
                actions=actions,
                is_active=is_active,
                timeout=timeout,
            )
        )

    async def delete(self, tid: str, *, timeout: Timeout | None = None) -> None:
        """Delete a webhook and its history."""
        await self._request(ops.delete_webhook(tid, timeout=timeout))

    async def history(
        self,
        tid: str,
        *,
        page: int | None = None,
        per: int | None = None,
        status: WebhookRequestStatus | None = None,
        timeout: Timeout | None = None,
    ) -> WebhookHistory:
        """Recorded inbound requests for a webhook. ``per`` is 1..200 (server default 50)."""
        return await self._request(
            ops.webhook_history(tid, page=page, per=per, status=status, timeout=timeout)
        )
