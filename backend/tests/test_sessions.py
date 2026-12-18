"""Sessions, Sitting periods and Sittings, from the Lok Sabha's official calendar."""

from __future__ import annotations

import logging

import pytest
from sqlalchemy import Engine

from doge.loader import load_calendar
from tests.conftest import Site, at, saved

CALENDAR = "session-dates-2026-12-18.json"
CALENDAR_URL = "https://sansad.in/api_ls/business/AllLoksabhaAndSessionDates"


def test_lists_every_session_with_its_sitting_periods(engine: Engine) -> None:
    site = Site(engine, saved(CALENDAR))
    clock = at("2026-12-18 09:00")
    load_calendar(engine, site.client(clock))

    sessions = site.get("/sessions", clock)

    assert [s["session"] for s in sessions["sessions"]] == [9, 8, 7, 6, 5, 4, 3, 2, 1]
    by_number = {s["session"]: s for s in sessions["sessions"]}
    # Session 8 was recalled: two Sitting periods, months apart.
    assert by_number[8] == {
        "session": 8,
        "sitting_periods": [
            {"number": 1, "first_date": "2026-07-20", "last_date": "2026-08-13"},
            {"number": 2, "first_date": "2026-11-30", "last_date": "2026-12-03"},
        ],
        "sittings": 23,
        "scheduled": 0,
    }
    # The Budget Session 2025 broke for a Recess.
    assert by_number[4]["sitting_periods"] == [
        {"number": 1, "first_date": "2025-01-31", "last_date": "2025-02-13"},
        {"number": 2, "first_date": "2025-03-10", "last_date": "2025-04-04"},
    ]
    # Session 9 has not begun: its Sitting days are only scheduled.
    assert (by_number[9]["sittings"], by_number[9]["scheduled"]) == (0, 7)
    assert sessions["source"] == {
        "credit": "Lok Sabha Secretariat",
        "url": CALENDAR_URL,
        "fetched_at": "2026-12-18T09:00:00+05:30",
    }


def test_where_a_stated_period_and_the_date_list_disagree_uses_the_dates_and_logs_it(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    site = Site(engine, saved(CALENDAR))
    clock = at("2026-12-18 09:00")

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        load_calendar(engine, site.client(clock))

    # Session 1 is stated as 24 Jun to 2 Jul 2024, but its date list adds 3 Jul.
    by_number = {s["session"]: s for s in site.get("/sessions", clock)["sessions"]}
    assert by_number[1]["sitting_periods"] == [{"number": 1, "first_date": "2024-06-24", "last_date": "2024-07-03"}]
    assert by_number[1]["sittings"] == 8
    assert (
        "Session 1, stated Sitting period 1: 2024-06-24 to 2024-07-02, "
        "but its dates run 2024-06-24 to 2024-07-03; the dates are used"
    ) in caplog.messages


def test_a_session_shows_its_sitting_periods_the_recess_between_them_and_its_sittings(engine: Engine) -> None:
    site = Site(engine, saved(CALENDAR))
    clock = at("2026-12-18 09:00")
    load_calendar(engine, site.client(clock))

    session = site.get("/sessions/4", clock)

    assert (session["session"], session["first_date"], session["last_date"]) == (4, "2025-01-31", "2025-04-04")
    first, second = session["sitting_periods"]
    assert first == {
        "number": 1,
        "first_date": "2025-01-31",
        "last_date": "2025-02-13",
        "sittings": [
            "2025-01-31", "2025-02-01", "2025-02-03", "2025-02-04", "2025-02-06",
            "2025-02-07", "2025-02-10", "2025-02-11", "2025-02-13",
        ],
        "scheduled": [],
    }
    assert (second["first_date"], second["last_date"], len(second["sittings"])) == ("2025-03-10", "2025-04-04", 17)
    assert session["recesses"] == [{"after_sitting_period": 1, "first_date": "2025-02-14", "last_date": "2025-03-09"}]
    assert session["source"]["url"] == CALENDAR_URL


def test_a_recalled_session_shows_the_months_between_its_sitting_periods_as_a_recess(engine: Engine) -> None:
    site = Site(engine, saved(CALENDAR))
    clock = at("2026-12-18 09:00")
    load_calendar(engine, site.client(clock))

    session = site.get("/sessions/8", clock)

    assert [(p["first_date"], p["last_date"]) for p in session["sitting_periods"]] == [
        ("2026-07-20", "2026-08-13"),
        ("2026-11-30", "2026-12-03"),
    ]
    assert session["recesses"] == [{"after_sitting_period": 1, "first_date": "2026-08-14", "last_date": "2026-11-29"}]


def test_a_week_or_more_without_a_sitting_day_inside_a_stated_period_is_a_recess(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    site = Site(engine, saved(CALENDAR))
    clock = at("2026-12-18 09:00")

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        load_calendar(engine, site.client(clock))

    # Session 7 states 28 Jan to 2 Apr 2026 as one Sitting period, but its dates have
    # no Sitting day from 14 Feb to 8 Mar.
    session = site.get("/sessions/7", clock)
    assert [(p["number"], p["first_date"], p["last_date"]) for p in session["sitting_periods"]] == [
        (1, "2026-01-28", "2026-02-13"),
        (2, "2026-03-09", "2026-04-02"),
        (3, "2026-04-16", "2026-04-17"),
    ]
    assert session["recesses"] == [
        {"after_sitting_period": 1, "first_date": "2026-02-14", "last_date": "2026-03-08"},
        {"after_sitting_period": 2, "first_date": "2026-04-03", "last_date": "2026-04-15"},
    ]
    assert (
        "Session 7, stated Sitting period 1: no Sitting day from 2026-02-14 to 2026-03-08; it is shown as a Recess"
    ) in caplog.messages


def test_once_a_session_is_underway_only_the_days_before_today_are_sittings(engine: Engine) -> None:
    site = Site(engine, saved(CALENDAR))
    load_calendar(engine, site.client(at("2026-12-18 09:00")))
    # The calendar cannot tell whether the House has met yet today.
    clock = at("2026-12-22 10:00")

    (period,) = site.get("/sessions/9", clock)["sitting_periods"]

    assert period["sittings"] == ["2026-12-21"]
    assert period["scheduled"] == ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30"]
    site.get("/sittings/2026-12-21", clock)
    site.get("/sittings/2026-12-22", clock, status=404)


def test_a_session_not_in_the_calendar_is_not_found(engine: Engine) -> None:
    site = Site(engine, saved(CALENDAR))
    clock = at("2026-12-18 09:00")
    load_calendar(engine, site.client(clock))

    site.get("/sessions/10", clock, status=404)


def test_a_sitting_shows_its_date_session_and_sitting_period(engine: Engine) -> None:
    site = Site(engine, saved(CALENDAR))
    clock = at("2026-12-18 09:00")
    load_calendar(engine, site.client(clock))

    assert site.get("/sittings/2025-03-10", clock) == {
        "date": "2025-03-10",
        "session": 4,
        "sitting_period": {"number": 2, "first_date": "2025-03-10", "last_date": "2025-04-04"},
        "source": {
            "credit": "Lok Sabha Secretariat",
            "url": CALENDAR_URL,
            "fetched_at": "2026-12-18T09:00:00+05:30",
        },
    }


def test_a_date_only_the_date_list_gives_is_still_a_sitting(engine: Engine) -> None:
    site = Site(engine, saved(CALENDAR))
    clock = at("2026-12-18 09:00")
    load_calendar(engine, site.client(clock))

    sitting = site.get("/sittings/2024-07-03", clock)

    assert (sitting["session"], sitting["sitting_period"]["number"]) == (1, 1)


@pytest.mark.parametrize(
    ("date", "why"),
    [("2025-02-20", "in Session 4's Recess"), ("2026-12-21", "scheduled, not yet held")],
)
def test_a_date_that_is_not_a_sitting_is_not_found(engine: Engine, date: str, why: str) -> None:
    site = Site(engine, saved(CALENDAR))
    clock = at("2026-12-18 09:00")
    load_calendar(engine, site.client(clock))

    site.get(f"/sittings/{date}", clock, status=404)


def test_a_date_listed_twice_is_one_sitting_and_is_logged(engine: Engine, caplog: pytest.LogCaptureFixture) -> None:
    calendar = saved(CALENDAR)
    lok_sabha = next(entry for entry in calendar.body if entry["loksabha"] == 18)
    session = next(s for s in lok_sabha["sessions"] if s["sessionNo"] == 8)
    session["dates"].append("02/12/2026")
    site = Site(engine, calendar)
    clock = at("2026-12-18 09:00")

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        load_calendar(engine, site.client(clock))

    (recall,) = [p for p in site.get("/sessions/8", clock)["sitting_periods"] if p["number"] == 2]
    assert recall["sittings"] == ["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"]
    assert "Session 8 lists 2026-12-02 more than once; it is one Sitting day" in caplog.messages
