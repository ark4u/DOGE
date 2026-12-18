"""Personal details in sansad.in's answers about people never reach DOGE's database,
not even its raw archive (ADR 0004).

These tests read every table whole, because the promise is about everything stored.
"""

from __future__ import annotations

import json

import pytest
from sqlalchemy import Engine, text

from doge.loader import load_members, load_offices
from doge.sansad import FetchFailed, SavedResponse, ShapeChanged
from tests.conftest import FETCHED, MEMBERS, VACANT, Site, saved, saved_offices

# The personal fields sansad.in's Member list carries today, plus a new one it might add.
PERSONAL = {
    "personalPhone": "PERSONAL-9800000001",
    "delhiPhone": "PERSONAL-01123000001",
    "phone": "PERSONAL-01123000002",
    "email": ["PERSONAL-someone@example.com", "PERSONAL-office@mpls.sansad.in"],
    "presentFaddr": "PERSONAL-1 Private Lane, New Delhi",
    "presentLaddr": "PERSONAL-110001",
    "permanentFaddr": "PERSONAL-2 Home Street, Hometown",
    "permanentLaddr": "PERSONAL-600001",
    "dob": "PERSONAL-1970-01-31",
    "age": 56,
    "maritalStatus": "PERSONAL-Married",
    "numberOfSons": 2,
    "numberOfDaughters": 1,
    "familyDetails": {"spouseName": "PERSONAL-Spouse", "fatherName": "PERSONAL-Father"},
}


def everything_stored(engine: Engine) -> str:
    """Every row of every table, as text; byte columns are written out as hex."""
    with engine.connect() as connection:
        tables = connection.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename")
        ).scalars()
        return "\n".join(
            row
            for table in list(tables)
            for row in connection.execute(text(f'SELECT row_to_json(t)::text FROM "{table}" t')).scalars()
        )


def assert_nothing_personal(stored: str) -> None:
    assert "PERSONAL" not in stored
    assert "PERSONAL".encode().hex() not in stored


def test_personal_fields_are_dropped_before_anything_is_stored(engine: Engine) -> None:
    members = saved(MEMBERS)
    for entry in members.body["membersDtoList"]:
        entry.update(PERSONAL)
    site = Site(engine, members, saved(VACANT))

    load_members(engine, site.client(FETCHED))

    stored = everything_stored(engine)
    assert "Purandeswari" in stored  # the public facts are there, in the tables and the raw archive
    assert "Purandeswari".encode().hex() in stored
    assert_nothing_personal(stored)
    # The archive keeps each personal field's name, so a changed answer can be seen,
    # but none of their values, not even the numbers.
    with engine.connect() as connection:
        body = connection.execute(text("SELECT body FROM raw_response WHERE url LIKE '%/member?%'")).scalar_one()
    for archived in json.loads(body)["membersDtoList"]:
        assert {field: archived[field] for field in PERSONAL} == dict.fromkeys(PERSONAL)
    page = site.get("/members/4022-rajahmundry-andhra-pradesh", FETCHED)
    assert_nothing_personal(str(page))


def test_personal_fields_in_the_answers_about_offices_are_dropped_too(engine: Engine) -> None:
    council, *histories = saved_offices()[:-3]
    for minister in council.body:
        minister.update(
            emailList=["PERSONAL-minister@example.com"],
            localPhoneList=["PERSONAL-01123000003"],
            permanentPhoneList=["PERSONAL-9800000002"],
        )
    for history in histories:
        for position in history.body:
            position["mobile"] = "PERSONAL-9800000003"  # a field sansad.in might add
    pages = [
        SavedResponse(
            page.url,
            page.fetched_at,
            page.status,
            content=page.raw()
            .replace(b'"email": null', b'"email": "PERSONAL-officer@example.com"')
            .replace(b'"phoneLocal": null', b'"phoneLocal": "PERSONAL-01123000004"')
            .replace(b'"phonePermanent": null', b'"phonePermanent": "PERSONAL-9800000004"'),
        )
        for page in saved_offices()[-3:]
    ]
    assert all(b"PERSONAL" in page.raw() for page in pages)
    site = Site(engine, saved(MEMBERS), saved(VACANT), council, *histories, *pages)

    load_members(engine, site.client(FETCHED))
    load_offices(engine, site.client(FETCHED))

    stored = everything_stored(engine)
    assert "Nirmala Sitharaman" in stored
    assert "Om Birla" in stored
    assert_nothing_personal(stored)
    for path in ("/people/rs-2288-nirmala-sitharaman", "/members/4716-kota-rajasthan", "/ministries"):
        assert_nothing_personal(str(site.get(path, FETCHED)))


@pytest.mark.parametrize(
    ("status", "failure", "detail"), [(200, ShapeChanged, "not JSON"), (500, FetchFailed, "HTTP 500")]
)
def test_a_member_answer_that_is_not_json_is_archived_without_its_body(
    engine: Engine, status: int, failure: type[Exception], detail: str
) -> None:
    url = saved(MEMBERS).url
    page = b"<html><p>Contact PERSONAL-9800000001, PERSONAL-1 Private Lane</p></html>"
    site = Site(engine, SavedResponse(url, FETCHED.now(), status, content=page), saved(VACANT))

    with pytest.raises(failure, match=detail):
        load_members(engine, site.client(FETCHED))

    stored = everything_stored(engine)
    assert url in stored  # the request is on record
    assert_nothing_personal(stored)
