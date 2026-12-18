"""Where "now" comes from. Everything that depends on the date asks a Clock, in IST,
so tests and browser tests can stop it at any moment."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Protocol

IST = timezone(timedelta(hours=5, minutes=30), "IST")


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(IST)


class FixedClock:
    def __init__(self, moment: datetime) -> None:
        if moment.tzinfo is None:
            raise ValueError("a FixedClock needs a time with its UTC offset")
        self.moment = moment.astimezone(IST)

    def now(self) -> datetime:
        return self.moment


def today(clock: Clock) -> date:
    """Today's date in India."""
    return clock.now().astimezone(IST).date()


def clock_from_env(fixed_now: str | None) -> Clock:
    """DOGE_FIXED_NOW, an ISO 8601 time with its offset, stops the clock for browser
    tests. Left unset, as in production, the clock is the real time."""
    return FixedClock(datetime.fromisoformat(fixed_now)) if fixed_now else SystemClock()
