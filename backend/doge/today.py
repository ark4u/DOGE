"""Today: what the Session data says about a day, in IST.

Every day is one of four (DayState): a Sitting day; a day within a Sitting period on
which the House does not sit; a day in a Recess, between two Sitting periods of a
Session; or a day outside any Session. The calendar plans days, not hours, so nothing
here says whether the House is sitting at a given moment: it can adjourn at any time.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from itertools import pairwise

from sqlalchemy import Connection, or_, select

from doge import LOK_SABHA
from doge.db import sitting, sitting_day, sitting_period


class DayState(StrEnum):
    SITTING_DAY = "sitting_day"
    # Within a Sitting period, but the House does not sit: a weekend or holiday.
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
    """The Lok Sabha's Sitting days, each with its Session: the days it sat, by its
    debates, and the days its calendar schedules that are still to come or too recent to
    tell, but not those it is known not to have sat on. And its Sitting periods, in order."""

    days: Mapping[date, int]
    periods: Sequence[Period]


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
    # The Sitting periods before and after the Recess the day falls in.
    recess: tuple[Period, Period] | None
    # On a Sitting day, its place among its Session's Sitting days (1 for the first), and
    # how many Sitting days the Session has.
    number: int | None
    of: int | None
    # The first Sitting day after the day, and its Session.
    next_sitting: tuple[date, int] | None
    # Outside any Session, the next Session, once its Sitting days are announced.
    next_session: NextSession | None

    @property
    def session(self) -> int | None:
        """The Session the day falls in; None outside any Session."""
        if self.period is not None:
            return self.period.session
        return self.recess[0].session if self.recess is not None else None


def classify(day: date, calendar: Calendar) -> Day:
    """Which of the four states a day is in, with the Sitting that comes next."""
    later = sorted(d for d in calendar.days if d > day)
    next_sitting = (later[0], calendar.days[later[0]]) if later else None
    period = next((p for p in calendar.periods if p.holds(day)), None)
    recess = next(
        (
            (before, after)
            for before, after in pairwise(calendar.periods)
            if before.session == after.session and before.last < day < after.first
        ),
        None,
    )
    if day in calendar.days:
        session = calendar.days[day]
        days = sorted(d for d, of in calendar.days.items() if of == session)
        return Day(day, DayState.SITTING_DAY, period, None, days.index(day) + 1, len(days), next_sitting, None)
    if period is not None:
        return Day(day, DayState.NO_SITTING, period, None, None, None, next_sitting, None)
    if recess is not None:
        return Day(day, DayState.RECESS, None, recess, None, None, next_sitting, None)
    next_session = None
    if next_sitting is not None:
        periods = [p for p in calendar.periods if p.session == next_sitting[1]]
        if periods:
            next_session = NextSession(next_sitting[1], periods[0].first, periods[-1].last)
    return Day(day, DayState.OUTSIDE_SESSION, None, None, None, None, next_sitting, next_session)


def read_calendar(connection: Connection) -> Calendar:
    """The 18th Lok Sabha's Sitting days and Sitting periods, as the sessions step loaded them."""
    scheduled = connection.execute(
        select(sitting_day.c.date, sitting_day.c.session).where(
            sitting_day.c.lok_sabha == LOK_SABHA, or_(sitting_day.c.held.is_(None), sitting_day.c.held)
        )
    ).all()
    sat = connection.execute(select(sitting.c.date, sitting.c.session).where(sitting.c.lok_sabha == LOK_SABHA)).all()
    periods = connection.execute(
        select(sitting_period)
        .where(sitting_period.c.lok_sabha == LOK_SABHA)
        .order_by(sitting_period.c.first_date, sitting_period.c.number)
    ).all()
    return Calendar(
        days={row.date: row.session for row in (*scheduled, *sat)},
        periods=[Period(row.session, row.number, row.first_date, row.last_date) for row in periods],
    )
