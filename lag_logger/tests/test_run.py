"""A run of the lag logger, driven through its seam: saved responses and a clock in, CSV rows out."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from conftest import Replay, at, fixture, rows

from lag_logger import SESSION_9, run_once

# The tests replay responses captured on 18 Dec, so they open the window then.
CONFIG = replace(SESSION_9, window_start=at("2026-12-18 00:00"), delay_seconds=0)

BULLETIN_2_PDF = "https://sansad.in/getFile/dms/fetch/00000000-0000-0000-0000-000000000018?source=dsp2"


def no_wait(seconds: float) -> None:
    pass


def calendar_18_dec(bulletin_2_published: bool) -> Replay:
    """sansad.in on 18 Dec, before or after that day's Bulletin Part II is published."""
    monthly = fixture("monthly-calendar-2026-12.json")
    today = fixture("daily-calendar-2026-12-18.json")
    if bulletin_2_published:
        monthly["bulletin2Dates"]["dates"].insert(0, "18/12/2026")
        today["bulletin2Url"] = {"name": "Bulletin-II", "date": "18/12/2026", "url": BULLETIN_2_PDF, "fileType": "PDF"}
    return (
        Replay()
        .on("api_ls/ppHome/MonthlyCalendar", monthly, month="12", year="2026")
        .on("api_ls/ppHome/DailyCalendar", today, month="12", year="2026", day="18")
        .on("api_ls/ppHome/DailyCalendar", fixture("daily-calendar-2026-12-21.json"), month="12", year="2026", day="21")
        .on("api_rs/legislation/getBills", fixture("bills-by-lok-sabha-passage.json"))
    )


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


def sitting_22_dec(slices: int, answered: set[int]) -> Replay:
    """sansad.in during the 22 Dec Sitting.

    The debate and Question responses are the saved Session 8 ones, moved to
    22 Dec: the first `slices` hourly PDFs are out, and only the Questions
    numbered in `answered` have their answer files.
    """
    debates = fixture("uncorrected-debate-pdfs-2026-12-01.json")
    hourly = [d for d in debates if d["fileName"] != "Full Day"][:slices]
    questions = fixture("questions-2026-08-12.json")
    for q in questions[0]["listOfQuestions"]:
        q["date"], q["sessionNo"] = "22.12.2026", "9"
        if q["quesNo"] not in answered:
            for key in ("questionsFilePath", "questionsFilePathHindi", "questionsDocPath", "questionsDocPathHindi"):
                q[key] = None
    return (
        Replay()
        .on("api_ls/ppHome/MonthlyCalendar", fixture("monthly-calendar-2026-12.json"), month="12", year="2026")
        .on("api_ls/ppHome/DailyCalendar", fixture("daily-calendar-2026-12-18.json"), month="12", year="2026")
        .on("api_ls/debate/uncorrected-debate-pdfs", hourly, lsno="18", sessionNo="9", debateDate="22/12/2026")
        .on("api_ls/debate/uncorrected-debate-pdfs", fixture("uncorrected-debate-pdfs-empty.json"), debateDate="21/12/2026")
        .on("api_ls/question/qetFilteredQuestionsAns", questions, loksabhaNo="18", sessionNumber="9", answerdate="22.12.2026")
        .on("api_ls/question/qetFilteredQuestionsAns", fixture("questions-empty.json"), answerdate="21.12.2026")
        .on("api_rs/legislation/getBills", fixture("bills-by-lok-sabha-passage.json"))
    )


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

    kinds = [(r["kind"], r["item"]) for r in rows(data_dir)]
    assert len(kinds) == len(set(kinds))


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


def test_earlier_sitting_days_are_checked_in_turn_for_late_debates_and_answers(data_dir: Path) -> None:
    # On 24 Dec the earlier Sitting days are 21, 22 and 23 Dec.
    asked: list[str] = []
    for time in ["2026-12-24 10:00", "2026-12-24 10:15", "2026-12-24 10:30", "2026-12-24 10:45"]:
        sansad = (
            Replay()
            .on("api_ls/ppHome/MonthlyCalendar", fixture("monthly-calendar-2026-12.json"))
            .on("api_ls/ppHome/DailyCalendar", fixture("daily-calendar-2026-12-18.json"))
            .on("api_ls/debate/uncorrected-debate-pdfs", fixture("uncorrected-debate-pdfs-empty.json"))
            .on("api_ls/question/qetFilteredQuestionsAns", fixture("questions-empty.json"))
            .on("api_rs/legislation/getBills", fixture("bills-by-lok-sabha-passage.json"))
        )
        run_once(sansad, lambda: at(time), data_dir, config=CONFIG, sleep=no_wait)
        assert sansad.unmatched == []
        asked.append(",".join(sorted(u.split("answerdate=")[1] for u in sansad.requests if "answerdate=" in u)))

    assert asked == [
        "21.12.2026,24.12.2026",
        "22.12.2026,24.12.2026",
        "23.12.2026,24.12.2026",
        "21.12.2026,24.12.2026",
    ]
