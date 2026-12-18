"""The sansad.in client asks gently and archives every answer: as it came or, for
Member answers, cut down to the fields DOGE keeps."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from doge.sansad import FetchFailed, ReplayTransport, Response, ShapeChanged, SourceClient
from tests.conftest import at, saved


class Recorder:
    """Stands in for the transport and the archive, noting the order things happen in."""

    def __init__(self, replay: ReplayTransport) -> None:
        self.replay = replay
        self.events: list[str] = []
        self.archived: list[tuple[Response, datetime]] = []

    def get(self, url: str) -> Response:
        self.events.append("request")
        return self.replay.get(url)

    def save(self, response: Response, fetched_at: datetime) -> None:
        self.events.append(f"archive {response.status}")
        self.archived.append((response, fetched_at))


def test_requests_go_one_at_a_time_with_a_wait_between_and_every_answer_is_archived() -> None:
    members = saved("members-2026-12-18.json")
    vacant = saved("vacant-constituencies-2026-12-18.json")
    photo = saved("photo-5814-stand-in.json")
    recorder = Recorder(ReplayTransport([members, vacant, photo]))
    client = SourceClient(
        recorder, recorder, at("2026-12-18 10:17"), sleep=lambda seconds: recorder.events.append(f"wait {seconds}s")
    )

    client.sitting_members()
    client.vacant_constituencies()
    client.photo(photo.url)
    with pytest.raises(FetchFailed, match="HTTP 404"):
        client.photo("https://sansad.in/getFile/dms/fetch/missing")

    assert recorder.events == [
        "request", "archive 200",
        "wait 2.0s", "request", "archive 200",
        "wait 2.0s", "request", "archive 200",
        "wait 2.0s", "request", "archive 404",
    ]  # fmt: skip
    assert [(response.url, fetched_at.isoformat()) for response, fetched_at in recorder.archived] == [
        ("https://sansad.in/api_ls/member?loksabha=18&size=600&page=1&locale=en&sitting=1", "2026-12-18T10:17:00+05:30"),
        ("https://sansad.in/api_ls/member/vacantConstituency?loksabha=18&locale=en", "2026-12-18T10:17:00+05:30"),
        (photo.url, "2026-12-18T10:17:00+05:30"),
        ("https://sansad.in/getFile/dms/fetch/missing", "2026-12-18T10:17:00+05:30"),
    ]
    bodies = [response.body for response, _ in recorder.archived]
    assert json.loads(bodies[0]) == members.body  # the saved list holds only the kept fields already
    assert json.loads(bodies[1]) == vacant.body
    assert bodies[2] == photo.content


def test_a_photo_is_only_fetched_from_sansad_in() -> None:
    recorder = Recorder(ReplayTransport([]))
    client = SourceClient(recorder, recorder, at("2026-12-18 10:17"), sleep=lambda seconds: None)

    with pytest.raises(ShapeChanged, match="not on sansad.in"):
        client.photo("https://example.com/photo.jpg")
    assert recorder.events == []
