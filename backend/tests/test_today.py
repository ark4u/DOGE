"""Today, from the Lok Sabha's official calendar of Sitting days."""

from __future__ import annotations

import pytest
from sqlalchemy import Engine

from doge.loader import load_sessions
from doge.sansad import ShapeChanged
from tests.conftest import CALENDAR, CALENDAR_URL, Site, at, saved, saved_sessions


def test_names_the_next_sitting_day_from_the_official_calendar(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    clock = at("2026-12-18 09:00")
    load_sessions(engine, site.client(clock))

    assert site.get("/today", clock) == {
        "date": "2026-12-18",
        "is_sitting_day": False,
        "next_sitting_day": {"date": "2026-12-21", "lok_sabha": 18, "session": 9},
        "source": {
            "credit": "Lok Sabha Secretariat",
            "url": CALENDAR_URL,
            "fetched_at": "2026-12-18T09:00:00+05:30",
        },
    }


def test_on_a_sitting_day_says_so_and_names_the_one_after(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    load_sessions(engine, site.client(at("2026-12-18 09:00")))

    today = site.get("/today", at("2026-12-24 23:59"))

    assert today["date"] == "2026-12-24"
    assert today["is_sitting_day"] is True
    # 25, 26 and 27 December are not Sitting days of Session 9.
    assert today["next_sitting_day"] == {"date": "2026-12-28", "lok_sabha": 18, "session": 9}


def test_after_the_last_scheduled_sitting_day_names_none(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    load_sessions(engine, site.client(at("2026-12-18 09:00")))

    today = site.get("/today", at("2026-12-31 08:00"))

    assert today["is_sitting_day"] is False
    assert today["next_sitting_day"] is None


def test_loading_again_replaces_the_calendar_and_its_date(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    load_sessions(engine, site.client(at("2026-12-18 09:00")))

    # The second fetch finds Session 9 cut to its first four Sittings.
    changed = saved(CALENDAR)
    session_9 = changed.body[-1]["sessions"][-1]
    session_9["dates"] = ["21/12/2026", "22/12/2026", "23/12/2026", "24/12/2026"]
    debates = saved("debate-dates-session-9-2026-12-18.json")
    debates.body[:] = ["2026-12-24", "2026-12-23", "2026-12-22", "2026-12-21"]
    site.transport.saved = [changed, debates, *saved_sessions()]
    load_sessions(engine, site.client(at("2026-12-26 06:00")))

    today = site.get("/today", at("2026-12-26 06:00"))
    assert today["next_sitting_day"] is None
    assert today["source"]["fetched_at"] == "2026-12-26T06:00:00+05:30"


def test_a_changed_answer_fails_loudly_and_keeps_the_calendar_already_loaded(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    load_sessions(engine, site.client(at("2026-12-18 09:00")))

    # sansad.in renames a field the loader relies on.
    changed = saved(CALENDAR)
    for lok_sabha in changed.body:
        for session in lok_sabha["sessions"]:
            session["sittingDates"] = session.pop("dates")
    site.transport.saved = [changed, *saved_sessions()]
    with pytest.raises(ShapeChanged, match="no sessionNo, sessionPeriod or dates list"):
        load_sessions(engine, site.client(at("2026-12-19 09:00")))

    today = site.get("/today", at("2026-12-19 09:00"))
    assert today["next_sitting_day"] == {"date": "2026-12-21", "lok_sabha": 18, "session": 9}
    assert today["source"]["fetched_at"] == "2026-12-18T09:00:00+05:30"


def test_an_answer_without_the_18th_lok_sabha_fails_loudly_and_keeps_the_calendar(engine: Engine) -> None:
    site = Site(engine, *saved_sessions())
    load_sessions(engine, site.client(at("2026-12-18 09:00")))

    changed = saved(CALENDAR)
    changed.body[:] = [lok_sabha for lok_sabha in changed.body if lok_sabha["loksabha"] != 18]
    site.transport.saved = [changed, *saved_sessions()]
    with pytest.raises(ShapeChanged, match="no 18th Lok Sabha"):
        load_sessions(engine, site.client(at("2026-12-19 09:00")))

    today = site.get("/today", at("2026-12-19 09:00"))
    assert today["next_sitting_day"] == {"date": "2026-12-21", "lok_sabha": 18, "session": 9}
