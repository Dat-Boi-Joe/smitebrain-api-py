import time
from typing import cast

import anyio
import pytest
from support import Api, Kind


@pytest.fixture(params=["sync", "async"])
def kind(request: pytest.FixtureRequest) -> Kind:
    return cast("Kind", request.param)


@pytest.fixture
def api(kind: Kind, monkeypatch: pytest.MonkeyPatch) -> Api:
    """A mock API. Waits between attempts are recorded instead of slept."""
    waits: list[float] = []

    async def sleep(seconds: float) -> None:
        waits.append(seconds)

    monkeypatch.setattr(time, "sleep", waits.append)
    monkeypatch.setattr(anyio, "sleep", sleep)
    return Api(kind, waits)
