"""The read API: JSON shaped for each page. It is the only part of DOGE that reads the
database for the web app (ADR 0005), and it takes "now" from an injected clock."""

from __future__ import annotations

import datetime as dt
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import Connection, Engine, and_, func, select
from sqlalchemy.dialects.postgresql import distinct_on

from doge import LOK_SABHA
from doge.clock import IST, Clock, today
from doge.db import (
    MEMBERS,
    SITTING_DAYS,
    constituency,
    member,
    party,
    party_snapshot,
    person,
    photo,
    record_source,
    sitting_day,
)
from doge.search import Searchable, search
from doge.slugs import slugify

CREDIT = "Lok Sabha Secretariat"
# sansad.in's own pages for what the Member list says, for citizens to check: the
# API answers behind them also carry personal details, so we do not link to those.
MEMBERS_PAGE = "https://sansad.in/ls/members"


def profile_url(mpsno: int) -> str:
    """A Member's official sansad.in profile, which has their contact details (ADR 0004)."""
    return f"https://sansad.in/ls/members/biography/{mpsno}?from=members"


class SittingDay(BaseModel):
    date: dt.date
    lok_sabha: int
    session: int


class Source(BaseModel):
    credit: str
    url: str
    fetched_at: dt.datetime


class Today(BaseModel):
    date: dt.date
    # Whether today is a Sitting day by the official calendar; not whether the House is sitting now.
    is_sitting_day: bool
    # The first Sitting day after today, if the calendar has one.
    next_sitting_day: SittingDay | None
    source: Source | None


class Party(BaseModel):
    name: str
    short_name: str


class MemberBrief(BaseModel):
    id: str
    name: str
    party: Party


class Constituency(BaseModel):
    name: str
    state: str
    state_slug: str


class Seat(BaseModel):
    constituency: Constituency
    # The sitting Member, or None while the seat is vacant.
    member: MemberBrief | None


class Search(BaseModel):
    query: str
    # True when nothing matched as written, and the results are near spellings.
    near_spellings: bool
    results: list[Seat]
    source: Source | None


class StateBrief(BaseModel):
    name: str
    slug: str
    seats: int
    vacant: int


class States(BaseModel):
    states: list[StateBrief]
    source: Source | None


class State(BaseModel):
    name: str
    slug: str
    seats: list[Seat]
    source: Source | None


class PartyAsOf(Party):
    # The date of the latest daily snapshot, and of the first one: Party history starts there.
    as_of: dt.date
    recorded_since: dt.date


class Member(BaseModel):
    id: str
    mpsno: int
    name: str
    # Whether the Member was in sansad.in's list of sitting Members at the last load.
    sitting: bool
    constituency: Constituency
    party: PartyAsOf
    lok_sabhas: list[int]
    # Our own copy is served at /people/{mpsno}/photo; this credits the original.
    photo: Source | None
    profile_url: str
    source: Source


def create_app(engine: Engine, clock: Clock) -> FastAPI:
    app = FastAPI(title="DOGE read API")

    @app.get("/today")
    def get_today() -> Today:
        day = today(clock)
        with engine.connect() as connection:
            days = connection.execute(
                select(sitting_day)
                .where(sitting_day.c.lok_sabha == LOK_SABHA, sitting_day.c.date >= day)
                .order_by(sitting_day.c.date)
                .limit(2)
            ).all()
            source = _source(connection, SITTING_DAYS)
        is_sitting_day = bool(days) and days[0].date == day
        later = days[1:] if is_sitting_day else days
        return Today(
            date=day,
            is_sitting_day=is_sitting_day,
            next_sitting_day=SittingDay(**later[0]._mapping) if later else None,
            source=source,
        )

    @app.get("/search")
    def get_search(q: str = "") -> Search:
        with engine.connect() as connection:
            seats = _seats(connection)
            source = _members_source(connection)
        found = search(
            q,
            (
                Searchable(
                    seat, seat.constituency.name, seat.constituency.state, seat.member.name if seat.member else None
                )
                for seat in seats
            ),
        )
        return Search(query=q, near_spellings=found.near_spellings, results=found.items, source=source)

    @app.get("/states")
    def get_states() -> States:
        with engine.connect() as connection:
            seats = _seats(connection)
            source = _members_source(connection)
        by_state: dict[str, list[Seat]] = {}
        for seat in seats:
            by_state.setdefault(seat.constituency.state, []).append(seat)
        return States(
            states=[
                StateBrief(
                    name=name,
                    slug=slugify(name),
                    seats=len(state_seats),
                    vacant=sum(seat.member is None for seat in state_seats),
                )
                for name, state_seats in sorted(by_state.items())
            ],
            source=source,
        )

    @app.get("/states/{slug}")
    def get_state(slug: str) -> State:
        with engine.connect() as connection:
            seats = [seat for seat in _seats(connection) if seat.constituency.state_slug == slug]
            source = _members_source(connection)
        if not seats:
            raise HTTPException(404, "No such state")
        return State(name=seats[0].constituency.state, slug=slug, seats=seats, source=source)

    @app.get("/members/{slug}")
    def get_member(slug: str) -> Member:
        latest, first = _latest_party(), _first_snapshot()
        with engine.connect() as connection:
            row = connection.execute(
                select(
                    member.c.slug,
                    member.c.sitting,
                    person.c.mpsno,
                    person.c.name,
                    person.c.lok_sabhas,
                    person.c.photo_url,
                    constituency.c.name.label("constituency"),
                    constituency.c.state,
                    latest.c.party,
                    latest.c.short_name,
                    latest.c.date.label("as_of"),
                    first.c.date.label("recorded_since"),
                    photo.c.fetched_at.label("photo_fetched_at"),
                )
                .join(person, person.c.mpsno == member.c.mpsno)
                .join(constituency, constituency.c.id == member.c.constituency_id)
                .join(latest, latest.c.member_id == member.c.id)
                .join(first, first.c.member_id == member.c.id)
                .outerjoin(photo, photo.c.url == person.c.photo_url)
                .where(member.c.slug == slug, member.c.lok_sabha == LOK_SABHA)
            ).first()
            source = _source(connection, MEMBERS)
        if row is None or source is None:
            raise HTTPException(404, "No such Member")
        profile = profile_url(row.mpsno)
        return Member(
            id=row.slug,
            mpsno=row.mpsno,
            name=row.name,
            sitting=row.sitting,
            constituency=Constituency(name=row.constituency, state=row.state, state_slug=slugify(row.state)),
            party=PartyAsOf(
                name=row.party, short_name=row.short_name, as_of=row.as_of, recorded_since=row.recorded_since
            ),
            lok_sabhas=sorted(row.lok_sabhas),
            photo=(
                Source(credit=CREDIT, url=row.photo_url, fetched_at=row.photo_fetched_at.astimezone(IST))
                if row.photo_fetched_at
                else None
            ),
            profile_url=profile,
            source=Source(credit=CREDIT, url=profile, fetched_at=source.fetched_at),
        )

    @app.get("/people/{mpsno}/photo")
    def get_photo(mpsno: int) -> Response:
        with engine.connect() as connection:
            row = connection.execute(
                select(photo.c.media_type, photo.c.content)
                .join(person, person.c.photo_url == photo.c.url)
                .where(person.c.mpsno == mpsno)
            ).first()
        if row is None:
            raise HTTPException(404, "No photo")
        return Response(content=row.content, media_type=row.media_type)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


def _seats(connection: Connection) -> list[Seat]:
    """Every Constituency with its sitting Member, or none while it is vacant,
    in order of state and then Constituency."""
    latest = _latest_party()
    rows = connection.execute(
        select(
            constituency.c.name.label("constituency"),
            constituency.c.state,
            member.c.slug,
            person.c.name,
            latest.c.party,
            latest.c.short_name,
        )
        .outerjoin(
            member,
            and_(
                member.c.constituency_id == constituency.c.id,
                member.c.sitting,
                member.c.lok_sabha == LOK_SABHA,
            ),
        )
        .outerjoin(person, person.c.mpsno == member.c.mpsno)
        .outerjoin(latest, latest.c.member_id == member.c.id)
        .order_by(constituency.c.state, constituency.c.name)
    ).all()
    return [_seat(row) for row in rows]


def _seat(row: Any) -> Seat:
    return Seat(
        constituency=Constituency(name=row.constituency, state=row.state, state_slug=slugify(row.state)),
        member=(
            MemberBrief(id=row.slug, name=row.name, party=Party(name=row.party, short_name=row.short_name))
            if row.slug
            else None
        ),
    )


def _latest_party() -> Any:
    """Each Member's latest Party snapshot, with the Party's names."""
    return (
        select(party_snapshot.c.member_id, party_snapshot.c.date, party.c.name.label("party"), party.c.short_name)
        .join(party, party.c.id == party_snapshot.c.party_id)
        .ext(distinct_on(party_snapshot.c.member_id))
        .order_by(party_snapshot.c.member_id, party_snapshot.c.date.desc())
        .subquery()
    )


def _first_snapshot() -> Any:
    return (
        select(party_snapshot.c.member_id, func.min(party_snapshot.c.date).label("date"))
        .group_by(party_snapshot.c.member_id)
        .subquery()
    )


def _source(connection: Connection, record_type: str) -> Source | None:
    row = connection.execute(select(record_source).where(record_source.c.record_type == record_type)).first()
    return Source(credit=CREDIT, url=row.url, fetched_at=row.fetched_at.astimezone(IST)) if row else None


def _members_source(connection: Connection) -> Source | None:
    source = _source(connection, MEMBERS)
    return Source(credit=CREDIT, url=MEMBERS_PAGE, fetched_at=source.fetched_at) if source else None
