"""Today: whether the Lok Sabha sits today, from the clock (IST) and the Session data, in
one of four states; and on a Sitting day its live video, papers and uncorrected debates.

The calendar and debate dates were saved on 18 Dec 2026, the calendars of papers and
lists of uncorrected debates on 19 Dec 2026. Tests stop the clock on the day they look at,
loading the papers then, as the refresh would have.
"""

from __future__ import annotations

import logging
from typing import Any

import pytest
from sqlalchemy import Engine

from doge import loader
from doge.loader import load_live_video, load_past_papers, load_papers, load_sessions
from doge.sansad import SavedResponse, ShapeChanged
from tests.conftest import (
    CALENDAR,
    CALENDAR_URL,
    FIXTURES,
    HOME,
    PAPERS,
    Site,
    at,
    day_papers_url,
    saved,
    saved_answer,
    saved_papers,
    saved_sessions,
    uncorrected_debates_url,
)

CREDIT = "Lok Sabha Secretariat"
DEBATES_PAGE = "https://sansad.in/ls/debates/uncorrected"
SANSAD_TV_1 = "https://www.youtube.com/embed/fXlNWqFc6q8"
# When the saved calendar and debate dates are loaded.
LOADED = at("2026-12-18 09:00")
CALENDAR_SOURCE = {"credit": CREDIT, "url": CALENDAR_URL, "fetched_at": "2026-12-18T09:00:00+05:30"}


def calendar_loaded(engine: Engine, *edited: SavedResponse) -> Site:
    """The saved calendar and debate dates loaded at LOADED, with the saved papers and
    home page to answer later steps; edited copies of saved answers go in front."""
    loaded = Site(engine, *edited, *saved_sessions(), *saved_papers(), saved(HOME))
    load_sessions(engine, loaded.client(LOADED))
    return loaded


def nothing_seen(day: str, fetched_at: str | None, debates_fetched_at: str | None = None) -> dict[str, Any]:
    """A day's papers when none has been seen, as last fetched at those times (or never)."""
    return {
        "date": day,
        "papers": [],
        "waiting": ["list_of_business", "bulletin_1", "bulletin_2"],
        "uncorrected_debates": [],
        "uncorrected_full_day": None,
        "source": {"credit": CREDIT, "url": day_papers_url(day), "fetched_at": fetched_at} if fetched_at else None,
        "uncorrected_debates_source": (
            {"credit": CREDIT, "url": DEBATES_PAGE, "fetched_at": debates_fetched_at} if debates_fetched_at else None
        ),
        "papers_page": "https://sansad.in/ls",
    }


def seen(url: str, at: str, **fields: Any) -> dict[str, Any]:
    return {"url": url, "first_seen_at": at, "replaced_at": None, **fields}


def test_on_a_sitting_day_shows_the_live_video_and_the_papers_and_debates_seen_so_far(engine: Engine) -> None:
    # 21 Dec 2026, the first Sitting day of Session 9. On 19 Dec its calendar of papers
    # listed none of the day's papers yet, and it had no uncorrected debates.
    site = calendar_loaded(engine)
    load_live_video(engine, site.client(LOADED))
    load_papers(engine, site.client(at("2026-12-21 09:15")))

    # By 12:20 the List of Business, Bulletin Part II and the first hour's debate are out.
    papers = saved_answer(day_papers_url("2026-12-21"))
    papers.body["listOfBusinessUrls"] = [
        {"type": "N", "url": "https://sansad.in/getFile/dms/fetch/lob?source=dsp2", "date": "21/12/2026"}
    ]
    papers.body["bulletin2Url"] = {"url": "https://sansad.in/getFile/dms/fetch/b2?source=dsp2", "date": "21/12/2026"}
    debates = saved_answer(uncorrected_debates_url(9, "2026-12-21"))
    debates.body[:] = [{"fileName": "11:00AM to 12:00PM", "fileType": "pdf", "fileUrl": "https://sansad.in/getFile/dms/fetch/h11"}]
    site.transport.saved = [papers, debates, *site.transport.saved]
    load_papers(engine, site.client(at("2026-12-21 12:20")))

    assert site.get("/today", at("2026-12-21 12:30")) == {
        "date": "2026-12-21",
        "state": "sitting_day",
        "session": 9,
        "sitting_period": {"number": 1, "first_date": "2026-12-21", "last_date": "2026-12-30"},
        "recess": None,
        "sitting_day": {"number": 1, "of": 7},
        "papers": {
            "date": "2026-12-21",
            "papers": [
                seen("https://sansad.in/getFile/dms/fetch/lob?source=dsp2", "2026-12-21T12:20:00+05:30",
                     kind="list_of_business", number=None),
                seen("https://sansad.in/getFile/dms/fetch/b2?source=dsp2", "2026-12-21T12:20:00+05:30",
                     kind="bulletin_2", number=None),
            ],  # fmt: skip
            "waiting": ["bulletin_1"],
            "uncorrected_debates": [
                seen("https://sansad.in/getFile/dms/fetch/h11", "2026-12-21T12:20:00+05:30", starts="11:00:00", ends="12:00:00")
            ],
            "uncorrected_full_day": None,
            "source": {"credit": CREDIT, "url": day_papers_url("2026-12-21"), "fetched_at": "2026-12-21T12:20:00+05:30"},
            "uncorrected_debates_source": {
                "credit": CREDIT,
                "url": DEBATES_PAGE,
                "fetched_at": "2026-12-21T12:20:00+05:30",
            },
            "papers_page": "https://sansad.in/ls",
        },
        # Read from sansad.in's own settings, not written here.
        "live_video": {
            "url": SANSAD_TV_1,
            "source": {"credit": CREDIT, "url": "https://sansad.in/ls", "fetched_at": "2026-12-18T09:00:00+05:30"},
        },
        "next_sitting": {
            "date": "2026-12-22",
            "session": 9,
            "days_away": 1,
            "papers": nothing_seen("2026-12-22", "2026-12-21T12:20:00+05:30"),
        },
        "next_session": None,
        "source": CALENDAR_SOURCE,
    }


def test_a_day_within_a_sitting_period_without_a_sitting_names_the_next_one(engine: Engine) -> None:
    site = calendar_loaded(engine)

    today = site.get("/today", at("2026-12-26 10:00"))

    # Session 9 sits 21-24 and 28-30 Dec: 26 Dec is a Saturday within its Sitting period.
    assert today == {
        "date": "2026-12-26",
        "state": "no_sitting",
        "session": 9,
        "sitting_period": {"number": 1, "first_date": "2026-12-21", "last_date": "2026-12-30"},
        "recess": None,
        "sitting_day": None,
        "papers": None,
        "live_video": None,
        "next_sitting": {
            "date": "2026-12-28",
            "session": 9,
            "days_away": 2,
            # The papers step has not read its papers yet.
            "papers": nothing_seen("2026-12-28", None),
        },
        "next_session": None,
        "source": CALENDAR_SOURCE,
    }


def test_today_goes_by_the_calendar_even_on_a_sitting_day_the_house_turned_out_not_to_sit(engine: Engine) -> None:
    # Session 8's calendar lists 2 Dec 2026, the 22nd of its 23 days. The House did not
    # sit that day: Bulletin Part II of 1 Dec said so, and no List of Business or Bulletin Part I
    # came out.
    site = calendar_loaded(engine)
    load_papers(engine, site.client(at("2026-12-02 09:00")))

    today = site.get("/today", at("2026-12-02 09:00"))

    assert (today["state"], today["session"], today["sitting_day"]) == ("sitting_day", 8, {"number": 22, "of": 23})
    assert [p["kind"] for p in today["papers"]["papers"]] == ["bulletin_2"]
    assert today["papers"]["waiting"] == ["list_of_business", "bulletin_1"]
    next_sitting = today["next_sitting"]
    assert (next_sitting["date"], next_sitting["days_away"]) == ("2026-12-03", 1)
    assert [p["kind"] for p in next_sitting["papers"]["papers"]] == ["list_of_business", "bulletin_1", "bulletin_2"]
    assert next_sitting["papers"]["papers"][0] == seen(
        "https://sansad.in/getFile/dms/fetch/face35de-6271-45d2-af6d-b1ff586bf55e?source=dsp2",
        "2026-12-02T09:00:00+05:30",
        kind="list_of_business",
        number=None,
    )


def test_in_a_recess_names_the_first_sitting_after_it_with_its_papers(engine: Engine) -> None:
    # The Budget Session 2025 broke for a Recess between 13 Feb and 10 Mar 2025.
    site = calendar_loaded(engine)
    load_papers(engine, site.client(at("2025-03-07 10:00")))

    today = site.get("/today", at("2025-03-07 10:00"))

    assert {key: today[key] for key in ("state", "session", "sitting_period", "recess", "papers")} == {
        "state": "recess",
        "session": 4,
        "sitting_period": None,
        "recess": {"after_sitting_period": 1, "first_date": "2025-02-14", "last_date": "2025-03-09"},
        "papers": None,
    }
    next_sitting = today["next_sitting"]
    assert (next_sitting["date"], next_sitting["session"], next_sitting["days_away"]) == ("2025-03-10", 4, 3)
    assert [p["kind"] for p in next_sitting["papers"]["papers"]] == ["list_of_business", "bulletin_1", "bulletin_2"]
    assert today["next_session"] is None


def test_outside_any_session_names_the_next_session_once_announced(engine: Engine) -> None:
    site = calendar_loaded(engine)
    load_papers(engine, site.client(LOADED))

    today = site.get("/today", LOADED)

    # Session 8 ended on 3 Dec 2026; Session 9 is announced for 21-30 Dec.
    assert today == {
        "date": "2026-12-18",
        "state": "outside_session",
        "session": None,
        "sitting_period": None,
        "recess": None,
        "sitting_day": None,
        "papers": None,
        "live_video": None,
        "next_sitting": {
            "date": "2026-12-21",
            "session": 9,
            "days_away": 3,
            "papers": nothing_seen("2026-12-21", "2026-12-18T09:00:00+05:30"),
        },
        "next_session": {"session": 9, "first_date": "2026-12-21", "last_date": "2026-12-30"},
        "source": CALENDAR_SOURCE,
    }

    # After Session 9, no later Session is announced yet.
    after = site.get("/today", at("2026-12-31 08:00"))
    assert (after["state"], after["next_sitting"], after["next_session"]) == ("outside_session", None, None)


def test_the_sitting_page_lists_the_same_papers_and_debates(engine: Engine) -> None:
    # Read that evening, as the refresh every 15 minutes would have.
    site = calendar_loaded(engine)
    load_papers(engine, site.client(at("2026-12-01 21:00")))

    sitting = site.get("/sittings/2026-12-01", LOADED)
    papers = sitting["papers"]

    assert [(p["kind"], p["number"]) for p in papers["papers"]] == [
        ("list_of_business", None),
        ("revised_list_of_business", None),
        ("supplementary_list_of_business", 1),
        ("bulletin_1", None),
        ("bulletin_2", None),
    ]
    assert [(d["starts"], d["ends"]) for d in papers["uncorrected_debates"]] == [
        ("11:00:00", "12:00:00"), ("12:00:00", "13:00:00"), ("13:00:00", "14:00:00"), ("14:00:00", "15:00:00"),
        ("15:00:00", "16:00:00"), ("16:00:00", "17:00:00"), ("17:00:00", "18:00:00"), ("18:00:00", "19:00:00"),
        ("19:00:00", "20:00:00"),
    ]  # fmt: skip
    assert papers["uncorrected_full_day"] == seen(
        "https://sansad.in/getFile/dms/fetch/6661ce17-849a-4ba1-981f-e8c70917958a?source=dsp2",
        "2026-12-01T21:00:00+05:30",
    )
    # The page shows what Today showed for that day.
    assert papers == site.get("/today", at("2026-12-01 21:00"))["papers"]
    assert papers["source"] == {
        "credit": CREDIT,
        "url": day_papers_url("2026-12-01"),
        "fetched_at": "2026-12-01T21:00:00+05:30",
    }


def test_papers_found_on_the_first_read_after_their_day_show_no_first_seen_time(engine: Engine) -> None:
    # The first read of 30 Nov comes on 1 Dec: its papers may have been out for a day or
    # more, so the time they were first seen says nothing about when they came out.
    site = calendar_loaded(engine)
    load_papers(engine, site.client(at("2026-12-01 21:00")))

    # By the next morning the Secretariat has added a supplementary list for 30 Nov.
    papers = saved_answer(day_papers_url("2026-11-30"))
    papers.body["listOfBusinessUrls"].append(
        {"type": "S1", "url": "https://sansad.in/getFile/dms/fetch/s1-30-nov", "date": "30/11/2026"}
    )
    site.transport.saved = [papers, *site.transport.saved]
    load_papers(engine, site.client(at("2026-12-02 09:00")))

    listed = site.get("/sittings/2026-11-30", LOADED)["papers"]
    assert [(p["kind"], p["first_seen_at"]) for p in listed["papers"]] == [
        ("list_of_business", None),
        ("revised_list_of_business", None),
        # It came out between two reads, so its first-seen time is shown.
        ("supplementary_list_of_business", "2026-12-02T09:00:00+05:30"),
        ("bulletin_1", None),
        ("bulletin_2", None),
    ]
    assert {d["first_seen_at"] for d in listed["uncorrected_debates"]} == {None}
    # 1 Dec was first read that evening, so its papers keep their time.
    assert site.get("/sittings/2026-12-01", LOADED)["papers"]["papers"][0]["first_seen_at"] == (
        "2026-12-01T21:00:00+05:30"
    )


def session_8_end_only() -> list[SavedResponse]:
    """The calendar and Session 8's debate dates cut to Session 8's last Sitting period
    (30 Nov to 3 Dec 2026), then Session 9: the Sittings whose papers are saved."""
    calendar = saved(CALENDAR)
    (lok_sabha,) = [entry for entry in calendar.body if entry["loksabha"] == 18]
    sessions = {session["sessionNo"]: session for session in lok_sabha["sessions"]}
    sessions[8].update(sessionPeriod=["30/11/2026 to 03/12/2026"], dates=["30/11/2026", "01/12/2026", "02/12/2026", "03/12/2026"])
    lok_sabha["sessions"] = [sessions[8], sessions[9]]
    debates = saved("debate-dates-session-8-2026-12-18.json")
    debates.body[:] = ["2026-12-03", "2026-12-01", "2026-11-30"]
    return [calendar, debates]


def test_the_back_fill_reads_each_past_sitting_once_and_shows_no_first_seen_time(engine: Engine) -> None:
    site = calendar_loaded(engine, *session_8_end_only())

    assert load_past_papers(engine, site.client(LOADED)) == 39

    papers = site.get("/sittings/2026-12-03", LOADED)["papers"]
    assert [(p["kind"], p["first_seen_at"]) for p in papers["papers"]] == [
        ("list_of_business", None),
        ("bulletin_1", None),
        ("bulletin_2", None),
    ]
    assert [(d["starts"], d["first_seen_at"]) for d in papers["uncorrected_debates"]] == [("16:00:00", None)]
    assert papers["uncorrected_full_day"]["first_seen_at"] is None
    # 30 Nov 2026 sat past midnight: its last hours come after 23:00.
    hours = site.get("/sittings/2026-11-30", LOADED)["papers"]["uncorrected_debates"]
    assert [d["starts"] for d in hours][-3:] == ["22:00:00", "23:00:00", "00:00:00"]
    assert papers["source"] == {"credit": CREDIT, "url": day_papers_url("2026-12-03"), "fetched_at": "2026-12-18T09:00:00+05:30"}
    # Each past Sitting is read once.
    assert load_past_papers(engine, site.client(at("2026-12-19 09:00"))) == 0
    assert site.get("/sittings/2026-12-03", LOADED)["papers"]["source"]["fetched_at"] == "2026-12-18T09:00:00+05:30"


def test_a_past_sitting_that_cannot_be_read_does_not_hold_back_the_others(engine: Engine) -> None:
    unavailable = SavedResponse(uncorrected_debates_url(8, "2026-12-01"), LOADED.now(), 503, body=None)
    site = calendar_loaded(engine, unavailable, *session_8_end_only())

    with pytest.raises(ExceptionGroup, match="the papers of 1 of 3 past Sittings could not be read") as failed:
        load_past_papers(engine, site.client(LOADED))
    assert [str(e) for e in failed.value.exceptions] == [f"HTTP 503: {uncorrected_debates_url(8, '2026-12-01')}"]
    assert site.get("/sittings/2026-11-30", LOADED)["papers"]["source"] is not None
    assert site.get("/sittings/2026-12-01", LOADED)["papers"]["source"] is None

    # The next run reads only the day that failed.
    site.transport.saved = site.transport.saved[1:]
    assert load_past_papers(engine, site.client(at("2026-12-19 09:00"))) == 15
    assert site.get("/sittings/2026-12-01", LOADED)["papers"]["source"]["fetched_at"] == "2026-12-19T09:00:00+05:30"


def test_a_paper_keeps_its_first_seen_time_when_its_file_is_replaced_or_no_longer_listed(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    site = calendar_loaded(engine)
    load_papers(engine, site.client(at("2026-12-01 21:00")))

    # The next morning the revised List of Business of 1 Dec has a new file, and its
    # supplementary list and the 11:00 hour's debate are no longer listed.
    papers = saved_answer(day_papers_url("2026-12-01"))
    papers.body["listOfBusinessUrls"][1]["url"] = "https://sansad.in/getFile/dms/fetch/revised-again"
    del papers.body["listOfBusinessUrls"][2]
    debates = saved_answer(uncorrected_debates_url(8, "2026-12-01"))
    del debates.body[1]
    site.transport.saved = [papers, debates, *site.transport.saved]
    with caplog.at_level(logging.INFO, logger="doge.loader"):
        load_papers(engine, site.client(at("2026-12-02 09:00")))

    listed = site.get("/sittings/2026-12-01", LOADED)["papers"]
    revised = listed["papers"][1]
    assert revised == {
        "url": "https://sansad.in/getFile/dms/fetch/revised-again",
        "first_seen_at": "2026-12-01T21:00:00+05:30",
        "replaced_at": "2026-12-02T09:00:00+05:30",
        "kind": "revised_list_of_business",
        "number": None,
    }
    assert [p["kind"] for p in listed["papers"]].count("supplementary_list_of_business") == 1
    assert listed["uncorrected_debates"][0]["starts"] == "11:00:00"
    assert listed["source"]["fetched_at"] == "2026-12-02T09:00:00+05:30"
    assert [m for m in caplog.messages if "2026-12-01" in m] == [
        "The revised_list_of_business of 2026-12-01 was replaced: "
        "https://sansad.in/getFile/dms/fetch/49f7b698-b1fb-4fe2-ab0b-2fcd8d1f8b8f?source=dsp2 is now "
        "https://sansad.in/getFile/dms/fetch/revised-again",
        "The papers of 2026-12-01 no longer list the supplementary_list_of_business 1 first seen at "
        "2026-12-01 21:00:00+05:30; it is kept",
        "The papers of 2026-12-01 no longer list the uncorrected_debate 11:00-12:00 first seen at "
        "2026-12-01 21:00:00+05:30; it is kept",
    ]


def test_a_second_file_listed_as_the_list_of_business_is_kept_and_numbered(engine: Engine) -> None:
    # 25 Mar 2025 lists two different files as its List of Business; a file listed twice
    # is one paper.
    site = calendar_loaded(engine)
    papers = saved_answer(day_papers_url("2026-12-01"))
    lists = papers.body["listOfBusinessUrls"]
    lists[1:1] = [
        {"type": "N", "url": "https://sansad.in/getFile/dms/fetch/second-list", "date": "01/12/2026"},
        dict(lists[0]),
    ]
    site.transport.saved = [papers, *site.transport.saved]
    load_papers(engine, site.client(at("2026-12-01 21:00")))

    listed = site.get("/sittings/2026-12-01", LOADED)["papers"]["papers"]
    assert [(p["kind"], p["number"]) for p in listed][:3] == [
        ("list_of_business", None),
        ("list_of_business", 2),
        ("revised_list_of_business", None),
    ]
    assert listed[1]["url"] == "https://sansad.in/getFile/dms/fetch/second-list"


@pytest.mark.parametrize(
    ("edit", "reason"),
    [
        (lambda body: body["listOfBusinessUrls"][0].update(type="X"), "a type the loader does not know: 'X'"),
        (lambda body: body["listOfBusinessUrls"][0].update(date="02/12/2026"), "include a list_of_business dated"),
        (lambda body: body["bulletin1Url"].update(url="https://example.com/b1.pdf"), "not on sansad.in"),
        (lambda body: body.pop("bulletin2Url"), "expected listOfBusinessUrls, bulletin1Url and bulletin2Url"),
    ],
)
def test_a_changed_calendar_of_papers_fails_loudly_and_keeps_the_papers_already_loaded(
    engine: Engine, edit: Any, reason: str
) -> None:
    site = calendar_loaded(engine)
    load_papers(engine, site.client(at("2026-12-02 09:00")))

    changed = saved_answer(day_papers_url("2026-12-01"))
    edit(changed.body)
    site.transport.saved = [changed, *site.transport.saved]
    with pytest.raises(ShapeChanged, match=reason):
        load_papers(engine, site.client(at("2026-12-02 09:15")))

    papers = site.get("/sittings/2026-12-01", LOADED)["papers"]
    assert len(papers["papers"]) == 5
    assert papers["source"]["fetched_at"] == "2026-12-02T09:00:00+05:30"


def test_an_uncorrected_debate_named_neither_by_hour_nor_full_day_fails_loudly(engine: Engine) -> None:
    site = calendar_loaded(engine)
    changed = saved_answer(uncorrected_debates_url(8, "2026-12-01"))
    changed.body[1]["fileName"] = "Morning"
    site.transport.saved = [changed, *site.transport.saved]

    with pytest.raises(ShapeChanged, match="neither 'Full Day' nor an hour"):
        load_papers(engine, site.client(at("2026-12-02 09:00")))

    assert site.get("/sittings/2026-12-01", LOADED)["papers"] == nothing_seen("2026-12-01", None)


def test_a_live_video_that_is_not_a_youtube_embed_fails_loudly_and_keeps_the_one_loaded(engine: Engine) -> None:
    site = calendar_loaded(engine)
    load_live_video(engine, site.client(LOADED))

    home = saved(HOME)
    assert home.content is not None
    changed = SavedResponse(
        home.url, home.fetched_at, home.status, content=home.content.replace(SANSAD_TV_1.encode(), b"https://example.com/live")
    )
    site.transport.saved = [changed, *site.transport.saved]
    with pytest.raises(ShapeChanged, match="not a YouTube embed: 'https://example.com/live'"):
        load_live_video(engine, site.client(at("2026-12-19 06:00")))

    assert site.get("/today", at("2026-12-21 11:00"))["live_video"]["url"] == SANSAD_TV_1


def test_the_frequent_refresh_loads_papers_only_on_sitting_days(
    engine: Engine, database_url: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    site = calendar_loaded(engine)
    monkeypatch.setenv("DATABASE_URL", database_url)
    replay = ["--replay", str(FIXTURES / PAPERS)]

    monkeypatch.setenv("DOGE_FIXED_NOW", "2026-12-26T10:00:00+05:30")
    loader.main(["--sitting-days-only", "papers", *replay])
    assert capsys.readouterr().out == "2026-12-26 is not a Sitting day by the loaded calendar, so nothing was loaded.\n"

    monkeypatch.setenv("DOGE_FIXED_NOW", "2026-12-21T09:15:00+05:30")
    loader.main(["--sitting-days-only", "papers", *replay])
    assert capsys.readouterr().out == "Loaded 0 day papers and uncorrected debates seen for the first time.\n"
    papers = site.get("/today", at("2026-12-21 09:30"))["papers"]
    assert papers == nothing_seen("2026-12-21", "2026-12-21T09:15:00+05:30", "2026-12-21T09:15:00+05:30")


def test_loading_again_replaces_the_calendar_and_its_date(engine: Engine) -> None:
    site = calendar_loaded(engine)

    # The second fetch finds Session 9 cut to its first four Sittings.
    changed = saved(CALENDAR)
    session_9 = changed.body[-1]["sessions"][-1]
    session_9["dates"] = ["21/12/2026", "22/12/2026", "23/12/2026", "24/12/2026"]
    debates = saved("debate-dates-session-9-2026-12-18.json")
    debates.body[:] = ["2026-12-24", "2026-12-23", "2026-12-22", "2026-12-21"]
    site.transport.saved = [changed, debates, *saved_sessions()]
    load_sessions(engine, site.client(at("2026-12-26 06:00")))

    today = site.get("/today", at("2026-12-26 06:00"))
    assert (today["state"], today["next_sitting"]) == ("outside_session", None)
    assert today["source"]["fetched_at"] == "2026-12-26T06:00:00+05:30"


def test_a_changed_answer_fails_loudly_and_keeps_the_calendar_already_loaded(engine: Engine) -> None:
    site = calendar_loaded(engine)

    # sansad.in renames a field the loader relies on.
    changed = saved(CALENDAR)
    for lok_sabha in changed.body:
        for session in lok_sabha["sessions"]:
            session["sittingDates"] = session.pop("dates")
    site.transport.saved = [changed, *saved_sessions()]
    with pytest.raises(ShapeChanged, match="no sessionNo, sessionPeriod or dates list"):
        load_sessions(engine, site.client(at("2026-12-19 09:00")))

    today = site.get("/today", at("2026-12-19 09:00"))
    assert today["next_sitting"]["date"] == "2026-12-21"
    assert today["source"]["fetched_at"] == "2026-12-18T09:00:00+05:30"


def test_an_answer_without_the_18th_lok_sabha_fails_loudly_and_keeps_the_calendar(engine: Engine) -> None:
    site = calendar_loaded(engine)

    changed = saved(CALENDAR)
    changed.body[:] = [lok_sabha for lok_sabha in changed.body if lok_sabha["loksabha"] != 18]
    site.transport.saved = [changed, *saved_sessions()]
    with pytest.raises(ShapeChanged, match="no 18th Lok Sabha"):
        load_sessions(engine, site.client(at("2026-12-19 09:00")))

    assert site.get("/today", at("2026-12-19 09:00"))["next_sitting"]["date"] == "2026-12-21"
