"""Loading Questions: how askers are matched, how a list in pages is read, and how
disagreements between the Members' lists, the names a Question prints, the Sittings and
the Offices are reported, never corrected, and which lists each run reads. Each test loads
every other saved answer of 18 Dec 2026, then Members' lists of Questions made up from the
saved ones of 19 Dec 2026: two Members' real lists, edited in the test, and an empty list
for every other Member."""

from __future__ import annotations

import copy
import gzip
import json
import logging
from functools import cache
from typing import Any

import pytest
from sqlalchemy import Engine, select

from doge.db import member, raw_response
from doge.loader import load_questions
from doge.sansad import FetchFailed, SavedResponse, ShapeChanged
from tests.conftest import FETCHED, FIXTURES, QUESTIONS, Site, at, recorded

MANI_A, NAVASKANI_K, RAJNATH = 5814, 4962, 4268
DHARMAPURI = "/members/5814-dharmapuri-tamil-nadu"  # Mani A
JOINT = "/questions/8-unstarred-2643"  # asked by Mani A and Navaskani K


@cache
def _saved_lists() -> dict[int, list[dict[str, Any]]]:
    data = json.loads(gzip.decompress((FIXTURES / QUESTIONS).read_bytes()))
    return {
        int(r["url"].split("memberCode=")[1].split("&")[0]): r["body"][0]["listOfQuestions"]
        for r in data
        if any(f"memberCode={mpsno}&" in r["url"] for mpsno in (MANI_A, NAVASKANI_K))
    }


def saved_list(mpsno: int) -> list[dict[str, Any]]:
    """A fresh copy of a Member's saved list of Questions, safe to edit."""
    return copy.deepcopy(_saved_lists()[mpsno])


def entry(listed: list[dict[str, Any]], session: int, number: int, kind: str = "UNSTARRED") -> dict[str, Any]:
    return next(q for q in listed if (q["sessionNo"], q["quesNo"], q["type"]) == (str(session), number, kind))


def answer(
    mpsno: int, listed: list[dict[str, Any]], total: int | None = None, page: int = 1, session: int | None = None
) -> SavedResponse:
    """One page of a Member's list of Questions, or of their list of one Session, counting
    `total` Questions in all."""
    url = (
        "https://sansad.in/api_ls/question/qetFilteredQuestionsAns?loksabhaNo=18"
        f"{f'&sessionNumber={session}' if session else ''}&memberCode={mpsno}&pageNo={page}&pageSize=1000&locale=en"
    )
    return SavedResponse(url, FETCHED.now(), 200, [{"listOfQuestions": listed, "totalRecordSize": total or len(listed)}])


def load(engine: Engine, site: Site, *answers: SavedResponse, clock: str = "2026-12-18 10:17") -> int:
    """Loads Questions from `answers`, and an empty list, whole and of Session 9, for every
    other Member."""
    with engine.connect() as connection:
        everyone = connection.execute(select(member.c.mpsno).distinct()).scalars().all()
    empty = [answer(mpsno, [], session=session) for mpsno in everyone for session in (None, 9)]
    site.transport.saved = [*answers, *empty, *site.transport.saved]
    return load_questions(engine, site.client(at(clock)))


def test_a_joint_question_is_matched_to_each_asker_by_their_number_not_their_name(engine: Engine) -> None:
    site = recorded(engine)
    navaskani = saved_list(NAVASKANI_K)
    # Whatever the name printed, it is the lists that say who asked.
    entry(navaskani, 8, 2643)["member"] = ["Shri Mani A", "Someone Else"]

    load(engine, site, answer(MANI_A, saved_list(MANI_A)), answer(NAVASKANI_K, navaskani))

    page = site.get(JOINT, FETCHED)
    assert [a["name"] for a in page["askers"]] == ["Mani A", "Navaskani K"]
    # The lists were fetched in number order; the first to include a Question gives its text.
    assert page["askers_as_given"] == ["Shri Mani A", "Someone Else"]


def test_a_name_printed_twice_is_one_asker(engine: Engine, caplog: pytest.LogCaptureFixture) -> None:
    site = recorded(engine)
    mani = saved_list(MANI_A)
    entry(mani, 8, 4028)["member"] = ["Shri Mani A", "Shri Mani A"]

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        load(engine, site, answer(MANI_A, mani))

    assert site.get("/questions/8-unstarred-4028", FETCHED)["askers_as_given"] == ["Shri Mani A"]
    assert "Question 4028 of Session 8 names" not in caplog.text


def test_disagreements_are_reported_and_the_lists_loaded(engine: Engine, caplog: pytest.LogCaptureFixture) -> None:
    site = recorded(engine)
    mani = saved_list(MANI_A)
    # Communications, spelt as Sessions 2 to 5 spell it, and a Ministry renamed in 2020.
    entry(mani, 8, 3792)["ministry"] = "COMMUNICATION"
    entry(mani, 6, 2226)["ministry"] = "HUMAN RESOURCE DEVELOPMENT"
    # Rajnath Singh, a Minister throughout, named on one of Mani A's Questions.
    rajnath = [entry(saved_list(MANI_A), 8, 4028)]

    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        # Navaskani K's list is left empty, so the joint Question is in one list only.
        assert load(engine, site, answer(MANI_A, mani), answer(RAJNATH, rajnath)) == 127

    assert (
        "UNSTARRED Question 2643 of Session 8 names 2 askers (Shri Mani A; Shri Navaskani K), "
        "but 1 Members' lists include it: LS 5814"
    ) in caplog.text
    assert (
        "1 Questions are put to 'COMMUNICATION', taken as a spelling of the Ministry of Communications "
        "(QUESTION_MINISTRY_SPELLINGS)"
    ) in caplog.text
    assert "1 Questions are put to 'HUMAN RESOURCE DEVELOPMENT', which no Office loaded names" in caplog.text
    assert "1 Questions of Session 4 are answered on 2025-03-13, which is not a Sitting by its debates" in caplog.text
    assert "LS 4268 is named on 1 Questions answered while cabinet_minister, 2026-08-12 to 2026-08-12" in caplog.text
    # Loaded as given: the Minister's Question counts nowhere, but is on the Question's page.
    assert [a["name"] for a in site.get("/questions/8-unstarred-4028", FETCHED)["askers"]] == ["Mani A", "Rajnath Singh"]
    assert site.get(DHARMAPURI, FETCHED)["questions"]["asked"] == 127
    assert site.get("/questions/8-unstarred-3792", FETCHED)["ministry"]["slug"] == "communications"
    assert site.get("/questions/6-unstarred-2226", FETCHED)["ministry"] is None


def test_question_and_answer_text_is_never_stored_not_even_in_the_archive(engine: Engine) -> None:
    site = recorded(engine)
    mani = saved_list(MANI_A)
    # Empty in every answer so far, but the fields are there (ADR 0004: linked, never copied).
    entry(mani, 8, 4028).update(questionText="QUESTION-TEXT", answerText="ANSWER-TEXT", extra="NEW-FIELD")

    load(engine, site, answer(MANI_A, mani))

    with engine.connect() as connection:
        archived = b"".join(connection.execute(select(raw_response.c.body)).scalars())
    assert b"QUESTION-TEXT" not in archived and b"ANSWER-TEXT" not in archived and b"NEW-FIELD" not in archived
    assert b"Improve Digital and Telecom Connectivity" in archived


def test_a_list_in_pages_is_read_to_its_end(engine: Engine) -> None:
    site = recorded(engine)
    mani = saved_list(MANI_A)

    load(engine, site, answer(MANI_A, mani[:100], total=127), answer(MANI_A, mani[100:], total=127, page=2))

    assert site.get(DHARMAPURI, FETCHED)["questions"]["asked"] == 127


def test_an_answer_that_cannot_be_trusted_fails_loudly_and_keeps_the_questions_loaded(engine: Engine) -> None:
    site = recorded(engine)
    load(engine, site, answer(MANI_A, saved_list(MANI_A)))
    before = site.get(DHARMAPURI, FETCHED)

    # Read again after Session 9 ends on 30 Dec 2026.
    later = saved_list(MANI_A)
    entry(later, 8, 4028)["lokNo"] = "17"
    with pytest.raises(ShapeChanged, match="UNSTARRED Question 4028 is from Lok Sabha '17'"):
        load(engine, site, answer(MANI_A, later), clock="2026-12-31 06:00")
    # A list that counts more Questions than its pages give.
    with pytest.raises(FetchFailed, match="pageNo=2"):
        load(engine, site, answer(MANI_A, saved_list(MANI_A), total=128), clock="2026-12-31 06:00")
    # A list of the Session underway that gives another Session's Questions.
    with pytest.raises(ShapeChanged, match="the list for Session 9 gives a Question of Session 8"):
        load(engine, site, answer(MANI_A, saved_list(MANI_A), session=9), clock="2026-12-22 06:00")

    assert site.get(DHARMAPURI, FETCHED) == before


def test_later_runs_read_the_session_underway_and_every_whole_list_once_after_it_ends(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    site = recorded(engine)
    load(engine, site, answer(MANI_A, saved_list(MANI_A)))
    # Session 9 sits from 21 to 30 Dec 2026. A first answer of it, made up from an earlier.
    first = entry(saved_list(MANI_A), 8, 4028) | {"sessionNo": "9", "quesNo": 101, "date": "21.12.2026"}

    with caplog.at_level(logging.INFO, logger="doge.loader"):
        # Between Sessions, with every whole list read after the last one ended.
        assert load(engine, site, clock="2026-12-19 06:00") == 0
        assert "nothing to read" in caplog.text
        # In a Session, only its lists are read, and only its Questions replaced.
        assert load(engine, site, answer(MANI_A, [first], session=9), clock="2026-12-21 20:00") == 1
        assert "Reading only Session 9's Questions, as it is underway" in caplog.text
        assert [a["name"] for a in site.get("/questions/9-unstarred-101", FETCHED)["askers"]] == ["Mani A"]
        assert site.get(JOINT, FETCHED)["askers"][0]["name"] == "Mani A"
        # After it ends, every whole list once more, which replaces every Question.
        assert load(engine, site, answer(MANI_A, saved_list(MANI_A)), clock="2026-12-31 06:00") == 127
        assert "Session 9 has ended since they were read on 2026-12-18" in caplog.text
        site.get("/questions/9-unstarred-101", FETCHED, status=404)
        caplog.clear()
        assert load(engine, site, clock="2027-01-01 06:00") == 0
        assert "nothing to read" in caplog.text
