"""The source client: one method per record type over the JSON behind sansad.in's own
pages (ADR 0003).

The endpoints are public but undocumented, so the client asks gently (one request
at a time, a pause between them), saves every response to the raw archive before
reading it, and fails loudly with ShapeChanged when an answer is not shaped as
expected. Its transport is injectable: tests and browser tests replay saved
responses instead of asking sansad.in.

Answers about people (the Member list, the Council of Ministers, the pages of the
Speaker and other Offices) also carry personal phone numbers, email addresses, home
addresses and family details. Before the archive sees such an answer, the client
empties every field not in that answer's list of kept fields, so none of that is
ever stored (ADR 0004).
"""

from __future__ import annotations

import base64
import gzip
import json
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from datetime import time as clock_time
from enum import StrEnum
from functools import partial
from io import BytesIO
from itertools import count
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote, urlencode

import httpx2
from pypdf import PdfReader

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
        """A JSON body is under "body"; a page, as text, under "body_text"; a photo, as
        base64, under "body_base64"."""
        url, fetched_at, status = data["url"], datetime.fromisoformat(data["fetched_at"]), data["status"]
        if "body_base64" in data:
            return cls(url, fetched_at, status, content=base64.b64decode(data["body_base64"]))
        if "body_text" in data:
            return cls(url, fetched_at, status, content=data["body_text"].encode())
        return cls(url, fetched_at, status, body=data["body"])

    @classmethod
    def from_file(cls, path: Path) -> list[SavedResponse]:
        """The saved responses in a file: one, or a list of them. A file whose name ends
        in .gz is read through gzip."""
        data = json.loads(gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_text())
        return [cls.from_json(item) for item in data] if isinstance(data, list) else [cls.from_json(data)]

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


# How the Member list describes a Member who still holds their Constituency. A former
# Member has another status, such as "Died" or "Resigned".
SITTING = "Sitting"


@dataclass(frozen=True)
class ListedMember:
    """A Member of the 18th Lok Sabha as sansad.in's Member list gives them, sitting or
    former. `mpsno` is sansad.in's lasting number for the Person, the same in every Lok
    Sabha."""

    mpsno: int
    name: str
    party: Party
    state: str
    constituency: str
    lok_sabhas: tuple[int, ...]
    photo_url: str | None
    status: str = SITTING

    @property
    def sitting(self) -> bool:
        return self.status == SITTING


class AttendanceCode(StrEnum):
    """The codes of the Lok Sabha's attendance register, as its legend
    (api_ls/member/attendance-legends) gives them."""

    SIGNED = "S"
    SIGNED_BY_APP = "S*"
    SIGNED_BOTH_WAYS = "S#"
    NOT_SIGNED = "NS"
    PRESENT_BUT_FORGOT_TO_SIGN = "NS@"
    NOT_REQUIRED = "NR"


@dataclass(frozen=True)
class AttendanceEntry:
    """One Member's line in a Sitting's attendance list."""

    mpsno: int
    name: str
    code: AttendanceCode


@dataclass(frozen=True)
class VacantConstituency:
    state: str
    constituency: str


@dataclass(frozen=True)
class Photo:
    media_type: str
    content: bytes


class House(StrEnum):
    """A House of Parliament, as sansad.in writes it. Each House numbers its members
    in its own way: the same number names different people in each."""

    LOK_SABHA = "LS"
    RAJYA_SABHA = "RS"


class Rank(StrEnum):
    """The ranks the Council of Ministers list gives. It does not tell a Minister of State
    (Independent Charge) from a Minister of State; their position history does."""

    PRIME_MINISTER = "Prime Minister"
    CABINET_MINISTER = "Cabinet Minister"
    MINISTER_OF_STATE = "Minister of State"


# Titles sansad.in writes before names. A search may leave them out or add them.
TITLES = frozenset(
    {"shri", "sri", "smt", "shrimati", "dr", "prof", "adv", "ms", "mr", "mrs", "km", "kumari", "thiru", "com"}
)


@dataclass(frozen=True)
class CouncilMinister:
    """A Minister in sansad.in's list of the Council of Ministers, numbered as their own
    House numbers them."""

    house: House
    number: int
    name: str
    rank: Rank
    photo_url: str | None


@dataclass(frozen=True)
class Position:
    """One line of a Person's position history, as the free text sansad.in gives:
    a period such as "09-Jun-2024 - " and a position such as "Union Cabinet
    Minister of Textiles"."""

    period: str
    position: str


@dataclass(frozen=True)
class OfficeHolder:
    """A holder of an Office on one of the Lok Sabha's own pages, with their Lok Sabha
    number. While the Office is vacant, the page lists one holder with no number and
    a remark that says so."""

    number: int | None
    name: str | None
    period: str
    remarks: str | None


@dataclass(frozen=True)
class OfficeHolders:
    present: list[OfficeHolder]
    former: list[OfficeHolder]


class OfficePage(StrEnum):
    """The Lok Sabha's pages for the Offices it elects or recognises, by their address."""

    SPEAKER = "speaker"
    DEPUTY_SPEAKER = "deputy-speaker"
    LEADER_OF_THE_OPPOSITION = "leader-of-opposition"

    @property
    def url(self) -> str:
        return f"{SANSAD}/ls/about/{self.value}"


class QuestionType(StrEnum):
    """A starred Question is answered orally in the House, an unstarred one in writing.
    Each type is numbered on its own within a Session."""

    STARRED = "STARRED"
    UNSTARRED = "UNSTARRED"


@dataclass(frozen=True)
class AskedQuestion:
    """A Question as sansad.in's Questions and answers search gives it: its number within
    its Session and type, the date it was answered, its subject, the Ministry it was put
    to, its askers' names in the order printed (each once), and the official question and
    answer as PDFs in English and Hindi. The names are text only: who asked it is known by
    the Members whose own list of Questions includes it."""

    session: int
    type: QuestionType
    number: int
    answer_date: date
    subject: str
    ministry: str
    askers: tuple[str, ...]
    pdf_url: str | None
    pdf_url_hindi: str | None

    @property
    def key(self) -> tuple[int, QuestionType, int]:
        return self.session, self.type, self.number


# How many Questions to ask for in one page of a Member's list: more than any Member has
# asked in the 18th Lok Sabha so far, so that most lists come in one request.
QUESTIONS_PAGE_SIZE = 1000


class PaperKind(StrEnum):
    """The official papers of a Sitting day that DOGE links to (ADR 0004), each a PDF the
    Lok Sabha Secretariat publishes."""

    LIST_OF_BUSINESS = "list_of_business"
    REVISED_LIST_OF_BUSINESS = "revised_list_of_business"
    SUPPLEMENTARY_LIST_OF_BUSINESS = "supplementary_list_of_business"
    BULLETIN_1 = "bulletin_1"
    BULLETIN_2 = "bulletin_2"
    # The floor version of an hour of the day's debates, or of the full day.
    UNCORRECTED_DEBATE = "uncorrected_debate"


# The `part` of a day's uncorrected debate that covers the whole day, not one hour.
FULL_DAY = "full_day"


@dataclass(frozen=True)
class DayPaper:
    """One of a day's papers: its kind, which one of that kind (`part`: a supplementary
    List of Business's number; a second or later file listed as the day's List of Business
    or revised list, numbered by its place; an uncorrected debate's hour written
    "11:00-12:00" or FULL_DAY; else empty), and the address of the PDF."""

    kind: PaperKind
    part: str
    url: str


# The Lok Sabha's home page on sansad.in. Its page data carries the site's settings for
# each House, among them the address of its live video (Sansad TV 1 for the Lok Sabha).
LOK_SABHA_HOME = f"{SANSAD}/ls"


class BillKind(StrEnum):
    GOVERNMENT = "government"
    PRIVATE_MEMBER = "private_member"


class BillStatus(StrEnum):
    """A Bill's status, in the words sansad.in's Bills list uses."""

    PENDING = "pending"
    PASSED = "passed"
    ASSENTED = "assented"
    WITHDRAWN = "withdrawn"
    NEGATIVED = "negatived"
    REMOVED = "removed"
    LAPSED = "lapsed"
    REPEALED = "repealed"
    PART_DISCUSSED = "part_discussed"


class BillDocument(StrEnum):
    """The official texts and papers a Bill's entry links to, all PDFs on sansad.in."""

    AS_INTRODUCED = "as_introduced"
    AS_PASSED_BY_LOK_SABHA = "as_passed_by_lok_sabha"
    AS_PASSED_BY_RAJYA_SABHA = "as_passed_by_rajya_sabha"
    AS_PASSED_BY_BOTH_HOUSES = "as_passed_by_both_houses"
    ERRATA = "errata"
    COMMITTEE_REPORT = "committee_report"
    GAZETTE = "gazette"
    SYNOPSIS = "synopsis"


@dataclass(frozen=True)
class BillRecord:
    """One entry of sansad.in's Bills list. The list can give one Bill more than once,
    with different statuses (docs/research/parliament-data-sources.md); doge.bills
    makes them one. `number` is as the House writes it: "158" in the Lok Sabha,
    "LIV" in the Rajya Sabha."""

    house: House
    number: str
    year: int
    title: str
    kind: BillKind
    category: str | None
    ministry: str | None
    # The Member who introduced a Private Member's Bill, as the list names them, with
    # their title last: "Shashi Tharoor Dr.". The list names nobody for a Government Bill.
    introduced_by: str | None
    introduced: date
    passed_lok_sabha: date | None
    passed_rajya_sabha: date | None
    assented: date | None
    act_number: str | None
    act_year: int | None
    status: BillStatus
    documents: tuple[tuple[BillDocument, str], ...]


def profile_url(house: House, number: int) -> str:
    """A member's official sansad.in profile, with their position history and their
    contact details (ADR 0004)."""
    if house is House.LOK_SABHA:
        return f"{SANSAD}/ls/members/biography/{number}?from=members"
    return f"{SANSAD}/rs/members/biography/{number}"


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

# The fields of a Sitting's attendance list that DOGE keeps: each Member's number,
# name, code and seat (division) number.
ATTENDANCE_FIELDS = frozenset({"mpsno", "memberName", "attendanceStatus", "division"})

# The fields of the Council of Ministers list that DOGE keeps; its phone numbers and
# email addresses are not among them.
COUNCIL_FIELDS = frozenset({"mpsno", "fullName", "house", "lastLoksabha", "position", "photoUrl"})

# The fields of a position history: the Lok Sabha calls the position "positionHeld",
# the Rajya Sabha "position".
POSITION_FIELDS = frozenset({"period", "positionHeld", "position", "createdAt", "updatedAt"})

# The fields of an Office page's data that DOGE keeps: who held the Office and when,
# but not the holders' email addresses, phone numbers or photos, nor the page's labels.
OFFICE_PAGE_FIELDS = frozenset(
    {"props", "pageProps", "page", "buildId", "present", "former", "mpsno", "name", "officerType", "period", "remarks"}
)

# The fields of a Member's list of Questions that DOGE keeps: what a Question is, who is
# named on it and where its official question and answer are. The answer has fields for
# the question and answer text too, empty so far; they are never kept (ADR 0004).
QUESTION_FIELDS = frozenset(
    {
        "listOfQuestions",
        "totalRecordSize",
        "quesNo",
        "subjects",
        "lokNo",
        "member",
        "ministry",
        "type",
        "date",
        "sessionNo",
        "questionsFilePath",
        "questionsFilePathHindi",
    }
)


# The fields of the Lok Sabha home page's data that DOGE keeps: the settings of each
# assembly sansad.in lists (both Houses, and the state assemblies), which name it, its
# locale, its address, its live video and when that setting last changed. The page's
# other data, such as the Speaker's profile, is not kept.
HOME_PAGE_FIELDS = frozenset(
    {"props", "pageProps", "page", "buildId", "sansad", "id", "attributes", "assembly", "locale", "url"}
    | {"liveStreamingUrl", "updatedAt"}
)

# The live video addresses DOGE embeds: YouTube's player, for one video. Anything else
# in the setting is a change to look at, not something to put in a page.
_EMBED = re.compile(r"https://www\.youtube(?:-nocookie)?\.com/embed/[A-Za-z0-9_-]{6,}(?:\?[^\s\"'<>]*)?")

# The Bills list serves both Houses. sansad.in's own Bills pages send every one of these
# filters, most of them empty, so the client does too.
BILLS = "/api_rs/legislation/getBills"
BILL_FILTERS = (
    "loksabha",
    "sessionNo",
    "billName",
    "house",
    "ministryName",
    "billType",
    "billCategory",
    "billStatus",
    "introductionDateFrom",
    "introductionDateTo",
    "passedInLsDateFrom",
    "passedInLsDateTo",
    "passedInRsDateFrom",
    "passedInRsDateTo",
)
# Bills asked for at a time. The 18th Lok Sabha had 294 entries on 18 Dec 2026.
BILLS_PAGE_SIZE = 500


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

    def debate_dates(self, session: int) -> Fetched[list[date]]:
        """The dates of a Session's debates in the 18th Lok Sabha, as sansad.in lists its
        uncorrected debates. Every Sitting has debates, so these are the days the House
        sat; sansad.in releases each day's debates the next day."""
        params: dict[str, str | int] = {"lsno": LOK_SABHA, "sessionNo": session, "locale": "en"}
        fetched = self._get_json("/api_ls/debate/uncorrected-session-dates", params)
        return Fetched(fetched.url, fetched.fetched_at, _parse_debate_dates(fetched.url, fetched.value))

    def members(self) -> Fetched[list[ListedMember]]:
        """Every Member of the 18th Lok Sabha, sitting or former, as the Member list gives
        them. Asked without `sitting=1`, which the Members page adds to list only the
        sitting ones, it also lists those who died or resigned."""
        params: dict[str, str | int] = {"loksabha": LOK_SABHA, "size": 600, "page": 1, "locale": "en"}
        fetched = self._get_json("/api_ls/member", params, keep=MEMBER_FIELDS)
        return Fetched(fetched.url, fetched.fetched_at, _parse_members(fetched.url, fetched.value))

    def attendance(self, session: int, day: date) -> Fetched[list[AttendanceEntry]]:
        """The attendance list of one Sitting of the 18th Lok Sabha: each Member's code in
        the register. It is empty until the Secretariat publishes it, and for a day the
        House did not sit."""
        params: dict[str, str | int] = {
            "loksabha": LOK_SABHA,
            "session": session,
            "dateOfAttendance": day.strftime("%Y/%m/%d"),
            "locale": "en",
        }
        fetched = self._get_json("/api_ls/member/getMemberAttendanceDateWise", params, keep=ATTENDANCE_FIELDS)
        return Fetched(fetched.url, fetched.fetched_at, _parse_attendance(fetched.url, fetched.value))

    def vacant_constituencies(self) -> Fetched[list[VacantConstituency]]:
        """The 18th Lok Sabha's Constituencies that have no Member at present."""
        params: dict[str, str | int] = {"loksabha": LOK_SABHA, "locale": "en"}
        fetched = self._get_json("/api_ls/member/vacantConstituency", params)
        return Fetched(fetched.url, fetched.fetched_at, _parse_vacant_constituencies(fetched.url, fetched.value))

    def council_of_ministers(self) -> Fetched[list[CouncilMinister]]:
        """The Ministers in the Council of Ministers today, from both Houses."""
        fetched = self._get_json("/api_ls/member/getInCouncilOfMinisters", keep=COUNCIL_FIELDS)
        return Fetched(fetched.url, fetched.fetched_at, _parse_council(fetched.url, fetched.value))

    def positions_held(self, house: House, number: int) -> Fetched[list[Position]]:
        """A Person's position history, as their House publishes it on their profile."""
        params: dict[str, str | int]
        if house is House.LOK_SABHA:
            path, params, field = "/api_ls/member/positionHeld", {"mpCode": number}, "positionHeld"
        else:
            path, params, field = "/api_rs/member/position-held", {"mpCode": number, "locale": "en"}, "position"
        fetched = self._get_json(path, params, keep=POSITION_FIELDS)
        return Fetched(fetched.url, fetched.fetched_at, _parse_positions(fetched.url, fetched.value, field))

    def questions_asked_by(self, mpsno: int, session: int | None = None) -> Fetched[list[AskedQuestion]]:
        """Every Question a Member has asked in the 18th Lok Sabha, alone or jointly, as the
        Questions and answers search lists them by the Member's number (its `memberCode`
        filter, which the search's own Member list fills with `mpNo`); with `session`,
        only those of that Session (its `sessionNumber` filter). A Question is listed once
        it is answered. The list comes in pages; the result is dated by its first."""

        def page(number: int) -> tuple[Fetched[Any], list[AskedQuestion], int]:
            params: dict[str, str | int] = {
                "loksabhaNo": LOK_SABHA,
                **({"sessionNumber": session} if session is not None else {}),
                "memberCode": mpsno,
                "pageNo": number,
                "pageSize": QUESTIONS_PAGE_SIZE,
                "locale": "en",
            }
            fetched = self._get_json("/api_ls/question/qetFilteredQuestionsAns", params, keep=QUESTION_FIELDS)
            return fetched, *_parse_question_page(fetched.url, fetched.value)

        first, questions, total = page(1)
        number = 1
        while len(questions) < total:
            number += 1
            _, listed, _ = page(number)
            if not listed:
                break
            questions += listed
        if len(questions) != total:
            raise ShapeChanged(first.url, f"the list gives {len(questions)} of the {total} Questions it counts")
        if session is not None and (other := next((q for q in questions if q.session != session), None)):
            raise ShapeChanged(first.url, f"the list for Session {session} gives a Question of Session {other.session}")
        return Fetched(first.url, first.fetched_at, questions)

    def office_holders(self, page: OfficePage) -> Fetched[OfficeHolders]:
        """The present and former holders of an Office, from the data of its Lok Sabha page."""
        fetched = self._fetch(page.url, partial(_cut_down_page, keep=OFFICE_PAGE_FIELDS))
        data = _page_data(fetched.value)
        if data is None:
            raise ShapeChanged(page.url, "the page carries no page data")
        return Fetched(page.url, fetched.fetched_at, _parse_office_holders(page.url, data))

    def day_papers(self, day: date) -> Fetched[list[DayPaper]]:
        """The Lok Sabha's Lists of Business (with any revised and supplementary lists) and
        its Bulletins Part I and II for a day, as far as they are published, from the
        calendar of papers on sansad.in's home page."""
        params: dict[str, str | int] = {"month": day.month, "year": day.year, "day": day.day, "locale": "en"}
        fetched = self._get_json("/api_ls/ppHome/DailyCalendar", params)
        return Fetched(fetched.url, fetched.fetched_at, _parse_day_papers(fetched.url, fetched.value, day))

    def uncorrected_debates(self, session: int, day: date) -> Fetched[list[DayPaper]]:
        """A Sitting's uncorrected debates published so far: one PDF per hour of the
        Sitting, and later one for the full day."""
        params: dict[str, str | int] = {
            "lsno": LOK_SABHA,
            "sessionNo": session,
            "debateDate": day.strftime("%d/%m/%Y"),
            "locale": "en",
        }
        fetched = self._get_json("/api_ls/debate/uncorrected-debate-pdfs", params)
        return Fetched(fetched.url, fetched.fetched_at, _parse_uncorrected_debates(fetched.url, fetched.value))

    def live_video(self) -> Fetched[str]:
        """The address of the Lok Sabha's live video (Sansad TV 1), as sansad.in's own
        settings give it and its home page embeds it."""
        fetched = self._fetch(LOK_SABHA_HOME, partial(_cut_down_page, keep=HOME_PAGE_FIELDS))
        data = _page_data(fetched.value)
        if data is None:
            raise ShapeChanged(LOK_SABHA_HOME, "the page carries no page data")
        return Fetched(LOK_SABHA_HOME, fetched.fetched_at, _parse_live_video(LOK_SABHA_HOME, data))

    def lok_sabha_bills(self) -> Fetched[list[BillRecord]]:
        """Every Bill introduced in the 18th Lok Sabha, Government and Private Member's.
        The list leaves out the Bills introduced in the Rajya Sabha."""
        return self._bills({"loksabha": LOK_SABHA})

    def rajya_sabha_bills(self, passed_by: House, since: date) -> Fetched[list[BillRecord]]:
        """The Bills introduced in the Rajya Sabha that `passed_by` passed on or after `since`."""
        field = "passedInLsDateFrom" if passed_by is House.LOK_SABHA else "passedInRsDateFrom"
        return self._bills({"house": "Rajya Sabha", field: since.strftime("%d/%m/%Y")})

    def bill_text(self, url: str) -> Fetched[str | None]:
        """The back cover of a Bill's text, a PDF the Bills list links to: the last page,
        which names the Minister or Member in charge of the Bill, as in "(Shri Amit Shah,
        Minister of Home Affairs and Cooperation)". The Bills list names no Minister (ADR 0007).

        Only the back cover's text is archived, never the PDF (ADR 0004). None when
        the back cover has no text to read, as a scanned text has not."""
        if not url.startswith(SANSAD + "/"):
            raise ShapeChanged(url, "a Bill's text is not on sansad.in")
        fetched = self._fetch(url, _cut_down_bill_text)
        match _json_or_none(fetched.value):
            case {"back_cover": str() | None as back_cover}:
                return Fetched(url, fetched.fetched_at, back_cover)
            case _:
                raise ShapeChanged(url, "the Bill's text is not a PDF")

    def _bills(self, filters: Mapping[str, str | int]) -> Fetched[list[BillRecord]]:
        """Every entry the Bills list gives for these filters, a page at a time."""
        records: list[BillRecord] = []
        first: Fetched[Any] | None = None
        for page in count(1):
            params: dict[str, str | int] = {name: filters.get(name, "") for name in BILL_FILTERS} | {
                "page": page,
                "size": BILLS_PAGE_SIZE,
                "locale": "en",
                "sortOn": "billIntroducedDate",
                "sortBy": "desc",
            }
            fetched = self._get_json(BILLS, params)
            first = first or fetched
            total, entries = _parse_bills_page(fetched.url, fetched.value)
            records += [_parse_bill(fetched.url, entry) for entry in entries]
            if len(records) >= total or not entries:
                break
        if len(records) != total:
            raise ShapeChanged(fetched.url, f"the Bills list is cut short: {len(records)} of {total} entries")
        assert first is not None
        return Fetched(first.url, first.fetched_at, records)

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
        """With `keep`, only those fields keep their values, and an answer that is not
        JSON is archived with no body."""
        # Dates such as 2026/12/03 go as sansad.in's own pages send them, slashes unescaped.
        url = SANSAD + path + (f"?{urlencode(params, safe='/')}" if params else "")
        fetched = self._fetch(url, partial(_cut_down, keep=keep) if keep is not None else None)
        try:
            return Fetched(url, fetched.fetched_at, json.loads(fetched.value))
        except ValueError as e:
            raise ShapeChanged(url, "the answer is not JSON") from e

    def _fetch(self, url: str, cut: Callable[[bytes], bytes] | None = None) -> Fetched[bytes]:
        """Asks for one URL and archives the answer, cut down by `cut` if given."""
        self._pace()
        fetched_at = self.clock.now()
        response = self.transport.get(url)
        if cut is not None:
            response = Response(response.url, response.status, cut(response.body))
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


def _json_or_none(body: bytes) -> Any:
    try:
        return json.loads(body)
    except ValueError:
        return None


def _cut_down_bill_text(body: bytes) -> bytes:
    """A Bill's text cut down to its back cover's text, as JSON: {"back_cover": text},
    with null when the last page has no text. An answer already cut down, as a saved
    one is, stays as it is; one that is not a PDF is archived with no body."""
    if not body.startswith(b"%PDF-"):
        return body if isinstance(_json_or_none(body), dict) else b""
    try:
        text = PdfReader(BytesIO(body)).pages[-1].extract_text()
    except Exception:  # pypdf can fail on a damaged file in many ways; it has no text to read
        text = ""
    return json.dumps({"back_cover": " ".join(text.split()) or None}, ensure_ascii=False).encode()


# The data a Next.js page is rendered from, as the page itself carries it.
_PAGE_DATA = re.compile(rb'<script id="__NEXT_DATA__" type="application/json"[^>]*>(.*?)</script>', re.S)


def _page_data(body: bytes) -> Any:
    """The JSON data a sansad.in page is rendered from, or None if it carries none."""
    match = _PAGE_DATA.search(body)
    try:
        return json.loads(match.group(1)) if match else None
    except ValueError:
        return None


def _cut_down_page(body: bytes, keep: frozenset[str]) -> bytes:
    """A page cut down to its page data, with only the `keep` fields' values: still a
    page, so a saved copy reads like the original. A page with no page data is
    archived with no body."""
    data = _page_data(body)
    if data is None:
        return b""
    text = json.dumps(_withhold(data, keep), ensure_ascii=False).replace("</", "<\\/")
    return f'<script id="__NEXT_DATA__" type="application/json">{text}</script>'.encode()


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
        raise ShapeChanged(url, f"a date is not dd/mm/yyyy: {text!r}") from e


def _parse_period(url: str, text: Any) -> tuple[date, date]:
    """A stated Sitting period, written "dd/mm/yyyy to dd/mm/yyyy"."""
    match text.split(" to ") if isinstance(text, str) else None:
        case [first, last]:
            return _parse_date(url, first), _parse_date(url, last)
        case _:
            raise ShapeChanged(url, f"a Sitting period is not 'dd/mm/yyyy to dd/mm/yyyy': {text!r}")


def _parse_debate_dates(url: str, data: Any) -> list[date]:
    if not isinstance(data, list):
        raise ShapeChanged(url, "expected a list of debate dates")
    try:
        return [date.fromisoformat(text) for text in data]
    except (TypeError, ValueError) as e:
        raise ShapeChanged(url, "a debate date is not yyyy-mm-dd") from e


def _parse_members(url: str, data: Any) -> list[ListedMember]:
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


def _parse_member(url: str, entry: Any) -> ListedMember:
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
    name, party, state, constituency, status = (_tidy(text) for text in (name, party, state, constituency, status))
    if not (name and party and state and constituency and status):
        raise ShapeChanged(url, f"Member {mpsno} has an empty name, Party, state, Constituency or status")
    if last_lok_sabha != LOK_SABHA:
        raise ShapeChanged(url, f"Member {mpsno} is listed as {status!r} in Lok Sabha {last_lok_sabha}")
    lok_sabhas = lok_sabhas.replace(" ", "")
    if not _LOK_SABHAS.fullmatch(lok_sabhas):
        raise ShapeChanged(url, f"Member {mpsno}'s Lok Sabhas are not a list of numbers: {lok_sabhas!r}")
    photo_url = entry.get("imageUrl")
    if photo_url is not None and not isinstance(photo_url, str):
        raise ShapeChanged(url, f"Member {mpsno}'s imageUrl is not text")
    photo_url = (photo_url or "").strip() or None
    return ListedMember(
        mpsno=mpsno,
        name=name,
        party=Party(party, _tidy(party_short)),
        state=state,
        constituency=constituency,
        lok_sabhas=tuple(sorted({int(number) for number in lok_sabhas.split(",")})),
        photo_url=photo_url,
        status=status,
    )


def _parse_attendance(url: str, data: Any) -> list[AttendanceEntry]:
    if not isinstance(data, list):
        raise ShapeChanged(url, "expected a list of Members' attendance")
    entries: dict[int, AttendanceEntry] = {}
    for item in data:
        match item:
            case {"mpsno": int(mpsno), "memberName": str(name), "attendanceStatus": str(code)}:
                pass
            case _:
                raise ShapeChanged(url, f"an attendance entry lacks a field the loader reads: {_brief(item)}")
        code = code.strip()
        if code not in tuple(AttendanceCode):
            raise ShapeChanged(url, f"Member {mpsno} has an attendance code the register's legend does not give: {code!r}")
        entry = AttendanceEntry(mpsno, _tidy(name), AttendanceCode(code))
        if entries.setdefault(mpsno, entry) != entry:
            raise ShapeChanged(url, f"Member {mpsno} is listed twice with different codes")
    return list(entries.values())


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


def _parse_council(url: str, data: Any) -> list[CouncilMinister]:
    if not isinstance(data, list) or not data:
        raise ShapeChanged(url, "expected a list of Ministers")
    ministers: dict[tuple[House, int], CouncilMinister] = {}
    for entry in data:
        match entry:
            case {"mpsno": int(number), "fullName": str(name), "house": str(house), "position": str(rank)}:
                pass
            case _:
                raise ShapeChanged(url, f"a Minister entry lacks a field the loader reads: {_brief(entry)}")
        name, rank = _without_title(_tidy(name)), _tidy(rank)
        if house not in tuple(House):
            raise ShapeChanged(url, f"Minister {number} sits in an unknown House: {house!r}")
        if rank not in tuple(Rank):
            raise ShapeChanged(url, f"Minister {number} has an unknown rank: {rank!r}")
        if not name:
            raise ShapeChanged(url, f"Minister {number} has no name")
        photo_url = entry.get("photoUrl")
        if photo_url is not None and not isinstance(photo_url, str):
            raise ShapeChanged(url, f"Minister {number}'s photoUrl is not text")
        minister = CouncilMinister(House(house), number, name, Rank(rank), (photo_url or "").strip() or None)
        if ministers.setdefault((minister.house, number), minister) != minister:
            raise ShapeChanged(url, f"Minister {house} {number} is listed twice")
    return list(ministers.values())


def _parse_positions(url: str, data: Any, field: str) -> list[Position]:
    if not isinstance(data, list):
        raise ShapeChanged(url, "expected a list of positions held")
    positions = []
    for entry in data:
        if not isinstance(entry, dict) or "period" not in entry or field not in entry:
            raise ShapeChanged(url, f"a position lacks a period or {field}: {_brief(entry)}")
        period, position = entry["period"], entry[field]
        if not isinstance(period, str | None) or not isinstance(position, str | None):
            raise ShapeChanged(url, f"a position's period or {field} is not text: {_brief(entry)}")
        positions.append(Position(period or "", position or ""))
    return positions


def _parse_office_holders(url: str, data: Any) -> OfficeHolders:
    match data:
        case {"props": {"pageProps": {"present": list(present), "former": list(former)}}}:
            return OfficeHolders(
                [_parse_office_holder(url, entry) for entry in present],
                [_parse_office_holder(url, entry) for entry in former],
            )
        case _:
            raise ShapeChanged(url, "the page data lists no present and former holders")


def _parse_office_holder(url: str, entry: Any) -> OfficeHolder:
    match entry:
        case {"mpsno": int() | None as number, "name": str() | None as name, "period": str() | None as period}:
            pass
        case _:
            raise ShapeChanged(url, f"a holder lacks a field the loader reads: {_brief(entry)}")
    remarks = entry.get("remarks")
    if not isinstance(remarks, str | None):
        raise ShapeChanged(url, f"holder {number}'s remarks are not text")
    return OfficeHolder(number, _tidy(name) if name else None, period or "", _tidy(remarks) if remarks else None)


def _parse_question_page(url: str, data: Any) -> tuple[list[AskedQuestion], int]:
    """One page of the Questions and answers search, and how many Questions it counts in all."""
    match data:
        case [{"listOfQuestions": list(entries), "totalRecordSize": int(total)}]:
            return [_parse_question(url, entry) for entry in entries], total
        case _:
            raise ShapeChanged(url, f"expected one listOfQuestions with its totalRecordSize: {_brief(data)}")


def _parse_question(url: str, entry: Any) -> AskedQuestion:
    match entry:
        case {
            "quesNo": int(number),
            "subjects": str(subject),
            "lokNo": str(lok_sabha),
            "member": list(askers),
            "ministry": str(ministry),
            "type": str(kind),
            "date": str(answered),
            "sessionNo": str(session),
        }:
            pass
        case _:
            raise ShapeChanged(url, f"a Question lacks a field the loader reads: {_brief(entry)}")
    who = f"{kind} Question {number}"
    if lok_sabha.strip() != str(LOK_SABHA):
        raise ShapeChanged(url, f"{who} is from Lok Sabha {lok_sabha!r}")
    if kind not in tuple(QuestionType):
        raise ShapeChanged(url, f"{who} has an unknown type")
    if not session.strip().isdigit():
        raise ShapeChanged(url, f"{who}'s sessionNo is not a number: {session!r}")
    try:
        answer_date = datetime.strptime(answered.strip(), "%d.%m.%Y").date()
    except ValueError as e:
        raise ShapeChanged(url, f"{who}'s answer date is not dd.mm.yyyy: {answered!r}") from e
    if not all(isinstance(name, str) and _tidy(name) for name in askers):
        raise ShapeChanged(url, f"{who} names an asker that is not text")
    links = []
    for field in ("questionsFilePath", "questionsFilePathHindi"):
        link = entry.get(field)
        if link is not None and not (isinstance(link, str) and link.startswith(SANSAD + "/")):
            raise ShapeChanged(url, f"{who}'s {field} is not a sansad.in address")
        links.append(link or None)
    if not _tidy(subject) or not _tidy(ministry):
        raise ShapeChanged(url, f"{who} has no subject or Ministry")
    return AskedQuestion(
        session=int(session),
        type=QuestionType(kind),
        number=number,
        answer_date=answer_date,
        subject=_tidy(subject),
        ministry=_tidy(ministry),
        # A Question sometimes prints an asker's name twice; it is one asker, named once.
        askers=tuple(dict.fromkeys(_tidy(name) for name in askers)),
        pdf_url=links[0],
        pdf_url_hindi=links[1],
    )


# The calendar of papers names each List of Business by a type: "N" the list itself, "R"
# the revised list, and "S1", "S2", ... the supplementary lists.
_SUPPLEMENTARY = re.compile(r"S([1-9][0-9]?)")


def _parse_day_papers(url: str, data: Any, day: date) -> list[DayPaper]:
    """A day's Lists of Business and Bulletins from the calendar of papers. Its other
    papers (question lists, the synopsis, papers to be laid) are not read. A paper not
    yet published is listed without an address, or not at all."""
    match data:
        case {
            "listOfBusinessUrls": list() | None as lists,
            "bulletin1Url": dict() | None as bulletin_1,
            "bulletin2Url": dict() | None as bulletin_2,
        }:
            pass
        case _:
            raise ShapeChanged(url, f"expected listOfBusinessUrls, bulletin1Url and bulletin2Url: {_brief(data)}")
    papers: list[DayPaper] = []
    for entry in lists or []:
        match entry:
            case {"type": str(code), "url": str() | None as link}:
                pass
            case _:
                raise ShapeChanged(url, f"a List of Business lacks a type or url: {_brief(entry)}")
        code = code.strip().upper()
        if code == "N":
            kind, part = PaperKind.LIST_OF_BUSINESS, ""
        elif code == "R":
            kind, part = PaperKind.REVISED_LIST_OF_BUSINESS, ""
        elif supplementary := _SUPPLEMENTARY.fullmatch(code):
            kind, part = PaperKind.SUPPLEMENTARY_LIST_OF_BUSINESS, supplementary.group(1)
        else:
            raise ShapeChanged(url, f"a List of Business has a type the loader does not know: {code!r}")
        if not (link and link.strip()):
            continue
        paper = _day_paper(url, day, kind, part, link, entry.get("date"))
        # A day can list more than one file as its List of Business or its revised list
        # (25 Mar 2025 lists two): each after the first is numbered by its place, "2", "3".
        if kind in (PaperKind.LIST_OF_BUSINESS, PaperKind.REVISED_LIST_OF_BUSINESS):
            same = [p for p in papers if p.kind is kind]
            if any(p.url == paper.url for p in same):
                continue
            if same:
                paper = DayPaper(kind, str(len(same) + 1), paper.url)
        papers.append(paper)
    for kind, entry in ((PaperKind.BULLETIN_1, bulletin_1), (PaperKind.BULLETIN_2, bulletin_2)):
        link = entry.get("url") if entry is not None else None
        if link is not None and not isinstance(link, str):
            raise ShapeChanged(url, f"the {kind} url is not text")
        if entry is not None and link and link.strip():
            papers.append(_day_paper(url, day, kind, "", link, entry.get("date")))
    return _unique(url, papers)


def _day_paper(url: str, day: date, kind: PaperKind, part: str, link: str, dated: Any) -> DayPaper:
    """A paper from the calendar of papers, checked to be the day's own and on sansad.in."""
    if dated is not None and _parse_date(url, dated) != day:
        raise ShapeChanged(url, f"the papers of {day} include a {kind} dated {dated!r}")
    return DayPaper(kind, part, _sansad_link(url, link))


def _sansad_link(url: str, link: str) -> str:
    """A paper's address, which DOGE links to: it must be on sansad.in."""
    link = link.strip()
    if not link.startswith(SANSAD + "/"):
        raise ShapeChanged(url, f"a paper's address is not on sansad.in: {link!r}")
    return link


# An uncorrected debate's hour, as its file is named: "11:00AM to 12:00PM".
_DEBATE_HOUR = re.compile(r"(\d{1,2}:\d{2}\s*[AP]M)\s+to\s+(\d{1,2}:\d{2}\s*[AP]M)", re.I)


def _parse_uncorrected_debates(url: str, data: Any) -> list[DayPaper]:
    if not isinstance(data, list):
        raise ShapeChanged(url, "expected a list of uncorrected debates")
    papers = []
    for entry in data:
        match entry:
            case {"fileName": str(name), "fileUrl": str() | None as link}:
                pass
            case _:
                raise ShapeChanged(url, f"an uncorrected debate lacks a fileName or fileUrl: {_brief(entry)}")
        if link and link.strip():
            papers.append(DayPaper(PaperKind.UNCORRECTED_DEBATE, _debate_part(url, name), _sansad_link(url, link)))
    return _unique(url, papers)


def _debate_part(url: str, name: str) -> str:
    """ "Full Day" → FULL_DAY; "12:00PM to 1:00PM" → "12:00-13:00"."""
    name = _tidy(name)
    if name.lower() == "full day":
        return FULL_DAY
    hour = _DEBATE_HOUR.fullmatch(name)
    if hour is None:
        raise ShapeChanged(url, f"an uncorrected debate is neither 'Full Day' nor an hour such as '11:00AM to 12:00PM': {name!r}")
    starts, ends = (datetime.strptime(text.replace(" ", "").upper(), "%I:%M%p").time() for text in hour.groups())
    return f"{starts:%H:%M}-{ends:%H:%M}"


def debate_hour(part: str) -> tuple[clock_time, clock_time]:
    """An uncorrected debate's hour from its `part`: "12:00-13:00" → (12:00, 13:00)."""
    starts, ends = part.split("-")
    return clock_time.fromisoformat(starts), clock_time.fromisoformat(ends)


# A Sitting can run past midnight (30 Nov 2026 sat until 01:00): an hour that starts
# before this time is in the night after the Sitting's day.
NIGHT_ENDS = clock_time(6)


def in_sitting_order(part: str) -> tuple[bool, clock_time]:
    """The sort key that puts a Sitting's hours in the order they came: "00:00-01:00"
    after "23:00-00:00"."""
    starts, _ = debate_hour(part)
    return starts < NIGHT_ENDS, starts


def _unique(url: str, papers: list[DayPaper]) -> list[DayPaper]:
    """The papers, each once: a paper listed twice must be listed the same way."""
    found: dict[tuple[PaperKind, str], DayPaper] = {}
    for paper in papers:
        if found.setdefault((paper.kind, paper.part), paper) != paper:
            what = f"{paper.kind} {paper.part}" if paper.part else paper.kind
            raise ShapeChanged(url, f"two different files are listed as {what}")
    return list(found.values())


def _parse_live_video(url: str, data: Any) -> str:
    """The Lok Sabha's live video from the settings in its home page's data: the English
    entry for the Lok Sabha, as the page itself picks it."""
    match data:
        case {"props": {"pageProps": {"sansad": list(entries)}}}:
            pass
        case _:
            raise ShapeChanged(url, "the page data has no settings for the Houses (props.pageProps.sansad)")
    found = [
        entry["attributes"]
        for entry in entries
        if isinstance(entry, dict)
        and isinstance(entry.get("attributes"), dict)
        and entry["attributes"].get("assembly") == "Lok Sabha"
        and entry["attributes"].get("locale") == "en"
    ]
    if len(found) != 1:
        raise ShapeChanged(url, f"the settings name the Lok Sabha (in English) {len(found)} times, not once")
    link = found[0].get("liveStreamingUrl")
    if not isinstance(link, str) or not _EMBED.fullmatch(link.strip()):
        raise ShapeChanged(url, f"the Lok Sabha's live video is not a YouTube embed: {link!r}")
    return link.strip()


def _parse_bills_page(url: str, data: Any) -> tuple[int, list[Any]]:
    match data:
        case {"_metadata": {"totalElements": int(total)}, "records": list(entries)}:
            return total, entries
        case _:
            raise ShapeChanged(url, f"expected _metadata.totalElements and a records list: {_brief(data)}")


_HOUSES = {"Lok Sabha": House.LOK_SABHA, "Rajya Sabha": House.RAJYA_SABHA}
_BILL_KINDS = {"Government": BillKind.GOVERNMENT, "Private Member": BillKind.PRIVATE_MEMBER}
# "Part-discussed" and its like, by their letters alone.
_BILL_STATUSES = {status.value.replace("_", ""): status for status in BillStatus}
_BILL_DOCUMENTS = {
    "billIntroducedFile": BillDocument.AS_INTRODUCED,
    "billPassedInLSFile": BillDocument.AS_PASSED_BY_LOK_SABHA,
    "billPassedInRSFile": BillDocument.AS_PASSED_BY_RAJYA_SABHA,
    "billPassedInBothHousesFile": BillDocument.AS_PASSED_BY_BOTH_HOUSES,
    "errataFile": BillDocument.ERRATA,
    "reportFile": BillDocument.COMMITTEE_REPORT,
    "billGazettedFile": BillDocument.GAZETTE,
    "billSynopsisFile": BillDocument.SYNOPSIS,
}


def _parse_bill(url: str, entry: Any) -> BillRecord:
    match entry:
        case {
            "billNumber": str(number),
            "billName": str(title),
            "billType": str(kind),
            "billYear": int(year),
            "billIntroducedInHouse": str(house),
            "billIntroducedDate": str(introduced),
            "status": str(status),
        }:
            pass
        case _:
            raise ShapeChanged(url, f"a Bill entry lacks a field the loader reads: {_brief(entry)}")
    number, title = number.strip(), _tidy(title)
    who = f"Bill {number} of {year}"
    if not number or not title:
        raise ShapeChanged(url, f"{who} has no number or no title")
    if house not in _HOUSES or kind not in _BILL_KINDS:
        raise ShapeChanged(url, f"{who} has an unknown House or type: {house!r}, {kind!r}")
    if (known := _BILL_STATUSES.get(re.sub(r"[^a-z]", "", status.lower()))) is None:
        raise ShapeChanged(url, f"{who} has an unknown status: {status!r}")
    act_year = entry.get("actYear")
    if act_year is not None and not isinstance(act_year, int):
        raise ShapeChanged(url, f"{who}'s actYear is not a number")
    return BillRecord(
        house=_HOUSES[house],
        number=number,
        year=year,
        title=title,
        kind=_BILL_KINDS[kind],
        category=_bill_text_or_none(url, entry, "billCategory"),
        ministry=_bill_text_or_none(url, entry, "ministryName"),
        introduced_by=_bill_text_or_none(url, entry, "billIntroducedBy"),
        introduced=_bill_date(url, introduced),
        passed_lok_sabha=_bill_date_or_none(url, entry, "billPassedInLSDate"),
        passed_rajya_sabha=_bill_date_or_none(url, entry, "billPassedInRSDate"),
        assented=_bill_date_or_none(url, entry, "billAssentedDate"),
        act_number=_bill_text_or_none(url, entry, "actNo"),
        act_year=act_year,
        status=known,
        documents=tuple(
            (document, _file_url(url, entry, field)) for field, document in _BILL_DOCUMENTS.items() if entry.get(field)
        ),
    )


def _bill_text_or_none(url: str, entry: dict[str, Any], field: str) -> str | None:
    """A text field of a Bills list entry, tidied; None when empty."""
    value = entry.get(field)
    if value is not None and not isinstance(value, str):
        raise ShapeChanged(url, f"a Bill's {field} is not text: {value!r}")
    return _tidy(value) if value else None


def _bill_date(url: str, text: str) -> date:
    """The Bills list writes most dates "2026-11-30 00:00:00.0", but the assent date
    "12/12/2026" (dd/mm/yyyy)."""
    text = text.strip()
    if "/" in text:
        return _parse_date(url, text)
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M:%S.%f").date()
    except ValueError as e:
        raise ShapeChanged(url, f"a Bill's date is neither 'yyyy-mm-dd 00:00:00.0' nor dd/mm/yyyy: {text!r}") from e


def _bill_date_or_none(url: str, entry: dict[str, Any], field: str) -> date | None:
    text = _bill_text_or_none(url, entry, field)
    return _bill_date(url, text) if text else None


def _file_url(url: str, entry: dict[str, Any], field: str) -> str:
    """A document's address, which sansad.in writes with spaces, sometimes two in a row:
    "…/Asintroduced/as intro11302026123910PM.pdf?source=legislation"."""
    text = entry[field]
    if not isinstance(text, str) or not text.strip().startswith(SANSAD + "/"):
        raise ShapeChanged(url, f"a Bill's {field} is not an address on sansad.in: {text!r}")
    return quote(text.strip(), safe=":/?=&%#~+,;@")


def _without_title(name: str) -> str:
    """ "Smt. Nirmala Sitharaman" → "Nirmala Sitharaman", as the Member list writes names."""
    words = name.split()
    while len(words) > 1 and words[0].rstrip(".").lower() in TITLES:
        words.pop(0)
    return " ".join(words)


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
