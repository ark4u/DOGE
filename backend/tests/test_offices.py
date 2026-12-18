"""Offices: Ministers with their levels and Ministries, the Speaker, the Deputy Speaker
and the Leader of the Opposition, loaded from sansad.in's answers of 18 Dec 2026 and
read on the Member, Person and Ministry pages."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select

from doge.api import create_app
from doge.clock import FixedClock
from doge.db import office
from doge.loader import load_members, load_offices, load_photos
from doge.offices import MinisterLevel, OfficeKind
from doge.record import HeldOffice, measure_over
from doge.sansad import SavedResponse, ShapeChanged
from tests.conftest import COUNCIL, FETCHED, MEMBERS, VACANT, Site, at, saved, saved_offices
from tests.test_member_loads import PHOTO, only

LUCKNOW = "/members/4268-lucknow-uttar-pradesh"  # Rajnath Singh
KOTA = "/members/4716-kota-rajasthan"  # Om Birla
RAJAHMUNDRY = "/members/4022-rajahmundry-andhra-pradesh"  # D. Purandeswari
SAMBALPUR = "/members/3999-sambalpur-odisha"  # Dharmendra Pradhan
SITHARAMAN = "/people/rs-2288-nirmala-sitharaman"
RS_PHOTO = "photo-rs-2288-stand-in.json"

LS = "Lok Sabha Secretariat"


def source(url: str, clock: FixedClock = FETCHED, credit: str = LS) -> dict[str, str]:
    return {"credit": credit, "url": url, "fetched_at": clock.now().isoformat()}


def history_page(mpsno: int) -> str:
    return f"https://sansad.in/ls/members/biography/{mpsno}?from=members"


def with_offices(engine: Engine) -> Site:
    """The saved Member list, then the saved Offices, both loaded at FETCHED."""
    site = Site(engine, saved(MEMBERS), saved(VACANT), *saved_offices())
    load_members(engine, site.client(FETCHED))
    load_offices(engine, site.client(FETCHED))
    return site


def answer(site: Site, url_end: str) -> SavedResponse:
    """The saved answer the site gives for a URL, to edit in a test."""
    return next(r for r in site.transport.saved if r.url.endswith(url_end))


def council_entry(site: Site, mpsno: int) -> dict[str, Any]:
    entries: list[dict[str, Any]] = answer(site, "getInCouncilOfMinisters").body
    return next(e for e in entries if e["mpsno"] == mpsno)


def minister(level: str, ministries: dict[str, str], first: str, url: str, last: str | None = None) -> dict[str, Any]:
    return {
        "kind": "minister",
        "level": level,
        "ministries": [{"slug": slug, "name": name} for slug, name in ministries.items()],
        "first_date": first,
        "last_date": last,
        "source": source(url),
    }


def test_a_member_page_gives_the_ministerial_offices_with_level_ministries_and_dates(engine: Engine) -> None:
    site = with_offices(engine)

    page = site.get(LUCKNOW, FETCHED)

    assert page["person_slug"] == "4268-rajnath-singh"
    assert page["offices"] == [
        minister("cabinet_minister", {"defence": "Ministry of Defence"}, "2024-06-09", history_page(4268))
    ]


def test_a_minister_can_hold_two_levels_at_once(engine: Engine) -> None:
    site = with_offices(engine)

    # Jitendra Singh: Independent Charge of two Ministries, and under the Prime Minister in four others.
    assert site.get("/members/4718-udhampur-jammu-and-kashmir", FETCHED)["offices"] == [
        minister(
            "minister_of_state_independent_charge",
            {"earth-sciences": "Ministry of Earth Sciences", "science-and-technology": "Ministry of Science and Technology"},
            "2024-06-09",
            history_page(4718),
        ),
        minister(
            "minister_of_state",
            {
                "department-of-atomic-energy": "Department of Atomic Energy",
                "department-of-space": "Department of Space",
                "personnel-public-grievances-and-pensions": "Ministry of Personnel, Public Grievances and Pensions",
                "prime-minister-s-office": "Prime Minister's Office",
            },
            "2024-06-09",
            history_page(4718),
        ),
    ]
    prime_minister = site.get("/members/4589-varanasi-uttar-pradesh", FETCHED)["offices"]
    assert [(o["level"], len(o["ministries"])) for o in prime_minister] == [("prime_minister", 3)]


def test_the_speaker_and_the_leader_of_the_opposition_come_from_their_pages(engine: Engine) -> None:
    site = with_offices(engine)
    speaker_page = "https://sansad.in/ls/about/speaker"

    # The page gives both of Om Birla's terms; the first ran until the 18th Lok Sabha first sat.
    assert site.get(KOTA, FETCHED)["offices"] == [
        {
            "kind": "speaker",
            "level": None,
            "ministries": [],
            "first_date": "2024-06-26",
            "last_date": None,
            "source": source(speaker_page),
        },
        {
            "kind": "speaker",
            "level": None,
            "ministries": [],
            "first_date": "2019-06-19",
            "last_date": "2024-06-24",
            "source": source(speaker_page),
        },
    ]
    assert site.get("/members/4074-rae-bareli-uttar-pradesh", FETCHED)["offices"] == [
        {
            "kind": "leader_of_the_opposition",
            "level": None,
            "ministries": [],
            "first_date": "2024-06-09",
            "last_date": None,
            "source": source("https://sansad.in/ls/about/leader-of-opposition"),
        }
    ]


def test_a_vacant_office_and_an_undated_end_are_reported_not_guessed(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="doge.loader"):
        site = with_offices(engine)

    assert "deputy_speaker: no present holder: The position of Deputy Speaker has been vacant since May 2019." in (
        caplog.messages
    )
    with engine.connect() as connection:
        assert connection.execute(select(func.count()).where(office.c.kind == OfficeKind.DEPUTY_SPEAKER)).scalar() == 0
    # Dharmendra Pradhan's history leaves his Education Office open, but the Council of
    # Ministers list no longer names him: its end is not published, so it is not loaded.
    assert [m for m in caplog.messages if m.startswith("LS 3999")] == [
        "LS 3999 is not in the Council of Ministers list, but their position history gives no end to their "
        "Office as cabinet_minister since 2024-06-09; it is left out until an end date is published"
    ]
    assert site.get(SAMBALPUR, FETCHED)["offices"] == []
    # Nothing else in the 18th Lok Sabha's answers is in doubt.
    assert [r for r in caplog.records if r.levelno >= logging.WARNING and "3999" not in r.getMessage()] == []


def test_a_ministry_page_names_its_ministers_today(engine: Engine) -> None:
    site = with_offices(engine)
    council = source("https://sansad.in/ls/members/in-council-of-ministers")

    defence = site.get("/ministries/defence", FETCHED)

    assert defence == {
        "slug": "defence",
        "name": "Ministry of Defence",
        "ministers": [
            {
                "person": {"slug": "4268-rajnath-singh", "name": "Rajnath Singh"},
                "level": "cabinet_minister",
                "first_date": "2024-06-09",
                "source": source(history_page(4268)),
            },
            {
                "person": {"slug": "5117-sanjay-seth", "name": "Sanjay Seth"},
                "level": "minister_of_state",
                "first_date": "2024-06-09",
                "source": source(history_page(5117)),
            },
        ],
        "source": council,
    }
    ministries = site.get("/ministries", FETCHED)
    assert ministries["source"] == council
    # In order of subject, departments among them; each with someone who answers for it.
    names = [m["name"] for m in ministries["ministries"]]
    assert len(names) == 56
    assert names[:3] == ["Ministry of Agriculture and Farmers Welfare", "Department of Atomic Energy", "Ministry of Ayush"]
    assert all(m["ministers"] for m in ministries["ministries"])
    site.get("/ministries/no-such-ministry", FETCHED, status=404)


def test_a_rajya_sabha_minister_gets_a_person_page_with_no_record(engine: Engine) -> None:
    # Only her and the Prime Minister, whose history gives the terms of each Council, and
    # one Member, so that only photos with a saved stand-in are fetched.
    council = saved(COUNCIL)
    council.body[:] = [e for e in council.body if e["mpsno"] in (2288, 4589)]
    responses = [r for r in saved_offices() if r.url != council.url]
    site = Site(engine, only(saved(MEMBERS), 5814), saved(VACANT), council, *responses, saved(PHOTO), saved(RS_PHOTO))
    load_members(engine, site.client(FETCHED))
    load_offices(engine, site.client(FETCHED))
    assert load_photos(engine, site.client(at("2026-12-18 10:18"))) == 2

    page = site.get(SITHARAMAN, FETCHED)

    assert page == {
        "slug": "rs-2288-nirmala-sitharaman",
        "name": "Nirmala Sitharaman",  # "Smt." is left out, as on Member pages
        "house": "RS",
        "photo": source(
            "https://sansad.in/getFile/newmembers/photos/P2288.jpg?source=rajyasabha",
            at("2026-12-18 10:18"),
            "Rajya Sabha Secretariat",
        ),
        "memberships": [],
        "offices": [
            {
                "kind": "minister",
                "level": "cabinet_minister",
                "ministries": [
                    {"slug": "corporate-affairs", "name": "Ministry of Corporate Affairs"},
                    {"slug": "finance", "name": "Ministry of Finance"},
                ],
                "first_date": "2024-06-09",
                "last_date": None,
                "source": source("https://sansad.in/rs/members/biography/2288", credit="Rajya Sabha Secretariat"),
            }
        ],
        "profile_url": "https://sansad.in/rs/members/biography/2288",
        "source": source("https://sansad.in/ls/members/in-council-of-ministers"),
    }
    photo = TestClient(create_app(engine, FETCHED)).get("/people/rs-2288/photo")
    assert photo.status_code == 200
    assert photo.content == saved(RS_PHOTO).content
    # She has a Person page, and no Member page: the numbers of the two Houses are apart.
    site.get("/people/2288", FETCHED, status=404)
    assert site.get("/ministries/finance", FETCHED)["ministers"][0]["person"] == {
        "slug": "rs-2288-nirmala-sitharaman",
        "name": "Nirmala Sitharaman",
    }


def test_a_person_page_gathers_their_memberships_and_offices(engine: Engine) -> None:
    site = with_offices(engine)

    page = site.get("/people/4716-om-birla", FETCHED)

    assert page["house"] == "LS"
    assert page["memberships"] == [
        {
            "slug": "4716-kota-rajasthan",
            "lok_sabha": 18,
            "constituency": {"name": "Kota", "state": "Rajasthan", "state_slug": "rajasthan"},
            "sitting": True,
        }
    ]
    assert page["offices"] == site.get(KOTA, FETCHED)["offices"]
    assert page["profile_url"] == history_page(4716)
    assert page["source"] == source(history_page(4716))
    # The address is found by its number, so an older name in it still finds the Person.
    assert site.get("/people/4716", FETCHED)["slug"] == "4716-om-birla"
    assert site.get("/people/4716-someone-else", FETCHED)["slug"] == "4716-om-birla"
    for missing in ("/people/rs-4716", "/people/99999", "/people/om-birla"):
        site.get(missing, FETCHED, status=404)


def test_a_member_who_becomes_a_minister_partway_through_the_term(engine: Engine) -> None:
    site = with_offices(engine)

    # As if, on 5 Jan 2027, D. Purandeswari joined the Council as a Minister of State
    # in the Ministry of Tourism, and Sanjay Seth left it. Neither happened: these
    # edits exist only in this test.
    reshuffle = at("2027-01-05 10:00")
    entries: list[dict[str, Any]] = answer(site, "getInCouncilOfMinisters").body
    leaving = council_entry(site, 5117)
    entries.remove(leaving)
    photo_url = "https://sansad.in/getFile/lsapps/mpimage/photo/4022.jpg?source=lsapps"
    entries.append(leaving | {"mpsno": 4022, "fullName": "Smt. D. Purandeswari", "photoUrl": photo_url})
    answer(site, "mpCode=4022").body.insert(
        0, {"period": "05-Jan-2027 - ", "positionHeld": "Union Minister of State in the Ministry of Tourism"}
    )
    answer(site, "mpCode=5117").body[0]["period"] = "09-Jun-2024 - 04-Jan-2027"
    load_offices(engine, site.client(reshuffle))

    offices = site.get(RAJAHMUNDRY, reshuffle)["offices"]
    assert offices == [
        {
            "kind": "minister",
            "level": "minister_of_state",
            "ministries": [{"slug": "tourism", "name": "Ministry of Tourism"}],
            "first_date": "2027-01-05",
            "last_date": None,
            "source": source(history_page(4022), reshuffle),
        }
    ]
    assert [o["last_date"] for o in site.get("/members/5117-ranchi-jharkhand", reshuffle)["offices"]] == ["2027-01-04"]
    # Each Ministry page names who answers for it on the day.
    tourism = [m["person"]["name"] for m in site.get("/ministries/tourism", reshuffle)["ministers"]]
    assert tourism == ["Gajendra Singh Shekhawat", "D. Purandeswari", "Suresh Gopi"]
    defence = [m["person"]["name"] for m in site.get("/ministries/defence", reshuffle)["ministers"]]
    assert defence == ["Rajnath Singh"]
    before = at("2027-01-04 10:00")
    assert [m["person"]["name"] for m in site.get("/ministries/defence", before)["ministers"]] == [
        "Rajnath Singh",
        "Sanjay Seth",
    ]
    # A figure that does not apply to Ministers is measured over her Sittings before then.
    held = [
        HeldOffice(OfficeKind(o["kind"]), MinisterLevel(o["level"]), date.fromisoformat(o["first_date"]), None)
        for o in offices
    ]
    sittings = [date(2026, 12, 1), date(2026, 12, 18), date(2027, 2, 1)]
    measured = measure_over(sittings, held, not_while={OfficeKind.MINISTER})
    assert measured.sittings == (date(2026, 12, 1), date(2026, 12, 18))
    assert [n.sittings for n in measured.not_applicable] == [(date(2027, 2, 1),)]


def test_an_answer_that_cannot_be_trusted_leaves_the_offices_loaded(engine: Engine) -> None:
    site = with_offices(engine)
    before = site.get(LUCKNOW, FETCHED)["offices"]

    council_entry(site, 4268)["position"] = "Deputy Prime Minister"
    with pytest.raises(ShapeChanged, match="Deputy Prime Minister"):
        load_offices(engine, site.client(at("2026-12-19 06:00")))

    assert site.get(LUCKNOW, FETCHED)["offices"] == before
