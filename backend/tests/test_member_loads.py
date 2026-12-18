"""Loading the Member list again: daily Party snapshots, Members who leave, official
photos, and answers that cannot be trusted."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from doge.api import create_app
from doge.loader import load_members, load_photos
from doge.sansad import FetchFailed, SavedResponse, ShapeChanged
from tests.conftest import FETCHED, MEMBERS, PHOTO, VACANT, Site, at, entry, loaded, names, only, saved

RAJAHMUNDRY = "/members/4022-rajahmundry-andhra-pradesh"
DHARMAPURI = "/members/5814-dharmapuri-tamil-nadu"


def without(members: SavedResponse, mpsno: int) -> SavedResponse:
    """The Member list with one Member gone, as if their seat had fallen vacant."""
    members.body["membersDtoList"].remove(entry(members, mpsno))
    members.body["metaDatasDto"]["totalElements"] -= 1
    return members


def test_each_daily_load_stores_a_party_snapshot_and_the_page_gives_the_latest(engine: Engine) -> None:
    site = loaded(engine)

    # The next day, sansad.in lists the Member under another Party.
    members = saved(MEMBERS)
    entry(members, 4022).update(partyFname="Independent", partySname="Ind.")
    site.transport.saved = [members, saved(VACANT)]
    next_day = at("2026-12-19 06:00")
    load_members(engine, site.client(next_day))

    assert site.get(RAJAHMUNDRY, next_day)["party"] == {
        "name": "Independent",
        "short_name": "Ind.",
        "as_of": "2026-12-19",
        "recorded_since": "2026-12-18",
    }
    # Every other Member's snapshot moved on too.
    assert site.get(DHARMAPURI, next_day)["party"]["as_of"] == "2026-12-19"


def without_fetch_times(page: Any) -> Any:
    if isinstance(page, dict):
        return {key: without_fetch_times(value) for key, value in page.items() if key != "fetched_at"}
    if isinstance(page, list):
        return [without_fetch_times(item) for item in page]
    return page


def test_loading_twice_on_one_day_changes_nothing_but_the_fetch_times(engine: Engine) -> None:
    site = loaded(engine)
    pages = ("/states", "/states/uttar-pradesh", "/search?q=singh", DHARMAPURI)
    before = [site.get(path, FETCHED) for path in pages]

    load_members(engine, site.client(at("2026-12-18 18:00")))

    after = [site.get(path, FETCHED) for path in pages]
    assert [without_fetch_times(page) for page in after] == [without_fetch_times(page) for page in before]
    assert after[3]["source"]["fetched_at"] == "2026-12-18T18:00:00+05:30"


def listed_as(members: SavedResponse, mpsno: int, status: str) -> SavedResponse:
    """The Member list with one Member's status changed, as when they die or resign."""
    entry(members, mpsno).update(status=status)
    return members


@pytest.mark.parametrize(
    ("leave", "last_named"),
    [
        # sansad.in lists a Member who died or resigned with that status: the list of 19 Dec
        # still names them.
        (lambda members: listed_as(members, 5814, "Died"), "2026-12-19T06:00:00+05:30"),
        (lambda members: without(members, 5814), "2026-12-18T10:17:00+05:30"),
    ],
    ids=["listed as died", "gone from the list"],
)
def test_a_member_who_leaves_no_longer_holds_the_constituency(engine: Engine, leave: Any, last_named: str) -> None:
    site = loaded(engine)

    site.transport.saved = [leave(saved(MEMBERS)), saved(VACANT)]
    load_members(engine, site.client(at("2026-12-19 06:00")))

    tamil_nadu = site.get("/states/tamil-nadu", FETCHED)
    assert next(c for c in tamil_nadu["constituencies"] if c["name"] == "Dharmapuri")["member"] is None
    assert "Mani A" not in names(site.get("/search?q=Mani A", FETCHED))
    page = site.get(DHARMAPURI, FETCHED)
    assert page["sitting"] is False
    # Their facts are as the last list that named them gave them.
    assert page["party"]["as_of"] == last_named[:10]
    assert page["source"]["fetched_at"] == last_named


def test_a_changed_answer_fails_loudly_and_keeps_the_members_already_loaded(engine: Engine) -> None:
    site = loaded(engine)

    # sansad.in renames a field the loader relies on.
    members = saved(MEMBERS)
    for e in members.body["membersDtoList"]:
        e["constituencyName"] = e.pop("constName")
    site.transport.saved = [members, saved(VACANT)]
    # The message names the fields the answer has, so what changed can be seen.
    with pytest.raises(ShapeChanged, match="lacks a field the loader reads: .*'constituencyName'"):
        load_members(engine, site.client(at("2026-12-19 06:00")))

    assert site.get("/search?q=Dharmapuri", FETCHED)["results"][0]["member"]["name"] == "Mani A"
    assert site.get(DHARMAPURI, FETCHED)["party"]["as_of"] == "2026-12-18"


@pytest.mark.parametrize(
    ("change", "failure"),
    [
        (lambda members: members.body["metaDatasDto"].update(totalElements=600), "cut short: 545 of 600"),
        (lambda members: entry(members, 5814).update(lastLoksabha=17), "listed as 'Sitting' in Lok Sabha 17"),
        (lambda members: entry(members, 5814).update(status=" "), "empty name, Party, state, Constituency or status"),
        (lambda members: entry(members, 5814).update(lsExpr="18th"), "not a list of numbers"),
        (lambda members: members.body.update(membersDtoList=[]), "list is empty"),
        (lambda members: entry(members, 4022).update(constName="Dharmapuri", stateName="Tamil Nadu"), "more than one"),
    ],
)
def test_an_answer_that_cannot_be_trusted_fails_loudly_and_keeps_the_members(
    engine: Engine, change: Any, failure: str
) -> None:
    site = loaded(engine)

    members = saved(MEMBERS)
    change(members)
    site.transport.saved = [members, saved(VACANT)]
    with pytest.raises(ShapeChanged, match=failure):
        load_members(engine, site.client(at("2026-12-19 06:00")))

    assert site.get(DHARMAPURI, FETCHED)["sitting"] is True
    assert sum(state["vacant"] for state in site.get("/states", FETCHED)["states"]) == 4


def test_lists_that_write_a_constituency_two_ways_fail_loudly(engine: Engine) -> None:
    site = loaded(engine)

    # The vacancy list starts writing a state differently from the Member list.
    vacant = saved(VACANT)
    vacant.body[2]["state"] = "Jammu & Kashmir"
    site.transport.saved = [saved(MEMBERS), vacant]
    with pytest.raises(ShapeChanged, match="name 544 Constituencies, more than the 543 .* Srinagar, Jammu & Kashmir"):
        load_members(engine, site.client(at("2026-12-19 06:00")))

    states = site.get("/states", FETCHED)["states"]
    assert len(states) == 36
    assert sum(state["constituencies"] for state in states) == 543


def test_a_failed_vacancy_list_leaves_the_members_untouched(engine: Engine) -> None:
    site = loaded(engine)

    site.transport.saved = [without(saved(MEMBERS), 5814)]  # the vacancy list answers 404
    with pytest.raises(FetchFailed, match="HTTP 404"):
        load_members(engine, site.client(at("2026-12-19 06:00")))

    assert site.get(DHARMAPURI, FETCHED)["sitting"] is True


def test_our_own_copy_of_the_official_photo_is_served_and_credited(engine: Engine) -> None:
    site = Site(engine, only(saved(MEMBERS), 5814), saved(VACANT), saved(PHOTO))
    load_members(engine, site.client(FETCHED))

    assert load_photos(engine, site.client(at("2026-12-18 10:18"))) == 1

    page = site.get(DHARMAPURI, FETCHED)
    assert page["photo"] == {
        "credit": "Lok Sabha Secretariat",
        "url": "https://sansad.in/getFile/dms/fetch/f67837c8-f1e6-4194-9939-01c9dcd4a09f?source=dsp2",
        "fetched_at": "2026-12-18T10:18:00+05:30",
    }
    response = TestClient(create_app(engine, FETCHED)).get("/people/5814/photo")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content == saved(PHOTO).content
    # A photo we already hold is not fetched again for a while,
    assert load_photos(engine, site.client(at("2027-01-17 10:17"))) == 0
    # then it is, in case sansad.in has replaced it at the same address.
    assert load_photos(engine, site.client(at("2027-01-17 10:19"))) == 1
    assert site.get(DHARMAPURI, FETCHED)["photo"]["fetched_at"] == "2027-01-17T10:19:00+05:30"


def test_a_photo_that_cannot_be_fetched_is_reported_and_the_others_still_load(engine: Engine) -> None:
    not_an_image = saved(PHOTO)
    members = only(saved(MEMBERS), 5814, 4022, 4569)
    rajahmundry_photo = entry(members, 4022)["imageUrl"]
    site = Site(
        engine,
        members,
        saved(VACANT),
        saved(PHOTO),
        SavedResponse(rajahmundry_photo, not_an_image.fetched_at, 200, body={"error": "not found"}),
    )
    load_members(engine, site.client(FETCHED))

    with pytest.raises(ExceptionGroup) as failed:
        load_photos(engine, site.client(at("2026-12-18 10:18")))

    assert sorted(str(e) for e in failed.value.exceptions) == sorted(
        [
            f"the photo is not a JPEG, PNG or WebP image: {rajahmundry_photo}",
            f"HTTP 404: {entry(members, 4569)['imageUrl']}",
        ]
    )
    assert site.get(DHARMAPURI, FETCHED)["photo"] is not None
    assert site.get(RAJAHMUNDRY, FETCHED)["photo"] is None
    assert TestClient(create_app(engine, FETCHED)).get("/people/4022/photo").status_code == 404
