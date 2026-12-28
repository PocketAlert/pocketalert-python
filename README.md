<div align="center">

# Pocket Alert Python SDK

**Push notifications to your phone from Python.**

Send push notifications from your code, ask for an approval and wait for the answer, and manage your Pocket Alert account.

[![PyPI](https://img.shields.io/pypi/v/pocketalert?color=f97316)](https://pypi.org/project/pocketalert/)
[![CI](https://github.com/PocketAlert/pocketalert-python/actions/workflows/ci.yml/badge.svg)](https://github.com/PocketAlert/pocketalert-python/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/PocketAlert/pocketalert-python/blob/main/LICENSE)

[Website](https://pocketalert.app) · [Documentation](https://info.pocketalert.app/) · [PyPI](https://pypi.org/project/pocketalert/) · [Releases](https://github.com/PocketAlert/pocketalert-python/releases)

<img src="https://raw.githubusercontent.com/PocketAlert/pocketalert-python/main/assets/hero.png" alt="Code that asks for a deploy approval, and the push notification with Approve and Deny buttons" width="900">

</div>

## Features

- **Send in one call.** Pick the application, the device and the level, or reach every device by default.
- **Ask and wait.** `client.ask()` blocks until someone taps Approve or Deny on the phone and returns the answer.
- **Alert levels.** Levels run from `silent` to `critical`, and critical alerts get through Do Not Disturb.
- **Action buttons.** Open a URL, call a webhook or copy text right from the notification.
- **Scheduled delivery.** Send at a set time or after a delay, and cancel any time.
- **Images.** Attach a picture by URL or upload a file.
- **Manage everything.** Messages, applications, devices, webhooks with request history, and API keys. `iterate()` pages through the whole history for you.
- **Safe retries.** Failed requests are retried with backoff, but never in a way that could deliver a push twice.
- **Sync and async, fully typed.** Python 3.10+, one dependency ([httpx](https://www.python-httpx.org/)).

## Quick start

```bash
pip install pocketalert
export POCKETALERT_API_KEY="..."   # from https://pocketalert.app/account/apikeys
```

```python
from pocketalert import PocketAlert

client = PocketAlert()  # reads POCKETALERT_API_KEY
client.messages.send(title="Hello", message="It works 🎉")
```

To receive it, install the Pocket Alert app ([iOS](https://apps.apple.com/us/app/pocket-alert/id6446805143), [Android](https://play.google.com/store/apps/details?id=com.pocketalert.app)) and sign in.

## Configuration

```python
client = PocketAlert(
    api_key="...",  # default: env POCKETALERT_API_KEY; sent as the `Token` header
    bearer_token=None,  # a JWT instead of an API key: `Authorization: Bearer <jwt>`
    base_url=None,  # default: env POCKETALERT_BASE_URL, else https://api.pocketalert.app
    timeout=30.0,  # seconds per attempt (float or httpx.Timeout)
    max_retries=2,  # extra attempts for retryable failures
    http_client=None,  # your own httpx.Client (you keep ownership and close it)
    default_headers=None,  # extra headers sent with every request
)
```

A client with neither an API key nor a bearer token raises `PocketAlertError` right away.
Clients hold a connection pool: reuse one client, and close it with `client.close()` or a
`with` block:

```python
with PocketAlert() as client:
    client.messages.send(title="Backup", message="Nightly backup completed")
```

Every method also accepts `timeout=` to override the timeout for that call
(`questions.create` calls it `request_timeout=`, since `timeout` is the question's lifetime).

### Async

`AsyncPocketAlert` has the same surface; every method is a coroutine and `iterate` is an
async generator.

```python
import asyncio
from pocketalert import AsyncPocketAlert


async def main() -> None:
    async with AsyncPocketAlert() as client:
        await client.messages.send(title="Hello", message="from asyncio")
        async for message in client.messages.iterate():
            print(message.title)


asyncio.run(main())
```

## Send notifications

```python
result = client.messages.send(
    title="Disk almost full",
    message="db-1: 92% used",
    application_id="APP_TID",  # optional
    device_id="DEVICE_TID",  # optional; omit to reach every device
    level="high",
)
print(result.tid, result.priority, result.created_at)
```

> The critical level and images need a paid plan. On the free plan critical is delivered as high, and a message with an image is refused with an error.

### Levels

| `level` | Integer | Behavior |
|---|---|---|
| `"silent"` | `-2` | Delivered to the tray only, no sound or vibration |
| `"low"` | `-1` | Quiet, does not interrupt |
| `"default"` | `0` | Standard banner and sound |
| `"high"` | `1` | Time-sensitive, gets through Focus and the scheduled summary |
| `"critical"` | `2` | Wakes the device through the silent switch and Do Not Disturb |

`level` takes a name or an integer. Responses carry the resolved level as the integer `priority`.

### Action buttons

Up to three buttons per notification. Pass
dicts or `Action` objects:

```python
from pocketalert import Action

client.messages.send(
    title="Build failed",
    message="main #1432",
    actions=[
        {"type": "view", "label": "Open build", "value": "https://ci.example.com/1432"},
        {
            "type": "http",
            "label": "Retry",
            "value": '{"url": "https://ci.example.com/1432/retry", "method": "POST"}',
        },
        Action(type="copy", label="Copy SHA", value="9f2c1ab"),
    ],
)
```

`view` opens a URL, `http` fires a background request described by a JSON string, `copy`
copies text.

### Scheduling

Deliver later with `send_at` or `delay` (at most 30 days ahead; use one or the
other). The result is then a `ScheduledMessageCreated` instead of a `SentMessage`:

```python
from datetime import datetime, timedelta, timezone
from pocketalert import ScheduledMessageCreated

result = client.messages.send(
    title="Stand-up",
    message="in 5 minutes",
    send_at=datetime(2027, 3, 1, 9, 0, tzinfo=timezone.utc),
)
if isinstance(result, ScheduledMessageCreated):
    print(result.deliver_at_utc, result.tz, result.status)

client.messages.send(title="Tea", message="ready", delay="30m")  # or "2h", "1h30m"
client.messages.send(title="Tea", message="ready", delay=90)  # seconds
client.messages.send(title="Tea", message="ready", delay=timedelta(hours=1))
```

`delay` takes `30m`, `2h`, `1h30m` (there is no day unit; use `48h`), integer seconds or a
`timedelta`.

`send_at` accepts:

- an aware `datetime` – sent as RFC 3339;
- a naive `datetime` – sent as `YYYY-MM-DD HH:MM` and read **in the account timezone**;
- a `str` (RFC 3339, `YYYY-MM-DD HH:MM`, ...) or an `int` of Unix seconds – passed through.

Scheduled messages:

```python
# status: pending (default), sending, sent, canceled, failed or all
for item in client.scheduled_messages.list(status="pending"):
    print(item.tid, item.deliver_at, item.status)

client.scheduled_messages.cancel("SCHEDULED_TID")  # ConflictError if no longer pending
```

### Images

Attach an image (paid plans, up to 10 MB). A `str` goes in the JSON body as an http(s)
URL for the server to download, a data URL, or base64:

```python
client.messages.send(title="Chart", message="CPU", image="https://example.com/cpu.png")
```

Bytes, a `pathlib.Path` or a binary file object is uploaded as `multipart/form-data`:

```python
from pathlib import Path

client.messages.send(title="Snapshot", message="Door camera", image=Path("door.jpg"))

with open("chart.png", "rb") as f:
    client.messages.send(title="Chart", message="CPU", image=f)

client.messages.send(title="Chart", message="CPU", image=png_bytes, image_filename="cpu.png")
```

A plain `str` is never treated as a file path; wrap paths in `Path(...)`.

## Ask and wait for an answer

Ask a question on the phone and wait for the answer, e.g. to gate a deploy:

```python
from pocketalert import PocketAlert, QuestionCancelledError, QuestionTimeoutError

client = PocketAlert()

try:
    answer = client.ask(
        "Deploy v1.4.2 to production?",
        details="3 commits since v1.4.1",
        timeout=600,  # the question expires after 10 minutes
    ).answer
except (QuestionTimeoutError, QuestionCancelledError):
    raise SystemExit("no approval")

if answer is None or answer.option != "approve":
    raise SystemExit("deploy denied")
```

Without `options` the buttons are Approve (`approve`) and Deny (`deny`). Pass up to three
labels or dicts instead (`{"id": "rollback", "label": "Roll back", "destructive": True,
"auth": True}`; `auth` requires unlocking the phone), and `allow_text=True` for a text
reply in `answer.text`.

`ask()` long-polls in 25-second slices (at least 1 s apart) until the question closes:

- answered → the `Question`, with `answer.option` / `answer.label` / `answer.text`;
- expired with `default_answer` set → the `Question`, with `answer.default == True`;
- expired without an answer → `QuestionTimeoutError`;
- cancelled → `QuestionCancelledError`.

Both errors carry the last state in `.question`. Network errors, 5xx and 429 while polling
keep polling; the initial `POST /v1/ask` is never retried, since a retry sends another push.
`max_wait=` (seconds or a `timedelta`) sets a local deadline; when it passes, or on Ctrl+C
(task cancellation for `AsyncPocketAlert`), `ask()` cancels the question so the push
disappears, then raises `QuestionTimeoutError` (or re-raises the interrupt).

The building blocks are under `client.questions`:

```python
q = client.questions.create(question="Restart db-1?", options=["Yes", "No"], wait=20)
q = client.questions.get(q.tid, wait=25)  # holds up to 25 s while pending
pending = client.questions.list(status="pending")  # newest 50
client.questions.cancel(q.tid)
```

`timeout` on `questions.create` and `ask` is the question's lifetime (30–86400 s, default
3600, int or `timedelta`); the HTTP timeout of `questions.create` is `request_timeout=`.
Long-polls (`wait`) get an HTTP timeout of `wait` + 15 s unless you pass one. With
`callback_url` the closed question is also POSTed there, signed with the `callback_secret`
from the create response.

## Manage your account

### Messages

```python
page = client.messages.list(offset=0, size=50, sort="desc", device_id=None)
print(page.meta.total, page.meta.has_more, page.meta.next_offset)

for message in client.messages.iterate(size=100):  # follows meta.next_offset
    print(message.tid, message.title, message.is_read)

message = client.messages.get("MESSAGE_TID")  # marks it as read
client.messages.mark_read("MESSAGE_TID")
client.messages.mark_all_read()
client.messages.delete("MESSAGE_TID")

for day in client.messages.stats():  # per-day counts, account timezone
    print(day.date, day.count)

usage = client.messages.usage()  # today's usage vs the daily limit
print(usage.used, usage.limit, usage.unlimited, usage.resets_at)
```

A message created by a question carries its outcome in `question` (status and answer).

`DELETE /v1/messages/bulk` (delete every message on the account) is intentionally not
exposed.

### Applications

```python
apps = client.applications.list()
app = client.applications.create(name="Production API", color="#FF5733", default_level="high")
app = client.applications.get(app.tid)
client.applications.update(app.tid, name="Prod API", color="#3366FF")  # only given fields change
client.applications.delete(app.tid)
```

`default_level` accepts a level name or `-2..2` and is sent as an integer. `update` skips
zero values on the server side: `is_active=False` and empty strings leave the current value
unchanged.

### Devices

```python
devices = client.devices.list()
device = client.devices.get("DEVICE_TID")
client.devices.update("DEVICE_TID", name="Work iPhone")  # an empty name is ignored
client.devices.delete("DEVICE_TID")
```

A phone that receives push notifications can only be removed in the Pocket Alert app or console; with an API key the API refuses with 403 (`PermissionDeniedError`). Devices without push can be deleted with a key.

### Webhooks

Webhook receivers turn JSON posted to `https://p4a.me/wh/{url}` into notifications.

```python
hook = client.webhooks.create(
    name="Grafana",
    message="%title%: %message%",  # template; "*" forwards the whole payload
    application_id="APP_TID",
    default_level="high",
    actions=[{"type": "view", "label": "Open", "value": "%ruleUrl%"}],  # or a JSON string
)
print(f"https://p4a.me/wh/{hook.url}")

hooks = client.webhooks.list()
hook = client.webhooks.get(hook.tid)

history = client.webhooks.history(hook.tid, page=1, per=50, status="error")
for request in history.requests:
    print(request.created_at, request.status, request.error_code)

client.webhooks.delete(hook.tid)
```

`update` always sends `name` and `message`; every other field you omit keeps its current
value. Pass an empty string to clear `application_id` or `device_id`.

```python
client.webhooks.update(
    hook.tid,
    name="Grafana",
    message="%title%: %message%",
    is_active=False,  # pause the receiver
)
```

### API keys

```python
keys = client.api_keys.list()
created = client.api_keys.create(name="ci-agent")
print(created.token)  # the plaintext key
client.api_keys.delete(created.tid)
```

## Error handling

Every error derives from `PocketAlertError`:

| Condition | Exception |
|---|---|
| any non-2xx response | `APIError` (`status_code`, `message`, `details`, `body`, `headers`) |
| 400 | `BadRequestError` |
| 401 | `AuthenticationError` |
| 403 (plan feature or limit) | `PermissionDeniedError` |
| 404, or 500 with `record not found` | `NotFoundError` |
| 409 | `ConflictError` |
| 422 | `UnprocessableEntityError` |
| 429 | `RateLimitError` (`limit`, `used`, `resets_at`, `upgrade_url`, `retry_after`) |
| other 5xx | `InternalServerError` |
| network failure | `APIConnectionError` |
| timeout | `APIConnectionTimeoutError` (subclass of `APIConnectionError`) |
| missing credential / bad config | `PocketAlertError` |

```python
from pocketalert import APIConnectionError, NotFoundError, PocketAlert, RateLimitError

try:
    client.messages.send(title="t", message="m")
except RateLimitError as e:
    print(f"daily limit {e.limit} reached, resets at {e.resets_at}")
except NotFoundError:
    print("unknown application or device")
except APIConnectionError:
    print("network problem")
```

`message` is the API's `error` field when present, otherwise the raw body or HTTP status text.

## Retries and idempotency

Failed requests are retried up to `max_retries` times (default 2):

- network errors, timeouts, 408, 500, 502, 503, 504 – retried for `GET`, `PUT` and `DELETE`
  only. `POST` is never retried on these, since a retry of `messages.send` could deliver a
  duplicate push;
- `500 record not found` – never retried (it is a not-found);
- 429 – retried for every method, but only when `Retry-After` is present and at most
  60 seconds. The daily message limit answers with hours and surfaces immediately as
  `RateLimitError`.

The delay is `Retry-After` when present, otherwise exponential backoff
(`min(0.5 s × 2^attempt, 8 s)` with ±25 % jitter).

Each `messages.send` call carries an `Idempotency-Key` header: a UUID v4 generated per
call and reused across its retries, or your own via `idempotency_key=`. The server will
start deduplicating on it in a future release; sending it now keeps this SDK version safe
once it does.

## Response models and timestamps

Responses are frozen dataclasses (`SentMessage`, `Message`, `Application`, ...) whose
fields use the API's snake_case names. Unknown fields are ignored and missing optional
fields are `None`, so newer API versions do not break this SDK.

`created_at` and `deliver_at` are **display strings** in the account timezone, formatted
`DD.MM.YYYY HH:MM:SS`, and are returned as `str` without parsing. Fields ending in `_utc`
and `resets_at` are RFC 3339 strings, and so are all `Question` timestamps (`created_at`,
`answered_at`, `expires_at`).

## Other SDKs and tools

[Node.js](https://github.com/PocketAlert/pocketalert-node) · [Go](https://github.com/PocketAlert/pocketalert-go) · [PHP](https://github.com/PocketAlert/pocketalert-php) · [CLI](https://github.com/PocketAlert/cli)

<details>
<summary><b>Development</b></summary>

```bash
uv sync
uv run ruff check && uv run ruff format --check
uv run mypy
uv run pytest
bash scripts/contract-test.sh   # Prism mock of spec/openapi.json on PORT (default 4012)
```

`spec/openapi.json` is a copy of the [published OpenAPI spec](https://pocketalert.app/openapi.json). The `spec-sync` workflow refreshes it daily and opens a pull request with the contract test result.

**Release.** Update `__version__` in `src/pocketalert/_version.py` and [CHANGELOG.md](https://github.com/PocketAlert/pocketalert-python/blob/main/CHANGELOG.md), merge to `main`, then push a matching tag:

```bash
git tag v0.1.1 && git push origin v0.1.1
```

The release workflow checks that the tag matches the version, runs the tests, publishes to PyPI and creates the GitHub release.

</details>

## License

[MIT](https://github.com/PocketAlert/pocketalert-python/blob/main/LICENSE)
