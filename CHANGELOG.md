# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.1] - 2026-12-28

### Security

- `messages.delete("bulk")` is refused before any request. It reached `DELETE /v1/messages/bulk`, which
  deletes every message on the account. Ids that are `.` or `..` are refused as well.

## [0.1.0] - 2026-12-26

### Added

- `PocketAlert` (sync) and `AsyncPocketAlert` (async) clients on httpx, configured by
  argument or the `POCKETALERT_API_KEY` / `POCKETALERT_BASE_URL` environment variables;
  API key (`Token`) or JWT (`Authorization: Bearer`) authentication.
- Resources: `messages` (send, list, iterate, get, delete, mark_read, mark_all_read,
  stats, usage), `scheduled_messages` (list, cancel), `applications`, `devices`,
  `webhooks` (including history) and `api_keys`.
- `messages.send` with levels, action buttons, scheduling (`send_at` / `delay`) and image
  attachments as URL/base64 (JSON) or binary upload (multipart).
- Auto-paging `messages.iterate()` over `GET /v2/messages`.
- Typed, frozen response models that ignore unknown fields.
- Error hierarchy mapped from HTTP status (`record not found` 500s map to `NotFoundError`),
  with daily-limit details on `RateLimitError`.
- Retries with backoff for idempotent methods and short `Retry-After` 429s; per-call
  `Idempotency-Key` on `messages.send`, reused across retries.
- Contract tests against a Prism mock of the vendored OpenAPI spec.
- Approvals: `questions` resource (`create`, `get` with long-poll `wait`, `list`,
  `cancel`) with `Question`, `QuestionAnswer` and `QuestionOption` models.
- `client.ask(...)` on `PocketAlert` and `AsyncPocketAlert`: asks and long-polls until the
  question is answered; raises `QuestionTimeoutError` / `QuestionCancelledError`
  (subclasses of `QuestionError`, carrying `.question`), keeps polling through transient
  errors, and cancels the question on `max_wait`, Ctrl+C or task cancellation.

[0.1.1]: https://github.com/PocketAlert/pocketalert-python/releases/tag/v0.1.1
[0.1.0]: https://github.com/PocketAlert/pocketalert-python/releases/tag/v0.1.0
