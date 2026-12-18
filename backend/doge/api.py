"""The read API: JSON shaped for each page. It is the only part of DOGE that reads the
database for the web app (ADR 0005), and it takes "now" from an injected clock."""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Collection, Sequence
from itertools import pairwise
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import ColumnElement, Connection, Engine, Subquery, and_, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on

from doge import LOK_SABHA
from doge.bills import Stage, text_as_introduced
from doge.clock import IST, Clock, today
from doge.db import (
    BILLS,
    MEMBERS,
    MINISTERS,
    SITTING_DAYS,
    VACANT_CONSTITUENCIES,
    bill,
    bill_document,
    bill_text,
    constituency,
    debate_dates_source,
    member,
    ministry,
    office,
    office_ministry,
    party,
    party_snapshot,
    person,
    photo,
    record_source,
    sitting,
    sitting_day,
    sitting_period,
)
from doge.offices import MinisterLevel, OfficeKind
from doge.sansad import SANSAD, BillDocument, BillKind, BillStatus, House, profile_url
from doge.search import Searchable, search
from doge.slugs import slugify

CREDIT = "Lok Sabha Secretariat"
RAJYA_SABHA_CREDIT = "Rajya Sabha Secretariat"
# sansad.in's own pages for what the Member list and the Council of Ministers list say,
# for citizens to check: the API answers behind them also carry personal details, so
# we do not link to those.
MEMBERS_PAGE = "https://sansad.in/ls/members"
COUNCIL_PAGE = "https://sansad.in/ls/members/in-council-of-ministers"
# sansad.in's own page for each Session's debates, where citizens can read the debates of
# each day the House sat: the answer the loader reads lists only their dates.
DEBATES_PAGE = "https://sansad.in/ls/debates/uncorrected"

# sansad.in's own pages for each House's Bills, where citizens can check what the Bills
# list says: the list the loader reads is the JSON behind them.
BILLS_PAGES = {
    House.LOK_SABHA: "https://sansad.in/ls/legislation/bills",
    House.RAJYA_SABHA: "https://sansad.in/rs/legislation/bills",
}

# Ministers' levels, most senior first.
SENIORITY = list(MinisterLevel)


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
    # How many Sittings its debates show, and how many Sitting days are still to come or
    # too recent for their debates to have been released.
    sittings: int
    scheduled: int


class Sessions(BaseModel):
    # Newest first.
    sessions: list[SessionSummary]
    # The calendar, and each Session's debate dates (as of the earliest fetched).
    source: Source | None
    debates_source: Source | None


class SittingPeriodDays(SittingPeriod):
    sittings: list[dt.date]
    scheduled: list[dt.date]


class Sitting(BaseModel):
    date: dt.date
    session: int
    sitting_period: SittingPeriod | None
    # The calendar, which places it in its Session, and its Session's debate dates, which
    # show the House sat that day.
    source: Source | None
    debates_source: Source | None
    # The Bills introduced in or passed by the Lok Sabha that day.
    bills: list[BillMoved]
    # The Bills list of each House whose Bills are listed, as fetched; none until the
    # Bills are loaded.
    bills_sources: list[Source]


class Recess(BaseModel):
    after_sitting_period: int
    first_date: dt.date
    last_date: dt.date


class Session(BaseModel):
    session: int
    # From the first day of its first Sitting period to the last day of its last.
    first_date: dt.date
    last_date: dt.date
    sitting_periods: list[SittingPeriodDays]
    # The gaps between consecutive Sitting periods, in order.
    recesses: list[Recess]
    # Sitting days on which the House did not sit, by its debates.
    not_held: list[dt.date]
    # The calendar, and the Session's debate dates.
    source: Source | None
    debates_source: Source | None
    # The Bills the Lok Sabha passed during the Session, in the order it passed them.
    bills_passed: list[BillBrief]
    # The Bills list of each House whose Bills are listed, as fetched; none until the
    # Bills are loaded.
    bills_sources: list[Source]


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
    # The Person's page, which gathers all their Memberships.
    person_slug: str
    # Every Office the Person held during the 18th Lok Sabha.
    offices: list[Office]
    # The Private Member's Bills they introduced, newest first.
    private_members_bills: list[BillBrief]
    # The Bills list of each House whose Bills are listed, as fetched; none until the
    # Bills are loaded.
    bills_sources: list[Source]


class MinistryBrief(BaseModel):
    slug: str
    name: str


class Office(BaseModel):
    kind: OfficeKind
    # A Minister's level, None for any other Office.
    level: MinisterLevel | None
    ministries: list[MinistryBrief]
    first_date: dt.date
    # None while the Office is still held.
    last_date: dt.date | None
    # The page that gives its dates.
    source: Source


class Membership(BaseModel):
    slug: str
    lok_sabha: int
    constituency: Constituency
    sitting: bool


class Person(BaseModel):
    slug: str
    name: str
    # "LS" for a Member of the Lok Sabha; "RS" for a Minister who sits in the Rajya
    # Sabha, who has no Lok Sabha Membership and so no Record.
    house: House
    # Our own copy is served at /people/{slug}/photo; this credits the original.
    photo: Source | None
    memberships: list[Membership]
    offices: list[Office]
    profile_url: str
    # Where their name and photo come from.
    source: Source | None
    # The Government Bills whose text as introduced names them in charge, newest first.
    # A Member's Private Member's Bills are on their Member page.
    bills_in_charge: list[BillBrief]
    # The Bills list of each House whose Bills are listed, as fetched; none until the
    # Bills are loaded.
    bills_sources: list[Source]


class PersonBrief(BaseModel):
    slug: str
    name: str


class MinistryHolder(BaseModel):
    """A Minister who holds a Ministry today, and since when."""

    person: PersonBrief
    level: MinisterLevel
    first_date: dt.date
    source: Source


class Ministry(BaseModel):
    slug: str
    name: str
    # Who holds it today, most senior level first.
    ministers: list[MinistryHolder]
    # The Council of Ministers list the Ministers were checked against.
    source: Source | None


class MinistryPage(Ministry):
    # Its Government Bills, newest first.
    bills: list[BillBrief]
    # The Bills list of each House whose Bills are listed, as fetched; none until the
    # Bills are loaded.
    bills_sources: list[Source]


class Ministries(BaseModel):
    ministries: list[Ministry]
    source: Source | None


class BillBrief(BaseModel):
    slug: str
    # The House it was introduced in, which numbers it as it writes numbers: "158", "LIV".
    house: House
    number: str
    year: int
    title: str
    kind: BillKind
    # In the Bills list's words, except where the list's own dates show the Bill went
    # further (an assent date with the status Passed), which the loader reports; None when
    # its entries give more than one status and its dates do not settle which.
    status: BillStatus | None
    introduced_date: dt.date


class BillStage(BaseModel):
    stage: Stage
    # The House that introduced or passed it; None for the President's assent.
    house: House | None
    # None until the Bill reaches the stage, and for a stage it is past but the source
    # gives no date for.
    date: dt.date | None


class InCharge(BaseModel):
    """Who is in charge of a Bill: the Minister for a Government Bill, the Member who
    introduced a Private Member's Bill."""

    # As the source gives it: the line on the back cover of a Government Bill's text
    # ("Shri Amit Shah, Minister of Home Affairs and Cooperation"), or the Member's name
    # in the Bills list ("Shashi Tharoor Dr.").
    as_given: str
    # The Person it names; None when the name matches no one loaded, or more than one.
    person: PersonBrief | None
    # Their Member page, for the Member in charge of a Private Member's Bill.
    member_slug: str | None
    # The Bill's text, for a Minister; the Bills list, for a Member.
    source: Source


class Act(BaseModel):
    number: str
    year: int | None


class Document(BaseModel):
    kind: BillDocument
    url: str


class Bill(BillBrief):
    category: str | None
    # The Ministry it belongs to, when the Bills list's name for it matches one loaded;
    # `ministry_as_given` is that name as the list writes it ("HOME AFFAIRS").
    ministry: MinistryBrief | None
    ministry_as_given: str | None
    in_charge: InCharge | None
    # Its stages in both Houses: introduced and passed in its own House, passed in the
    # other, then assent, each with its own date.
    stages: list[BillStage]
    act: Act | None
    # Links to the official texts on sansad.in; DOGE does not keep copies (ADR 0004).
    documents: list[Document]
    # The Bills list, credited to the House it was introduced in.
    source: Source


class Bills(BaseModel):
    # Newest first.
    bills: list[BillBrief]
    sources: list[Source]


class BillMoved(BaseModel):
    """A Bill that reached one or more of the Lok Sabha's stages on a day."""

    bill: BillBrief
    stages: list[BillStage]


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
        with engine.connect() as connection:
            days = _sitting_days(connection)
            sittings = _sittings(connection)
            periods = _sitting_periods(connection)
            source = _source(connection, SITTING_DAYS)
            numbers = sorted({row.session for row in (*days, *sittings)}, reverse=True)
            debates_source = _debates_source(connection, numbers)
        return Sessions(
            sessions=[
                SessionSummary(
                    session=number,
                    sitting_periods=[_period(p) for p in periods if p.session == number],
                    sittings=sum(1 for s in sittings if s.session == number),
                    scheduled=sum(1 for d in days if d.session == number and d.held is None),
                )
                for number in numbers
            ],
            source=source,
            debates_source=debates_source,
        )

    @app.get("/sessions/{number}")
    def get_session(number: int) -> Session:
        with engine.connect() as connection:
            days = _sitting_days(connection, number)
            sittings = [row.date for row in _sittings(connection, number)]
            periods = _sitting_periods(connection, number)
            source = _source(connection, SITTING_DAYS)
            debates_source = _debates_source(connection, [number])
            dates = sorted({*sittings, *(d.date for d in days)})
            if not dates:
                raise HTTPException(404, f"Session {number} is not in the {LOK_SABHA}th Lok Sabha's calendar")
            first_date = periods[0].first_date if periods else dates[0]
            last_date = periods[-1].last_date if periods else dates[-1]
            bills_passed = _bill_briefs(
                connection,
                bill.c.passed_lok_sabha_date.between(first_date, last_date),
                order=(bill.c.passed_lok_sabha_date, bill.c.id),
            )
            bills_sources = _bills_sources(connection, bills_passed)
        scheduled = [d.date for d in days if d.held is None]
        return Session(
            session=number,
            first_date=first_date,
            last_date=last_date,
            sitting_periods=[
                SittingPeriodDays(
                    number=p.number,
                    first_date=p.first_date,
                    last_date=p.last_date,
                    sittings=[d for d in sittings if _within(d, p)],
                    scheduled=[d for d in scheduled if _within(d, p)],
                )
                for p in periods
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
            not_held=[d.date for d in days if d.held is False],
            source=source,
            debates_source=debates_source,
            bills_passed=bills_passed,
            bills_sources=bills_sources,
        )

    @app.get("/sittings/{date}")
    def get_sitting(date: dt.date) -> Sitting:
        with engine.connect() as connection:
            row = connection.execute(
                select(sitting.c.session).where(sitting.c.lok_sabha == LOK_SABHA, sitting.c.date == date)
            ).first()
            if row is None:
                raise HTTPException(404, f"{date} is not a Sitting of the {LOK_SABHA}th Lok Sabha")
            period = next((p for p in _sitting_periods(connection, row.session) if _within(date, p)), None)
            source = _source(connection, SITTING_DAYS)
            debates_source = _debates_source(connection, [row.session])
            # Only the Lok Sabha's own stages: a Bill introduced in it or passed by it that
            # day. The Rajya Sabha's stages and assent are on the Bill's page.
            moved = connection.execute(
                select(bill)
                .where(
                    or_(
                        and_(bill.c.house == House.LOK_SABHA, bill.c.introduced_date == date),
                        bill.c.passed_lok_sabha_date == date,
                    )
                )
                .order_by(bill.c.house, bill.c.year, bill.c.id)
            ).all()
            bills = [
                BillMoved(
                    bill=_bill_brief(b),
                    stages=[s for s in _stages(b) if s.house == House.LOK_SABHA and s.date == date],
                )
                for b in moved
            ]
            bills_sources = _bills_sources(connection, [b.bill for b in bills])
        return Sitting(
            date=date,
            session=row.session,
            sitting_period=_period(period) if period else None,
            source=source,
            debates_source=debates_source,
            bills=bills,
            bills_sources=bills_sources,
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
                    person.c.id.label("person_id"),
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
            offices = _offices(connection, row.person_id)
            private_members_bills = _bill_briefs(
                connection, bill.c.in_charge_person_id == row.person_id, bill.c.kind == BillKind.PRIVATE_MEMBER
            )
            bills_sources = _bills_sources(connection, private_members_bills)
        profile = profile_url(House.LOK_SABHA, row.mpsno)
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
            person_slug=_person_slug(row.mpsno, None, row.name),
            offices=offices,
            private_members_bills=private_members_bills,
            bills_sources=bills_sources,
        )

    @app.get("/people/{slug}")
    def get_person(slug: str) -> Person:
        with engine.connect() as connection:
            row = connection.execute(
                select(person, photo.c.fetched_at.label("photo_fetched_at"))
                .outerjoin(photo, photo.c.url == person.c.photo_url)
                .where(_person_named(slug))
            ).first()
            if row is None:
                raise HTTPException(404, "No such Person")
            memberships = connection.execute(
                select(member.c.slug, member.c.lok_sabha, member.c.sitting, constituency.c.name, constituency.c.state)
                .join(constituency, constituency.c.id == member.c.constituency_id)
                .where(member.c.mpsno == row.mpsno)
                .order_by(member.c.lok_sabha.desc(), member.c.sitting.desc(), constituency.c.name)
            ).all()
            listed_at = connection.execute(
                select(func.max(member.c.listed_at)).where(member.c.mpsno == row.mpsno)
            ).scalar_one()
            offices = _offices(connection, row.id)
            council = _source(connection, MINISTERS)
            bills_in_charge = _bill_briefs(
                connection, bill.c.in_charge_person_id == row.id, bill.c.kind == BillKind.GOVERNMENT
            )
            bills_sources = _bills_sources(connection, bills_in_charge)
        house = House.LOK_SABHA if row.mpsno is not None else House.RAJYA_SABHA
        number = row.mpsno if house is House.LOK_SABHA else row.rs_mpsno
        profile = profile_url(house, number)
        if house is House.LOK_SABHA:
            source = Source(credit=CREDIT, url=profile, fetched_at=listed_at.astimezone(IST)) if listed_at else None
        else:
            source = _council(council)
        return Person(
            slug=_person_slug(row.mpsno, row.rs_mpsno, row.name),
            name=row.name,
            house=house,
            photo=(
                Source(
                    credit=_credit(house),
                    url=row.photo_url,
                    fetched_at=row.photo_fetched_at.astimezone(IST),
                )
                if row.photo_fetched_at
                else None
            ),
            memberships=[
                Membership(
                    slug=m.slug, lok_sabha=m.lok_sabha, constituency=_constituency(m.name, m.state), sitting=m.sitting
                )
                for m in memberships
            ],
            offices=offices,
            profile_url=profile,
            source=source,
            bills_in_charge=bills_in_charge,
            bills_sources=bills_sources,
        )

    @app.get("/people/{slug}/photo")
    def get_photo(slug: str) -> Response:
        with engine.connect() as connection:
            row = connection.execute(
                select(photo.c.media_type, photo.c.content)
                .join(person, person.c.photo_url == photo.c.url)
                .where(_person_named(slug))
            ).first()
        if row is None:
            raise HTTPException(404, "No photo")
        return Response(content=row.content, media_type=row.media_type)

    @app.get("/ministries")
    def get_ministries() -> Ministries:
        day = today(clock)
        with engine.connect() as connection:
            rows = connection.execute(select(ministry).order_by(ministry.c.name)).all()
            holders = _holders(connection, day)
            source = _source(connection, MINISTERS)
        return Ministries(
            ministries=[
                Ministry(slug=row.slug, name=row.name, ministers=holders.get(row.id, []), source=_council(source))
                for row in sorted(rows, key=lambda row: _sort_name(row.name))
            ],
            source=_council(source),
        )

    @app.get("/ministries/{slug}")
    def get_ministry(slug: str) -> MinistryPage:
        day = today(clock)
        with engine.connect() as connection:
            row = connection.execute(select(ministry).where(ministry.c.slug == slug)).first()
            if row is None:
                raise HTTPException(404, "No such Ministry")
            holders = _holders(connection, day, row.id)
            source = _source(connection, MINISTERS)
            bills = _bill_briefs(connection, bill.c.ministry_id == row.id, bill.c.kind == BillKind.GOVERNMENT)
            bills_sources = _bills_sources(connection, bills)
        return MinistryPage(
            slug=row.slug,
            name=row.name,
            ministers=holders.get(row.id, []),
            source=_council(source),
            bills=bills,
            bills_sources=bills_sources,
        )

    @app.get("/bills")
    def get_bills() -> Bills:
        with engine.connect() as connection:
            bills = _bill_briefs(connection)
            return Bills(bills=bills, sources=_bills_sources(connection, bills))

    @app.get("/bills/{slug}")
    def get_bill(slug: str) -> Bill:
        with engine.connect() as connection:
            row = connection.execute(select(bill).where(bill.c.slug == slug)).first()
            if row is None:
                raise HTTPException(404, "No such Bill")
            documents = connection.execute(
                select(bill_document.c.kind, bill_document.c.url).where(bill_document.c.bill_id == row.id)
            ).all()
            in_charge = _in_charge(connection, row, documents)
            matched = connection.execute(select(ministry).where(ministry.c.id == row.ministry_id)).first()
        house = House(row.house)
        return Bill(
            **_bill_brief(row).model_dump(),
            category=row.category,
            ministry=MinistryBrief(slug=matched.slug, name=matched.name) if matched else None,
            ministry_as_given=row.ministry,
            in_charge=in_charge,
            stages=_stages(row),
            act=Act(number=row.act_number, year=row.act_year) if row.act_number else None,
            documents=[
                Document(kind=d.kind, url=d.url)
                for d in sorted(documents, key=lambda d: list(BillDocument).index(BillDocument(d.kind)))
            ],
            source=Source(credit=_credit(house), url=BILLS_PAGES[house], fetched_at=row.fetched_at.astimezone(IST)),
        )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


def _within(date: dt.date, period: Any) -> bool:
    return bool(period.first_date <= date <= period.last_date)


def _period(row: Any) -> SittingPeriod:
    return SittingPeriod(number=row.number, first_date=row.first_date, last_date=row.last_date)


def _sitting_days(connection: Connection, session: int | None = None) -> Sequence[Any]:
    """The 18th Lok Sabha's Sitting days, of one Session or all, in date order."""
    query = select(sitting_day.c.session, sitting_day.c.date, sitting_day.c.held).where(
        sitting_day.c.lok_sabha == LOK_SABHA
    )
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


_PERSON_KEY = re.compile(r"(rs-)?(\d+)(?:-.*)?")


def _person_slug(mpsno: int | None, rs_mpsno: int | None, name: str) -> str:
    """A Person's address: their Lok Sabha number, or "rs-" and their Rajya Sabha number,
    then their name, which may change: "4022-d-purandeswari", "rs-2288-nirmala-sitharaman"."""
    key = str(mpsno) if mpsno is not None else f"rs-{rs_mpsno}"
    return f"{key}-{slugify(name)}"


def _person_named(slug: str) -> ColumnElement[bool]:
    """Finds a Person by the number their address begins with; the name part can be stale."""
    match = _PERSON_KEY.fullmatch(slug)
    if match is None:
        return person.c.id.is_(None)
    number = int(match.group(2))
    return person.c.rs_mpsno == number if match.group(1) else person.c.mpsno == number


def _office_source(row: Any) -> Source:
    """The page an Office's dates come from: a position history on the Member's or
    Minister's profile, credited to their own House, or one of the Lok Sabha's pages."""
    credit = RAJYA_SABHA_CREDIT if row.source_url.startswith(f"{SANSAD}/rs/") else CREDIT
    return Source(credit=credit, url=row.source_url, fetched_at=row.fetched_at.astimezone(IST))


def _offices(connection: Connection, person_id: int) -> list[Office]:
    """A Person's Offices, those still held first, then the latest first."""
    rows = connection.execute(
        select(office).where(office.c.person_id == person_id).order_by(office.c.first_date.desc(), office.c.id)
    ).all()
    ministries = _office_ministries(connection, [row.id for row in rows])
    offices = [
        Office(
            kind=row.kind,
            level=row.level,
            ministries=ministries.get(row.id, []),
            first_date=row.first_date,
            last_date=row.last_date,
            source=_office_source(row),
        )
        for row in rows
    ]
    return sorted(
        offices,
        key=lambda o: (o.last_date is not None, -o.first_date.toordinal(), SENIORITY.index(o.level) if o.level else 0),
    )


def _office_ministries(connection: Connection, office_ids: list[int]) -> dict[int, list[MinistryBrief]]:
    found: dict[int, list[MinistryBrief]] = {}
    for row in connection.execute(
        select(office_ministry.c.office_id, ministry.c.slug, ministry.c.name)
        .join(ministry, ministry.c.id == office_ministry.c.ministry_id)
        .where(office_ministry.c.office_id.in_(office_ids))
        .order_by(office_ministry.c.office_id, ministry.c.name)
    ):
        found.setdefault(row.office_id, []).append(MinistryBrief(slug=row.slug, name=row.name))
    return found


def _holders(connection: Connection, day: dt.date, ministry_id: int | None = None) -> dict[int, list[MinistryHolder]]:
    """Who holds each Ministry on a day, most senior level first, then by name."""
    query = (
        select(
            office_ministry.c.ministry_id,
            office.c.level,
            office.c.first_date,
            office.c.source_url,
            office.c.fetched_at,
            person.c.mpsno,
            person.c.rs_mpsno,
            person.c.name,
        )
        .join(office, office.c.id == office_ministry.c.office_id)
        .join(person, person.c.id == office.c.person_id)
        .where(
            office.c.kind == OfficeKind.MINISTER,
            office.c.first_date <= day,
            or_(office.c.last_date.is_(None), office.c.last_date >= day),
        )
    )
    if ministry_id is not None:
        query = query.where(office_ministry.c.ministry_id == ministry_id)
    holders: dict[int, list[MinistryHolder]] = {}
    for row in sorted(connection.execute(query).all(), key=lambda r: (SENIORITY.index(r.level), r.name)):
        holders.setdefault(row.ministry_id, []).append(
            MinistryHolder(
                person=PersonBrief(slug=_person_slug(row.mpsno, row.rs_mpsno, row.name), name=row.name),
                level=row.level,
                first_date=row.first_date,
                source=_office_source(row),
            )
        )
    return holders


def _council(source: Source | None) -> Source | None:
    """The Council of Ministers list's fetch, credited to its page on sansad.in."""
    return Source(credit=CREDIT, url=COUNCIL_PAGE, fetched_at=source.fetched_at) if source else None


def _sort_name(name: str) -> str:
    """Ministries in order of their subject: "Ministry of Defence" under D, as is the
    "Department of Space" under S."""
    return re.sub(r"^(?:ministry|department) of ", "", name.lower())


def _sittings(connection: Connection, session: int | None = None) -> Sequence[Any]:
    """The 18th Lok Sabha's Sittings, of one Session or all, in date order."""
    query = select(sitting.c.session, sitting.c.date).where(sitting.c.lok_sabha == LOK_SABHA)
    if session is not None:
        query = query.where(sitting.c.session == session)
    return connection.execute(query.order_by(sitting.c.date)).all()


def _debates_source(connection: Connection, sessions: Collection[int]) -> Source | None:
    """Where these Sessions' Sittings come from: their debate dates, credited to sansad.in's
    page for their debates, as of the earliest fetched."""
    fetched_at = connection.execute(
        select(func.min(record_source.c.fetched_at)).where(
            record_source.c.record_type.in_([debate_dates_source(n) for n in sessions])
        )
    ).scalar_one()
    return Source(credit=CREDIT, url=DEBATES_PAGE, fetched_at=fetched_at.astimezone(IST)) if fetched_at else None


def _list_sources(connection: Connection) -> ListSources | None:
    members = _source(connection, MEMBERS)
    if members is None:
        return None
    return ListSources(
        members=Source(credit=CREDIT, url=MEMBERS_PAGE, fetched_at=members.fetched_at),
        vacant_constituencies=_source(connection, VACANT_CONSTITUENCIES),
    )


def _credit(house: House) -> str:
    return CREDIT if house is House.LOK_SABHA else RAJYA_SABHA_CREDIT


def _bill_brief(row: Any) -> BillBrief:
    return BillBrief(
        slug=row.slug,
        house=row.house,
        number=row.number,
        year=row.year,
        title=row.title,
        kind=row.kind,
        status=row.status,
        introduced_date=row.introduced_date,
    )


def _bill_briefs(
    connection: Connection, *where: ColumnElement[bool], order: Sequence[Any] = (bill.c.introduced_date.desc(), bill.c.id)
) -> list[BillBrief]:
    """The Bills that meet every condition, newest first unless `order` says otherwise."""
    return [_bill_brief(row) for row in connection.execute(select(bill).where(*where).order_by(*order))]


def _stages(row: Any) -> list[BillStage]:
    """A Bill's stages in both Houses: introduced and passed in its own House, passed in
    the other, then assent."""
    own = House(row.house)
    other = House.RAJYA_SABHA if own is House.LOK_SABHA else House.LOK_SABHA
    passed = {House.LOK_SABHA: row.passed_lok_sabha_date, House.RAJYA_SABHA: row.passed_rajya_sabha_date}
    return [
        BillStage(stage=Stage.INTRODUCED, house=own, date=row.introduced_date),
        BillStage(stage=Stage.PASSED, house=own, date=passed[own]),
        BillStage(stage=Stage.PASSED, house=other, date=passed[other]),
        BillStage(stage=Stage.ASSENTED, house=None, date=row.assented_date),
    ]


def _in_charge(connection: Connection, row: Any, documents: Sequence[Any]) -> InCharge | None:
    """Who is in charge of a Bill, with the Person their name matched and where it comes
    from: the back cover of a Government Bill's text, or the Bills list."""
    if row.in_charge is None:
        return None
    house = House(row.house)
    person_row = (
        connection.execute(select(person).where(person.c.id == row.in_charge_person_id)).first()
        if row.in_charge_person_id is not None
        else None
    )
    member_slug = None
    if row.kind == BillKind.PRIVATE_MEMBER and person_row is not None:
        member_slug = connection.execute(
            select(member.c.slug)
            .where(member.c.mpsno == person_row.mpsno, member.c.lok_sabha == LOK_SABHA)
            .order_by(member.c.sitting.desc(), member.c.listed_at.desc())
            .limit(1)
        ).scalar_one_or_none()
    text = text_as_introduced(documents)
    read_at = (
        connection.execute(select(bill_text.c.fetched_at).where(bill_text.c.url == text)).scalar_one_or_none()
        if row.kind == BillKind.GOVERNMENT and text
        else None
    )
    source = (
        Source(credit=_credit(house), url=text, fetched_at=read_at.astimezone(IST))
        if text and read_at
        else Source(credit=_credit(house), url=BILLS_PAGES[house], fetched_at=row.fetched_at.astimezone(IST))
    )
    return InCharge(
        as_given=row.in_charge,
        person=(
            PersonBrief(
                slug=_person_slug(person_row.mpsno, person_row.rs_mpsno, person_row.name), name=person_row.name
            )
            if person_row
            else None
        ),
        member_slug=member_slug,
        source=source,
    )


def _bills_sources(connection: Connection, bills: Sequence[BillBrief]) -> list[Source]:
    """Where a list of Bills comes from: the Bills list of each House whose Bills are in
    it, credited to its Secretariat, as fetched. A list with no Bills in it credits the
    Lok Sabha's, which was read to find none; nothing is credited before the Bills are loaded."""
    loaded = _source(connection, BILLS)
    if loaded is None:
        return []
    houses = {b.house for b in bills} or {House.LOK_SABHA}
    fetched = dict(connection.execute(select(bill.c.house, func.min(bill.c.fetched_at)).group_by(bill.c.house)).all())
    return [
        Source(
            credit=_credit(house), url=BILLS_PAGES[house], fetched_at=fetched.get(house, loaded.fetched_at).astimezone(IST)
        )
        for house in House
        if house in houses
    ]
