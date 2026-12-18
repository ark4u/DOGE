"""The source client: one method per record type over the JSON behind sansad.in's own
pages (ADR 0003).

The endpoints are public but undocumented, so the client asks gently (one request
at a time, a pause between them), saves every response to the raw archive before
reading it, and fails loudly with ShapeChanged when an answer is not shaped as
expected. Its transport is injectable: tests and browser tests replay saved
responses instead of asking sansad.in.
"""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Protocol

import httpx2

from doge.clock import Clock

SANSAD = "https://sansad.in"
USER_AGENT = "DOGE/0.1 (+https://github.com/ark4u/DOGE; non-commercial civic record of the Lok Sabha)"


@dataclass(frozen=True)
class Response:
    url: str
    status: int
    body: bytes


class Transport(Protocol):
    def get(self, url: str) -> Response: ...


class HttpTransport:
    """The real transport, naming the project in its User-Agent."""

    def __init__(self, timeout_seconds: float = 30) -> None:
        self.http = httpx2.Client(
            timeout=timeout_seconds,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )

    def get(self, url: str) -> Response:
        try:
            answer = self.http.get(url)
        except httpx2.HTTPError as e:
            raise FetchFailed(url, f"no answer ({type(e).__name__}: {e})") from e
        return Response(url, answer.status_code, answer.content)


@dataclass(frozen=True)
class SavedResponse:
    """A response saved as a JSON file for replaying: its URL, fetch time, status and
    JSON body (replayed re-serialised, so not byte for byte as sansad.in sent it)."""

    url: str
    fetched_at: datetime
    status: int
    body: Any

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> SavedResponse:
        return cls(data["url"], datetime.fromisoformat(data["fetched_at"]), data["status"], data["body"])

    @classmethod
    def from_file(cls, path: Path) -> SavedResponse:
        return cls.from_json(json.loads(path.read_text()))


@dataclass
class ReplayTransport:
    """Answers from saved responses by exact URL; any other URL gets a 404."""

    saved: Sequence[SavedResponse]

    def get(self, url: str) -> Response:
        for response in self.saved:
            if response.url == url:
                return Response(url, response.status, json.dumps(response.body).encode())
        return Response(url, 404, b"")


class SourceError(Exception):
    def __init__(self, url: str, detail: str) -> None:
        super().__init__(f"{detail}: {url}")
        self.url = url
        self.detail = detail


class FetchFailed(SourceError):
    """sansad.in did not answer, or answered with an error."""


class ShapeChanged(SourceError):
    """sansad.in answered, but not in the shape the loader expects: the endpoint has
    probably changed. Nothing is loaded from such an answer."""


class Archive(Protocol):
    def save(self, response: Response, fetched_at: datetime) -> None: ...


@dataclass(frozen=True)
class Fetched[T]:
    url: str
    fetched_at: datetime
    value: T


@dataclass(frozen=True)
class SessionDates:
    """One Session's Sitting days, as sansad.in's calendar lists them, with the Sitting
    periods it states (first and last date of each). The two can disagree."""

    lok_sabha: int
    session: int
    periods: tuple[tuple[date, date], ...]
    dates: tuple[date, ...]


class SourceClient:
    def __init__(
        self,
        transport: Transport,
        archive: Archive,
        clock: Clock,
        min_interval_seconds: float = 2.0,
    ) -> None:
        self.transport = transport
        self.archive = archive
        self.clock = clock
        self.min_interval_seconds = min_interval_seconds
        self._last_request: float | None = None

    def session_dates(self) -> Fetched[list[SessionDates]]:
        """Every Lok Sabha's Sessions and their Sitting days (13th Lok Sabha onwards)."""
        fetched = self._get_json("/api_ls/business/AllLoksabhaAndSessionDates")
        return Fetched(fetched.url, fetched.fetched_at, _parse_session_dates(fetched.url, fetched.value))

    def _get_json(self, path: str) -> Fetched[Any]:
        url = SANSAD + path
        self._pace()
        fetched_at = self.clock.now()
        response = self.transport.get(url)
        self.archive.save(response, fetched_at)
        if response.status != 200:
            raise FetchFailed(url, f"HTTP {response.status}")
        try:
            return Fetched(url, fetched_at, json.loads(response.body))
        except ValueError as e:
            raise ShapeChanged(url, "the answer is not JSON") from e

    def _pace(self) -> None:
        if self._last_request is not None:
            wait = self.min_interval_seconds - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
        self._last_request = time.monotonic()


def _parse_session_dates(url: str, data: Any) -> list[SessionDates]:
    if not isinstance(data, list):
        raise ShapeChanged(url, "expected a list of Lok Sabhas")
    result = []
    for lok_sabha in data:
        match lok_sabha:
            case {"loksabha": int(number), "sessions": list(sessions)}:
                pass
            case _:
                raise ShapeChanged(url, f"a Lok Sabha entry has no loksabha number or sessions list: {_brief(lok_sabha)}")
        for session in sessions:
            match session:
                case {"sessionNo": int(session_number), "sessionPeriod": list(periods), "dates": list(dates)}:
                    result.append(
                        SessionDates(
                            number,
                            session_number,
                            tuple(_parse_period(url, p) for p in periods),
                            tuple(_parse_date(url, d) for d in dates),
                        )
                    )
                case _:
                    raise ShapeChanged(
                        url, f"a Session entry has no sessionNo, sessionPeriod or dates list: {_brief(session)}"
                    )
    return result


def _parse_date(url: str, text: Any) -> date:
    """sansad.in writes these dates as dd/mm/yyyy."""
    try:
        return datetime.strptime(text, "%d/%m/%Y").date()
    except (TypeError, ValueError) as e:
        raise ShapeChanged(url, f"a Sitting date is not dd/mm/yyyy: {text!r}") from e


def _parse_period(url: str, text: Any) -> tuple[date, date]:
    """A stated Sitting period, written "dd/mm/yyyy to dd/mm/yyyy"."""
    match text.split(" to ") if isinstance(text, str) else None:
        case [first, last]:
            return _parse_date(url, first), _parse_date(url, last)
        case _:
            raise ShapeChanged(url, f"a Sitting period is not 'dd/mm/yyyy to dd/mm/yyyy': {text!r}")


def _brief(value: Any) -> str:
    return repr(sorted(value)) if isinstance(value, dict) else type(value).__name__
