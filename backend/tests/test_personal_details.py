"""Personal details in sansad.in's Member answers never reach DOGE's database, not
even its raw archive (ADR 0004).

These tests read every table whole, because the promise is about everything stored.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import Engine, text

from doge.loader import load_members
from doge.clock import IST
from doge.sansad import FetchFailed, SavedResponse, ShapeChanged
from tests.conftest import Site, saved
from tests.test_members import FETCHED, MEMBERS, VACANT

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
    # Neither the values nor the fields' names, as JSON keys ("age" is inside "page").
    for secret in ["PERSONAL", *(f'"{field}"' for field in PERSONAL)]:
        assert secret not in stored
        assert secret.encode().hex() not in stored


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
    page = site.get("/members/4022-rajahmundry-andhra-pradesh", FETCHED)
    assert_nothing_personal(str(page))


@pytest.mark.parametrize(
    ("status", "failure", "detail"), [(200, ShapeChanged, "not JSON"), (500, FetchFailed, "HTTP 500")]
)
def test_a_member_answer_that_is_not_json_is_archived_without_its_body(
    engine: Engine, status: int, failure: type[Exception], detail: str
) -> None:
    url = saved(MEMBERS).url
    page = b"<html><p>Contact PERSONAL-9800000001, PERSONAL-1 Private Lane</p></html>"
    site = Site(engine, SavedResponse(url, datetime.now(IST), status, content=page), saved(VACANT))

    with pytest.raises(failure, match=detail):
        load_members(engine, site.client(FETCHED))

    stored = everything_stored(engine)
    assert url in stored  # the request is on record
    assert_nothing_personal(stored)
