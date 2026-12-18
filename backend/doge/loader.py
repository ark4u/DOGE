"""The loader: turns sansad.in's answers into DOGE's records, idempotently.

Run it with `python -m doge.loader` (reads DATABASE_URL) to run every step, or name
the steps to run: `python -m doge.loader members photos`. For browser tests,
`--replay FILE` answers from saved responses instead of asking sansad.in.
"""

from __future__ import annotations

import argparse
import logging
import os
from collections import Counter
from collections.abc import Callable
from datetime import date, datetime, timedelta
from itertools import pairwise
from pathlib import Path

from sqlalchemy import Connection, Engine, Table, delete, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as upsert

from doge import CONSTITUENCIES, LOK_SABHA
from doge.archive import RawArchive
from doge.clock import IST, clock_from_env
from doge.db import (
    MEMBERS,
    SITTING_DAYS,
    VACANT_CONSTITUENCIES,
    constituency,
    make_engine,
    member,
    party,
    party_snapshot,
    person,
    photo,
    record_source,
    sitting_day,
    sitting_period,
)
from doge.sansad import (
    HttpTransport,
    ReplayTransport,
    SavedResponse,
    SessionDates,
    ShapeChanged,
    SourceClient,
    SourceError,
    Transport,
)
from doge.slugs import slugify

# Named, not __name__, so `python -m doge.loader` logs as doge.loader too.
log = logging.getLogger("doge.loader")

# A week or more with no Sitting day inside a stated Sitting period is taken as a Recess.
# On 18 Dec 2026 the longest break inside any other stated period of the 18th Lok Sabha
# was 5 days; Session 7 hides a 23-day one.
RECESS_DAYS = 7


def load_calendar(engine: Engine, client: SourceClient) -> int:
    """Replace the 18th Lok Sabha's Sitting days and Sitting periods with those in
    sansad.in's calendar, and return how many Sitting days were loaded.

    The answer is read and checked in full before anything is written, so an answer
    that cannot be trusted fails loudly and leaves the Sitting days already loaded
    untouched.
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
            if days.setdefault(day, session.session) != session.session:
                raise ShapeChanged(fetched.url, f"{day} is listed under Sessions {days[day]} and {session.session}")
    periods = [
        {"lok_sabha": LOK_SABHA, "session": session.session, "number": number, "first_date": first, "last_date": last}
        for session in sessions
        for number, (first, last) in enumerate(
            _sitting_periods(session, sorted(day for day, listed in days.items() if listed == session.session)),
            start=1,
        )
    ]
    with engine.begin() as connection:
        connection.execute(delete(sitting_day).where(sitting_day.c.lok_sabha == LOK_SABHA))
        connection.execute(delete(sitting_period).where(sitting_period.c.lok_sabha == LOK_SABHA))
        if days:
            connection.execute(
                insert(sitting_day),
                [{"lok_sabha": LOK_SABHA, "date": day, "session": session} for day, session in sorted(days.items())],
            )
        if periods:
            connection.execute(insert(sitting_period), periods)
        _record_source(connection, SITTING_DAYS, fetched.url, fetched.fetched_at)
    return len(days)


def _sitting_periods(session: SessionDates, dates: list[date]) -> list[tuple[date, date]]:
    """Split a Session's Sitting days into its Sitting periods, first and last date of each.

    The periods the source states decide which Sitting days go together: each day joins
    the stated period that holds it, or else the nearest one. The days then bound each
    period, so where the stated period and the date list disagree, the date list wins
    and the difference is logged. A stated period whose days break for RECESS_DAYS or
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


# Our copy of a photo is fetched again once it is this old, in case sansad.in has
# replaced the photo at the same address.
PHOTO_REFRESH = timedelta(days=30)


def load_photos(engine: Engine, client: SourceClient) -> int:
    """Keep our own copy of each sitting Member's official photo (ADR 0004).

    A photo is fetched when we have no copy from its current address, or when our
    copy is older than PHOTO_REFRESH. Copies no Person points to any more are
    removed. A photo that cannot be fetched does not stop the others; they are all
    reported together at the end, and the copy already held is kept.
    """
    fresh = select(photo.c.url).where(photo.c.fetched_at > client.clock.now() - PHOTO_REFRESH)
    with engine.connect() as connection:
        urls = list(
            connection.execute(
                select(person.c.photo_url)
                .distinct()
                .join(member, member.c.mpsno == person.c.mpsno)
                .where(member.c.sitting, person.c.photo_url.is_not(None), person.c.photo_url.not_in(fresh))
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
        raise ExceptionGroup(f"{len(failures)} of {len(urls)} Member photos could not be fetched", failures)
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
    "calendar": (load_calendar, "Sitting days of the 18th Lok Sabha"),
    "members": (load_members, "sitting Members of the 18th Lok Sabha"),
    "photos": (load_photos, "new official Member photos"),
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
        ReplayTransport([SavedResponse.from_file(path) for path in args.replay]) if args.replay else HttpTransport()
    )
    # Saved responses ask nothing of sansad.in, so a replay need not wait between them.
    client = SourceClient(transport, RawArchive(engine), clock, min_interval_seconds=0 if args.replay else 2.0)
    for step in args.steps or STEPS:
        load, what = STEPS[step]
        print(f"Loaded {load(engine, client)} {what}.")


if __name__ == "__main__":
    main()
