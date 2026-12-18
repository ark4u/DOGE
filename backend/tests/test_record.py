"""The "not applicable while <Office>" rule every figure of the Record uses: the Sittings
a figure is measured over, and the House average beside it."""

from __future__ import annotations

from datetime import date

from doge.offices import MinisterLevel, OfficeKind
from doge.record import HeldOffice, NotApplicable, house_average, measure_over

SITTINGS = [date(2024, 6, 24), date(2024, 7, 22), date(2025, 2, 3), date(2025, 7, 21), date(2025, 12, 1)]
MINISTER_SINCE_2025 = HeldOffice(OfficeKind.MINISTER, MinisterLevel.MINISTER_OF_STATE, date(2025, 1, 15), None)


def test_a_member_who_becomes_a_minister_partway_is_measured_only_before() -> None:
    measured = measure_over(SITTINGS, [MINISTER_SINCE_2025], not_while={OfficeKind.MINISTER})

    assert measured.sittings == (date(2024, 6, 24), date(2024, 7, 22))
    assert measured.not_applicable == (NotApplicable(MINISTER_SINCE_2025, tuple(SITTINGS[2:])),)
    assert measured.applies


def test_an_office_that_ends_makes_the_figure_apply_again() -> None:
    minister = HeldOffice(OfficeKind.MINISTER, MinisterLevel.CABINET_MINISTER, date(2024, 6, 9), date(2025, 3, 1))

    measured = measure_over(SITTINGS, [minister], not_while={OfficeKind.MINISTER})

    assert measured.sittings == (date(2025, 7, 21), date(2025, 12, 1))
    assert measured.not_applicable == (NotApplicable(minister, (date(2024, 6, 24), date(2024, 7, 22), date(2025, 2, 3))),)


def test_an_office_of_another_kind_changes_nothing() -> None:
    measured = measure_over(SITTINGS, [MINISTER_SINCE_2025], not_while={OfficeKind.SPEAKER})

    assert measured.sittings == tuple(SITTINGS)
    assert measured.not_applicable == ()


def test_a_sitting_under_two_offices_is_put_down_to_the_one_held_first() -> None:
    speaker = HeldOffice(OfficeKind.SPEAKER, None, date(2024, 6, 26), None)

    measured = measure_over(
        SITTINGS, [MINISTER_SINCE_2025, speaker], not_while={OfficeKind.MINISTER, OfficeKind.SPEAKER}
    )

    assert measured.sittings == (date(2024, 6, 24),)
    assert measured.not_applicable == (NotApplicable(speaker, tuple(SITTINGS[1:])),)


def test_a_figure_that_never_applies_is_left_out_of_the_house_average() -> None:
    always = HeldOffice(OfficeKind.MINISTER, MinisterLevel.PRIME_MINISTER, date(2024, 6, 9), None)
    measured = measure_over(SITTINGS, [always], not_while={OfficeKind.MINISTER})

    assert not measured.applies
    # Not zero: the Prime Minister's figure is "not applicable", so the average is of the others.
    assert house_average([0.5, None, 1.0]) == 0.75
    assert house_average([None, None]) is None
