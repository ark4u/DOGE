"""Questions, loaded from every saved answer (the calendar, the Member lists, the Offices,
every Sitting's attendance list and all 545 Members' lists of Questions, fetched on 19 Dec
2026) and read on the Member, Question, Sitting, Session and Ministry pages.

The expected figures were counted from the saved answers by a separate script, not by the
loader: each Member's Questions answered in their time in the House on a day they held no
Minister's Office, over the Sittings of that time at which any Question was answered, less
a Minister's.

Every test here only reads, so the answers are loaded once for the module."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from tests.conftest import FETCHED, Site, empty_database, recorded

MANI_A = "/members/5814-dharmapuri-tamil-nadu"
NAVASKANI_K = "/members/4962-ramanathapuram-tamil-nadu"
PRIYANKA = "/members/5836-wayanad-keralam"  # by-election of Nov 2024
RAJNATH = "/members/4268-lucknow-uttar-pradesh"  # Cabinet Minister
PRADHAN = "/members/3999-sambalpur-odisha"  # Office open, end not published
OM_BIRLA = "/members/4716-kota-rajasthan"  # the Speaker
DEVASISH_SHARMA = "/members/5837-nagaon-assam"  # by-election, first sat 30 Nov 2026
# Answered on 4 Aug 2026, asked jointly by Mani A and Navaskani K.
JOINT = "/questions/8-unstarred-2643"
AGRICULTURE = "/ministries/agriculture-and-farmers-welfare"

QUESTIONS_PAGE = "https://sansad.in/ls/questions/questions-and-answers"
# Every list is fetched at FETCHED, the clock the tests stop.
QUESTIONS_SOURCE = {"credit": "Lok Sabha Secretariat", "url": QUESTIONS_PAGE, "fetched_at": "2026-12-18T10:17:00+05:30"}
# The latest day with an answer published: Questions' own "data up to".
DATA_UP_TO = "2026-08-12"
# The Sittings of a whole time in the House (24 Jun 2024 to 3 Dec 2026) at which Questions
# were answered: 136, none in Session 1 and none published after 12 Aug 2026.
WHOLE_TIME = 136
# Per Sitting, the mean over the 485 Members it applies to: all but the Ministers, Dharmendra
# Pradhan among them, the Speaker, and those who left before any Question was answered.
STARRED_PER_SITTING = 0.056433894
UNSTARRED_PER_SITTING = 0.812381853
MEMBERS_AVERAGED = 485


def house_average(sittings: int) -> dict[str, Any]:
    """The House average for as many Sittings as a Member's."""
    return {
        "asked": pytest.approx((STARRED_PER_SITTING + UNSTARRED_PER_SITTING) * sittings, abs=1e-6),
        "starred": pytest.approx(STARRED_PER_SITTING * sittings, abs=1e-6),
        "unstarred": pytest.approx(UNSTARRED_PER_SITTING * sittings, abs=1e-6),
        "members": MEMBERS_AVERAGED,
    }


@pytest.fixture(scope="module")
def site(database_url: str) -> Iterator[Site]:
    engine = empty_database(database_url)
    yield recorded(engine, questions=True)
    engine.dispose()


def questions(site: Site, path: str) -> Any:
    return site.get(path, FETCHED)["questions"]


def figure(site: Site, path: str) -> dict[str, Any]:
    """A Member's Questions without the list of them."""
    return {key: value for key, value in questions(site, path).items() if key != "questions"}


def slugs(listed: list[dict[str, Any]]) -> list[str]:
    return [q["slug"] for q in listed]


def asker(path: str, name: str) -> dict[str, str]:
    return {"slug": path.removeprefix("/members/"), "name": name}


def test_a_member_asked_x_questions_starred_and_unstarred_beside_the_house_average(site: Site) -> None:
    assert figure(site, MANI_A) == {
        "asked": 127,
        "starred": 9,
        "unstarred": 118,
        "joint": 8,
        "sittings": WHOLE_TIME,
        "not_applicable": [],
        "house_average": house_average(WHOLE_TIME),
        "data_up_to": DATA_UP_TO,
        "source": QUESTIONS_SOURCE,
    }
    # Every Question the Member is named on, latest first.
    listed = questions(site, MANI_A)["questions"]
    assert len(listed) == 127
    assert listed[0] == {
        "slug": "8-unstarred-4028",
        "session": 8,
        "type": "UNSTARRED",
        "number": 4028,
        "answer_date": "2026-08-12",
        "subject": "Improve Digital and Telecom Connectivity",
        "ministry": {"slug": "communications", "name": "Ministry of Communications"},
        "ministry_as_given": "COMMUNICATIONS",
        "askers": [asker(MANI_A, "Mani A")],
    }


def test_questions_dated_to_a_day_that_is_not_a_sitting_count_but_the_day_is_no_sitting(site: Site) -> None:
    # sansad.in dates all 250 answers of 13 Mar 2025, and of 19 and 20 Mar 2026, to days no
    # debate or calendar gives as Sittings. Three of Mani A's 127 are among them: they
    # count, while the 136 Sittings the figure is measured over do not take in those days.
    not_sittings = ("2025-03-13", "2026-03-19", "2026-03-20")
    dated = [q for q in questions(site, MANI_A)["questions"] if q["answer_date"] in not_sittings]
    assert slugs(dated) == ["7-unstarred-4772", "7-unstarred-4552", "4-unstarred-2340"]

    page = site.get("/questions/4-starred-201", FETCHED)
    assert (page["answer_date"], page["at_sitting"]) == ("2025-03-13", False)
    site.get("/sittings/2025-03-13", FETCHED, status=404)
    assert site.get(JOINT, FETCHED)["at_sitting"] is True


def test_a_joint_question_counts_for_every_member_who_asked_it(site: Site) -> None:
    page = site.get(JOINT, FETCHED)
    assert page["askers"] == [asker(MANI_A, "Mani A"), asker(NAVASKANI_K, "Navaskani K")]

    # In each asker's own list and figure: matched by the official number, never the name.
    assert "8-unstarred-2643" in slugs(questions(site, MANI_A)["questions"])
    assert "8-unstarred-2643" in slugs(questions(site, NAVASKANI_K)["questions"])
    assert figure(site, NAVASKANI_K) == {
        "asked": 219,
        "starred": 7,
        "unstarred": 212,
        "joint": 168,
        "sittings": WHOLE_TIME,
        "not_applicable": [],
        "house_average": house_average(WHOLE_TIME),
        "data_up_to": DATA_UP_TO,
        "source": QUESTIONS_SOURCE,
    }


def test_a_question_printing_no_names_is_asked_by_the_members_whose_lists_include_it(site: Site) -> None:
    page = site.get("/questions/4-unstarred-2482", FETCHED)

    assert page["askers_as_given"] == []
    assert [a["name"] for a in page["askers"]] == ["Dinesh Chandra Yadav", "Giridhari Yadav", "Kaushalendra Kumar"]


def test_a_minister_asks_no_questions_and_is_not_applicable_never_zero(site: Site) -> None:
    page = site.get(RAJNATH, FETCHED)

    (defence,) = page["offices"]
    assert page["questions"] == {
        "asked": 0,
        "starred": 0,
        "unstarred": 0,
        "joint": 0,
        "sittings": 0,
        "not_applicable": [{"office": defence, "sittings": WHOLE_TIME}],
        # Left out of the House average, so none is shown beside a figure that is not there.
        "house_average": None,
        "questions": [],
        "data_up_to": DATA_UP_TO,
        "source": QUESTIONS_SOURCE,
    }


def test_an_office_whose_end_is_not_published_leaves_out_every_sitting_and_he_asked_none(site: Site) -> None:
    page = site.get(PRADHAN, FETCHED)

    # sansad.in keeps his Office open since 9 Jun 2024, and his own list of Questions is
    # empty: whatever his Office's end, he asked none in the 18th Lok Sabha.
    (education,) = page["offices"]
    assert education["end_not_published"] is True
    assert page["questions"]["sittings"] == 0
    assert page["questions"]["not_applicable"] == [{"office": education, "sittings": WHOLE_TIME}]
    assert page["questions"]["questions"] == []


def test_a_by_election_member_is_measured_from_their_first_sitting(site: Site) -> None:
    # Priyanka Gandhi Vadra first sat on 25 Nov 2024: 122 Sittings with Questions since.
    assert figure(site, PRIYANKA) == {
        "asked": 45,
        "starred": 7,
        "unstarred": 38,
        "joint": 0,
        "sittings": 122,
        "not_applicable": [],
        "house_average": house_average(122),
        "data_up_to": DATA_UP_TO,
        "source": QUESTIONS_SOURCE,
    }


def test_a_member_whose_time_has_no_answers_published_yet_has_no_figure_and_no_office_blamed(site: Site) -> None:
    page = site.get(DEVASISH_SHARMA, FETCHED)

    # His time in the House began after the latest answer published: no Sitting to measure
    # over, and no Office is why. The page says the answers are not published yet.
    assert page["time_in_house"]["first_sitting"] == "2026-11-30"
    assert page["questions"] | {"house_average": None} == {
        "asked": 0,
        "starred": 0,
        "unstarred": 0,
        "joint": 0,
        "sittings": 0,
        "not_applicable": [],
        "house_average": None,
        "questions": [],
        "data_up_to": DATA_UP_TO,
        "source": QUESTIONS_SOURCE,
    }
    assert page["questions"]["house_average"] is None


def test_the_speaker_presides_and_asks_none_so_questions_are_not_applicable(site: Site) -> None:
    page = site.get(OM_BIRLA, FETCHED)

    # Speaker since 26 Jun 2024, before any Question of the 18th Lok Sabha was answered
    # (#8). Unlike Attendance, where the register's codes count as given.
    (speaker,) = page["offices"]
    assert speaker["kind"] == "speaker"
    assert page["questions"] == {
        "asked": 0,
        "starred": 0,
        "unstarred": 0,
        "joint": 0,
        "sittings": 0,
        "not_applicable": [{"office": speaker, "sittings": WHOLE_TIME}],
        "house_average": None,
        "questions": [],
        "data_up_to": DATA_UP_TO,
        "source": QUESTIONS_SOURCE,
    }


def test_a_sitting_lists_the_questions_answered_at_it(site: Site) -> None:
    day = questions(site, "/sittings/2026-08-12")

    assert (day["answered"], day["starred"], day["unstarred"]) == (250, 20, 230)
    assert (day["data_up_to"], day["source"]) == (DATA_UP_TO, QUESTIONS_SOURCE)
    # Starred first, each type in number order.
    listed = [(q["type"], q["number"]) for q in day["questions"]]
    assert listed == sorted(listed, key=lambda q: (q[0] != "STARRED", q[1]))
    assert "8-unstarred-4028" in slugs(day["questions"])


def test_a_sitting_after_the_latest_published_answers_has_none_yet(site: Site) -> None:
    day = questions(site, "/sittings/2026-12-01")

    # Later than "data up to", so the page says its answers are not published yet.
    assert (day["answered"], day["questions"], day["data_up_to"]) == (0, [], DATA_UP_TO)


def test_a_session_totals_its_questions(site: Site) -> None:
    assert questions(site, "/sessions/8") == {
        "answered": 4500,
        "starred": 360,
        "unstarred": 4140,
        "data_up_to": DATA_UP_TO,
        "source": QUESTIONS_SOURCE,
    }
    # The first Session answered none.
    assert questions(site, "/sessions/1")["answered"] == 0


def test_a_ministry_lists_its_questions_by_session(site: Site) -> None:
    page = questions(site, AGRICULTURE)

    assert page["sessions"] == [
        {"session": 8, "answered": 247},
        {"session": 7, "answered": 303},
        {"session": 6, "answered": 198},
        {"session": 5, "answered": 336},
        {"session": 4, "answered": 370},
        {"session": 3, "answered": 175},
        {"session": 2, "answered": 137},
    ]
    # The latest Session's, latest first, unless another is asked for.
    assert page["session"] == 8
    assert len(page["questions"]) == 247
    assert "8-unstarred-2643" in slugs(page["questions"])
    dates = [q["answer_date"] for q in page["questions"]]
    assert dates == sorted(dates, reverse=True)

    earlier = questions(site, f"{AGRICULTURE}?session=2")
    assert (earlier["session"], len(earlier["questions"])) == (2, 137)
    assert {q["session"] for q in earlier["questions"]} == {2}
    # A Session it answered none in lists the latest instead of nothing.
    assert questions(site, f"{AGRICULTURE}?session=1")["session"] == 8


def test_a_spelling_of_a_ministry_s_name_is_linked_to_it(site: Site) -> None:
    # Sessions 2 to 5 write "COMMUNICATION" for what Offices call Communications, a
    # Ministry never renamed: one spelling, listed in the loader (#8).
    page = site.get("/questions/5-unstarred-2982", FETCHED)

    assert page["ministry"] == {"slug": "communications", "name": "Ministry of Communications"}
    assert page["ministry_as_given"] == "COMMUNICATION"


def test_a_question_links_the_official_question_and_answer_and_shows_only_its_subject(site: Site) -> None:
    assert site.get(JOINT, FETCHED) == {
        "slug": "8-unstarred-2643",
        "session": 8,
        "type": "UNSTARRED",
        "number": 2643,
        "answer_date": "2026-08-04",
        "subject": "Implementation of Digital Agriculture Mission in Tamil Nadu",
        "ministry": {"slug": "agriculture-and-farmers-welfare", "name": "Ministry of Agriculture and Farmers Welfare"},
        "ministry_as_given": "AGRICULTURE AND FARMERS WELFARE",
        "askers": [asker(MANI_A, "Mani A"), asker(NAVASKANI_K, "Navaskani K")],
        "at_sitting": True,
        "askers_as_given": ["Shri Mani A", "Shri Navaskani K"],
        "pdf_url": "https://sansad.in/getFile/lsapps/loksabhaquestions/annex/188/AU2643_mM0cVD.pdf?source=lsapps",
        "pdf_url_hindi": "https://sansad.in/getFile/lsapps/loksabhaquestions/qhindi/188/AU2643_mM0cVD.pdf?source=lsapps",
        "source": QUESTIONS_SOURCE,
    }


def test_an_unknown_question_is_not_found(site: Site) -> None:
    site.get("/questions/8-unstarred-99999", FETCHED, status=404)
