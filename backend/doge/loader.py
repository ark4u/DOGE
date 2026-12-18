"""The loader: turns sansad.in's answers into DOGE's records, idempotently.

Run it with `python -m doge.loader` (reads DATABASE_URL) to run every step, or name
the steps to run: `python -m doge.loader members photos`. For browser tests,
`--replay FILE` answers from saved responses instead of asking sansad.in.
"""

from __future__ import annotations

import argparse
import os
from collections import Counter
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import Connection, Engine, Table, delete, insert, select, update
from sqlalchemy.dialects.postgresql import insert as upsert

from doge import LOK_SABHA
from doge.archive import RawArchive
from doge.clock import IST, clock_from_env
from doge.db import (
    MEMBERS,
    SITTING_DAYS,
    VACANT_SEATS,
    constituency,
    make_engine,
    member,
    party,
    party_snapshot,
    person,
    photo,
    record_source,
    sitting_day,
)
from doge.sansad import (
    HttpTransport,
    ReplayTransport,
    SavedResponse,
    ShapeChanged,
    SourceClient,
    SourceError,
    Transport,
)
from doge.slugs import slugify


def load_sitting_days(engine: Engine, client: SourceClient) -> int:
    """Replace the 18th Lok Sabha's Sitting days with those in sansad.in's calendar.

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
        for day in session.dates:
            if days.setdefault(day, session.session) != session.session:
                raise ShapeChanged(fetched.url, f"{day} is listed under Sessions {days[day]} and {session.session}")
    with engine.begin() as connection:
        connection.execute(delete(sitting_day).where(sitting_day.c.lok_sabha == LOK_SABHA))
        if days:
            connection.execute(
                insert(sitting_day),
                [{"lok_sabha": LOK_SABHA, "date": day, "session": session} for day, session in sorted(days.items())],
            )
        _record_source(connection, SITTING_DAYS, fetched.url, fetched.fetched_at)
    return len(days)


def load_members(engine: Engine, client: SourceClient) -> int:
    """Load the 18th Lok Sabha's sitting Members, with their Persons, Constituencies and
    Parties, and store each sitting Member's Party as of today (IST).

    Loading again is safe: records are updated in place, a Member who has left the
    list is marked as no longer sitting, and a second load on the same day replaces
    that day's Party snapshot. Both answers are read and checked in full before
    anything is written, so an answer that cannot be trusted fails loudly and leaves
    the records already loaded untouched.

    A seat is vacant when no sitting Member holds it. The vacancy list adds the seats
    the Member list cannot name; where the two disagree, the Member list wins.
    """
    members = client.sitting_members()
    vacant = client.vacant_constituencies()
    held = Counter((m.state, m.constituency) for m in members.value)
    shared = sorted(f"{name}, {state}" for (state, name), count in held.items() if count > 1)
    if shared:
        raise ShapeChanged(members.url, f"more than one sitting Member for {'; '.join(shared)}")
    seats = sorted(set(held) | {(seat.state, seat.constituency) for seat in vacant.value})
    today = members.fetched_at.astimezone(IST).date()

    with engine.begin() as connection:
        party_ids = _upsert_ids(
            connection,
            party,
            ["name"],
            sorted({m.party.name: m.party.short_name for m in members.value}.items()),
            ("name", "short_name"),
        )
        people = upsert(person).values(
            [
                {"mpsno": m.mpsno, "name": m.name, "lok_sabhas": list(m.lok_sabhas), "photo_url": m.photo_url}
                for m in {m.mpsno: m for m in members.value}.values()
            ]
        )
        connection.execute(
            people.on_conflict_do_update(
                index_elements=["mpsno"],
                set_={column: people.excluded[column] for column in ("name", "lok_sabhas", "photo_url")},
            )
        )
        seat_ids = _upsert_ids(
            connection,
            constituency,
            ["state", "name"],
            [(state, name, slugify(f"{name} {state}")) for state, name in seats],
            ("state", "name", "slug"),
        )
        connection.execute(update(member).where(member.c.lok_sabha == LOK_SABHA).values(sitting=False))
        memberships = upsert(member).values(
            [
                {
                    "lok_sabha": LOK_SABHA,
                    "mpsno": m.mpsno,
                    "constituency_id": seat_ids[(m.state, m.constituency)],
                    "slug": f"{m.mpsno}-{slugify(f'{m.constituency} {m.state}')}",
                    "sitting": True,
                }
                for m in members.value
            ]
        )
        member_ids = connection.execute(
            memberships.on_conflict_do_update(
                index_elements=["lok_sabha", "mpsno", "constituency_id"],
                set_={"slug": memberships.excluded.slug, "sitting": True},
            ).returning(member.c.mpsno, member.c.constituency_id, member.c.id)
        ).all()
        member_id = {(mpsno, seat): id for mpsno, seat, id in member_ids}
        snapshots = upsert(party_snapshot).values(
            [
                {
                    "member_id": member_id[(m.mpsno, seat_ids[(m.state, m.constituency)])],
                    "date": today,
                    "party_id": party_ids[(m.party.name,)],
                }
                for m in members.value
            ]
        )
        connection.execute(
            snapshots.on_conflict_do_update(
                index_elements=["member_id", "date"], set_={"party_id": snapshots.excluded.party_id}
            )
        )
        _record_source(connection, MEMBERS, members.url, members.fetched_at)
        _record_source(connection, VACANT_SEATS, vacant.url, vacant.fetched_at)
    return len(members.value)


def load_photos(engine: Engine, client: SourceClient) -> int:
    """Keep our own copy of each sitting Member's official photo (ADR 0004).

    A photo is fetched when we have no copy from its current address, so a new
    photo is picked up when sansad.in moves it. Copies no Person points to any more
    are removed. A photo that cannot be fetched does not stop the others; they are
    all reported together at the end.
    """
    with engine.connect() as connection:
        wanted = connection.execute(
            select(person.c.photo_url)
            .distinct()
            .join(member, member.c.mpsno == person.c.mpsno)
            .where(
                member.c.sitting,
                person.c.photo_url.is_not(None),
                person.c.photo_url.not_in(select(photo.c.url)),
            )
            .order_by(person.c.photo_url)
        ).scalars()
        urls = list(wanted)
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
    connection: Connection, table: Table, key: list[str], rows: list[tuple[str, ...]], columns: tuple[str, ...]
) -> dict[tuple[str, ...], int]:
    """Inserts or updates rows by their natural key, and returns each row's id by that key."""
    if not rows:
        return {}
    statement = upsert(table).values([dict(zip(columns, row, strict=True)) for row in rows])
    statement = statement.on_conflict_do_update(
        index_elements=key, set_={column: statement.excluded[column] for column in columns if column not in key}
    )
    returned = connection.execute(statement.returning(table.c.id, *(table.c[k] for k in key))).all()
    return {tuple(row[1:]): row[0] for row in returned}


def _record_source(connection: Connection, record_type: str, url: str, fetched_at: datetime) -> None:
    source = {"record_type": record_type, "url": url, "fetched_at": fetched_at}
    connection.execute(
        upsert(record_source).values(source).on_conflict_do_update(index_elements=["record_type"], set_=source)
    )


STEPS: dict[str, tuple[Callable[[Engine, SourceClient], int], str]] = {
    "sitting-days": (load_sitting_days, "Sitting days of the 18th Lok Sabha"),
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

    engine = make_engine(os.environ["DATABASE_URL"])
    clock = clock_from_env(os.environ.get("DOGE_FIXED_NOW"))
    transport: Transport = (
        ReplayTransport([SavedResponse.from_file(path) for path in args.replay]) if args.replay else HttpTransport()
    )
    client = SourceClient(transport, RawArchive(engine), clock)
    for step in args.steps or STEPS:
        load, what = STEPS[step]
        print(f"Loaded {load(engine, client)} {what}.")


if __name__ == "__main__":
    main()
