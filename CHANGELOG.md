# Changelog

All notable changes to this package are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the package follows
[Semantic Versioning](https://semver.org).

## [0.1.0] - 2026-12-22

First version, a port of version 1.0.0 of the Rust crate.

### Added

- `Client` and `AsyncClient`, with a method for every operation in the SmiteBrain API's
  OpenAPI document (version 1.0.0-beta).
- Conditional requests (`if_none_match`), with a result that type checkers can narrow.
- Release pinning, and the response's cache lifetime and `RateLimit-Policy` on every result.
- Typed errors for every documented API error code, with `Retry-After`.
- Opt-in automatic retry (`RetryPolicy`).
- A custom `httpx` client, base URL and `User-Agent` suffix.

[0.1.0]: https://github.com/Dat-Boi-Joe/smitebrain-api-py/releases/tag/v0.1.0
