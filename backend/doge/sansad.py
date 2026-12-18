"""The source client: one method per record type over the JSON behind sansad.in's own
pages (ADR 0003).

The endpoints are public but undocumented, so the client asks gently (one request
at a time, a pause between them), saves every response to the raw archive before
reading it, and fails loudly with ShapeChanged when an answer is not shaped as
expected. Its transport is injectable: tests and browser tests replay saved
responses instead of asking sansad.in.

Member answers also carry personal phone numbers, email addresses, home addresses
and family details. Before the archive sees a Member answer, the client empties
every field not in MEMBER_FIELDS, so none of that is ever stored (ADR 0004).
"""

from __future__ import annotations

import base64
import json
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlencode

import httpx2

from doge import LOK_SABHA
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
        self.http = httpx2.Client(timeout=timeout_seconds, headers={"User-Agent": USER_AGENT})

    def get(self, url: str) -> Response:
        try:
            answer = self.http.get(url)
        except httpx2.HTTPError as e:
            raise FetchFailed(url, f"no answer ({type(e).__name__}: {e})") from e
        return Response(url, answer.status_code, answer.content)


@dataclass(frozen=True)
class SavedResponse:
    """A response saved as a JSON file for replaying: its URL, fetch time, status and
    either a JSON body (replayed re-serialised, so not byte for byte as sansad.in sent
    it) or, for a photo, the exact bytes written as base64 under "body_base64"."""

    url: str
    fetched_at: datetime
    status: int
    body: Any = None
    content: bytes | None = None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> SavedResponse:
        url, fetched_at, status = data["url"], datetime.fromisoformat(data["fetched_at"]), data["status"]
        if "body_base64" in data:
            return cls(url, fetched_at, status, content=base64.b64decode(data["body_base64"]))
        return cls(url, fetched_at, status, body=data["body"])

    @classmethod
    def from_file(cls, path: Path) -> SavedResponse:
        return cls.from_json(json.loads(path.read_text()))

    def raw(self) -> bytes:
        return self.content if self.content is not None else json.dumps(self.body).encode()


@dataclass
class ReplayTransport:
    """Answers from saved responses by exact URL; any other URL gets a 404."""

    saved: Sequence[SavedResponse]

    def get(self, url: str) -> Response:
        for response in self.saved:
            if response.url == url:
                return Response(url, response.status, response.raw())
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


@dataclass(frozen=True)
class Party:
    name: str
    short_name: str


@dataclass(frozen=True)
class SittingMember:
    """A sitting Member as sansad.in's Member list gives them. `mpsno` is sansad.in's
    lasting number for the Person, the same in every Lok Sabha."""

    mpsno: int
    name: str
    party: Party
    state: str
    constituency: str
    lok_sabhas: tuple[int, ...]
    photo_url: str | None


@dataclass(frozen=True)
class VacantConstituency:
    state: str
    constituency: str


@dataclass(frozen=True)
class Photo:
    media_type: str
    content: bytes


# The fields of a Member answer whose values DOGE keeps. Every other field, including
# any field sansad.in adds later, keeps its name but has its value replaced by null
# before the answer reaches the archive (ADR 0004): what changed stays visible, the
# personal details do not.
MEMBER_FIELDS = frozenset(
    {
        # The list's envelope.
        "metaDatasDto",
        "currentPageNumber",
        "perPageSize",
        "totalElements",
        "totalPages",
        "membersDtoList",
        # Each Member: public facts only.
        "mpsno",
        "initial",
        "firstName",
        "lastName",
        "mpFirstLastName",
        "mpLastFirstName",
        "partyFname",
        "partySname",
        "stateName",
        "constName",
        "lastLoksabha",
        "lsExpr",
        "noOfTerms",
        "status",
        "imageUrl",
        "updatedAt",
    }
)


class SourceClient:
    def __init__(
        self,
        transport: Transport,
        archive: Archive,
        clock: Clock,
        min_interval_seconds: float = 2.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.transport = transport
        self.archive = archive
        self.clock = clock
        self.min_interval_seconds = min_interval_seconds
        self.sleep = sleep
        self._asked = False

    def session_dates(self) -> Fetched[list[SessionDates]]:
        """Every Lok Sabha's Sessions and their Sitting days (13th Lok Sabha onwards)."""
        fetched = self._get_json("/api_ls/business/AllLoksabhaAndSessionDates")
        return Fetched(fetched.url, fetched.fetched_at, _parse_session_dates(fetched.url, fetched.value))

    def sitting_members(self) -> Fetched[list[SittingMember]]:
        """The 18th Lok Sabha's sitting Members, as the Members page lists them."""
        params: dict[str, str | int] = {"loksabha": LOK_SABHA, "size": 600, "page": 1, "locale": "en", "sitting": 1}
        fetched = self._get_json("/api_ls/member", params, keep=MEMBER_FIELDS)
        return Fetched(fetched.url, fetched.fetched_at, _parse_sitting_members(fetched.url, fetched.value))

    def vacant_constituencies(self) -> Fetched[list[VacantConstituency]]:
        """The 18th Lok Sabha's Constituencies that have no Member at present."""
        params: dict[str, str | int] = {"loksabha": LOK_SABHA, "locale": "en"}
        fetched = self._get_json("/api_ls/member/vacantConstituency", params)
        return Fetched(fetched.url, fetched.fetched_at, _parse_vacant_constituencies(fetched.url, fetched.value))

    def photo(self, url: str) -> Fetched[Photo]:
        """An official Member photo, at the address the Member list gives for it."""
        if not url.startswith(SANSAD + "/"):
            raise ShapeChanged(url, "a photo address is not on sansad.in")
        fetched = self._fetch(url)
        media_type = _image_type(fetched.value)
        if media_type is None:
            raise ShapeChanged(url, "the photo is not a JPEG, PNG or WebP image")
        return Fetched(url, fetched.fetched_at, Photo(media_type, fetched.value))

    def _get_json(
        self, path: str, params: Mapping[str, str | int] | None = None, keep: frozenset[str] | None = None
    ) -> Fetched[Any]:
        url = SANSAD + path + (f"?{urlencode(params)}" if params else "")
        fetched = self._fetch(url, keep)
        try:
            return Fetched(url, fetched.fetched_at, json.loads(fetched.value))
        except ValueError as e:
            raise ShapeChanged(url, "the answer is not JSON") from e

    def _fetch(self, url: str, keep: frozenset[str] | None = None) -> Fetched[bytes]:
        """Asks for one URL and archives the answer. With `keep`, only those fields keep
        their values, and an answer that is not JSON is archived with no body."""
        self._pace()
        fetched_at = self.clock.now()
        response = self.transport.get(url)
        if keep is not None:
            response = Response(response.url, response.status, _cut_down(response.body, keep))
        self.archive.save(response, fetched_at)
        if response.status != 200:
            raise FetchFailed(url, f"HTTP {response.status}")
        return Fetched(url, fetched_at, response.body)

    def _pace(self) -> None:
        if self._asked and self.min_interval_seconds > 0:
            self.sleep(self.min_interval_seconds)
        self._asked = True


def _cut_down(body: bytes, keep: frozenset[str]) -> bytes:
    try:
        data = json.loads(body)
    except ValueError:
        return b""
    return json.dumps(_withhold(data, keep), ensure_ascii=False).encode()


def _withhold(value: Any, keep: frozenset[str]) -> Any:
    """Replaces the value of every object field not named in `keep` with null, at any depth."""
    if isinstance(value, dict):
        return {key: _withhold(item, keep) if key in keep else None for key, item in value.items()}
    if isinstance(value, list):
        return [_withhold(item, keep) for item in value]
    return value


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


def _parse_sitting_members(url: str, data: Any) -> list[SittingMember]:
    match data:
        case {"metaDatasDto": {"totalElements": int(total)}, "membersDtoList": list(entries)}:
            pass
        case _:
            raise ShapeChanged(url, f"expected metaDatasDto.totalElements and a membersDtoList: {_brief(data)}")
    if not entries:
        raise ShapeChanged(url, "the Member list is empty")
    if len(entries) != total:
        raise ShapeChanged(url, f"the Member list is cut short: {len(entries)} of {total} Members")
    return [_parse_member(url, entry) for entry in entries]


_LOK_SABHAS = re.compile(r"\d+(,\d+)*")


def _parse_member(url: str, entry: Any) -> SittingMember:
    match entry:
        case {
            "mpsno": int(mpsno),
            "mpFirstLastName": str(name),
            "partyFname": str(party),
            "partySname": str(party_short),
            "stateName": str(state),
            "constName": str(constituency),
            "lastLoksabha": int(last_lok_sabha),
            "lsExpr": str(lok_sabhas),
            "status": str(status),
        }:
            pass
        case _:
            raise ShapeChanged(url, f"a Member entry lacks a field the loader reads: {_brief(entry)}")
    name, party, state, constituency = (_tidy(text) for text in (name, party, state, constituency))
    if not (name and party and state and constituency):
        raise ShapeChanged(url, f"Member {mpsno} has an empty name, Party, state or Constituency")
    if status != "Sitting" or last_lok_sabha != LOK_SABHA:
        raise ShapeChanged(url, f"Member {mpsno} is listed as {status!r} in Lok Sabha {last_lok_sabha}")
    lok_sabhas = lok_sabhas.replace(" ", "")
    if not _LOK_SABHAS.fullmatch(lok_sabhas):
        raise ShapeChanged(url, f"Member {mpsno}'s Lok Sabhas are not a list of numbers: {lok_sabhas!r}")
    photo_url = entry.get("imageUrl")
    if photo_url is not None and not isinstance(photo_url, str):
        raise ShapeChanged(url, f"Member {mpsno}'s imageUrl is not text")
    photo_url = (photo_url or "").strip() or None
    return SittingMember(
        mpsno=mpsno,
        name=name,
        party=Party(party, _tidy(party_short)),
        state=state,
        constituency=constituency,
        lok_sabhas=tuple(sorted({int(number) for number in lok_sabhas.split(",")})),
        photo_url=photo_url,
    )


def _parse_vacant_constituencies(url: str, data: Any) -> list[VacantConstituency]:
    if not isinstance(data, list):
        raise ShapeChanged(url, "expected a list of vacant Constituencies")
    vacant = []
    for entry in data:
        match entry:
            case {"constituency": str(constituency), "state": str(state)} if _tidy(constituency) and _tidy(state):
                vacant.append(VacantConstituency(_tidy(state), _tidy(constituency)))
            case _:
                raise ShapeChanged(url, f"a vacant Constituency has no constituency or state: {_brief(entry)}")
    return vacant


def _tidy(text: str) -> str:
    """sansad.in's names have stray and doubled spaces: "Gajendra  Singh Patel"."""
    return " ".join(text.split())


def _image_type(content: bytes) -> str | None:
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    return None


def _brief(value: Any) -> str:
    return repr(sorted(value)) if isinstance(value, dict) else type(value).__name__
