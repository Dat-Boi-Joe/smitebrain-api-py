# Contributing to smitebrain-api-py

Thanks for your interest. This is an unofficial Python client for the
[SmiteBrain API](https://api.smitebrain.com/docs). The OpenAPI document is at
<https://api.smitebrain.com/v1/openapi.json>.

## How to contribute

- Open an [issue](https://github.com/Dat-Boi-Joe/smitebrain-api-py/issues) first for
  anything beyond a small fix, so the approach can be agreed before you write
  code.
- Send pull requests against `main`. It is protected: every change goes through
  a pull request, and every check must pass before it is merged.
- Keep each pull request focused on one change.
- Describe what changed and how it was tested.
- If users will notice the change, add it to `CHANGELOG.md` under
  `## [Unreleased]`. Leave the version number to the maintainer.
- Only the maintainer pushes release tags.

## Checks

CI runs these on Python 3.11 to 3.14, and the tests on Windows too:

```bash
uv sync
uv run ruff format --check
uv run ruff check
uv run mypy
uv run python scripts/generate_sync.py --check
uv run pytest
```

CI also runs the tests with the oldest dependencies the package allows.

## Testing

- Tests go through the public client only. Do not test private helpers.
- Tests answer from recorded responses and never call the live API.
- Every new endpoint needs a test of the path and query it sends, including that
  options left unset are not sent, a test of what it returns, and a test that a
  prior ETag gives a not-modified result.
- Fixtures are in `tests/fixtures`, and its README says where each came from. Do not
  edit a recording by hand. Label a trimmed or made-up body as such.
- The API needs no key, but please be polite to it when recording. It allows 120
  requests per minute per IP, and 30 shared across the bulk endpoints.

## Design rules

- `src/smitebrain_api/_client.py` is generated. Change `_async_client.py`, then
  run `uv run python scripts/generate_sync.py`.
- `Client` and `AsyncClient` have the same methods. Only input and output differ;
  everything else is shared.
- Everything public is typed and passes `mypy --strict`. Filters are enums that
  hold only values the API accepts.
- Attributes are snake_case, and models are immutable.
- An HTTP client the caller passed in is never closed.
- Think twice before adding a runtime dependency.
- The library caches nothing and does not limit its own request rate.
- Response types are written by hand, not generated from the OpenAPI document.
- The API is in beta, so unknown fields are ignored and unknown values of an
  enumerated field are kept. A body of the wrong shape is a decode error.
- "Not modified" is a normal result, never an error.
- API, transport and decode errors stay distinct. Do not add an error type per
  endpoint or per status.
- Retry is off by default, and a feedback report is never retried.
- Image URLs are used as the API returned them, never constructed.
- Behaviour matches the
  [Rust crate](https://github.com/Dat-Boi-Joe/smitebrain-api-rust) unless there
  is a reason not to. If you find a bug here, it may be there too, so please say
  so in the issue.

## Licence

This project is licensed under either of
[Apache License, Version 2.0](LICENSE-APACHE) or [MIT licence](LICENSE-MIT) at
your option.

Unless you explicitly state otherwise, any contribution intentionally submitted
for inclusion in the work by you, as defined in the Apache-2.0 licence, shall be
dual licensed as above, without any additional terms or conditions.

## Data and game content

Stats come from SmiteBrain and are licensed CC BY 4.0. SMITE game names, text
and art belong to Hi-Rez Studios, so do not commit game art to this repository.
