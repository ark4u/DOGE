"""Sessions, Sitting periods and Sittings: the official calendar schedules Sitting days,
and each Session's debate dates show the days the House sat."""

from __future__ import annotations

import logging

import pytest
from sqlalchemy import Engine

from doge.loader import load_sessions
from doge.sansad import ShapeChanged
from tests.conftest import CALENDAR, CALENDAR_URL, Site, at, saved, saved_sessions

DEBATES_PAGE = "https://sansad.in/ls/debates/uncorrected"
DEBATES_2 = saved("debate-dates-session-2-2026-12-18.json").body


def test_lists_every_session_with_its_sitting_periods_and_sittings(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    clock = at("2026-12-18 09:00")
    load_sessions(engine, site.client(clock))

    sessions = site.get("/sessions", clock)

    assert [s["session"] for s in sessions["sessions"]] == [9, 8, 7, 6, 5, 4, 3, 2, 1]
    by_number = {s["session"]: s for s in sessions["sessions"]}
    # Session 8 was recalled: two Sitting periods, months apart. Its calendar lists 23
    # Sitting days, but the House did not sit on 2 Dec 2026.
    assert by_number[8] == {
        "session": 8,
        "sitting_periods": [
            {"number": 1, "first_date": "2026-07-20", "last_date": "2026-08-13"},
            {"number": 2, "first_date": "2026-11-30", "last_date": "2026-12-03"},
        ],
        "sittings": 22,
        "scheduled": 0,
    }
    # The Lok Sabha Secretariat counts 7, 15 and 31 Sittings; the calendar lists 8, 16 and 30 days.
    assert [by_number[n]["sittings"] for n in (1, 2, 7)] == [7, 15, 31]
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
    assert sessions["debates_source"] == {
        "credit": "Lok Sabha Secretariat",
        "url": DEBATES_PAGE,
        "fetched_at": "2026-12-18T09:00:00+05:30",
    }


def test_a_sitting_day_missing_from_the_debate_dates_was_not_held_and_is_logged(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    site = Site(engine, *saved_sessions())
    clock = at("2026-12-18 09:00")

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        load_sessions(engine, site.client(clock))

    # Session 1's calendar lists 3 Jul 2024, but the House adjourned sine die on 2 Jul.
    session = site.get("/sessions/1", clock)
    assert (session["first_date"], session["last_date"]) == ("2024-06-24", "2024-07-02")
    (period,) = session["sitting_periods"]
    assert (period["first_date"], period["last_date"], len(period["sittings"])) == ("2024-06-24", "2024-07-02", 7)
    assert session["not_held"] == ["2024-07-03"]
    site.get("/sittings/2024-07-03", clock, status=404)
    assert (
        "Session 1 lists 2024-07-03 as a Sitting day, but the House did not sit by its debates"
    ) in caplog.messages
    # Its stated Sitting period agrees with its Sittings, so that is all that is logged for it.
    assert [m for m in caplog.messages if m.startswith("Session 1")] == [
        "Session 1 lists 2024-07-03 as a Sitting day, but the House did not sit by its debates"
    ]


def test_a_session_shows_its_sitting_periods_the_recess_between_them_and_its_sittings(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    clock = at("2026-12-18 09:00")
    load_sessions(engine, site.client(clock))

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
    assert session["not_held"] == []
    assert session["source"]["url"] == CALENDAR_URL
    assert session["debates_source"]["url"] == DEBATES_PAGE


def test_a_recalled_session_shows_the_months_between_its_sitting_periods_as_a_recess(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    clock = at("2026-12-18 09:00")
    load_sessions(engine, site.client(clock))

    session = site.get("/sessions/8", clock)

    assert [(p["first_date"], p["last_date"]) for p in session["sitting_periods"]] == [
        ("2026-07-20", "2026-08-13"),
        ("2026-11-30", "2026-12-03"),
    ]
    assert session["recesses"] == [{"after_sitting_period": 1, "first_date": "2026-08-14", "last_date": "2026-11-29"}]
    # The House was to sit on 2 Dec 2026 too, but on 1 Dec it adjourned until 3 Dec.
    assert session["sitting_periods"][1]["sittings"] == ["2026-11-30", "2026-12-01", "2026-12-03"]
    assert session["not_held"] == ["2026-12-02"]


def test_a_week_or_more_without_a_sitting_day_inside_a_stated_period_is_a_recess(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    site = Site(engine, *saved_sessions())
    clock = at("2026-12-18 09:00")

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        load_sessions(engine, site.client(clock))

    # Session 7 states 28 Jan to 2 Apr 2026 as one Sitting period, but it has no
    # Sitting day from 14 Feb to 8 Mar.
    session = site.get("/sessions/7", clock)
    assert [(p["number"], p["first_date"], p["last_date"]) for p in session["sitting_periods"]] == [
        (1, "2026-01-28", "2026-02-13"),
        (2, "2026-03-09", "2026-04-02"),
        (3, "2026-04-16", "2026-04-18"),
    ]
    assert session["recesses"] == [
        {"after_sitting_period": 1, "first_date": "2026-02-14", "last_date": "2026-03-08"},
        {"after_sitting_period": 2, "first_date": "2026-04-03", "last_date": "2026-04-15"},
    ]
    assert (
        "Session 7, stated Sitting period 1: no Sitting day from 2026-02-14 to 2026-03-08; it is shown as a Recess"
    ) in caplog.messages


def test_a_sitting_the_calendar_leaves_out_is_still_a_sitting_and_is_logged(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    site = Site(engine, *saved_sessions())
    clock = at("2026-12-18 09:00")

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        load_sessions(engine, site.client(clock))

    # The House sat on Saturday 18 Apr 2026, which Session 7's calendar does not list.
    sitting = site.get("/sittings/2026-04-18", clock)
    assert (sitting["session"], sitting["sitting_period"]) == (
        7,
        {"number": 3, "first_date": "2026-04-16", "last_date": "2026-04-18"},
    )
    assert (
        "Session 7's debates show a Sitting on 2026-04-18, which its calendar does not list"
    ) in caplog.messages


def test_a_sitting_counts_once_its_session_s_debate_dates_show_it(engine: Engine) -> None:
    clock = at("2026-12-22 10:00")
    debates = saved("debate-dates-session-9-2026-12-18.json")
    debates.body[:] = ["2026-12-21"]
    site = Site(engine, debates, *saved_sessions())
    load_sessions(engine, site.client(clock))

    (period,) = site.get("/sessions/9", clock)["sitting_periods"]

    assert period["sittings"] == ["2026-12-21"]
    assert period["scheduled"] == ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30"]
    site.get("/sittings/2026-12-21", clock)
    site.get("/sittings/2026-12-22", clock, status=404)


def test_a_sitting_day_is_not_counted_as_missed_until_its_debates_have_had_a_day_to_appear(engine: Engine) -> None:
    # Each day's debates are released the next day: read on 22 Dec, the dates may not show 21 Dec yet.
    site = Site(engine, *saved_sessions())
    load_sessions(engine, site.client(at("2026-12-22 10:00")))

    session = site.get("/sessions/9", at("2026-12-22 10:00"))
    assert session["sitting_periods"][0]["scheduled"][0] == "2026-12-21"
    assert session["not_held"] == []

    # Read again on 23 Dec, the debate dates show 22 Dec but still not 21 Dec: it was not held.
    debates = saved("debate-dates-session-9-2026-12-18.json")
    debates.body[:] = ["2026-12-22"]
    site.transport.saved = [debates, *saved_sessions()]
    load_sessions(engine, site.client(at("2026-12-23 10:00")))
    session = site.get("/sessions/9", at("2026-12-23 10:00"))
    assert session["not_held"] == ["2026-12-21"]


def test_a_session_not_in_the_calendar_is_not_found(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    clock = at("2026-12-18 09:00")
    load_sessions(engine, site.client(clock))

    site.get("/sessions/10", clock, status=404)


def test_a_sitting_shows_its_date_session_and_sitting_period(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    clock = at("2026-12-18 09:00")
    load_sessions(engine, site.client(clock))

    assert site.get("/sittings/2025-03-10", clock) == {
        "date": "2025-03-10",
        "session": 4,
        "sitting_period": {"number": 2, "first_date": "2025-03-10", "last_date": "2025-04-04"},
        # The calendar places it in its Session; the debate dates show the House sat.
        "source": {
            "credit": "Lok Sabha Secretariat",
            "url": CALENDAR_URL,
            "fetched_at": "2026-12-18T09:00:00+05:30",
        },
        "debates_source": {
            "credit": "Lok Sabha Secretariat",
            "url": DEBATES_PAGE,
            "fetched_at": "2026-12-18T09:00:00+05:30",
        },
        # The Bills are not loaded.
        "bills": [],
        "bills_sources": [],
        # Its attendance list comes with the attendance step, its papers with the papers step
        # and its Questions with the questions step.
        "attendance": None,
        "questions": None,
        "papers": {
            "date": "2025-03-10",
            "papers": [],
            "waiting": ["list_of_business", "bulletin_1", "bulletin_2"],
            "uncorrected_debates": [],
            "uncorrected_full_day": None,
            "source": None,
            "uncorrected_debates_source": None,
            "papers_page": "https://sansad.in/ls",
        },
    }


@pytest.mark.parametrize(
    ("date", "why"),
    [
        ("2025-02-20", "in Session 4's Recess"),
        ("2026-12-02", "scheduled, but the House did not sit"),
        ("2026-12-21", "scheduled, not yet held"),
    ],
)
def test_a_date_that_is_not_a_sitting_is_not_found(engine: Engine, date: str, why: str) -> None:
    site = Site(engine, *saved_sessions())
    clock = at("2026-12-18 09:00")
    load_sessions(engine, site.client(clock))

    site.get(f"/sittings/{date}", clock, status=404)


def test_a_date_listed_twice_is_one_sitting_and_is_logged(engine: Engine, caplog: pytest.LogCaptureFixture) -> None:
    listed_twice = saved(CALENDAR)
    lok_sabha = next(entry for entry in listed_twice.body if entry["loksabha"] == 18)
    session = next(s for s in lok_sabha["sessions"] if s["sessionNo"] == 8)
    session["dates"].append("01/12/2026")
    site = Site(engine, listed_twice, *saved_sessions())
    clock = at("2026-12-18 09:00")

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        load_sessions(engine, site.client(clock))

    (recall,) = [p for p in site.get("/sessions/8", clock)["sitting_periods"] if p["number"] == 2]
    assert recall["sittings"] == ["2026-11-30", "2026-12-01", "2026-12-03"]
    assert "Session 8 lists 2026-12-01 more than once; it is one Sitting day" in caplog.messages


def test_changed_debate_dates_fail_loudly_and_keep_what_is_loaded(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    load_sessions(engine, site.client(at("2026-12-18 09:00")))

    # sansad.in starts answering with objects instead of dates.
    changed = saved("debate-dates-session-8-2026-12-18.json")
    changed.body[:] = [{"date": day} for day in changed.body]
    site.transport.saved = [changed, *saved_sessions()]
    with pytest.raises(ShapeChanged, match="a debate date is not yyyy-mm-dd"):
        load_sessions(engine, site.client(at("2026-12-19 09:00")))

    session = site.get("/sessions/8", at("2026-12-19 09:00"))
    assert (session["not_held"], session["debates_source"]["fetched_at"]) == (
        ["2026-12-02"],
        "2026-12-18T09:00:00+05:30",
    )


@pytest.mark.parametrize(
    ("session", "debate_dates", "why"),
    [
        # A date from another Lok Sabha, as sansad.in's synopsis dates once carried.
        (2, ["2004-08-09", *DEBATES_2], "Session 2's debate dates include 2004-08-09, outside the Session"),
        (1, [], "Session 1's debate dates leave out 8 of its 8 Sitting days"),
    ],
)
def test_debate_dates_that_cannot_be_right_fail_loudly_and_keep_what_is_loaded(
    engine: Engine, session: int, debate_dates: list[str], why: str
) -> None:
    site = Site(engine, *saved_sessions())
    load_sessions(engine, site.client(at("2026-12-18 09:00")))

    changed = saved(f"debate-dates-session-{session}-2026-12-18.json")
    changed.body[:] = debate_dates
    site.transport.saved = [changed, *saved_sessions()]
    with pytest.raises(ShapeChanged, match=why):
        load_sessions(engine, site.client(at("2026-12-19 09:00")))

    assert [s["sittings"] for s in site.get("/sessions", at("2026-12-19 09:00"))["sessions"]][-2:] == [15, 7]
