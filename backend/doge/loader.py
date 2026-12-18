"""The loader: turns sansad.in's answers into DOGE's records, idempotently.

Run it with `python -m doge.loader` (reads DATABASE_URL) to run every step, or name
the steps to run: `python -m doge.loader members photos`. For browser tests,
`--replay FILE` answers from saved responses instead of asking sansad.in.

Facts the sources do not give exactly, such as an Office with no end date, are
reported as warnings in the log, never guessed.
"""

from __future__ import annotations

import argparse
import logging
import os
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from itertools import pairwise
from pathlib import Path

from sqlalchemy import Connection, Engine, Table, delete, func, insert, or_, select, update
from sqlalchemy.dialects.postgresql import insert as upsert

from doge import CONSTITUENCIES, FIRST_SITTING, LOK_SABHA
from doge.archive import RawArchive
from doge.bills import Bill, InCharge, Match, Names, describe, in_charge, merge, ministry_key, text_as_introduced
from doge.clock import IST, clock_from_env
from doge.db import (
    BILLS,
    DEPUTY_SPEAKER,
    LEADER_OF_THE_OPPOSITION,
    MEMBERS,
    MINISTERS,
    SITTING_DAYS,
    SPEAKER,
    VACANT_CONSTITUENCIES,
    bill,
    bill_document,
    bill_text,
    constituency,
    debate_dates_source,
    make_engine,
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
from doge.offices import (
    MinisterLevel,
    Ministry,
    OfficeKind,
    Period,
    held_periods,
    ministerial_offices,
    prime_ministers_terms,
)
from doge.sansad import (
    BillKind,
    BillRecord,
    CouncilMinister,
    Fetched,
    House,
    HttpTransport,
    OfficeHolders,
    OfficePage,
    Position,
    Rank,
    ReplayTransport,
    SavedResponse,
    SessionDates,
    ShapeChanged,
    SourceClient,
    SourceError,
    Transport,
    profile_url,
)
from doge.slugs import slugify

# Named, not __name__, so `python -m doge.loader` logs as doge.loader too.
log = logging.getLogger("doge.loader")

# sansad.in releases each day's debates the next day, so a Sitting day missing from the
# debate dates counts as not held only once they were read after that next day.
DEBATES_DELAY = timedelta(days=1)

# A week or more with no Sitting day inside a stated Sitting period is taken as a Recess.
# On 18 Dec 2026 the longest break inside any other stated period of the 18th Lok Sabha
# was 5 days; Session 7 hides a 23-day one.
RECESS_DAYS = 7


def load_sessions(engine: Engine, client: SourceClient) -> int:
    """Replace the 18th Lok Sabha's Sitting days, Sittings and Sitting periods with those
    in sansad.in's calendar and each Session's debate dates, and return how many Sitting
    days and Sittings were loaded.

    The calendar is the plan made before each Session, and sansad.in does not correct it
    when the House skips a scheduled day or sits on another
    (docs/research/sitting-days-with-empty-attendance.md). So the Sittings are the debate
    dates, whether the calendar lists them or not, and a Sitting day not among them was
    not held. Both differences are logged.

    Every answer is read and checked in full before anything is written, so an answer
    that cannot be trusted fails loudly and leaves what is already loaded untouched.
    """
    fetched = client.session_dates()
    sessions = [session for session in fetched.value if session.lok_sabha == LOK_SABHA]
    if not sessions:
        raise ShapeChanged(fetched.url, f"the answer has no {LOK_SABHA}th Lok Sabha")
    days: dict[date, int] = {}
    for session in sessions:
        for day, times in sorted(Counter(session.dates).items()):
            if times > 1:
                log.warning("Session %d lists %s more than once; it is one Sitting day", session.session, day)
            _claim(days, day, session.session, fetched.url)
    debates = {session.session: client.debate_dates(session.session) for session in sessions}
    held: dict[date, bool | None] = {}
    sittings: dict[date, int] = {}
    for session in sessions:
        held |= _held(session, debates[session.session])
        for day in debates[session.session].value:
            _claim(sittings, day, session.session, debates[session.session].url)
    periods = [
        {"lok_sabha": LOK_SABHA, "session": session.session, "number": number, "first_date": first, "last_date": last}
        for session in sessions
        for number, (first, last) in enumerate(
            _sitting_periods(
                session,
                sorted(
                    {day for day, of in sittings.items() if of == session.session}
                    | {day for day in set(session.dates) if held[day] is None}
                ),
            ),
            start=1,
        )
    ]
    with engine.begin() as connection:
        for table in (sitting_day, sitting, sitting_period):
            connection.execute(delete(table).where(table.c.lok_sabha == LOK_SABHA))
        if days:
            connection.execute(
                insert(sitting_day),
                [
                    {"lok_sabha": LOK_SABHA, "date": day, "session": of, "held": held[day]}
                    for day, of in sorted(days.items())
                ],
            )
        if sittings:
            connection.execute(
                insert(sitting),
                [{"lok_sabha": LOK_SABHA, "date": day, "session": of} for day, of in sorted(sittings.items())],
            )
        if periods:
            connection.execute(insert(sitting_period), periods)
        _record_source(connection, SITTING_DAYS, fetched.url, fetched.fetched_at)
        for number, dates in debates.items():
            _record_source(connection, debate_dates_source(number), dates.url, dates.fetched_at)
    return len(days.keys() | sittings.keys())


def _claim(sessions: dict[date, int], day: date, session: int, url: str) -> None:
    """Records which Session a date belongs to, failing loudly if another already has it."""
    if sessions.setdefault(day, session) != session:
        raise ShapeChanged(url, f"{day} is under Sessions {sessions[day]} and {session}")


def _held(session: SessionDates, debates: Fetched[list[date]]) -> dict[date, bool | None]:
    """Whether the House sat on each of a Session's Sitting days, by its debate dates:
    None for a day whose debates may not have been released when they were read.

    Fails loudly on debate dates that cannot be right: one outside the Session, or a
    list that leaves out most of the Sitting days it should have. Logs each Sitting day
    that was not held, and each Sitting the calendar does not list.
    """
    sat = set(debates.value)
    bounds = [*session.dates, *(day for period in session.periods for day in period)]
    first, last = (min(bounds), max(bounds)) if bounds else (date.max, date.min)
    if stray := sorted(day for day in sat if not first <= day <= last):
        raise ShapeChanged(debates.url, f"Session {session.session}'s debate dates include {stray[0]}, outside the Session")
    read_on = debates.fetched_at.astimezone(IST).date()
    held: dict[date, bool | None] = {
        day: True if day in sat else False if day + DEBATES_DELAY < read_on else None for day in set(session.dates)
    }
    missing = sorted(day for day, was in held.items() if was is False)
    past = sum(was is not None for was in held.values())
    # Early adjournments cost a Session a day or a few, not most of it.
    if 2 * len(missing) > past:
        raise ShapeChanged(
            debates.url,
            f"Session {session.session}'s debate dates leave out {len(missing)} of its {past} Sitting days",
        )
    for day in missing:
        log.warning("Session %d lists %s as a Sitting day, but the House did not sit by its debates", session.session, day)
    for day in sorted(sat - set(session.dates)):
        log.warning("Session %d's debates show a Sitting on %s, which its calendar does not list", session.session, day)
    return held


def _sitting_periods(session: SessionDates, dates: list[date]) -> list[tuple[date, date]]:
    """Split a Session's Sittings and Sitting days still to come into its Sitting
    periods, first and last date of each.

    The periods the source states decide which days go together: each day joins the
    stated period that holds it, or else the nearest one. The days then bound each
    period, so where the stated period and the days disagree, the days win and the
    difference is logged. A stated period whose days break for RECESS_DAYS or
    more becomes two Sitting periods with a Recess between them, also logged.
    """
    if not dates:
        return []
    stated = sorted(session.periods)
    if not stated:
        log.warning("Session %d states no Sitting period; its dates are used as one", session.session)
        stated = [(dates[0], dates[-1])]
    groups: list[list[date]] = [[] for _ in stated]
    for day in dates:
        groups[min(range(len(stated)), key=lambda i: _days_outside(day, stated[i]))].append(day)
    periods = []
    for number, ((first, last), group) in enumerate(zip(stated, groups, strict=True), start=1):
        if not group:
            log.warning(
                "Session %d, stated Sitting period %d: %s to %s, but none of its dates fall in it; it is left out",
                session.session, number, first, last,
            )
            continue
        if (group[0], group[-1]) != (first, last):
            log.warning(
                "Session %d, stated Sitting period %d: %s to %s, but its dates run %s to %s; the dates are used",
                session.session, number, first, last, group[0], group[-1],
            )
        run_start = group[0]
        for before, after in pairwise(group):
            if (after - before).days - 1 >= RECESS_DAYS:
                log.warning(
                    "Session %d, stated Sitting period %d: no Sitting day from %s to %s; it is shown as a Recess",
                    session.session, number, before + timedelta(days=1), after - timedelta(days=1),
                )
                periods.append((run_start, before))
                run_start = after
        periods.append((run_start, group[-1]))
    return periods


def _days_outside(day: date, period: tuple[date, date]) -> int:
    first, last = period
    return max((first - day).days, (day - last).days, 0)


def load_members(engine: Engine, client: SourceClient) -> int:
    """Load the 18th Lok Sabha's sitting Members, with their Persons, Constituencies and
    Parties, and store each sitting Member's Party as of today (IST).

    Loading again is safe: records are updated in place, a Member who has left the
    list is marked as no longer sitting, and a second load on the same day replaces
    that day's Party snapshot. Both answers are read and checked in full before
    anything is written, so an answer that cannot be trusted fails loudly and leaves
    the records already loaded untouched.

    A Constituency is vacant when no sitting Member holds it. The vacancy list adds
    the vacant Constituencies the Member list cannot name; where the two lists
    disagree about a Constituency, the Member list wins.
    """
    members = client.sitting_members()
    vacant = client.vacant_constituencies()
    held = Counter((m.state, m.constituency) for m in members.value)
    shared = sorted(f"{name}, {state}" for (state, name), count in held.items() if count > 1)
    if shared:
        raise ShapeChanged(members.url, f"more than one sitting Member for {'; '.join(shared)}")
    slugs = {
        (state, name): slugify(f"{name} {state}")
        for state, name in sorted(set(held) | {(c.state, c.constituency) for c in vacant.value})
    }
    today = members.fetched_at.astimezone(IST).date()

    with engine.begin() as connection:
        short_names = {m.party.name: m.party.short_name for m in members.value}
        party_rows = [{"name": name, "short_name": short_names[name]} for name in sorted(short_names)]
        party_ids = {
            name: id_ for (name,), id_ in _upsert_ids(connection, party, key=("name",), rows=party_rows).items()
        }
        person_upsert = upsert(person).values(
            [
                {"mpsno": m.mpsno, "name": m.name, "lok_sabhas": list(m.lok_sabhas), "photo_url": m.photo_url}
                for m in {m.mpsno: m for m in members.value}.values()
            ]
        )
        connection.execute(
            person_upsert.on_conflict_do_update(
                index_elements=["mpsno"],
                set_={column: person_upsert.excluded[column] for column in ("name", "lok_sabhas", "photo_url")},
            )
        )
        constituency_ids = _upsert_ids(
            connection, constituency, key=("state", "name"), rows=[{"state": s, "name": n} for s, n in slugs]
        )
        # More would mean two answers write one Constituency or state differently.
        known = connection.execute(select(func.count()).select_from(constituency)).scalar_one()
        if known > CONSTITUENCIES:
            new = sorted(f"{name}, {state}" for (state, name) in slugs if (state, name) not in held)
            raise ShapeChanged(
                vacant.url,
                f"the lists name {known} Constituencies, more than the {CONSTITUENCIES} there are; "
                f"vacant ones named: {'; '.join(new)}",
            )
        connection.execute(update(member).where(member.c.lok_sabha == LOK_SABHA).values(sitting=False))
        member_upsert = upsert(member).values(
            [
                {
                    "lok_sabha": LOK_SABHA,
                    "mpsno": m.mpsno,
                    "constituency_id": constituency_ids[(m.state, m.constituency)],
                    "slug": f"{m.mpsno}-{slugs[(m.state, m.constituency)]}",
                    "sitting": True,
                    "listed_at": members.fetched_at,
                }
                for m in members.value
            ]
        )
        member_rows = connection.execute(
            member_upsert.on_conflict_do_update(
                index_elements=["lok_sabha", "mpsno", "constituency_id"],
                set_={column: member_upsert.excluded[column] for column in ("slug", "sitting", "listed_at")},
            ).returning(member.c.mpsno, member.c.constituency_id, member.c.id)
        ).all()
        member_ids = {(mpsno, constituency_id): id_ for mpsno, constituency_id, id_ in member_rows}
        snapshot_upsert = upsert(party_snapshot).values(
            [
                {
                    "member_id": member_ids[(m.mpsno, constituency_ids[(m.state, m.constituency)])],
                    "date": today,
                    "party_id": party_ids[m.party.name],
                }
                for m in members.value
            ]
        )
        connection.execute(
            snapshot_upsert.on_conflict_do_update(
                index_elements=["member_id", "date"], set_={"party_id": snapshot_upsert.excluded.party_id}
            )
        )
        _record_source(connection, MEMBERS, members.url, members.fetched_at)
        _record_source(connection, VACANT_CONSTITUENCIES, vacant.url, vacant.fetched_at)
    return len(members.value)


# The Offices the Lok Sabha's own pages list, and where each one's source is recorded.
OFFICE_PAGES: Mapping[OfficeKind, tuple[OfficePage, str]] = {
    OfficeKind.SPEAKER: (OfficePage.SPEAKER, SPEAKER),
    OfficeKind.DEPUTY_SPEAKER: (OfficePage.DEPUTY_SPEAKER, DEPUTY_SPEAKER),
    OfficeKind.LEADER_OF_THE_OPPOSITION: (OfficePage.LEADER_OF_THE_OPPOSITION, LEADER_OF_THE_OPPOSITION),
}

# The levels a Minister's rank in the Council of Ministers list can stand for.
RANK_LEVELS: Mapping[Rank, frozenset[MinisterLevel]] = {
    Rank.PRIME_MINISTER: frozenset({MinisterLevel.PRIME_MINISTER}),
    Rank.CABINET_MINISTER: frozenset({MinisterLevel.CABINET_MINISTER}),
    Rank.MINISTER_OF_STATE: frozenset(
        {MinisterLevel.MINISTER_OF_STATE_INDEPENDENT_CHARGE, MinisterLevel.MINISTER_OF_STATE}
    ),
}


@dataclass(frozen=True)
class _Office:
    holder: tuple[House, int]
    kind: OfficeKind
    level: MinisterLevel | None
    period: Period
    ministries: tuple[Ministry, ...]
    source_url: str
    fetched_at: datetime


def load_offices(engine: Engine, client: SourceClient) -> int:
    """Replace the Offices held during the 18th Lok Sabha with those the sources give
    now, and return how many were loaded: Ministers with their levels and Ministries,
    the Speaker, the Deputy Speaker and the Leader of the Opposition.

    Who is a Minister today comes from the Council of Ministers list. The dates, levels
    and Ministries of ministerial Offices come from position histories, read for every
    Member of the 18th Lok Sabha (a former Minister is in no other list), every
    Minister in the list, and everyone who held a ministerial Office at the last load.
    The other Offices come from their pages on the Lok Sabha's site. A Minister who
    sits in the Rajya Sabha is added as a Person with no Lok Sabha Membership.

    An Office whose dates the sources do not give exactly is reported and not loaded,
    and so is one held by a Person the Member list does not name: run the members step
    first. Every answer is read and checked before anything is written, so one that
    cannot be trusted fails loudly and leaves the Offices already loaded untouched.
    """
    council = client.council_of_ministers()
    ministers = {(m.house, m.number): m for m in council.value}
    # Each Prime Minister's term brings a new Council, which is how an old Office left
    # open in a history is known to be over. Without the terms, nothing can be trusted.
    prime_minister = next((key for key, m in ministers.items() if m.rank is Rank.PRIME_MINISTER), None)
    if prime_minister is None:
        raise ShapeChanged(council.url, "the Council of Ministers list names no Prime Minister")
    pages = {kind: client.office_holders(page) for kind, (page, _) in OFFICE_PAGES.items()}
    with engine.connect() as connection:
        earlier = connection.execute(
            select(person.c.mpsno, person.c.rs_mpsno)
            .distinct()
            .join(office, office.c.person_id == person.c.id)
            .where(office.c.kind == OfficeKind.MINISTER)
        ).all()
        members = set(connection.execute(select(member.c.mpsno).where(member.c.lok_sabha == LOK_SABHA)).scalars())
    holders = sorted(
        set(ministers)
        | {(House.LOK_SABHA, number) for number in members}
        | {(House.LOK_SABHA, ls) if ls is not None else (House.RAJYA_SABHA, rs) for ls, rs in earlier}
    )
    histories = {holder: client.positions_held(*holder) for holder in holders}
    terms = prime_ministers_terms(_pairs(histories[prime_minister].value))
    if not terms:
        raise ShapeChanged(histories[prime_minister].url, "the Prime Minister's position history gives no term")

    offices = [o for holder, fetched in histories.items() for o in _ministerial(holder, ministers, fetched, terms)]
    offices += [o for kind, fetched in pages.items() for o in _office_holders(kind, fetched)]
    for holder in sorted({o.holder for o in offices if o.holder[0] is House.LOK_SABHA and o.holder[1] not in members}):
        log.warning("%s %d holds an Office but is not a Member of the 18th Lok Sabha; it is left out", *holder)
    offices = [o for o in offices if o.holder[0] is House.RAJYA_SABHA or o.holder[1] in members]

    with engine.begin() as connection:
        people = {(House.LOK_SABHA, number): id_ for number, id_ in connection.execute(
            select(person.c.mpsno, person.c.id).where(person.c.mpsno.is_not(None))
        ).all()}  # fmt: skip
        rajya_sabha = [m for m in council.value if m.house is House.RAJYA_SABHA]
        if rajya_sabha:
            statement = upsert(person).values(
                [{"rs_mpsno": m.number, "name": m.name, "photo_url": m.photo_url} for m in rajya_sabha]
            )
            returned = connection.execute(
                statement.on_conflict_do_update(
                    index_elements=["rs_mpsno"], set_={c: statement.excluded[c] for c in ("name", "photo_url")}
                ).returning(person.c.rs_mpsno, person.c.id)
            ).all()
            people |= {(House.RAJYA_SABHA, number): id_ for number, id_ in returned}
        people |= {(House.RAJYA_SABHA, number): id_ for number, id_ in connection.execute(
            select(person.c.rs_mpsno, person.c.id).where(person.c.rs_mpsno.is_not(None))
        ).all() if (House.RAJYA_SABHA, number) not in people}  # fmt: skip
        named = {m.slug: m for o in offices for m in o.ministries}
        ministry_ids = {
            slug: id_
            for (slug,), id_ in _upsert_ids(
                connection, ministry, key=("slug",), rows=[{"slug": m.slug, "name": m.name} for m in named.values()]
            ).items()
        }
        connection.execute(delete(office))
        for o in offices:
            office_id = connection.execute(
                insert(office)
                .values(
                    person_id=people[o.holder],
                    kind=o.kind,
                    level=o.level,
                    first_date=o.period.first,
                    last_date=o.period.last,
                    source_url=o.source_url,
                    fetched_at=o.fetched_at,
                )
                .returning(office.c.id)
            ).scalar_one()
            if o.ministries:
                connection.execute(
                    insert(office_ministry),
                    [{"office_id": office_id, "ministry_id": ministry_ids[m.slug]} for m in o.ministries],
                )
        _record_source(connection, MINISTERS, council.url, council.fetched_at)
        for kind, fetched in pages.items():
            _record_source(connection, OFFICE_PAGES[kind][1], fetched.url, fetched.fetched_at)
    return len(offices)


def _pairs(history: list[Position]) -> list[tuple[str, str]]:
    return [(p.period, p.position) for p in history]


def _ministerial(
    holder: tuple[House, int],
    ministers: Mapping[tuple[House, int], CouncilMinister],
    fetched: Fetched[list[Position]],
    terms: list[date],
) -> list[_Office]:
    """The ministerial Offices in one Person's position history, checked against the
    Council of Ministers list, with what cannot be trusted reported and left out."""
    who = f"{holder[0]} {holder[1]}"
    read = ministerial_offices(_pairs(fetched.value), FIRST_SITTING, terms)
    for doubt in read.doubts:
        log.warning("%s: %s, so it is left out: %r, %r", who, doubt.reason, doubt.period, doubt.position)
    found = read.offices
    current = [o for o in found if o.period.last is None]
    minister = ministers.get(holder)
    if minister is None and current:
        for o in current:
            log.warning(
                "%s is not in the Council of Ministers list, but their position history gives no end to their "
                "Office as %s since %s; it is left out until an end date is published",
                who, o.appointment.level, o.period.first,
            )  # fmt: skip
        found = [o for o in found if o.period.last is not None]
    elif minister is not None and not current:
        log.warning(
            "%s (%s) is a %s in the Council of Ministers list, but their position history gives no "
            "Office they hold now with exact dates",
            who, minister.name, minister.rank,
        )  # fmt: skip
    elif minister is not None:
        for o in current:
            if o.appointment.level not in RANK_LEVELS[minister.rank]:
                log.warning(
                    "%s (%s) is a %s in the Council of Ministers list, but their position history makes them %s; "
                    "the position history is loaded",
                    who, minister.name, minister.rank, o.appointment.level,
                )  # fmt: skip
    return [
        _Office(
            holder,
            OfficeKind.MINISTER,
            o.appointment.level,
            o.period,
            o.appointment.ministries,
            profile_url(*holder),
            fetched.fetched_at,
        )
        for o in found
    ]


def _office_holders(kind: OfficeKind, fetched: Fetched[OfficeHolders]) -> list[_Office]:
    offices = []
    for holder in fetched.value.present + fetched.value.former:
        if holder.number is None:
            if holder in fetched.value.present:
                log.info("%s: no present holder: %s", kind, holder.remarks or "the page names none")
            continue
        # The Speaker of a dissolved House stays in office "until immediately before the
        # first meeting" of the next (Constitution, art. 94); the others, who must be
        # Members, leave with the dissolution. So a term that ends on the day the 18th
        # Lok Sabha first sat belonged to the 17th.
        read = held_periods(holder.period, FIRST_SITTING + timedelta(days=1))
        for doubt in read.doubts:
            log.warning(
                "%s %s (%s %d): %s, so it is left out: %r",
                kind, holder.name, House.LOK_SABHA, holder.number, doubt.reason, doubt.period,
            )  # fmt: skip
        offices += [
            _Office((House.LOK_SABHA, holder.number), kind, None, period, (), fetched.url, fetched.fetched_at)
            for period in read.offices
        ]
    return offices


def load_bills(engine: Engine, client: SourceClient) -> int:
    """Replace the Bills with those sansad.in's Bills list gives now, and return how many
    were loaded: every Bill introduced in the 18th Lok Sabha, and every Bill introduced in
    the Rajya Sabha that either House passed on or after the 18th Lok Sabha's first
    Sitting. A Bill the Rajya Sabha passes goes to the Lok Sabha, so that is how a Bill
    from the Rajya Sabha is taken up by it (ADR 0001).

    A Government Bill's Minister in charge is read from the back cover of its text as
    introduced, once per text, because the list names no Minister (ADR 0007); a Private
    Member's Bill's Member comes from the list. Each is matched to the Persons loaded
    (Members of the 18th Lok Sabha only, for a Private Member's Bill), and each Bill's
    Ministry to the Ministries the Offices name, so run the members and offices steps
    first. A Ministry's name is matched exactly; a Person's by first and last names when
    the whole name matches no one, which is reported. A name that matches no one, or more
    than one, is reported and left unlinked (doge.bills).

    The lists are read and checked in full before anything is written, so one that cannot
    be trusted fails loudly and leaves the Bills already loaded untouched. A Bill's text
    that cannot be fetched does not stop the rest: the Bills are loaded without its
    Minister, and the failures are reported together at the end.
    """
    in_lok_sabha = client.lok_sabha_bills()
    from_rajya_sabha = [client.rajya_sabha_bills(house, FIRST_SITTING) for house in (House.LOK_SABHA, House.RAJYA_SABHA)]
    records = [r for r in in_lok_sabha.value if _taken_up(r, House.LOK_SABHA)]
    records += [r for fetched in from_rajya_sabha for r in fetched.value if _taken_up(r, House.RAJYA_SABHA)]
    merged = merge(records)
    for doubt in merged.doubts:
        log.warning("%s", doubt)
    fetched_at = {
        House.LOK_SABHA: in_lok_sabha.fetched_at,
        House.RAJYA_SABHA: min(fetched.fetched_at for fetched in from_rajya_sabha),
    }

    with engine.connect() as connection:
        people = connection.execute(select(person.c.id, person.c.name, person.c.mpsno)).all()
        members = set(connection.execute(select(member.c.mpsno).where(member.c.lok_sabha == LOK_SABHA)).scalars())
        ministries = connection.execute(select(ministry.c.id, ministry.c.name)).all()
        back_covers: dict[str, str | None] = {
            url: text for url, text in connection.execute(select(bill_text.c.url, bill_text.c.back_cover)).all()
        }
    # The names to match: the Persons', the 18th Lok Sabha's Members' among them, and the
    # Ministries', whose ids are kept by the key their names are matched on.
    persons = Names((row.id, row.name) for row in people)
    members_of_this_lok_sabha = Names((row.id, row.name) for row in people if row.mpsno in members)
    ministries_by_name: dict[str, list[int]] = {}
    for ministry_row in ministries:
        ministries_by_name.setdefault(ministry_key(ministry_row.name), []).append(ministry_row.id)

    def find_ministry(name: str) -> Match:
        return Match(ministries_by_name.get(ministry_key(name), []))

    failures: list[SourceError] = []
    texts = {text_as_introduced(b.record.documents) for b in merged.bills if b.record.kind is BillKind.GOVERNMENT}
    for url in sorted(url for url in texts if url is not None and url not in back_covers):
        try:
            text = client.bill_text(url)
        except SourceError as e:
            failures.append(e)
            continue
        back_covers[url] = text.value
        with engine.begin() as connection:
            connection.execute(insert(bill_text).values(url=url, back_cover=text.value, fetched_at=text.fetched_at))

    rows = []
    unmatched_names = Unmatched("%r, in charge of %s,", "Persons", "no one", persons.names)
    unmatched_ministries = Unmatched("Ministry %r, of %s,", "Ministries", "no Ministry")
    for merged_bill in merged.bills:
        record, who = merged_bill.record, describe(merged_bill.record)
        if record.kind is BillKind.PRIVATE_MEMBER:
            line = name = record.introduced_by
            person_id = unmatched_names.match(name, members_of_this_lok_sabha.match, who)
        else:
            named = _minister_in_charge(merged_bill, back_covers)
            line, name = (named.line, named.name) if named else (None, None)
            person_id = unmatched_names.match(name, persons.match, who)
        ministry_id = unmatched_ministries.match(record.ministry, find_ministry, who)
        rows.append(
            {
                "slug": merged_bill.slug,
                "house": record.house,
                "number": record.number,
                "year": record.year,
                "title": record.title,
                "kind": record.kind,
                "category": record.category,
                "ministry": record.ministry,
                "ministry_id": ministry_id,
                "in_charge": line,
                "in_charge_person_id": person_id,
                "introduced_date": record.introduced,
                "passed_lok_sabha_date": record.passed_lok_sabha,
                "passed_rajya_sabha_date": record.passed_rajya_sabha,
                "assented_date": record.assented,
                "act_number": record.act_number,
                "act_year": record.act_year,
                "status": merged_bill.status,
                "fetched_at": fetched_at[record.house],
            }
        )
    unmatched_names.report()
    unmatched_ministries.report()

    with engine.begin() as connection:
        connection.execute(delete(bill))
        if rows:
            returned = connection.execute(
                insert(bill).returning(bill.c.slug, bill.c.id, sort_by_parameter_order=True), rows
            ).all()
            ids = {slug: id_ for slug, id_ in returned}
            documents = [
                {"bill_id": ids[b.slug], "kind": kind, "url": url} for b in merged.bills for kind, url in b.record.documents
            ]
            if documents:
                connection.execute(insert(bill_document), documents)
        _record_source(connection, BILLS, in_lok_sabha.url, min(fetched_at.values()))
    if failures:
        raise ExceptionGroup(f"{len(failures)} Bill texts could not be fetched", failures)
    return len(rows)


def _taken_up(record: BillRecord, listed_for: House) -> bool:
    """Whether an entry belongs where its list says, which the filters asked for:
    introduced in the 18th Lok Sabha, or introduced in the Rajya Sabha and passed by a
    House since the 18th Lok Sabha first sat. Any other is reported and left out."""
    if record.house is not listed_for:
        reason = f"introduced in the {record.house}"
    elif listed_for is House.LOK_SABHA and record.introduced < FIRST_SITTING:
        reason = f"introduced on {record.introduced}, before the {LOK_SABHA}th Lok Sabha first sat"
    elif listed_for is House.RAJYA_SABHA and not any(
        passed and passed >= FIRST_SITTING for passed in (record.passed_lok_sabha, record.passed_rajya_sabha)
    ):
        reason = f"passed by neither House since the {LOK_SABHA}th Lok Sabha first sat"
    else:
        return True
    log.warning("The %s Bills list gives %s, %s; it is left out", listed_for, describe(record), reason)
    return False


@dataclass
class Unmatched:
    """Takes the one id each name matched, and reports together, with the Bills that gave
    it, each name that matched no one or more than one, which is left unlinked, and each
    linked by its first and last names alone."""

    named: str  # with the name and the Bills
    plural: str
    nothing: str
    names: Mapping[int, str] = field(default_factory=dict)  # what each id is called
    left: dict[tuple[str, int, bool], list[str]] = field(default_factory=dict)
    linked_loosely: dict[tuple[str, int], list[str]] = field(default_factory=dict)

    def match(self, name: str | None, find: Callable[[str], Match], who: str) -> int | None:
        """The one id the name matched, or None, with the name noted to report."""
        if name is None:
            return None
        matched = find(name)
        if len(matched.ids) == 1:
            if matched.loosely:
                self.linked_loosely.setdefault((name, matched.ids[0]), []).append(who)
            return matched.ids[0]
        self.left.setdefault((name, len(matched.ids), matched.loosely), []).append(who)
        return None

    def report(self) -> None:
        for (name, matched, loosely), bills_named in sorted(self.left.items()):
            how_many = f"{matched} {self.plural} loaded" if matched else f"{self.nothing} loaded"
            how = " by first and last names" if loosely and matched else ""
            log.warning(self.named + " matches %s%s; it is left unlinked", name, ", ".join(bills_named), how_many, how)
        for (name, id_), bills_named in sorted(self.linked_loosely.items()):
            log.warning(
                self.named + " matches %s by the whole name; it is linked to %s, the only one loaded with the "
                "same first and last names",
                name, ", ".join(bills_named), self.nothing, self.names[id_],
            )  # fmt: skip


def _minister_in_charge(merged_bill: Bill, back_covers: Mapping[str, str | None]) -> InCharge | None:
    """Who the back cover of a Government Bill's text names in charge of it, with what
    cannot be read reported."""
    url, who = text_as_introduced(merged_bill.record.documents), describe(merged_bill.record)
    if url is None:
        log.warning("%s links to no text as introduced, so its Minister in charge is not known", who)
        return None
    if url not in back_covers:
        return None  # Its text could not be fetched; that is reported with the others.
    back_cover = back_covers[url]
    named = in_charge(back_cover) if back_cover else None
    if named is None:
        log.warning(
            "%s: the back cover of its text names no Minister in charge%s; %s",
            who, "" if back_cover else " (it has no text to read, as a scan has not)", url,
        )  # fmt: skip
    return named


# Our copy of a photo is fetched again once it is this old, in case sansad.in has
# replaced the photo at the same address.
PHOTO_REFRESH = timedelta(days=30)


def load_photos(engine: Engine, client: SourceClient) -> int:
    """Keep our own copy of the official photo of each sitting Member and each Person
    who holds or held an Office (ADR 0004).

    A photo is fetched when we have no copy from its current address, or when our
    copy is older than PHOTO_REFRESH. Copies no Person points to any more are
    removed. A photo that cannot be fetched does not stop the others; they are all
    reported together at the end, and the copy already held is kept.
    """
    fresh = select(photo.c.url).where(photo.c.fetched_at > client.clock.now() - PHOTO_REFRESH)
    shown = or_(
        person.c.mpsno.in_(select(member.c.mpsno).where(member.c.sitting)),
        person.c.id.in_(select(office.c.person_id)),
    )
    with engine.connect() as connection:
        urls = list(
            connection.execute(
                select(person.c.photo_url)
                .distinct()
                .where(shown, person.c.photo_url.is_not(None), person.c.photo_url.not_in(fresh))
                .order_by(person.c.photo_url)
            ).scalars()
        )
    failures: list[SourceError] = []
    for url in urls:
        try:
            fetched = client.photo(url)
        except SourceError as e:
            failures.append(e)
            continue
        with engine.begin() as connection:
            copy = {
                "url": url,
                "media_type": fetched.value.media_type,
                "content": fetched.value.content,
                "fetched_at": fetched.fetched_at,
            }
            connection.execute(upsert(photo).values(copy).on_conflict_do_update(index_elements=["url"], set_=copy))
    with engine.begin() as connection:
        connection.execute(
            delete(photo).where(photo.c.url.not_in(select(person.c.photo_url).where(person.c.photo_url.is_not(None))))
        )
    if failures:
        raise ExceptionGroup(f"{len(failures)} of {len(urls)} photos could not be fetched", failures)
    return len(urls)


def _upsert_ids(
    connection: Connection, table: Table, key: tuple[str, ...], rows: list[dict[str, str]]
) -> dict[tuple[str, ...], int]:
    """Inserts or updates rows by their natural key, and returns each row's id by that key.
    A row whose columns are all key is updated to itself, so that RETURNING still gives it."""
    if not rows:
        return {}
    statement = upsert(table).values(rows)
    columns = [column for column in rows[0] if column not in key] or list(key)
    statement = statement.on_conflict_do_update(
        index_elements=list(key), set_={column: statement.excluded[column] for column in columns}
    )
    returned = connection.execute(statement.returning(table.c.id, *(table.c[k] for k in key))).all()
    return {tuple(row[1:]): row[0] for row in returned}


def _record_source(connection: Connection, record_type: str, url: str, fetched_at: datetime) -> None:
    source = {"record_type": record_type, "url": url, "fetched_at": fetched_at}
    connection.execute(
        upsert(record_source).values(source).on_conflict_do_update(index_elements=["record_type"], set_=source)
    )


STEPS: dict[str, tuple[Callable[[Engine, SourceClient], int], str]] = {
    "sessions": (load_sessions, "Sitting days and Sittings of the 18th Lok Sabha"),
    "members": (load_members, "sitting Members of the 18th Lok Sabha"),
    "offices": (load_offices, "Offices held during the 18th Lok Sabha"),
    "bills": (load_bills, "Bills introduced in or taken up by the 18th Lok Sabha"),
    "photos": (load_photos, "new official photos"),
}


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m doge.loader", description=__doc__)
    parser.add_argument("steps", nargs="*", metavar="STEP", help=f"any of {', '.join(STEPS)} (default: all, in that order)")
    parser.add_argument("--replay", type=Path, action="append", metavar="FILE", help="a saved response to answer from")
    args = parser.parse_args()
    if unknown := [step for step in args.steps if step not in STEPS]:
        parser.error(f"no such step: {', '.join(unknown)}")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    engine = make_engine(os.environ["DATABASE_URL"])
    clock = clock_from_env(os.environ.get("DOGE_FIXED_NOW"))
    transport: Transport = (
        ReplayTransport([saved for path in args.replay for saved in SavedResponse.from_file(path)])
        if args.replay
        else HttpTransport()
    )
    # Saved responses ask nothing of sansad.in, so a replay need not wait between them.
    client = SourceClient(transport, RawArchive(engine), clock, min_interval_seconds=0 if args.replay else 2.0)
    for step in args.steps or STEPS:
        load, what = STEPS[step]
        print(f"Loaded {load(engine, client)} {what}.")


if __name__ == "__main__":
    main()
