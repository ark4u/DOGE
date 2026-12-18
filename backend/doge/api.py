"""The read API: JSON shaped for each page. It is the only part of DOGE that reads the
database for the web app (ADR 0005), and it takes "now" from an injected clock."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from itertools import pairwise
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import Connection, Engine, Subquery, and_, func, select
from sqlalchemy.dialects.postgresql import distinct_on

from doge import LOK_SABHA
from doge.clock import IST, Clock, today
from doge.db import (
    MEMBERS,
    SITTING_DAYS,
    VACANT_CONSTITUENCIES,
    constituency,
    member,
    party,
    party_snapshot,
    person,
    photo,
    record_source,
    sitting_day,
    sitting_period,
)
from doge.search import Searchable, search
from doge.slugs import slugify

CREDIT = "Lok Sabha Secretariat"
# sansad.in's own page for what the Member list says, for citizens to check: the API
# answer behind it also carries personal details, so we do not link to that.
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


class SittingPeriod(BaseModel):
    number: int
    first_date: dt.date
    last_date: dt.date


class SessionSummary(BaseModel):
    session: int
    sitting_periods: list[SittingPeriod]
    # How many of its Sitting days have been held as Sittings, and how many are still to come.
    sittings: int
    scheduled: int


class Sessions(BaseModel):
    # Newest first.
    sessions: list[SessionSummary]
    source: Source | None


class SittingPeriodDays(SittingPeriod):
    sittings: list[dt.date]
    scheduled: list[dt.date]


class Sitting(BaseModel):
    date: dt.date
    session: int
    sitting_period: SittingPeriod | None
    source: Source | None


class Recess(BaseModel):
    after_sitting_period: int
    first_date: dt.date
    last_date: dt.date


class Session(BaseModel):
    session: int
    first_date: dt.date
    last_date: dt.date
    sitting_periods: list[SittingPeriodDays]
    # The gaps between consecutive Sitting periods, in order.
    recesses: list[Recess]
    source: Source | None


class Party(BaseModel):
    name: str
    short_name: str


class MemberBrief(BaseModel):
    slug: str
    name: str
    party: Party


class Constituency(BaseModel):
    name: str
    state: str
    state_slug: str


class ConstituencyWithMember(Constituency):
    # The sitting Member, or None while the Constituency is vacant.
    member: MemberBrief | None


class ListSources(BaseModel):
    """Where a list of Constituencies comes from: who holds each comes from the Member
    list, and the vacant Constituencies it cannot name from the vacancy list."""

    members: Source
    vacant_constituencies: Source | None


class Search(BaseModel):
    query: str
    # True when nothing matched as written, and the results are near spellings.
    near_spellings: bool
    results: list[ConstituencyWithMember]
    sources: ListSources | None


class StateBrief(BaseModel):
    name: str
    slug: str
    constituencies: int
    vacant: int


class States(BaseModel):
    states: list[StateBrief]
    sources: ListSources | None


class State(BaseModel):
    name: str
    slug: str
    constituencies: list[ConstituencyWithMember]
    sources: ListSources | None


class PartyAsOf(Party):
    # The date of the latest daily snapshot, and of the first one: Party history starts there.
    as_of: dt.date
    recorded_since: dt.date


class Member(BaseModel):
    slug: str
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
    # The Member list that last named the Member, credited to their profile page.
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

    @app.get("/sessions")
    def get_sessions() -> Sessions:
        day = today(clock)
        with engine.connect() as connection:
            days = _sitting_days(connection)
            periods = _sitting_periods(connection)
            source = _source(connection, SITTING_DAYS)
        sessions = []
        for number in sorted({row.session for row in days}, reverse=True):
            dates = [row.date for row in days if row.session == number]
            sessions.append(
                SessionSummary(
                    session=number,
                    sitting_periods=[_period(p) for p in periods if p.session == number],
                    sittings=sum(1 for d in dates if _held(d, day)),
                    scheduled=sum(1 for d in dates if not _held(d, day)),
                )
            )
        return Sessions(sessions=sessions, source=source)

    @app.get("/sessions/{number}")
    def get_session(number: int) -> Session:
        day = today(clock)
        with engine.connect() as connection:
            dates = [row.date for row in _sitting_days(connection, number)]
            periods = _sitting_periods(connection, number)
            source = _source(connection, SITTING_DAYS)
        if not dates:
            raise HTTPException(404, f"Session {number} is not in the {LOK_SABHA}th Lok Sabha's calendar")
        in_period = [[d for d in dates if _within(d, p)] for p in periods]
        return Session(
            session=number,
            first_date=dates[0],
            last_date=dates[-1],
            sitting_periods=[
                SittingPeriodDays(
                    number=p.number,
                    first_date=p.first_date,
                    last_date=p.last_date,
                    sittings=[d for d in period_dates if _held(d, day)],
                    scheduled=[d for d in period_dates if not _held(d, day)],
                )
                for p, period_dates in zip(periods, in_period, strict=True)
            ],
            recesses=[
                Recess(
                    after_sitting_period=before.number,
                    first_date=before.last_date + dt.timedelta(days=1),
                    last_date=after.first_date - dt.timedelta(days=1),
                )
                for before, after in pairwise(periods)
                if after.first_date - before.last_date > dt.timedelta(days=1)
            ],
            source=source,
        )

    @app.get("/sittings/{date}")
    def get_sitting(date: dt.date) -> Sitting:
        with engine.connect() as connection:
            row = connection.execute(
                select(sitting_day.c.session).where(sitting_day.c.lok_sabha == LOK_SABHA, sitting_day.c.date == date)
            ).first()
            if row is None or not _held(date, today(clock)):
                raise HTTPException(404, f"{date} is not a Sitting of the {LOK_SABHA}th Lok Sabha")
            period = next((p for p in _sitting_periods(connection, row.session) if _within(date, p)), None)
            source = _source(connection, SITTING_DAYS)
        return Sitting(
            date=date,
            session=row.session,
            sitting_period=_period(period) if period else None,
            source=source,
        )

    @app.get("/search")
    def get_search(q: str = "") -> Search:
        with engine.connect() as connection:
            constituencies = _constituencies(connection)
            sources = _list_sources(connection)
        found = search(
            q,
            (Searchable(c, c.name, c.state, c.member.name if c.member else None) for c in constituencies),
        )
        return Search(query=q, near_spellings=found.near_spellings, results=found.items, sources=sources)

    @app.get("/states")
    def get_states() -> States:
        with engine.connect() as connection:
            constituencies = _constituencies(connection)
            sources = _list_sources(connection)
        by_state: dict[str, list[ConstituencyWithMember]] = {}
        for c in constituencies:
            by_state.setdefault(c.state, []).append(c)
        return States(
            states=[
                StateBrief(
                    name=name,
                    slug=slugify(name),
                    constituencies=len(in_state),
                    vacant=sum(c.member is None for c in in_state),
                )
                for name, in_state in sorted(by_state.items())
            ],
            sources=sources,
        )

    @app.get("/states/{slug}")
    def get_state(slug: str) -> State:
        with engine.connect() as connection:
            constituencies = [c for c in _constituencies(connection) if c.state_slug == slug]
            sources = _list_sources(connection)
        if not constituencies:
            raise HTTPException(404, "No such state")
        return State(name=constituencies[0].state, slug=slug, constituencies=constituencies, sources=sources)

    @app.get("/members/{slug}")
    def get_member(slug: str) -> Member:
        latest, first = _latest_party(), _first_snapshot()
        with engine.connect() as connection:
            row = connection.execute(
                select(
                    member.c.slug,
                    member.c.sitting,
                    member.c.listed_at,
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
        if row is None:
            raise HTTPException(404, "No such Member")
        profile = profile_url(row.mpsno)
        return Member(
            slug=row.slug,
            mpsno=row.mpsno,
            name=row.name,
            sitting=row.sitting,
            constituency=_constituency(row.constituency, row.state),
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
            source=Source(credit=CREDIT, url=profile, fetched_at=row.listed_at.astimezone(IST)),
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


def _held(date: dt.date, today: dt.date) -> bool:
    """Whether a Sitting day counts as a Sitting: one the House has met on. The calendar
    cannot tell whether the House has met yet today, so only earlier days count."""
    return date < today


def _within(date: dt.date, period: Any) -> bool:
    return bool(period.first_date <= date <= period.last_date)


def _period(row: Any) -> SittingPeriod:
    return SittingPeriod(number=row.number, first_date=row.first_date, last_date=row.last_date)


def _sitting_days(connection: Connection, session: int | None = None) -> Sequence[Any]:
    """The 18th Lok Sabha's Sitting days, of one Session or all, in date order."""
    query = select(sitting_day.c.session, sitting_day.c.date).where(sitting_day.c.lok_sabha == LOK_SABHA)
    if session is not None:
        query = query.where(sitting_day.c.session == session)
    return connection.execute(query.order_by(sitting_day.c.date)).all()


def _sitting_periods(connection: Connection, session: int | None = None) -> Sequence[Any]:
    """The 18th Lok Sabha's Sitting periods, of one Session or all, in order."""
    query = select(sitting_period).where(sitting_period.c.lok_sabha == LOK_SABHA)
    if session is not None:
        query = query.where(sitting_period.c.session == session)
    return connection.execute(query.order_by(sitting_period.c.session, sitting_period.c.number)).all()



def _constituencies(connection: Connection) -> list[ConstituencyWithMember]:
    """Every Constituency with its sitting Member, or none while it is vacant, in order
    of state and then Constituency."""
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
    return [
        ConstituencyWithMember(
            **_constituency(row.constituency, row.state).model_dump(),
            member=(
                MemberBrief(slug=row.slug, name=row.name, party=Party(name=row.party, short_name=row.short_name))
                if row.slug
                else None
            ),
        )
        for row in rows
    ]


def _constituency(name: str, state: str) -> Constituency:
    return Constituency(name=name, state=state, state_slug=slugify(state))


def _latest_party() -> Subquery:
    """Each Member's latest Party snapshot, with the Party's names."""
    return (
        select(party_snapshot.c.member_id, party_snapshot.c.date, party.c.name.label("party"), party.c.short_name)
        .join(party, party.c.id == party_snapshot.c.party_id)
        .ext(distinct_on(party_snapshot.c.member_id))
        .order_by(party_snapshot.c.member_id, party_snapshot.c.date.desc())
        .subquery()
    )


def _first_snapshot() -> Subquery:
    """The date of each Member's first Party snapshot: their Party history starts there."""
    return (
        select(party_snapshot.c.member_id, func.min(party_snapshot.c.date).label("date"))
        .group_by(party_snapshot.c.member_id)
        .subquery()
    )


def _source(connection: Connection, record_type: str) -> Source | None:
    """Where a kind of record was last loaded from, and when."""
    row = connection.execute(select(record_source).where(record_source.c.record_type == record_type)).first()
    return Source(credit=CREDIT, url=row.url, fetched_at=row.fetched_at.astimezone(IST)) if row else None


def _list_sources(connection: Connection) -> ListSources | None:
    members = _source(connection, MEMBERS)
    if members is None:
        return None
    return ListSources(
        members=Source(credit=CREDIT, url=MEMBERS_PAGE, fetched_at=members.fetched_at),
        vacant_constituencies=_source(connection, VACANT_CONSTITUENCIES),
    )
