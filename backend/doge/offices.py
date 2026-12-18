"""Offices: the dated positions a Person holds (GLOSSARY: Office, Minister, Ministry),
read from the free text sansad.in writes by hand.

A position history says, for example, "09-Jun-2024 - " and "Union Minister of State
(Independent Charge) of the Ministry of Ayush; and Minister of State in the Ministry
of Health and Family Welfare"; the Speaker's page says "26 June 2024 - Present".
These functions read such text into Offices with exact dates. Text they cannot read
exactly is not guessed at: it comes back as a Doubt for the loader to report.

Only Offices held during the 18th Lok Sabha matter (ADR 0001): those still held on
or after its first Sitting. Position histories often leave an old ministerial
Office open ("30 May 2019 onwards") or give only the day it began ("28 Oct. 2012").
Such an Office was over once a later Prime Minister's term began, because each term
brings a new Council of Ministers whose members are appointed afresh: the histories
show it ("30 May 2019 - 9 June 2024 and 9 June 2024 onwards"). That bound decides
only whether an Office reaches the 18th Lok Sabha, never the dates it is shown with.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from doge.slugs import ascii_fold, slugify


class OfficeKind(StrEnum):
    MINISTER = "minister"
    SPEAKER = "speaker"
    DEPUTY_SPEAKER = "deputy_speaker"
    LEADER_OF_THE_OPPOSITION = "leader_of_the_opposition"


class MinisterLevel(StrEnum):
    """A Minister's level. A Minister can hold more than one at once, such as Minister
    of State (Independent Charge) of one Ministry and Minister of State in another:
    each level is an Office of its own, with its own Ministries."""

    PRIME_MINISTER = "prime_minister"
    CABINET_MINISTER = "cabinet_minister"
    MINISTER_OF_STATE_INDEPENDENT_CHARGE = "minister_of_state_independent_charge"
    MINISTER_OF_STATE = "minister_of_state"


@dataclass(frozen=True)
class Ministry:
    slug: str
    name: str


@dataclass(frozen=True)
class Period:
    """The days an Office was held, from first to last; `last` is None while it is held."""

    first: date
    last: date | None


@dataclass(frozen=True)
class Appointment:
    """A Minister's appointment at one level, and the Ministries it is for."""

    level: MinisterLevel
    ministries: tuple[Ministry, ...]


@dataclass(frozen=True)
class MinisterialOffice:
    period: Period
    appointment: Appointment


@dataclass(frozen=True)
class Doubt:
    """Text that may describe an Office held during the 18th Lok Sabha, but whose dates
    cannot be read exactly from it. It is reported, and no Office is made from it."""

    period: str
    position: str
    reason: str


@dataclass(frozen=True)
class Read[T]:
    """What some text gave: the Offices it dates exactly, and the Doubts to report."""

    offices: list[T]
    doubts: list[Doubt]


def ministerial_offices(
    history: Iterable[tuple[str, str]], since: date, terms: Iterable[date] = ()
) -> Read[MinisterialOffice]:
    """The ministerial Offices in a position history, given as (period, position) pairs,
    that were held on or after `since`. `terms` are the first days of Prime Ministers'
    terms: an Office left open that began before one of them was over by then."""
    starts = sorted(set(terms))
    offices: list[MinisterialOffice] = []
    doubts: list[Doubt] = []
    for period_text, position in history:
        found = appointments(position)
        if not found:
            continue
        for span in _spans(period_text) or [_Span(None, None, None)]:
            if span.latest_last is not None and span.latest_last < since:
                continue
            # The first Prime Minister's term to begin after the Office did, which ended it.
            ended_by = next((t for t in starts if span.latest_first and t > span.latest_first), None)
            if span.period and span.period.last is not None and ended_by and ended_by < span.period.last:
                doubts.append(Doubt(period_text, position, "it ends after a later Prime Minister's term began"))
            elif ended_by and ended_by < since:
                continue
            elif span.period is None:
                doubts.append(Doubt(period_text, position, "its dates are not given exactly"))
            elif span.period.last is None and ended_by:
                doubts.append(Doubt(period_text, position, "it is left open, but a later Prime Minister's term began"))
            else:
                for appointment in found:
                    if (office := MinisterialOffice(span.period, appointment)) not in offices:
                        offices.append(office)
    return Read(offices, doubts)


def prime_ministers_terms(history: Iterable[tuple[str, str]]) -> list[date]:
    """The first day of each term as Prime Minister that a position history dates exactly."""
    return sorted(
        {
            span.period.first
            for period, position in history
            if any(p.level is MinisterLevel.PRIME_MINISTER for p in appointments(position))
            for span in _spans(period)
            if span.period
        }
    )


def held_periods(period: str, since: date) -> Read[Period]:
    """The periods in an Office page's text ("26 June 2024 - Present<br>19 June 2019 -
    24 June 2024<br>") that were held on or after `since`."""
    periods: list[Period] = []
    doubts: list[Doubt] = []
    for span in _spans(period) or [_Span(None, None, None)]:
        if span.latest_last is not None and span.latest_last < since:
            continue
        if span.period is None:
            doubts.append(Doubt(period, "", "its dates are not given exactly"))
        elif span.period not in periods:
            periods.append(span.period)
    return Read(periods, doubts)


def period_start(period: str) -> tuple[date, date] | None:
    """The earliest and latest day on which a period in a position history could have
    begun: "23-Nov-2024 - " on 23 Nov 2024, "June 2024" between 1 and 30 June 2024.
    None when its first date cannot be read."""
    parts = [part.strip(" ,.") for part in _NEXT.split(" ".join(re.sub(r"<[^>]*>", " ", period).lower().split()))]
    first = next((part for part in parts if part), None)
    if first is None:
        return None
    return _bounds(_split_to(_OPEN_END.sub("", first).strip())[0])


# --- Positions -------------------------------------------------------------------

_LEVELS: Sequence[tuple[re.Pattern[str], MinisterLevel]] = [
    (re.compile(r"(?:union )?minister of state \(independent charge\)[\s,]*(?:of|in)?\s*(.+)"),
     MinisterLevel.MINISTER_OF_STATE_INDEPENDENT_CHARGE),
    (re.compile(r"(?:union )?minister of state(?:,\s*|\s+(?:of|in)\s+)(.+)"), MinisterLevel.MINISTER_OF_STATE),
    (re.compile(r"(?:union )?(?:cabinet )?minister(?:\s+of\s+|,\s*)(.+)"), MinisterLevel.CABINET_MINISTER),
]  # fmt: skip
_PRIME_MINISTER = re.compile(r"prime minister(?: of india)?(?:\s+and also in-charge of\s*:?\s*(.*))?")
# Between two appointments: a semicolon, or "and" before the next Minister.
_APPOINTMENTS = re.compile(r";|\s+and\s+(?=(?:union\s+)?(?:cabinet\s+)?minister\b)", re.I)
_UNIT = re.compile(r"(?:the\s+)?((?:ministry|department) of .+|.+ office)")
# Words that mark a state government's Office, not the Union's.
_STATE = re.compile(r"\b(?:govt|government of|chief minister|legislative|pwd)\b")


def appointments(position: str) -> list[Appointment]:
    """The Union ministerial levels and Ministries a position names, in the order it
    names them; none if it is not a Union Minister's position. The Prime Minister's
    "also in-charge of" list gives Ministries and departments at the Prime Minister's
    level; its other items ("All important policy issues") are not Ministries."""
    text = " ".join(re.sub(r"<[^>]+>", " ", position).replace("’", "'").split()).strip(" .")
    found: dict[MinisterLevel, list[Ministry]] = {}
    in_charge = False
    for clause in _APPOINTMENTS.split(text):
        clause = re.sub(r"^and\s+", "", clause.strip(" .:,"), flags=re.I)
        lower = clause.lower()
        if not clause or _STATE.search(lower):
            continue
        if match := _PRIME_MINISTER.fullmatch(lower):
            in_charge = match.group(1) is not None
            _add(found.setdefault(MinisterLevel.PRIME_MINISTER, []), _ministry(clause[match.start(1) :] if in_charge else ""))
            continue
        for pattern, level in _LEVELS:
            if match := pattern.fullmatch(lower):
                _add(found.setdefault(level, []), _ministry(clause[match.start(1) :], bare_is_ministry=True))
                in_charge = False
                break
        else:
            if in_charge:
                _add(found[MinisterLevel.PRIME_MINISTER], _ministry(clause))
    return [Appointment(level, tuple(ministries)) for level, ministries in found.items()]


def _ministry(unit: str, bare_is_ministry: bool = False) -> Ministry | None:
    """ "Ministry of Defence", "the Department of Space", "the Prime Minister's Office",
    and after "Minister of", a bare "Textiles"."""
    unit = unit.strip(" .,:;")
    if match := _UNIT.fullmatch(unit.lower()):
        name = unit[match.start(1) :]
        name = name[0].upper() + name[1:]
    elif bare_is_ministry and unit:
        name = f"Ministry of {unit}"
    else:
        return None
    return Ministry(slugify(re.sub(r"^ministry of ", "", name, flags=re.I)), name)


def ministry_key(name: str) -> str:
    """A Ministry's name as the Bills list and the Questions write it ("HOME AFFAIRS",
    "Co-operation", "ATOMIC ENERGY") or as the Offices name it ("Ministry of Home Affairs",
    "Ministry of Cooperation", "Department of Atomic Energy"), reduced to its letters and
    digits, so the same Ministry has the same key however it is written. A name is never
    guessed beyond that: "COMMUNICATION" is not "Communications"."""
    text = re.sub(r"\s*&\s*", " and ", ascii_fold(name).strip())
    text = re.sub(r"^(?:the\s+)?(?:ministry|department)\s+of\s+", "", text)
    return re.sub(r"[^a-z0-9]", "", text)


def _add(ministries: list[Ministry], ministry: Ministry | None) -> None:
    if ministry and ministry.slug not in {m.slug for m in ministries}:
        ministries.append(ministry)


# --- Periods ---------------------------------------------------------------------

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}  # fmt: skip

_DAY = re.compile(r"(\d{1,2})(?:st|nd|rd|th)?[\s-]+([a-z]+)\.?,?[\s-]*(\d{4})")  # "09-Jun-2024", "18th May 2023"
_NUMERIC_DAY = re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})")  # "07/07/2021", dd/mm/yyyy
_MONTH = re.compile(r"([a-z]+)\.?,?\s*(\d{4})")  # "June 2024", "May, 2019"
_YEAR = re.compile(r"(\d{4})")
# A period still held: "onwards", "- Present", or a dash with nothing after it.
_OPEN_END = re.compile(r"\s*(?:[-–]\s*)?(?:onwards|present|till date)\s*$|\s*[-–]\s*$")
# Between two dates: a dash with space on at least one side or just after a year
# ("09-Jun-2024" has dashes too), or "to".
_TO = re.compile(r"\s+[-–]\s*|\s*[-–]\s+|(?<=\d{4})[-–](?=[a-z\d])|\s+to\s+")
# Between two periods: a line break, or a comma or "and" before the next date.
_NEXT = re.compile(r"<br\s*/?>|,?\s+(?:and|&)\s+(?=\d)|,\s*(?=\d{1,2}[\s-][a-z])")


@dataclass(frozen=True)
class _Span:
    """One period as written, read as far as it can be: `period` when its dates are
    exact, and otherwise only the bounds of what it could mean."""

    period: Period | None
    # The latest day it could have begun; None when the text cannot be read at all.
    latest_first: date | None
    # The latest day it could have been held; None while it is held, when only the
    # day it began is given, or when the text cannot be read at all.
    latest_last: date | None


def _spans(text: str) -> list[_Span]:
    spans = []
    text = re.sub(r"<(?!br\b)[^>]*>", " ", text)  # "<body>", "<sup>"
    for part in _NEXT.split(" ".join(text.lower().split())):
        part = part.strip(" ,.")
        if not part:
            continue
        open_ended = bool(_OPEN_END.search(part))
        first_text, last_text = _split_to(_OPEN_END.sub("", part).strip())
        first = _bounds(first_text)
        last = None if open_ended or not last_text else _bounds(last_text)
        if first is None or (last_text and not open_ended and last is None):
            # It began no later than the latest year it names.
            years = [int(year) for year in re.findall(r"\d{4}", part)]
            spans.append(_Span(None, first[1] if first else date(max(years), 12, 31) if years else None, None))
            continue
        exact = first[0] == first[1] and (open_ended or (last is not None and last[0] == last[1]))
        period = Period(first[0], last[0] if last else None) if exact else None
        if period and period.last and period.last < period.first:
            period = None
        spans.append(_Span(period, first[1], last[1] if last else None))
    return spans


def _split_to(part: str) -> tuple[str, str]:
    pieces = _TO.split(part, maxsplit=1)
    return (pieces[0].strip(), pieces[1].strip()) if len(pieces) == 2 else (part, "")


def _day(text: str) -> date | None:
    try:
        if (match := _DAY.fullmatch(text)) and match.group(2) in _MONTHS:
            return date(int(match.group(3)), _MONTHS[match.group(2)], int(match.group(1)))
        if match := _NUMERIC_DAY.fullmatch(text):
            return date(int(match.group(3)), int(match.group(2)), int(match.group(1)))
    except ValueError:
        return None
    return None


def _bounds(text: str) -> tuple[date, date] | None:
    """The first and last day a date could mean: "9 June 2024" is that day, "June 2024"
    is 1 to 30 June 2024, and "2024" the whole year."""
    if day := _day(text):
        return day, day
    if (match := _MONTH.fullmatch(text)) and match.group(1) in _MONTHS:
        first = date(int(match.group(2)), _MONTHS[match.group(1)], 1)
        return first, (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    if match := _YEAR.fullmatch(text):
        return date(int(match.group(1)), 1, 1), date(int(match.group(1)), 12, 31)
    return None
