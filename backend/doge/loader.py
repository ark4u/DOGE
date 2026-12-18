"""The loader: turns sansad.in's answers into DOGE's records, idempotently.

Run it with `python -m doge.loader` (reads DATABASE_URL). For browser tests,
`--replay FILE` answers from saved responses instead of asking sansad.in.
"""

from __future__ import annotations

import argparse
import os
from datetime import date
from pathlib import Path

from sqlalchemy import Engine, delete, insert
from sqlalchemy.dialects.postgresql import insert as upsert

from doge import LOK_SABHA
from doge.archive import RawArchive
from doge.clock import clock_from_env
from doge.db import SITTING_DAYS, make_engine, record_source, sitting_day
from doge.sansad import HttpTransport, ReplayTransport, SavedResponse, ShapeChanged, SourceClient, Transport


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
        source = {"record_type": SITTING_DAYS, "url": fetched.url, "fetched_at": fetched.fetched_at}
        connection.execute(
            upsert(record_source).values(source).on_conflict_do_update(index_elements=["record_type"], set_=source)
        )
    return len(days)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m doge.loader", description=__doc__)
    parser.add_argument("--replay", type=Path, action="append", metavar="FILE", help="a saved response to answer from")
    args = parser.parse_args()

    engine = make_engine(os.environ["DATABASE_URL"])
    clock = clock_from_env(os.environ.get("DOGE_FIXED_NOW"))
    transport: Transport = (
        ReplayTransport([SavedResponse.from_file(path) for path in args.replay]) if args.replay else HttpTransport()
    )
    client = SourceClient(transport, RawArchive(engine), clock)
    print(f"Loaded {load_sitting_days(engine, client)} Sitting days of the 18th Lok Sabha.")


if __name__ == "__main__":
    main()
