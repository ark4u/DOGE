"""Test helpers: a real Postgres, saved sansad.in responses and an injected IST clock.

Tests drive the main seam (ADR 0003, spec #1): saved responses go in through
the source client and the loader, and the read API's JSON comes out.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from testcontainers.community.postgres import PostgresContainer

from doge.api import create_app
from doge.archive import RawArchive
from doge.clock import IST, FixedClock
from doge.loader import load_attendance, load_members, load_offices, load_questions, load_sessions
from doge.migrate import upgrade
from doge.sansad import ReplayTransport, SavedResponse, SourceClient

FIXTURES = Path(__file__).parent / "fixtures"
CALENDAR = "session-dates-2026-12-18.json"
CALENDAR_URL = "https://sansad.in/api_ls/business/AllLoksabhaAndSessionDates"
MEMBERS = "members-2026-12-18.json"
VACANT = "vacant-constituencies-2026-12-18.json"
# A stand-in for Mani A's (5814) official photo.
PHOTO = "photo-5814-stand-in.json"
COUNCIL = "council-of-ministers-2026-12-18.json"
# Every Person's position history the offices step reads, in one file.
POSITIONS = "positions-held-2026-12-18.json"
OFFICE_PAGES = ("speaker-2026-12-18.json", "deputy-speaker-2026-12-18.json", "leader-of-opposition-2026-12-18.json")
# Every Sitting's attendance list, one answer per line, in date order.
ATTENDANCE = "attendance-2026-12-18.json"
# Every Member's list of Questions, one answer per line, by Member number; gzipped.
QUESTIONS = "questions-2026-12-19.json.gz"
# Calendars of papers and lists of uncorrected debates for the days the Today tests watch.
PAPERS = "day-papers-2026-12-19.json"
# The Lok Sabha's home page, whose settings give its live video.
HOME = "lok-sabha-home-2026-12-19.json"
BILLS_LS = "bills-lok-sabha-2026-12-18.json"
# The two Rajya Sabha lists: its Bills passed by the Lok Sabha, and by the Rajya Sabha,
# since the 18th Lok Sabha first sat.
BILLS_RS = "bills-rajya-sabha-2026-12-18.json"
# The back cover of each Government Bill's text as introduced, as the loader archived it.
BILL_TEXTS = "bill-texts-2026-12-18.json"


def debate_dates_url(session: int) -> str:
    return f"https://sansad.in/api_ls/debate/uncorrected-session-dates?lsno=18&sessionNo={session}&locale=en"


def at(text: str) -> FixedClock:
    """A clock stopped at an IST time, written as 'YYYY-MM-DD HH:MM'."""
    return FixedClock(datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=IST))


def saved(name: str) -> SavedResponse:
    """A fresh copy of a saved response, safe to edit in the test that uses it."""
    return SavedResponse.from_json(json.loads((FIXTURES / name).read_text()))


def entry(members: SavedResponse, mpsno: int) -> dict[str, Any]:
    """A Member's entry in the saved Member list."""
    entries: list[dict[str, Any]] = members.body["membersDtoList"]
    return next(e for e in entries if e["mpsno"] == mpsno)


def only(members: SavedResponse, *mpsnos: int) -> SavedResponse:
    """The Member list with only these Members in it."""
    members.body["membersDtoList"] = [entry(members, mpsno) for mpsno in mpsnos]
    members.body["metaDatasDto"]["totalElements"] = len(mpsnos)
    return members


def saved_offices() -> list[SavedResponse]:
    """Fresh copies of the saved answers the offices step reads: the Council of
    Ministers, every position history and the three Office pages."""
    return [saved(COUNCIL), *SavedResponse.from_file(FIXTURES / POSITIONS), *map(saved, OFFICE_PAGES)]


def saved_bills() -> list[SavedResponse]:
    """Fresh copies of the saved answers the bills step reads: the three Bills lists and
    the back covers of the Government Bills' texts."""
    return [saved(BILLS_LS), *SavedResponse.from_file(FIXTURES / BILLS_RS), *SavedResponse.from_file(FIXTURES / BILL_TEXTS)]


def saved_sessions() -> list[SavedResponse]:
    """The saved calendar and, for each of its nine Sessions, its debate dates.
    The first saved response for a URL answers, so a test that edits one puts its
    edited copy in front of these."""
    return [saved(CALENDAR), *(saved(f"debate-dates-session-{n}-2026-12-18.json") for n in range(1, 10))]


def saved_attendance() -> list[SavedResponse]:
    """Fresh copies of every Sitting's saved attendance list."""
    return SavedResponse.from_file(FIXTURES / ATTENDANCE)


def saved_questions() -> list[SavedResponse]:
    """Fresh copies of every Member's saved list of Questions."""
    return SavedResponse.from_file(FIXTURES / QUESTIONS)


def saved_papers() -> list[SavedResponse]:
    """Fresh copies of the saved calendars of papers and lists of uncorrected debates."""
    return SavedResponse.from_file(FIXTURES / PAPERS)


def day_papers_url(day: str) -> str:
    """The calendar of papers for a day, written YYYY-MM-DD."""
    year, month, number = (int(part) for part in day.split("-"))
    return f"https://sansad.in/api_ls/ppHome/DailyCalendar?month={month}&year={year}&day={number}&locale=en"


def uncorrected_debates_url(session: int, day: str) -> str:
    """The list of a Sitting's uncorrected debates, the day written YYYY-MM-DD."""
    year, month, number = day.split("-")
    return (
        f"https://sansad.in/api_ls/debate/uncorrected-debate-pdfs?lsno=18&sessionNo={session}"
        f"&debateDate={number}/{month}/{year}&locale=en"
    )


def saved_answer(url: str) -> SavedResponse:
    """A fresh copy of the saved answer for a calendar of papers or a list of debates."""
    return next(r for r in saved_papers() if r.url == url)


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    with PostgresContainer("postgres:16-alpine", driver="psycopg") as postgres:
        yield postgres.get_connection_url()


def empty_database(database_url: str) -> Engine:
    """The database emptied and brought to the latest migration."""
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    upgrade(database_url)
    return engine


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    """An empty database at the latest migration, for each test."""
    engine = empty_database(database_url)
    yield engine
    engine.dispose()


class Site:
    """sansad.in replayed from saved responses, loaded into Postgres, read through the API."""

    def __init__(self, engine: Engine, *responses: SavedResponse) -> None:
        self.engine = engine
        self.transport = ReplayTransport(responses)

    def client(self, clock: FixedClock) -> SourceClient:
        return SourceClient(self.transport, RawArchive(self.engine), clock, min_interval_seconds=0)

    def get(self, path: str, clock: FixedClock, status: int = 200) -> Any:
        response = TestClient(create_app(self.engine, clock)).get(path)
        assert response.status_code == status, response.text
        return response.json()


# When the saved Member list was fetched, as the tests stop the clock.
FETCHED = at("2026-12-18 10:17")


def loaded(engine: Engine) -> Site:
    """The saved Member list and vacant Constituencies, loaded at FETCHED."""
    site = Site(engine, saved(MEMBERS), saved(VACANT))
    load_members(engine, site.client(FETCHED))
    return site


def names(found: dict[str, Any]) -> list[str]:
    """The Members' names in a search's results."""
    return [c["member"]["name"] for c in found["results"]]


def recorded(engine: Engine, *edited: SavedResponse, questions: bool = False) -> Site:
    """Every saved answer loaded at FETCHED, step by step as the loader runs them: the
    calendar and debate dates, the Member lists, the Offices and every Sitting's
    attendance list, and with `questions` every Member's list of Questions. Edited
    copies of saved answers go in front, so they answer instead."""
    site = Site(
        engine,
        *edited,
        *saved_sessions(),
        saved(MEMBERS),
        saved(VACANT),
        *saved_offices(),
        *saved_attendance(),
        *(saved_questions() if questions else []),
    )
    steps = [load_sessions, load_members, load_offices, load_attendance] + ([load_questions] if questions else [])
    for load in steps:
        load(engine, site.client(FETCHED))
    return site
