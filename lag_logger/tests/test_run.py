"""A run of the lag logger, driven through its seam: saved responses and a clock in, CSV rows out."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from conftest import (
    BULLETIN_2_PDF,
    CONFIG,
    Replay,
    at,
    calendar_18_dec,
    fixture,
    no_wait,
    questions_answered_22_dec,
    rows,
    sitting_22_dec,
)

from lag_logger import run_once


def test_an_item_seen_on_several_runs_is_recorded_once_at_its_first_seen_time(data_dir: Path) -> None:
    runs = [
        ("2026-12-18 18:45", calendar_18_dec(bulletin_2_published=False)),
        ("2026-12-18 19:00", calendar_18_dec(bulletin_2_published=True)),
        ("2026-12-18 19:15", calendar_18_dec(bulletin_2_published=True)),
    ]
    for time, sansad in runs:
        run_once(sansad, lambda: at(time), data_dir, config=CONFIG, sleep=no_wait)
        assert sansad.unmatched == []

    bulletins = [r for r in rows(data_dir) if r["kind"] == "bulletin_2" and r["item"] == "2026-12-18"]
    assert bulletins == [
        {
            "kind": "bulletin_2",
            "item": "2026-12-18",
            "for_date": "2026-12-18",
            "first_seen_ist": "2026-12-18T19:00:00+05:30",
            "source_url": BULLETIN_2_PDF,
        }
    ]


def test_hourly_debates_questions_and_answer_files_are_recorded_when_they_first_appear(data_dir: Path) -> None:
    runs = [
        ("2026-12-22 12:15", sitting_22_dec(slices=1, answered=set())),
        ("2026-12-22 13:15", sitting_22_dec(slices=2, answered={360})),
        ("2026-12-22 13:30", sitting_22_dec(slices=2, answered={360})),
    ]
    for time, sansad in runs:
        run_once(sansad, lambda: at(time), data_dir, config=CONFIG, sleep=no_wait)
        assert sansad.unmatched == []

    recorded = {(r["kind"], r["item"]): r for r in rows(data_dir)}
    first_slice = recorded[("uncorrected_debate", "2026-12-22 11:00AM to 12:00PM")]
    assert first_slice["first_seen_ist"] == "2026-12-22T12:15:00+05:30"
    assert first_slice["for_date"] == "2026-12-22"
    assert first_slice["source_url"] == (
        "https://sansad.in/getFile/dms/fetch/e1ae313f-c93b-4e0a-913a-dcdb289e75ff?source=dsp2"
    )
    assert recorded[("uncorrected_debate", "2026-12-22 12:00PM to 1:00PM")]["first_seen_ist"] == "2026-12-22T13:15:00+05:30"

    assert recorded[("question", "starred 360")]["first_seen_ist"] == "2026-12-22T12:15:00+05:30"
    assert recorded[("question", "starred 360")]["for_date"] == "2026-12-22"
    answer = recorded[("answer_file", "starred 360")]
    assert answer["first_seen_ist"] == "2026-12-22T13:15:00+05:30"
    assert answer["source_url"] == (
        "https://sansad.in/getFile/lsapps/loksabhaquestions/annex/188/AS360_7GaY3g.pdf?source=lsapps"
    )
    assert ("answer_file", "starred 359") not in recorded

    keys = [(r["kind"], r["item"]) for r in rows(data_dir)]
    assert len(keys) == len(set(keys))


def test_bill_stages_dated_inside_the_window_are_recorded_and_older_ones_are_not(data_dir: Path) -> None:
    # The saved Bills passed the Lok Sabha on 1 Dec 2026, having been
    # introduced on 30 Nov; open the window on 1 Dec to split them.
    config = replace(CONFIG, window_start=at("2026-12-01 00:00"))
    sansad = calendar_18_dec(bulletin_2_published=False)
    run_once(sansad, lambda: at("2026-12-18 18:45"), data_dir, config=config, sleep=no_wait)
    assert sansad.unmatched == []

    stages = {r["kind"]: r for r in rows(data_dir) if r["item"] == "Lok Sabha Bill 158 of 2026"}
    assert {kind: r["for_date"] for kind, r in stages.items()} == {
        "bill_passed_lok_sabha": "2026-12-01",
        "bill_passed_rajya_sabha": "2026-12-03",
        "bill_assented": "2026-12-12",
    }
    # A stage links to its own text when sansad.in has one, else to the Bills list.
    assert stages["bill_passed_lok_sabha"]["source_url"] == (
        "https://sansad.in/getFile/BillsTexts/LSBillTexts/PassedLoksabha/1581222026100519AM.pdf?source=legislation"
    )
    assert stages["bill_assented"]["source_url"].startswith("https://sansad.in/api_rs/legislation/getBills?")
    assert not [r for r in rows(data_dir) if r["item"] == "Lok Sabha Bill 154 of 2026"]


def test_a_scheduled_run_outside_the_window_asks_nothing_and_writes_nothing(data_dir: Path) -> None:
    # Session 9's window opens at midnight IST on 20 Dec; GitHub's cron runs in UTC from 19 Dec.
    sansad = calendar_18_dec(bulletin_2_published=False)
    result = run_once(sansad, lambda: at("2026-12-19 23:45"), data_dir, sleep=no_wait)

    assert result.skipped
    assert sansad.requests == []
    assert not data_dir.exists()


def test_a_run_started_by_hand_ignores_the_window(data_dir: Path) -> None:
    sansad = calendar_18_dec(bulletin_2_published=False)
    run_once(sansad, lambda: at("2026-12-18 09:00"), data_dir, sleep=no_wait, ignore_window=True)

    assert sansad.requests
    assert [r["run_at_ist"] for r in rows(data_dir, "runs.csv")] == ["2026-12-18T09:00:00+05:30"]


def test_an_answer_file_published_days_after_its_sitting_is_recorded_within_a_few_runs(data_dir: Path) -> None:
    # On 24 Dec the earlier Sitting days, 21, 22 and 23 Dec, are checked one per run, in order.
    # The answer to starred Question 360, asked on 22 Dec, is already out.
    times = ["2026-12-24 10:00", "2026-12-24 10:15", "2026-12-24 10:30"]
    for time in times:
        sansad = (
            Replay()
            .on("api_ls/ppHome/MonthlyCalendar", fixture("monthly-calendar-2026-12.json"))
            .on("api_ls/ppHome/DailyCalendar", fixture("daily-calendar-2026-12-18.json"))
            .on("api_ls/debate/uncorrected-debate-pdfs", fixture("uncorrected-debate-pdfs-empty.json"))
            .on("api_ls/question/qetFilteredQuestionsAns", fixture("questions-empty.json"))
            .on("api_ls/question/qetFilteredQuestionsAns", questions_answered_22_dec({360}), answerdate="22.12.2026")
            .on("api_rs/legislation/getBills", fixture("bills-by-lok-sabha-passage.json"))
        )
        run_once(sansad, lambda: at(time), data_dir, config=CONFIG, sleep=no_wait)
        assert sansad.unmatched == []

    [answer] = [r for r in rows(data_dir) if r["kind"] == "answer_file"]
    assert (answer["item"], answer["for_date"]) == ("starred 360", "2026-12-22")
    assert answer["first_seen_ist"] == "2026-12-24T10:15:00+05:30"
