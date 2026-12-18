"""Attendance, Members' dates and Vacancies, loaded from every saved answer of 18 Dec 2026
(the calendar, the Member lists, the Offices and all 157 Sittings' attendance lists) and
read on the Member, Sitting and Constituency pages.

Every test here only reads, so the answers are loaded once for the module."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from tests.conftest import FETCHED, Site, empty_database, recorded

PRIYANKA = "/members/5836-wayanad-keralam"  # Priyanka Gandhi Vadra, by-election of Nov 2024
RAJNATH = "/members/4268-lucknow-uttar-pradesh"  # Rajnath Singh, Cabinet Minister
PRADHAN = "/members/3999-sambalpur-odisha"  # Dharmendra Pradhan
OM_BIRLA = "/members/4716-kota-rajasthan"  # the Speaker
NURUL_ISLAM = "/members/4490-basirhat-west-bengal"  # died 25 Sep 2024
DHARMAPURI = "/members/5814-dharmapuri-tamil-nadu"  # Mani A

ATTENDANCE_PAGE = "https://sansad.in/ls/members/attendance"
# The attendance lists are fetched at FETCHED, the clock the tests stop.
ATTENDANCE_SOURCE = {"credit": "Lok Sabha Secretariat", "url": ATTENDANCE_PAGE, "fetched_at": "2026-12-18T10:17:00+05:30"}
# The mean of each Member's own share, over every Member of the 18th Lok Sabha, sitting or
# former, but the 58 the register marks not required to sign on every Sitting of their
# time: 57 Ministers and Dharmendra Pradhan. Counted from the saved lists by hand.
HOUSE_AVERAGE = {"share": pytest.approx(0.854837, abs=5e-7), "members": 487}


@pytest.fixture(scope="module")
def site(database_url: str) -> Iterator[Site]:
    engine = empty_database(database_url)
    yield recorded(engine)
    engine.dispose()


def attendance(site: Site, path: str) -> Any:
    return site.get(path, FETCHED)["attendance"]


def test_a_member_signed_the_register_on_x_of_y_sittings_beside_the_house_average(site: Site) -> None:
    page = site.get(DHARMAPURI, FETCHED)

    assert page["time_in_house"] == {"first_sitting": "2024-06-24", "last_sitting": "2026-12-03"}
    assert page["attendance"] == {
        "signed": 87,
        "sittings": 157,
        "not_required": [],
        "house_average": HOUSE_AVERAGE,
        # The latest Sitting with an attendance list: Attendance's own "data up to".
        "data_up_to": "2026-12-03",
        "source": ATTENDANCE_SOURCE,
    }


def test_a_by_election_member_is_measured_from_their_first_sitting_only(site: Site) -> None:
    page = site.get(PRIYANKA, FETCHED)

    # Elected on 23 Nov 2024, she is in the lists from the next Sitting, 25 Nov 2024: the
    # 22 Sittings of Sessions 1 and 2 are not hers.
    assert page["time_in_house"] == {"first_sitting": "2024-11-25", "last_sitting": "2026-12-03"}
    assert (page["attendance"]["signed"], page["attendance"]["sittings"]) == (114, 157 - 22)
    assert page["attendance"]["not_required"] == []


def test_a_minister_marked_not_required_is_not_applicable_never_zero(site: Site) -> None:
    page = site.get(RAJNATH, FETCHED)

    (defence,) = page["offices"]
    # Not required to sign on any of their Sittings: no figure, and the Office that says why.
    assert page["attendance"] | {"house_average": None} == {
        "signed": 0,
        "sittings": 0,
        "not_required": [{"office": defence, "sittings": 157}],
        "house_average": None,
        "data_up_to": "2026-12-03",
        "source": ATTENDANCE_SOURCE,
    }
    # They are left out of the House average, which is the same on every page.
    assert page["attendance"]["house_average"] == HOUSE_AVERAGE


def test_an_office_whose_end_is_not_published_names_the_not_required_sittings(site: Site) -> None:
    page = site.get(PRADHAN, FETCHED)

    # Not in today's Council of Ministers, but the register marks him not required to sign
    # on every Sitting, so his Attendance needs no end date for his Office.
    (education,) = page["offices"]
    assert (education["level"], education["first_date"], education["last_date"], education["end_not_published"]) == (
        "cabinet_minister",
        "2024-06-09",
        None,
        True,
    )
    assert page["attendance"]["sittings"] == 0
    assert page["attendance"]["not_required"] == [{"office": education, "sittings": 157}]


def test_the_codes_decide_even_where_they_disagree_with_an_office(site: Site) -> None:
    page = site.get(OM_BIRLA, FETCHED)

    # Speaker from 26 Jun 2024, but the register gives him NS, not NR, on every Sitting of
    # Sessions 1 and 2. The codes are counted as they are; the disagreement is reported
    # when loading (test_attendance_loads.py).
    (speaker,) = page["offices"]
    assert page["attendance"]["signed"] == 0
    assert page["attendance"]["sittings"] == 22
    assert page["attendance"]["not_required"] == [{"office": speaker, "sittings": 157 - 22}]


def test_a_former_member_has_a_page_with_their_own_time_in_the_house(site: Site) -> None:
    page = site.get(NURUL_ISLAM, FETCHED)

    assert page["sitting"] is False
    assert page["time_in_house"] == {"first_sitting": "2024-06-24", "last_sitting": "2024-08-09"}
    assert page["attendance"]["sittings"] == 22


def test_wayanad_was_vacant_from_the_first_sitting_until_its_by_election_winner_first_sat(site: Site) -> None:
    page = site.get("/constituencies/wayanad-keralam", FETCHED)

    # Rahul Gandhi, elected for both Wayanad and Rae Bareli in June 2024, kept Rae Bareli.
    assert (page["name"], page["state"], page["slug"]) == ("Wayanad", "Keralam", "wayanad-keralam")
    assert page["member"]["name"] == "Priyanka Gandhi Vadra"
    assert [(m["name"], m["sitting"], m["time_in_house"]) for m in page["members"]] == [
        ("Priyanka Gandhi Vadra", True, {"first_sitting": "2024-11-25", "last_sitting": "2026-12-03"})
    ]
    assert page["vacancies"] == [
        {"first_sitting": "2024-06-24", "last_sitting": "2024-08-09", "sittings": 22, "until": "2024-11-25"}
    ]
    assert page["data_up_to"] == "2026-12-03"
    assert page["attendance_source"] == ATTENDANCE_SOURCE


def test_a_seat_whose_member_died_lists_them_and_its_vacancy_since(site: Site) -> None:
    page = site.get("/constituencies/basirhat-west-bengal", FETCHED)

    assert page["member"] is None
    assert [(m["name"], m["sitting"], m["time_in_house"]) for m in page["members"]] == [
        ("Nurul Islam", False, {"first_sitting": "2024-06-24", "last_sitting": "2024-08-09"})
    ]
    # Still vacant: no next Member.
    assert page["vacancies"] == [
        {"first_sitting": "2024-11-25", "last_sitting": "2026-12-03", "sittings": 157 - 22, "until": None}
    ]


def test_a_by_election_with_no_sitting_between_leaves_no_vacancy(site: Site) -> None:
    page = site.get("/constituencies/nanded-maharashtra", FETCHED)

    # Vasantrao Chavan died on 26 Aug 2024, between Sessions; his son, elected on 23 Nov,
    # sat from the next Sitting. No Sitting passed without a Member.
    assert [(m["name"], m["sitting"], m["time_in_house"]) for m in page["members"]] == [
        ("Chavan Vasantrao Balwantrao", False, {"first_sitting": "2024-06-24", "last_sitting": "2024-08-09"}),
        ("Chavan Ravindra Vasantrao", True, {"first_sitting": "2024-11-25", "last_sitting": "2026-12-03"}),
    ]
    assert page["vacancies"] == []


def test_a_sitting_lists_its_attendance(site: Site) -> None:
    sitting = site.get("/sittings/2024-11-28", FETCHED)

    day = sitting["attendance"]
    entries = day["entries"]
    codes = [e["code"] for e in entries]
    # Counted by the register's codes: all 409 who signed did so as S that day.
    assert (len(entries), day["signed"], day["not_signed"], day["not_required"]) == (542, 409, 73, 60)
    assert (codes.count("S"), codes.count("NS"), codes.count("NR")) == (409, 73, 60)
    # In the order of the register's legend, then by name.
    assert codes == sorted(codes, key=["S", "S*", "S#", "NS", "NS@", "NR"].index)
    assert {"slug": "4268-lucknow-uttar-pradesh", "name": "Rajnath Singh", "constituency": "Lucknow", "code": "NR"} in (
        entries
    )
    assert sitting["attendance"]["source"] == {
        "credit": "Lok Sabha Secretariat",
        "url": (
            "https://sansad.in/api_ls/member/getMemberAttendanceDateWise"
            "?loksabha=18&session=3&dateOfAttendance=2024/11/28&locale=en"
        ),
        "fetched_at": "2026-12-18T10:17:00+05:30",
    }


def test_the_lists_link_each_constituency_to_its_page(site: Site) -> None:
    kerala = site.get("/states/keralam", FETCHED)

    assert next(c for c in kerala["constituencies"] if c["name"] == "Wayanad")["slug"] == "wayanad-keralam"
    site.get("/constituencies/nowhere-at-all", FETCHED, status=404)
