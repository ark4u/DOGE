"""Record rules: the part of a Member's time in the House a figure is measured over,
and the House average beside it (ADR 0002).

Some figures do not apply to some Offices: a Minister asks no Questions, and the
Speaker joins no debates. While a Member holds such an Office, the figure is "not
applicable while <Office>" rather than zero. Every figure in the Record uses these
two functions, naming the kinds of Office it does not apply to:

    measured = measure_over(member_sittings, held_offices, not_while={OfficeKind.MINISTER})
    signed = count(s for s in measured.sittings if ...)   # only the Sittings it applies to
    shown_as = measured.not_applicable                    # "not applicable while ..."

    house_average([figure_or_none_for_each_member])       # None is left out
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date
from statistics import fmean

from doge.offices import MinisterLevel, OfficeKind


@dataclass(frozen=True)
class HeldOffice:
    """An Office a Person held, from its first day to its last, or still held while
    `last_date` is None."""

    kind: OfficeKind
    level: MinisterLevel | None
    first_date: date
    last_date: date | None

    def covers(self, day: date) -> bool:
        return self.first_date <= day and (self.last_date is None or day <= self.last_date)


@dataclass(frozen=True)
class NotApplicable:
    """Sittings a figure is not measured over, because of the Office held on them."""

    office: HeldOffice
    sittings: tuple[date, ...]


@dataclass(frozen=True)
class Measured:
    """The Sittings a figure is measured over, and those it is not, by Office."""

    sittings: tuple[date, ...]
    not_applicable: tuple[NotApplicable, ...]

    @property
    def applies(self) -> bool:
        """False when the figure applies on none of the Member's Sittings: it is then
        shown only as "not applicable while ..." and left out of the House average."""
        return bool(self.sittings)


def measure_over(
    sittings: Iterable[date], offices: Iterable[HeldOffice], not_while: Collection[OfficeKind]
) -> Measured:
    """Splits a Member's Sittings into those a figure applies to and those it does not,
    because on them the Member held an Office of a kind in `not_while`. A Sitting
    covered by more than one such Office is put down to the one held first."""
    excluding = sorted((o for o in offices if o.kind in not_while), key=lambda o: (o.first_date, o.kind))
    applies: list[date] = []
    left_out: dict[HeldOffice, list[date]] = {}
    for day in sorted(set(sittings)):
        office = next((o for o in excluding if o.covers(day)), None)
        if office is None:
            applies.append(day)
        else:
            left_out.setdefault(office, []).append(day)
    return Measured(
        tuple(applies), tuple(NotApplicable(office, tuple(days)) for office, days in left_out.items())
    )


def house_average(figures: Iterable[float | None]) -> float | None:
    """The average of a figure over the Members it applies to, each figure measured over
    that Member's own Sittings where it applies. None stands for a Member it does not
    apply to at all, who is left out; with no such Members there is no average."""
    applicable = [figure for figure in figures if figure is not None]
    return fmean(applicable) if applicable else None
