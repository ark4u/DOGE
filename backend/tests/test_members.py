"""Finding a Member: search, the state list and the Member page, loaded from
sansad.in's saved list of sitting Members and vacant Constituencies."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from doge.api import create_app
from doge.loader import load_members
from tests.conftest import Site, at, saved

MEMBERS = "members-2026-12-18.json"
VACANT = "vacant-constituencies-2026-12-18.json"
FETCHED = at("2026-12-18 10:17")


def loaded(engine: Engine) -> Site:
    site = Site(engine, saved(MEMBERS), saved(VACANT))
    load_members(engine, site.client(FETCHED))
    return site


def test_search_finds_a_member_by_a_name_written_without_title_or_initials(engine: Engine) -> None:
    site = loaded(engine)

    search = site.get("/search?q=Purandeswari", FETCHED)

    assert search["results"] == [
        {
            "constituency": {"name": "Rajahmundry", "state": "Andhra Pradesh", "state_slug": "andhra-pradesh"},
            "member": {
                "id": "4022-rajahmundry-andhra-pradesh",
                "name": "D. Purandeswari",
                "party": {"name": "Bharatiya Janata Party", "short_name": "BJP"},
            },
        }
    ]


def names(search: dict[str, Any]) -> list[str]:
    return [seat["member"]["name"] for seat in search["results"]]


@pytest.mark.parametrize(
    ("query", "found"),
    [
        ("purande", "D. Purandeswari"),
        ("D Purandeswari", "D. Purandeswari"),
        ("Dr. D. Purandeswari", "D. Purandeswari"),
        ("Smt. Priyanka Gandhi", "Priyanka Gandhi Vadra"),
        ("T.M. Selvaganapathi", "Selvaganapathi T.M."),
        ("selvaganapathi tm", "Selvaganapathi T.M."),
        ("THAROOR", "Shashi Tharoor"),
    ],
)
def test_search_matches_partial_names_with_or_without_initials_and_titles(
    engine: Engine, query: str, found: str
) -> None:
    site = loaded(engine)

    assert names(site.get(f"/search?q={query}", FETCHED)) == [found]


def test_search_offers_near_spellings_when_nothing_matches_as_written(engine: Engine) -> None:
    site = loaded(engine)

    search = site.get("/search?q=Purandeshwari", FETCHED)

    assert search["near_spellings"] is True
    assert names(search) == ["D. Purandeswari"]


def test_search_finds_every_seat_of_a_constituency_name_in_state_order(engine: Engine) -> None:
    site = loaded(engine)

    search = site.get("/search?q=Hamirpur", FETCHED)

    assert search["near_spellings"] is False
    assert [(seat["constituency"]["state"], seat["member"]["name"]) for seat in search["results"]] == [
        ("Himachal Pradesh", "Anurag Singh Thakur"),
        ("Uttar Pradesh", "Ajendra Singh Lodhi"),
    ]


def test_search_finds_a_vacant_constituency_and_says_it_has_no_member(engine: Engine) -> None:
    site = loaded(engine)

    search = site.get("/search?q=srinagar", FETCHED)

    assert search["results"] == [
        {
            "constituency": {"name": "Srinagar", "state": "Jammu and Kashmir", "state_slug": "jammu-and-kashmir"},
            "member": None,
        }
    ]
    assert search["source"] == {
        "credit": "Lok Sabha Secretariat",
        "url": "https://sansad.in/ls/members",
        "fetched_at": "2026-12-18T10:17:00+05:30",
    }


def test_an_empty_search_finds_nothing(engine: Engine) -> None:
    site = loaded(engine)

    assert site.get("/search?q=", FETCHED)["results"] == []
    assert site.get("/search", FETCHED)["results"] == []


def test_the_state_list_counts_every_seat_and_the_vacant_ones(engine: Engine) -> None:
    site = loaded(engine)

    states = site.get("/states", FETCHED)["states"]

    assert len(states) == 36
    assert sum(state["seats"] for state in states) == 543
    assert {state["name"]: state["vacant"] for state in states if state["vacant"]} == {
        "Jammu and Kashmir": 1,
        "Meghalaya": 1,
        "West Bengal": 2,
    }
    assert states[0] == {"name": "Andaman and Nicobar Islands", "slug": "andaman-and-nicobar-islands", "seats": 1, "vacant": 0}


def test_a_state_lists_its_constituencies_with_their_current_member_and_marks_vacant_seats(engine: Engine) -> None:
    site = loaded(engine)

    state = site.get("/states/west-bengal", FETCHED)

    assert state["name"] == "West Bengal"
    seats = {seat["constituency"]["name"]: seat["member"] for seat in state["seats"]}
    assert len(seats) == 42
    assert list(seats)[:4] == ["Alipurduars", "Arambag", "Asansol", "Baharampur"]
    assert seats["Basirhat"] is None
    assert seats["Tamluk"] is None
    assert sum(member is None for member in seats.values()) == 2


def test_an_unknown_state_is_not_found(engine: Engine) -> None:
    loaded(engine)

    assert TestClient(create_app(engine, FETCHED)).get("/states/atlantis").status_code == 404


def test_the_member_page_gives_the_register_entry_credited_to_its_source(engine: Engine) -> None:
    site = loaded(engine)

    assert site.get("/members/4022-rajahmundry-andhra-pradesh", FETCHED) == {
        "id": "4022-rajahmundry-andhra-pradesh",
        "mpsno": 4022,
        "name": "D. Purandeswari",
        "sitting": True,
        "constituency": {"name": "Rajahmundry", "state": "Andhra Pradesh", "state_slug": "andhra-pradesh"},
        "party": {
            "name": "Bharatiya Janata Party",
            "short_name": "BJP",
            "as_of": "2026-12-18",
            "recorded_since": "2026-12-18",
        },
        "lok_sabhas": [14, 15, 18],
        "photo": None,
        "profile_url": "https://sansad.in/ls/members/biography/4022?from=members",
        "source": {
            "credit": "Lok Sabha Secretariat",
            "url": "https://sansad.in/ls/members/biography/4022?from=members",
            "fetched_at": "2026-12-18T10:17:00+05:30",
        },
    }


def test_an_unknown_member_is_not_found(engine: Engine) -> None:
    loaded(engine)

    assert TestClient(create_app(engine, FETCHED)).get("/members/1-nowhere").status_code == 404
