"""Every limit exactly at its boundary, and the token rules (closing audit F5 and F6)."""

import json
from collections.abc import AsyncIterator
from types import SimpleNamespace

import pytest
from accept_support import BASE, TOKEN, Client, FakeQueue, event, line, make_settings, run
from driftwatch_api.auth import Authenticator, Unauthorized, hash_token
from driftwatch_core.settings import Settings

LIMIT = 1024


def _line_of(size: int) -> bytes:
    """A valid event of exactly ``size`` bytes."""
    empty = len(line(attributes={"pad": ""}))
    text = line(attributes={"pad": "x" * min(size - empty, 256)})
    return text + b" " * (size - len(text))  # JSON allows spaces at the end.


def _post(settings: Settings, path: str, body: bytes | list[bytes]) -> tuple[int, FakeQueue]:
    """A list is sent in parts without a declared length."""
    queue = FakeQueue()

    async def parts(chunks: list[bytes]) -> AsyncIterator[bytes]:
        for chunk in chunks:
            yield chunk

    async def go() -> int:
        async with Client(settings, queue) as client:
            if isinstance(body, bytes):
                return (await client.post(path, body)).status_code
            headers = {"Authorization": f"Bearer {TOKEN}"}
            response = await client._http.post(path, content=parts(body), headers=headers)
            return response.status_code

    return run(go), queue


@pytest.mark.parametrize(("over", "status"), [(0, 202), (1, 413)])
def test_the_size_of_a_single_event(
    monkeypatch: pytest.MonkeyPatch, over: int, status: int
) -> None:
    settings = make_settings(monkeypatch, max_event_bytes=str(LIMIT))
    assert _post(settings, "/v1/events", _line_of(LIMIT + over))[0] == status


def test_the_size_of_one_line_in_a_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(monkeypatch, max_event_bytes=str(LIMIT))
    body = b"\n".join([_line_of(LIMIT), _line_of(LIMIT + 1)])
    status, queue = _post(settings, "/v1/events/batch", body)
    assert status == 202
    assert [len(entry.text) for entry in queue.entries] == [LIMIT]


@pytest.mark.parametrize("streamed", [False, True])
@pytest.mark.parametrize(("over", "status"), [(0, 202), (1, 413)])
def test_the_size_of_a_body(
    monkeypatch: pytest.MonkeyPatch, streamed: bool, over: int, status: int
) -> None:
    settings = make_settings(monkeypatch, max_body_bytes=str(LIMIT), max_event_bytes=str(LIMIT))
    body = _line_of(LIMIT + over)
    sent = [body[:500], body[500:]] if streamed else body
    assert _post(settings, "/v1/events", sent)[0] == status


@pytest.mark.parametrize(("count", "status"), [(3, 202), (4, 413)])
def test_the_number_of_events_in_a_batch(
    monkeypatch: pytest.MonkeyPatch, count: int, status: int
) -> None:
    settings = make_settings(monkeypatch, max_batch_events="3")
    assert _post(settings, "/v1/events/batch", b"\n".join([line()] * count))[0] == status


def test_the_rate_exactly_at_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("driftwatch_api.app.time", SimpleNamespace(time=lambda: 5.0))
    settings = make_settings(monkeypatch, rate_limit_events_per_second="50", max_batch_events="50")

    async def go() -> list[int]:
        async with Client(settings, FakeQueue()) as client:
            batches = [[line()] * 49, [line()], [line()]]
            return [
                (await client.post("/v1/events/batch", b"\n".join(b))).status_code for b in batches
            ]

    assert run(go) == [202, 202, 429]


@pytest.mark.parametrize(("depth", "status"), [(99, 202), (100, 503)])
def test_back_pressure_starts_exactly_at_the_guard(
    monkeypatch: pytest.MonkeyPatch, depth: int, status: int
) -> None:
    settings = make_settings(monkeypatch, stream_max_entries="100", max_batch_events="50")
    queue = FakeQueue()
    queue.depth_value = depth

    async def go() -> int:
        async with Client(settings, queue) as client:
            return (await client.post("/v1/events", line())).status_code

    assert run(go) == status


# ----- tokens


def _authenticator(token: str) -> Authenticator:
    return Authenticator(Settings(project_token_hashes={BASE["project_id"]: hash_token(token)}))


@pytest.mark.parametrize("scheme", ["Bearer", "bearer", "BEARER"])
def test_the_scheme_is_not_case_sensitive(scheme: str) -> None:
    principal = _authenticator(TOKEN).authenticate(f"{scheme} {TOKEN}")
    assert principal.project == BASE["project_id"]


@pytest.mark.parametrize(
    "header",
    [
        f"Basic {TOKEN}",
        f"Token {TOKEN}",
        TOKEN,
        f"Bearer{TOKEN}",
        f"Bearer\t{TOKEN}",
        f"Bearer  {TOKEN}",
        f"Bearer {TOKEN} ",
        "Bearer ",
        "Bearer",
        "",
    ],
)
def test_the_right_token_in_the_wrong_form_is_refused(header: str) -> None:
    with pytest.raises(Unauthorized):
        _authenticator(TOKEN).authenticate(header)


def test_a_token_longer_than_the_cap_is_refused_even_if_its_hash_is_known() -> None:
    longest = "a" * 256
    assert _authenticator(longest).authenticate(f"Bearer {longest}").project
    with pytest.raises(Unauthorized):
        _authenticator(longest + "a").authenticate(f"Bearer {longest}a")


@pytest.mark.parametrize("token", ["é" * 32, "a\x00" * 16, "a\x7f" * 16])
def test_a_token_that_is_not_printable_ascii_is_refused(token: str) -> None:
    with pytest.raises(Unauthorized):
        _authenticator(token).authenticate(f"Bearer {token}")


def test_the_padding_helper_makes_valid_events_of_the_exact_size() -> None:
    assert len(_line_of(LIMIT)) == LIMIT
    assert json.loads(_line_of(LIMIT))["event_id"] == event()["event_id"]
