"""The read API: JSON shaped for each page. It is the only part of DOGE that reads the
database for the web app (ADR 0005), and it takes "now" from an injected clock."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from itertools import pairwise
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import Connection, Engine, select

from doge import LOK_SABHA
from doge.clock import IST, Clock, today
from doge.db import SITTING_DAYS, record_source, sitting_day, sitting_period

CREDIT = "Lok Sabha Secretariat"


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
            source = _source(connection)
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
            source = _source(connection)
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
            source = _source(connection)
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
            source = _source(connection)
        return Sitting(
            date=date,
            session=row.session,
            sitting_period=_period(period) if period else None,
            source=source,
        )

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


def _source(connection: Connection) -> Source | None:
    """Where the Sitting days were loaded from, and when."""
    row = connection.execute(select(record_source).where(record_source.c.record_type == SITTING_DAYS)).first()
    return Source(credit=CREDIT, url=row.url, fetched_at=row.fetched_at.astimezone(IST)) if row else None
