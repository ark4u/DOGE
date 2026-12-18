"""The loader: turns sansad.in's answers into DOGE's records, idempotently.

Run it with `python -m doge.loader` (reads DATABASE_URL). For browser tests,
`--replay FILE` answers from saved responses instead of asking sansad.in.
"""

from __future__ import annotations

import argparse
import logging
import os
from collections import Counter
from itertools import pairwise
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import Engine, delete, insert
from sqlalchemy.dialects.postgresql import insert as upsert

from doge import LOK_SABHA
from doge.archive import RawArchive
from doge.clock import clock_from_env
from doge.db import SITTING_DAYS, make_engine, record_source, sitting_day, sitting_period
from doge.sansad import (
    HttpTransport,
    ReplayTransport,
    SavedResponse,
    SessionDates,
    ShapeChanged,
    SourceClient,
    Transport,
)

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
        source = {"record_type": SITTING_DAYS, "url": fetched.url, "fetched_at": fetched.fetched_at}
        connection.execute(
            upsert(record_source).values(source).on_conflict_do_update(index_elements=["record_type"], set_=source)
        )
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


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m doge.loader", description=__doc__)
    parser.add_argument("--replay", type=Path, action="append", metavar="FILE", help="a saved response to answer from")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    engine = make_engine(os.environ["DATABASE_URL"])
    clock = clock_from_env(os.environ.get("DOGE_FIXED_NOW"))
    transport: Transport = (
        ReplayTransport([SavedResponse.from_file(path) for path in args.replay]) if args.replay else HttpTransport()
    )
    client = SourceClient(transport, RawArchive(engine), clock)
    print(f"Loaded {load_calendar(engine, client)} Sitting days of the 18th Lok Sabha.")


if __name__ == "__main__":
    main()
