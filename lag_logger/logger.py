"""Record when each Lok Sabha item first appears on sansad.in.

One run asks sansad.in, a few requests in a row, what is published now, and
appends a row to `observations.csv` for every item it has not seen before.
`runs.csv` gets one row per run saying how many requests sansad.in answered.
"""

from __future__ import annotations

import argparse
import csv
import http.client
import json
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Protocol, TypeVar
from urllib.parse import urlencode

IST = timezone(timedelta(hours=5, minutes=30), "IST")

SANSAD = "https://sansad.in"
USER_AGENT = "DOGE-lag-logger/1.0 (+https://github.com/ark4u/DOGE; measures Lok Sabha publishing delays)"


@dataclass(frozen=True)
class Config:
    lok_sabha: int
    session: int
    # Runs outside [window_start, window_end) do nothing unless told to ignore the window.
    window_start: datetime
    window_end: datetime
    # Seconds to wait between two requests.
    delay_seconds: float = 2.0
    # Questions asked for one answer date; a Sitting has about 250.
    question_page_size: int = 500
    # Bills fetched for each of the three most-recent-first orders.
    bills_per_order: int = 25


SESSION_9 = Config(
    lok_sabha=18,
    session=9,
    window_start=datetime(2026, 12, 20, tzinfo=IST),
    window_end=datetime(2027, 1, 1, tzinfo=IST),
)


class FetchError(Exception):
    """sansad.in did not answer a request."""


class Transport(Protocol):
    def get(self, url: str) -> bytes: ...


class HttpTransport:
    """The real transport: one GET at a time, naming the project in its User-Agent."""

    def __init__(self, timeout_seconds: float = 30) -> None:
        self.timeout_seconds = timeout_seconds

    def get(self, url: str) -> bytes:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                body: bytes = response.read()
                return body
        except urllib.error.HTTPError as e:
            raise FetchError(f"HTTP {e.code}") from e
        except urllib.error.URLError as e:
            raise FetchError(f"no answer ({e.reason})") from e
        except (OSError, http.client.HTTPException) as e:  # timeouts, dropped or cut-off connections
            raise FetchError(f"no answer ({type(e).__name__}: {e})") from e


@dataclass(frozen=True)
class Observation:
    kind: str
    item: str
    for_date: date
    source_url: str

    @property
    def key(self) -> tuple[str, str]:
        return (self.kind, self.item)


@dataclass
class RunResult:
    skipped: bool = False
    requests: int = 0
    # Requests that came back as JSON.
    answered: int = 0
    # Answers not shaped as expected: a sign that sansad.in changed, so the run fails.
    unexpected: int = 0
    new_items: int = 0
    failures: list[str] = field(default_factory=list)


# --- The CSV files on the lag-log branch -------------------------------------

OBSERVATION_FIELDS = ["kind", "item", "for_date", "first_seen_ist", "source_url"]
RUN_FIELDS = ["run_at_ist", "trigger", "requests", "answered", "new_items", "failures"]


def ist_stamp(moment: datetime) -> str:
    return moment.astimezone(IST).isoformat(timespec="seconds")


def append_rows(path: Path, header: list[str], rows: Iterable[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new_file = not path.exists()
    with path.open("a", newline="") as f:
        writer = csv.writer(f)
        if is_new_file:
            writer.writerow(header)
        writer.writerows(rows)


def read_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


class LagLog:
    """`observations.csv`: one row per item, written the first time it is seen.
    `runs.csv`: one row per run."""

    def __init__(self, data_dir: Path) -> None:
        self.observations = data_dir / "observations.csv"
        self.runs = data_dir / "runs.csv"

    def run_count(self) -> int:
        return len(read_rows(self.runs))

    def append(self, found: Iterable[Observation], first_seen: datetime) -> int:
        """Write the items not seen before; return how many there were."""
        seen = {(r["kind"], r["item"]) for r in read_rows(self.observations)}
        new: list[Observation] = []
        for o in found:
            if o.key not in seen:
                seen.add(o.key)
                new.append(o)
        stamp = ist_stamp(first_seen)
        append_rows(
            self.observations,
            OBSERVATION_FIELDS,
            ([o.kind, o.item, o.for_date.isoformat(), stamp, o.source_url] for o in new),
        )
        return len(new)

    def record_run(self, at: datetime, trigger: str, result: RunResult) -> None:
        row = [ist_stamp(at), trigger, result.requests, result.answered, result.new_items, "; ".join(result.failures)]
        append_rows(self.runs, RUN_FIELDS, [[str(v) for v in row]])


# --- Asking sansad.in ----------------------------------------------------------

T = TypeVar("T")


class Sansad:
    """Sequential, paced requests; a failed or unexpected response is noted and skipped."""

    def __init__(self, transport: Transport, sleep: Callable[[float], None], delay: float) -> None:
        self.transport = transport
        self.sleep = sleep
        self.delay = delay
        self.result = RunResult()

    def read(self, what: str, parse: Callable[[Any, str], T], path: str, **params: str | int) -> T | None:
        """GET one endpoint and parse its JSON; None if sansad.in did not answer or the answer was unexpected."""
        url = f"{SANSAD}/{path}?{urlencode(params, safe='/')}"
        if self.result.requests:
            self.sleep(self.delay)
        self.result.requests += 1
        try:
            body = json.loads(self.transport.get(url))
        except FetchError as e:
            self.result.failures.append(f"{what}: {e}")
            return None
        except ValueError:
            self.result.failures.append(f"{what}: answer was not JSON")
            return None
        self.result.answered += 1
        try:
            return parse(body, url)
        except (KeyError, IndexError, TypeError, AttributeError, ValueError) as e:
            self.unexpected(what, f"unexpected response shape ({type(e).__name__}: {e})")
            return None

    def unexpected(self, what: str, problem: str) -> None:
        self.result.unexpected += 1
        self.result.failures.append(f"{what}: {problem}")


def parse_date(text: str) -> date:
    text = text.strip()
    if len(text) >= 10 and text[4] == "-":  # "2026-12-01 00:00:00.0"
        return date.fromisoformat(text[:10])
    for fmt in ("%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"unknown date format: {text!r}")


# --- Daily papers ----------------------------------------------------------------

LIST_OF_BUSINESS_KINDS = {
    "N": "list_of_business",
    "R": "revised_list_of_business",
    "S1": "supplementary_list_of_business_1",
    "S2": "supplementary_list_of_business_2",
    "S3": "supplementary_list_of_business_3",
}

# Key in the monthly calendar, key in the daily calendar, kind.
PAPERS = [
    ("bulletin1Dates", "bulletin1Url", "bulletin_1"),
    ("bulletin2Dates", "bulletin2Url", "bulletin_2"),
    ("questionListDates", "questionListUrl", "question_list"),
    ("synopsisDates", "synopsisUrl", "synopsis"),
    ("papersToBeLaidDates", "papersToBeLaidUrl", "papers_to_be_laid"),
]


def list_of_business_kind(code: str) -> str:
    return LIST_OF_BUSINESS_KINDS.get(code, f"list_of_business_{code.lower()}")


def daily_calendar_url(day: date) -> str:
    return f"{SANSAD}/api_ls/ppHome/DailyCalendar?month={day.month}&year={day.year}&day={day.day}&locale=en"


@dataclass
class Month:
    sitting_days: set[date]
    papers: list[Observation]


def parse_month_calendar(monthly: Any, url: str) -> Month:
    """The month's Sitting days, and every paper it lists, linked to its day's calendar."""
    papers = []

    def add(kind: str, dates: Iterable[str]) -> None:
        for text in dates:
            day = parse_date(text)
            papers.append(Observation(kind, day.isoformat(), day, daily_calendar_url(day)))

    for group in monthly["listOfBusinessDates"] or []:
        add(list_of_business_kind(group["type"]), group["dates"] or [])
    for key, _, kind in PAPERS:
        add(kind, (monthly[key] or {}).get("dates") or [])
    return Month({parse_date(d) for d in monthly["sessionDates"] or []}, papers)


def parse_day_calendar(day: date) -> Callable[[Any, str], list[Observation]]:
    def parse(daily: Any, url: str) -> list[Observation]:
        found = []
        for entry in daily["listOfBusinessUrls"] or []:
            if entry.get("url"):
                found.append(Observation(list_of_business_kind(entry["type"]), day.isoformat(), day, entry["url"]))
        for _, key, kind in PAPERS:
            entry = daily[key] or {}
            if entry.get("url"):
                found.append(Observation(kind, day.isoformat(), day, entry["url"]))
        return found

    return parse


# --- Uncorrected debates and Questions ------------------------------------------


def parse_debates(day: date) -> Callable[[Any, str], list[Observation]]:
    """The hourly uncorrected debate PDFs of one Sitting, and its "Full Day" file."""

    def parse(pdfs: Any, url: str) -> list[Observation]:
        return [
            Observation("uncorrected_debate", f"{day} {p['fileName']}", day, p["fileUrl"])
            for p in pdfs
            if p.get("fileUrl")
        ]

    return parse


@dataclass
class QuestionsPage:
    found: list[Observation]
    # Questions on this page, and how many sansad.in says there are for the date.
    listed: int
    total: int


def parse_questions(response: Any, url: str) -> QuestionsPage:
    """Questions listed for one answer date, and those whose answer file is present."""
    page = response[0]
    found = []
    for q in page["listOfQuestions"]:
        item = f"{q['type'].lower()} {q['quesNo']}"
        day = parse_date(q["date"])
        found.append(Observation("question", item, day, url))
        if q.get("questionsFilePath"):
            found.append(Observation("answer_file", item, day, q["questionsFilePath"]))
    return QuestionsPage(found, len(page["listOfQuestions"]), int(page.get("totalRecordSize") or 0))


# --- Bills ---------------------------------------------------------------------------

# Date field, the field holding that stage's text (if any), kind.
BILL_STAGES = [
    ("billIntroducedDate", "billIntroducedFile", "bill_introduced"),
    ("billPassedInLSDate", "billPassedInLSFile", "bill_passed_lok_sabha"),
    ("billPassedInRSDate", "billPassedInRSFile", "bill_passed_rajya_sabha"),
    ("referredToCommitteeDate", None, "bill_referred_to_committee"),
    ("reportPresentedDate", "reportFile", "bill_committee_report"),
    ("billAssentedDate", None, "bill_assented"),
]

# The Bills list sorted by each of these, most recent first, holds every Bill
# that reached a stage lately. The assent date is text, so it does not sort
# by date; assent follows passage, so those Bills are already near the top.
BILL_ORDERS = ["billIntroducedDate", "billPassedInLSDate", "billPassedInRSDate"]

# The Bills list's own filters, sent empty as sansad.in's page sends them.
BILL_FILTERS = [
    "loksabha", "sessionNo", "billName", "house", "ministryName", "billType", "billCategory", "billStatus",
    "introductionDateFrom", "introductionDateTo", "passedInLsDateFrom", "passedInLsDateTo",
    "passedInRsDateFrom", "passedInRsDateTo",
]  # fmt: skip


def parse_bill_stages(since: date) -> Callable[[Any, str], list[Observation]]:
    """Each stage a Bill reached on or after `since`, one item per Bill and stage."""

    def parse(response: Any, url: str) -> list[Observation]:
        found = []
        for bill in response["records"]:
            item = f"{bill['billIntroducedInHouse']} Bill {str(bill['billNumber']).strip()} of {bill['billYear']}"
            for date_field, file_field, kind in BILL_STAGES:
                if not bill.get(date_field):
                    continue
                day = parse_date(bill[date_field])
                if day >= since:
                    found.append(Observation(kind, item, day, (file_field and bill.get(file_field)) or url))
        return found

    return parse


# --- One run -------------------------------------------------------------------------


def run_once(
    transport: Transport,
    clock: Callable[[], datetime],
    data_dir: Path,
    *,
    config: Config = SESSION_9,
    sleep: Callable[[float], None] = time.sleep,
    ignore_window: bool = False,
    trigger: str = "",
) -> RunResult:
    """Ask sansad.in what is published now and record each item not seen before."""
    now = clock()
    if not ignore_window and not config.window_start <= now < config.window_end:
        return RunResult(skipped=True)
    today = now.astimezone(IST).date()
    log = LagLog(data_dir)
    sansad = Sansad(transport, sleep, config.delay_seconds)
    found: list[Observation] = []

    month = sansad.read(
        "monthly calendar",
        parse_month_calendar,
        "api_ls/ppHome/MonthlyCalendar",
        month=today.month,
        year=today.year,
        locale="en",
    ) or Month(set(), [])

    # Today's papers and the next Sitting day's.
    later = sorted(d for d in month.sitting_days if d > today)
    for day in [today] + later[:1]:
        found += (
            sansad.read(
                f"daily calendar {day}",
                parse_day_calendar(day),
                "api_ls/ppHome/DailyCalendar",
                month=day.month,
                year=day.year,
                day=day.day,
                locale="en",
            )
            or []
        )
    # After the daily calendars, so an item they list keeps its PDF link.
    found += month.papers

    # Today, if the House sits, and one earlier Sitting day of the month in
    # turn, since debates and answers can appear days after their Sitting.
    earlier = sorted(d for d in month.sitting_days if d < today)
    days = [today] if today in month.sitting_days else []
    if earlier:
        days.append(earlier[log.run_count() % len(earlier)])
    for day in days:
        found += (
            sansad.read(
                f"uncorrected debates {day}",
                parse_debates(day),
                "api_ls/debate/uncorrected-debate-pdfs",
                lsno=config.lok_sabha,
                sessionNo=config.session,
                debateDate=day.strftime("%d/%m/%Y"),
                locale="en",
            )
            or []
        )
    for day in days:
        page = sansad.read(
            f"questions {day}",
            parse_questions,
            "api_ls/question/qetFilteredQuestionsAns",
            loksabhaNo=config.lok_sabha,
            sessionNumber=config.session,
            pageNo=1,
            pageSize=config.question_page_size,
            locale="en",
            answerdate=day.strftime("%d.%m.%Y"),
        )
        if page:
            found += page.found
            if page.total > page.listed:
                sansad.unexpected(f"questions {day}", f"one page held {page.listed} of {page.total}")

    since = config.window_start.astimezone(IST).date()
    for order in BILL_ORDERS:
        found += (
            sansad.read(
                f"bills by {order}",
                parse_bill_stages(since),
                "api_rs/legislation/getBills",
                **dict.fromkeys(BILL_FILTERS, ""),
                page=1,
                size=config.bills_per_order,
                locale="en",
                sortOn=order,
                sortBy="desc",
            )
            or []
        )

    result = sansad.result
    result.new_items = log.append(found, now)
    log.record_run(now, trigger, result)
    return result


# --- Command line ----------------------------------------------------------------------


def main(
    argv: Sequence[str] | None = None,
    *,
    transport: Transport | None = None,
    clock: Callable[[], datetime] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    parser = argparse.ArgumentParser(prog="python -m lag_logger", description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path, help="where observations.csv and runs.csv live")
    parser.add_argument("--trigger", default="manual", help="what started this run, recorded in runs.csv")
    parser.add_argument("--ignore-window", action="store_true", help="run even outside 20-31 Dec 2026 (IST)")
    args = parser.parse_args(argv)

    result = run_once(
        transport or HttpTransport(),
        clock or (lambda: datetime.now(IST)),
        args.data_dir,
        sleep=sleep,
        ignore_window=args.ignore_window,
        trigger=args.trigger,
    )
    if result.skipped:
        print("Outside the logging window (20-31 Dec 2026 IST); nothing asked.")
        return 0
    print(f"{result.answered} of {result.requests} requests answered; {result.new_items} new items.")
    for failure in result.failures:
        print(f"  {failure}", file=sys.stderr)
    if result.answered == 0:
        print("sansad.in answered none of this run's requests.", file=sys.stderr)
        return 1
    if result.unexpected:
        print("sansad.in answered in an unexpected shape; the logger needs a look.", file=sys.stderr)
        return 1
    return 0
