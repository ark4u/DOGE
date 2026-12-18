"""Loading Attendance: what the register's codes count as, and how disagreements between
the attendance lists, the Member list, the position histories and the Offices are
reported, never corrected. Each test loads every saved answer of 18 Dec 2026, some of
them edited in the test."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from sqlalchemy import Engine

from doge.loader import load_attendance
from doge.sansad import SavedResponse, ShapeChanged
from tests.conftest import FETCHED, at, recorded, saved_attendance, saved_offices

DHARMAPURI = "/members/5814-dharmapuri-tamil-nadu"  # Mani A
MANI_A = 5814


def day_list(day: str) -> SavedResponse:
    """A fresh copy of one Sitting's saved attendance list, written YYYY-MM-DD."""
    return next(r for r in saved_attendance() if r.url.endswith(f"dateOfAttendance={day.replace('-', '/')}&locale=en"))


def line(answer: SavedResponse, mpsno: int) -> dict[str, Any]:
    entries: list[dict[str, Any]] = answer.body
    return next(e for e in entries if e["mpsno"] == mpsno)


def days_coded(mpsno: int, code: str) -> list[str]:
    """The Sittings on which the saved lists give a Member a code, in date order."""
    return [
        r.url.split("dateOfAttendance=")[1][:10].replace("/", "-")
        for r in saved_attendance()
        if any(e["mpsno"] == mpsno and e["attendanceStatus"] == code for e in r.body)
    ]


def test_disagreements_with_the_histories_and_offices_are_reported_and_the_lists_loaded(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        site = recorded(engine)

    reported = [r.getMessage() for r in caplog.records if r.funcName.startswith(("_check", "load_attendance"))]
    assert reported == [
        # Every other Member who joined late or left early agrees with their history: the
        # by-elections at Wayanad, Nanded and Nagaon, four deaths and one other resignation.
        "LS 5108 last sat on 2026-03-23 by the attendance lists, but their position history says "
        "'Resigned his seat from Nagaon Parliamentary Constituency of Assam, w.e.f 20-Mar-2026', '20-Mar-2026'",
        # The Leader of the Opposition and the Speaker were coded as signing or not in
        # Sessions 1 and 2, and "not required" only from Session 3.
        "LS 4074 is coded as signing or not on 22 Sittings, 2024-06-24 to 2024-08-09, while "
        "leader_of_the_opposition; they are counted as the register says",
        "LS 4716 is coded as signing or not on 20 Sittings, 2024-06-26 to 2024-08-09, while speaker; "
        "they are counted as the register says",
    ]
    # The lists are loaded as they are: Pradyut Bordoloi's time runs to 23 Mar 2026.
    nagaon = site.get("/constituencies/nagaon-assam", FETCHED)
    assert [(m["name"], m["time_in_house"]["last_sitting"]) for m in nagaon["members"]][0] == (
        "Pradyut Bordoloi",
        "2026-03-23",
    )


def test_every_code_for_signing_counts_as_signed_and_not_required_counts_in_neither(engine: Engine) -> None:
    before = recorded(engine).get(DHARMAPURI, FETCHED)["attendance"]
    not_signed, signed = days_coded(MANI_A, "NS"), days_coded(MANI_A, "S")
    edited = []
    # Three days on which Mani A did not sign become the register's other ways of signing;
    # a day they signed becomes "not required".
    for day, code in [(not_signed[0], "S*"), (not_signed[1], "S#"), (not_signed[2], "NS@"), (signed[0], "NR")]:
        answer = day_list(day)
        line(answer, MANI_A)["attendanceStatus"] = code
        edited.append(answer)

    after = recorded(engine, *edited).get(DHARMAPURI, FETCHED)["attendance"]

    assert (after["signed"], after["sittings"]) == (before["signed"] + 3 - 1, before["sittings"] - 1)
    # No Office explains the day they were not required to sign.
    assert after["not_required"] == [{"office": None, "sittings": 1}]


def test_the_house_average_leaves_out_a_member_it_never_applies_to(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    edited = []
    for answer in saved_attendance():
        line(answer, MANI_A)["attendanceStatus"] = "NR"
        edited.append(answer)

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        page = recorded(engine, *edited).get(DHARMAPURI, FETCHED)

    assert page["attendance"]["sittings"] == 0
    assert page["attendance"]["not_required"] == [{"office": None, "sittings": 157}]
    assert page["attendance"]["house_average"]["members"] == 487 - 1
    assert (
        "LS 5814 is not required to sign on 157 Sittings, 2024-06-24 to 2026-12-03, while holding no Office loaded"
    ) in caplog.messages


def test_a_member_missing_from_a_list_within_their_time_is_reported(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    answer = day_list("2025-02-03")
    answer.body.remove(line(answer, MANI_A))

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        page = recorded(engine, answer).get(DHARMAPURI, FETCHED)

    # That Sitting is in neither number; their time in the House is unchanged.
    assert page["attendance"]["sittings"] == 157 - 1
    assert page["time_in_house"] == {"first_sitting": "2024-06-24", "last_sitting": "2026-12-03"}
    assert (
        "LS 5814 is missing from the attendance lists of 1 Sittings within their time in the House, "
        "2024-06-24 to 2026-12-03: first on 2025-02-03"
    ) in caplog.messages


def test_a_seat_whose_leaving_day_is_not_published_is_vacant_from_the_first_sitting_without_a_member(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    # Nurul Islam's history dates his death only to the month.
    history = next(r for r in saved_offices() if r.url.endswith("/positionHeld?mpCode=4490"))
    died: dict[str, Any] = next(p for p in history.body if p["positionHeld"].startswith("Passed away"))
    died["period"] = "September 2024"

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        site = recorded(engine, history)

    assert (
        "LS 4490's position history gives ['September 2024'] for their leaving the House, not one day: "
        "a Vacancy after them starts at the first Sitting without a Member"
    ) in caplog.messages
    # No day is guessed: the Vacancy starts at the first Sitting after his last.
    assert site.get("/constituencies/basirhat-west-bengal", FETCHED)["vacancies"] == [
        {"since": "2024-11-25", "since_source": None, "until": None, "sittings": 157 - 22}
    ]


def test_a_list_not_yet_published_is_reported_and_attendance_is_data_up_to_the_one_before(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    answer = day_list("2026-12-03")
    answer.body.clear()  # the list answers, but empty

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        site = recorded(engine, answer)

    assert "No attendance list is published for the Sitting of 2026-12-03 yet" in caplog.messages
    assert site.get(DHARMAPURI, FETCHED)["attendance"]["data_up_to"] == "2026-12-01"
    assert site.get("/sittings/2026-12-03", FETCHED)["attendance"] is None


def test_an_answer_that_cannot_be_trusted_fails_loudly_and_keeps_the_attendance_loaded(engine: Engine) -> None:
    site = recorded(engine)
    before = site.get(DHARMAPURI, FETCHED)

    answer = day_list("2025-02-03")
    line(answer, MANI_A)["attendanceStatus"] = "P"
    site.transport.saved = [answer, *site.transport.saved]
    with pytest.raises(ShapeChanged, match="Member 5814 has an attendance code the register's legend does not give: 'P'"):
        load_attendance(engine, site.client(at("2026-12-19 06:00")))

    assert site.get(DHARMAPURI, FETCHED) == before
