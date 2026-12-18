"""Test helpers: replayed sansad.in responses, an injected clock, and the CSVs a run leaves."""

from __future__ import annotations

import copy
import csv
import json
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import pytest

from lag_logger import IST, SESSION_9, FetchError

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str) -> Any:
    """A fresh copy of a saved response, safe to edit."""
    return copy.deepcopy(json.loads((FIXTURES / name).read_text()))


def at(text: str) -> datetime:
    """An IST time, written as 'YYYY-MM-DD HH:MM'."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=IST)


def no_wait(seconds: float) -> None:
    pass


# The saved responses were captured on 18 Dec, so the tests open the window then.
CONFIG = replace(SESSION_9, window_start=at("2026-12-18 00:00"), delay_seconds=0)


@dataclass
class Replay:
    """A transport that answers from saved responses.

    Each route is an endpoint path and the query parameters that pick out
    one response; a URL matches when its path ends with the route's path and
    its query holds those parameters. The route added last wins, so a test
    can override one response of a scenario. Unmatched URLs fail like a 404
    and are kept, so a test can assert that no unexpected request was made.
    """

    routes: list[tuple[str, dict[str, str], Any]] = field(default_factory=list)
    requests: list[str] = field(default_factory=list)
    unmatched: list[str] = field(default_factory=list)

    def on(self, path: str, body: Any, **params: str) -> Replay:
        self.routes.append((path, params, body))
        return self

    def get(self, url: str) -> bytes:
        self.requests.append(url)
        parts = urlsplit(url)
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        for path, params, body in reversed(self.routes):
            if parts.path.endswith(path) and all(query.get(k) == v for k, v in params.items()):
                return json.dumps(body).encode()
        self.unmatched.append(url)
        raise FetchError("HTTP 404")


class Refusing:
    """A transport whose every request is refused, as a blocked runner would see."""

    def __init__(self) -> None:
        self.requests: list[str] = []

    def get(self, url: str) -> bytes:
        self.requests.append(url)
        raise FetchError("HTTP 403")


BULLETIN_2_PDF = "https://sansad.in/getFile/dms/fetch/00000000-0000-0000-0000-000000000018?source=dsp2"


def calendar_18_dec(bulletin_2_published: bool) -> Replay:
    """sansad.in on 18 Dec, a day without a Sitting, before or after that day's Bulletin Part II is published."""
    monthly = fixture("monthly-calendar-2026-12.json")
    today = fixture("daily-calendar-2026-12-18.json")
    if bulletin_2_published:
        monthly["bulletin2Dates"]["dates"].insert(0, "18/12/2026")
        today["bulletin2Url"] = {"name": "Bulletin-II", "date": "18/12/2026", "url": BULLETIN_2_PDF, "fileType": "PDF"}
    return (
        Replay()
        .on("api_ls/ppHome/MonthlyCalendar", monthly, month="12", year="2026")
        .on("api_ls/ppHome/DailyCalendar", today, month="12", year="2026", day="18")
        .on("api_ls/ppHome/DailyCalendar", fixture("daily-calendar-2026-12-21.json"), month="12", year="2026", day="21")
        .on("api_rs/legislation/getBills", fixture("bills-by-lok-sabha-passage.json"))
    )


def questions_answered_22_dec(answered: set[int]) -> Any:
    """The saved Session 8 Questions, moved to 22 Dec; only those numbered in `answered` have answer files.

    The saved page was asked for 3 Questions of 250; here it claims to hold them all.
    """
    questions = fixture("questions-2026-08-12.json")
    questions[0]["totalRecordSize"] = len(questions[0]["listOfQuestions"])
    for q in questions[0]["listOfQuestions"]:
        q["date"], q["sessionNo"] = "22.12.2026", "9"
        if q["quesNo"] not in answered:
            for key in ("questionsFilePath", "questionsFilePathHindi", "questionsDocPath", "questionsDocPathHindi"):
                q[key] = None
    return questions


def sitting_22_dec(slices: int, answered: set[int]) -> Replay:
    """sansad.in during the 22 Dec Sitting.

    The debate response is the saved Session 8 one, moved to 22 Dec, with
    only its first `slices` hourly PDFs out; the Questions are as in
    `questions_answered_22_dec`.
    """
    debates = fixture("uncorrected-debate-pdfs-2026-12-01.json")
    hourly = [d for d in debates if d["fileName"] != "Full Day"][:slices]
    return (
        Replay()
        .on("api_ls/ppHome/MonthlyCalendar", fixture("monthly-calendar-2026-12.json"), month="12", year="2026")
        .on("api_ls/ppHome/DailyCalendar", fixture("daily-calendar-2026-12-18.json"), month="12", year="2026")
        .on("api_ls/debate/uncorrected-debate-pdfs", hourly, lsno="18", sessionNo="9", debateDate="22/12/2026")
        .on("api_ls/debate/uncorrected-debate-pdfs", fixture("uncorrected-debate-pdfs-empty.json"), debateDate="21/12/2026")
        .on(
            "api_ls/question/qetFilteredQuestionsAns",
            questions_answered_22_dec(answered),
            loksabhaNo="18",
            sessionNumber="9",
            answerdate="22.12.2026",
        )
        .on("api_ls/question/qetFilteredQuestionsAns", fixture("questions-empty.json"), answerdate="21.12.2026")
        .on("api_rs/legislation/getBills", fixture("bills-by-lok-sabha-passage.json"))
    )


def rows(data_dir: Path, name: str = "observations.csv") -> list[dict[str, str]]:
    with (data_dir / name).open(newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "lag-log"
