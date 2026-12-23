# smitebrain-api

An unofficial, typed Python client for the
[SmiteBrain API](https://api.smitebrain.com/docs), which serves a read-only SMITE 2
catalogue and ranked Conquest stats. No API key is needed.

It has a sync `Client` and an `AsyncClient` with the same methods, and covers every
operation of the API: the manifest, the god and item catalogues, god, item, aspect, matchup
and counter-pick stats, rank and patch trends, recent builds, patches, the rank ladder,
search, the name index, problem reports and images. It is a port of the
[Rust crate](https://github.com/Dat-Boi-Joe/smitebrain-api-rust) of the same name.

## Install

Python 3.11 or newer:

```bash
uv add smitebrain-api    # or: pip install smitebrain-api
```

It depends on [`httpx`](https://www.python-httpx.org),
[`pydantic`](https://docs.pydantic.dev) 2 and [`anyio`](https://anyio.readthedocs.io).

## Usage

```python
from smitebrain_api import Client, GodStatsSort, Rank, Role

with Client() as client:
    manifest = client.manifest()
    print(f"release {manifest.release} on patch {manifest.data.current_patch}")

    # A jungle tier list at Master and above.
    stats = client.god_stats(
        Rank.MASTER, role=Role.JUNGLE, sort=GodStatsSort.WIN_RATE_LOWER_BOUND, min_games=50
    )
    for god in stats.data.gods:
        print(stats.data.names[god.god], god.win_rate_lower_bound, god.games)
```

The same with `asyncio` (or `trio`):

```python
import asyncio

from smitebrain_api import AsyncClient


async def main() -> None:
    async with AsyncClient() as client:
        gods, items = await asyncio.gather(client.gods(), client.items())
        print(len(gods.data), len(items.data))


asyncio.run(main())
```

What an endpoint requires is an argument; everything else is a keyword option. An option you
leave out, or set to `None`, is not sent, so the API's own default applies. Ranks, roles,
windows and sort orders are enums, and a value they do not hold is a `ValueError`. A stats
window can also be one patch: `window=PatchId("ob49")`.

Every call returns a `Response` with the typed `data`, the `release` it was computed from,
and the `etag`, `cache_lifetime` and `rate_limit_policy` the API sent, so that you can cache
it yourself. The package caches nothing. Results are immutable pydantic models: store one
with `model_dump_json()`.

To read several endpoints from one consistent data set, pin each request to the release the
manifest names, with `release=manifest.release`. Once the API moves on, a pinned request
fails with `ErrorCode.RELEASE_EXPIRED` and you read the manifest again.

### Values the API adds later

Fields the package does not know are ignored. An enum value it does not know arrives as an
`UnknownValue`, a `str` with the text the API sent, and the field's type says so:

```python
from smitebrain_api import God, GodStatus, UnknownValue


def describe(god: God) -> str:
    match god.status:
        case GodStatus.ACTIVE:
            return "playable"
        case GodStatus.REMOVED:
            return "removed from the game"
        case UnknownValue() as status:
            return f"new status: {status}"
```

### Conditional requests

To check whether data you kept is still current, pass its `etag` as `if_none_match`. The
call then returns fresh data or `NotModified`, which is not an error. The return type
changes with it, so a type checker makes you tell the two apart:

```python
from smitebrain_api import Client, God, NotModified, Response

Gods = Response[tuple[God, ...]]


def refresh(client: Client, kept: Gods) -> Gods:
    newer = client.gods(if_none_match=kept.etag)
    if isinstance(newer, NotModified):
        return kept
    return newer
```

### Errors

Everything the package raises for a failed call is a `SmiteBrainError`:

| Error | Meaning |
|---|---|
| `ApiError` | The API answered with a non-success status. It has a `code`, `title`, `status`, `detail`, `retryable`, `invalid_params`, `suggestions` and `retry_after` |
| `TransportError` | The request could not be sent or the answer could not be read. `__cause__` is the `httpx` exception |
| `DecodeError` | A success answer was not the JSON the package expects |
| `InvalidFeedbackError`, `InvalidOpponentsError` | An argument broke one of the API's limits, so nothing was sent |

```python
from smitebrain_api import ApiError, Client, ErrorCode, Rank, TransportError

with Client() as client:
    try:
        stats = client.god_stats(Rank.MASTER)
    except ApiError as error:
        match error.code:
            case ErrorCode.RATE_LIMITED:
                print("wait", error.retry_after)
            case ErrorCode.STATS_PENDING:
                print("not published yet:", error.detail)
            case _:
                print("the API said no:", error)
    except TransportError as error:
        print("could not reach the API:", error)
```

### Automatic retry

Retry is off by default. To switch it on, say how often one request may be sent:

```python
from datetime import timedelta

from smitebrain_api import Client, RetryPolicy

# At most three attempts, never waiting more than ten seconds at a time.
client = Client(retry=RetryPolicy(3, max_wait=timedelta(seconds=10)))
```

- Retried: rate limiting (429), any error the API flags `retryable`, a 502, 503 or 504
  without the API's error body, and a request that got no complete answer.
- Never retried: any other error, an answer that cannot be decoded, and feedback reports, so
  that none is filed twice.
- The client waits for the response's `Retry-After`. Without one it waits 500 ms, then
  doubles (`backoff`).
- No wait exceeds `max_wait`, 60 seconds by default. If the API asks for longer, the error
  is raised at once.

### Limits

The API allows 120 requests per minute per IP, and 30 per minute shared by the bulk
endpoints: `gods`, `items`, `bulk_god_details` and `bulk_recent_builds`. Retries count too.
The package does not throttle itself.

### Configuration

```python
import httpx

from smitebrain_api import Client

with httpx.Client(timeout=10, follow_redirects=True) as http:
    client = Client(http_client=http, user_agent_suffix="my-tier-list/1.2")
```

- `http_client` sets timeouts, proxies and TLS. **Without one there is no timeout.** A client
  you supply stays yours: closing the SmiteBrain client does not close it.
- `user_agent_suffix` names your application after the package's own `User-Agent`, which is
  sent on every request so that the API operators can tell who is calling.
- `base_url` sends requests to another server, such as a mock.

### Reporting a problem

```python
from smitebrain_api import Client, FeedbackCategory

with Client() as client:
    client.feedback(
        FeedbackCategory.WRONG_DATA, "Win rate looks too high", route="/v1/stats/gods"
    )
```

Leave credentials and personal information out of a report.

## Data licence and attribution

Stats come from SmiteBrain and are licensed CC BY 4.0. If you show them, credit
"Stats by smitebrain" with a link to <https://smitebrain.com>.

This project is not affiliated with or endorsed by SmiteBrain or Hi-Rez Studios. SMITE game
names, text and art belong to Hi-Rez Studios.

## Development

```bash
uv sync
uv run ruff format --check && uv run ruff check
uv run mypy
uv run python scripts/generate_sync.py --check
uv run pytest
```

The tests use a mock transport and a server on this machine, never the live API.

`src/smitebrain_api/_client.py` is generated. Change `_async_client.py`, then run
`uv run python scripts/generate_sync.py`.

Changes are listed in [CHANGELOG.md](https://github.com/Dat-Boi-Joe/smitebrain-api-py/blob/main/CHANGELOG.md). The package follows
[Semantic Versioning](https://semver.org); before 1.0, a minor release may break code.

## Releasing

For maintainers. Pushing a tag such as `v0.1.0` runs the release workflow: it checks that the
tag matches the package version, runs the checks, publishes to PyPI with
[Trusted Publishing](https://docs.pypi.org/trusted-publishers/) and creates a GitHub release
from the changelog. A published version cannot be replaced.

1. Set the version in `src/smitebrain_api/_version.py`, and give it a dated section in
   `CHANGELOG.md`.
2. Merge that to `main`.
3. Tag the merge commit and push the tag:

   ```bash
   git tag -a v0.1.0 -m "v0.1.0"
   git push origin v0.1.0
   ```

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](https://github.com/Dat-Boi-Joe/smitebrain-api-py/blob/main/CONTRIBUTING.md) for
the checks, testing approach and design rules.

## Licence

Licensed under either of [Apache License, Version 2.0](https://github.com/Dat-Boi-Joe/smitebrain-api-py/blob/main/LICENSE-APACHE) or
[MIT licence](https://github.com/Dat-Boi-Joe/smitebrain-api-py/blob/main/LICENSE-MIT) at your option.
