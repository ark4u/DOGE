"""Today: what the Session data says about a day, in IST.

Every day is one of four (DayState), by the official calendar: a Sitting day; a day
within a Sitting period for which the calendar schedules no Sitting; a day in a Recess,
between two Sitting periods of a Session; or a day outside any Session. The calendar
plans days, not hours, so nothing here says whether the House is sitting at a given
moment: it can adjourn at any time.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from itertools import pairwise

from sqlalchemy import Connection, select

from doge import LOK_SABHA
from doge.db import sitting, sitting_day, sitting_period


class DayState(StrEnum):
    SITTING_DAY = "sitting_day"
    # Within a Sitting period, but the calendar schedules no Sitting: a weekend or holiday.
    NO_SITTING = "no_sitting"
    RECESS = "recess"
    OUTSIDE_SESSION = "outside_session"


@dataclass(frozen=True)
class Period:
    """A Sitting period: its Session, its number within it, and its first and last day."""

    session: int
    number: int
    first: date
    last: date

    def holds(self, day: date) -> bool:
        return self.first <= day <= self.last


@dataclass(frozen=True)
class Calendar:
    """What the sessions step loaded: each Sitting day the official calendar schedules,
    and each Sitting its debates show, with its Session; and the Sitting periods, in
    order. The calendar is the plan: the House can skip a Sitting day, or sit on a day it
    does not list."""

    sitting_days: Mapping[date, int]
    sittings: Mapping[date, int]
    periods: Sequence[Period]


@dataclass(frozen=True)
class SittingDay:
    date: date
    session: int


@dataclass(frozen=True)
class Recess:
    """The gap between two Sitting periods of a Session."""

    before: Period
    after: Period

    @property
    def first(self) -> date:
        return self.before.last + timedelta(days=1)

    @property
    def last(self) -> date:
        return self.after.first - timedelta(days=1)


@dataclass(frozen=True)
class NextSession:
    session: int
    first: date
    last: date


@dataclass(frozen=True)
class Day:
    day: date
    state: DayState
    # The Sitting period the day falls in, on a Sitting day or a day within it without one.
    period: Period | None
    recess: Recess | None
    # On a Sitting day, its place among its Session's Sitting days in the calendar (1 for
    # the first), and how many Sitting days the calendar gives the Session.
    sitting_day_number: int | None
    sitting_days: int | None
    next_sitting_day: SittingDay | None
    # Outside any Session, the next Session, once its Sitting days are announced.
    next_session: NextSession | None

    @property
    def session(self) -> int | None:
        """The Session the day falls in; None outside any Session."""
        if self.period is not None:
            return self.period.session
        return self.recess.before.session if self.recess is not None else None


def classify(day: date, calendar: Calendar) -> Day:
    """Which of the four states a day is in, by the official calendar, with the Sitting day
    that comes next. A day the calendar schedules is a Sitting day, even if the House turns
    out not to sit on it."""
    scheduled = calendar.sitting_days
    later = sorted(d for d in scheduled if d > day)
    next_sitting_day = SittingDay(later[0], scheduled[later[0]]) if later else None
    period = next((p for p in calendar.periods if p.holds(day)), None)
    recess = next(
        (
            Recess(before, after)
            for before, after in pairwise(calendar.periods)
            if before.session == after.session and before.last < day < after.first
        ),
        None,
    )
    if day in scheduled:
        days = sorted(d for d, session in scheduled.items() if session == scheduled[day])
        return Day(day, DayState.SITTING_DAY, period, None, days.index(day) + 1, len(days), next_sitting_day, None)
    if period is not None:
        return Day(day, DayState.NO_SITTING, period, None, None, None, next_sitting_day, None)
    if recess is not None:
        return Day(day, DayState.RECESS, None, recess, None, None, next_sitting_day, None)
    next_session = None
    if next_sitting_day is not None:
        periods = [p for p in calendar.periods if p.session == next_sitting_day.session]
        if periods:
            next_session = NextSession(next_sitting_day.session, periods[0].first, periods[-1].last)
    return Day(day, DayState.OUTSIDE_SESSION, None, None, None, None, next_sitting_day, next_session)


def read_calendar(connection: Connection) -> Calendar:
    """The 18th Lok Sabha's Sitting days, Sittings and Sitting periods, as the sessions step loaded them."""
    scheduled = connection.execute(
        select(sitting_day.c.date, sitting_day.c.session).where(sitting_day.c.lok_sabha == LOK_SABHA)
    ).all()
    sat = connection.execute(select(sitting.c.date, sitting.c.session).where(sitting.c.lok_sabha == LOK_SABHA)).all()
    periods = connection.execute(
        select(sitting_period)
        .where(sitting_period.c.lok_sabha == LOK_SABHA)
        .order_by(sitting_period.c.first_date, sitting_period.c.number)
    ).all()
    return Calendar(
        sitting_days={row.date: row.session for row in scheduled},
        sittings={row.date: row.session for row in sat},
        periods=[Period(row.session, row.number, row.first_date, row.last_date) for row in periods],
    )
