"""The post-Session summary, driven through its seam: the lag-log CSVs in, a Markdown summary out."""

from __future__ import annotations

from pathlib import Path

from lag_logger.summary import summarize

RUNS_HEADER = "run_at_ist,trigger,requests,answered,new_items,failures\n"
OBSERVATIONS_HEADER = "kind,item,for_date,first_seen_ist,source_url\n"


def lag_log(tmp_path: Path, runs: list[str], observations: list[str]) -> Path:
    (tmp_path / "runs.csv").write_text(RUNS_HEADER + "".join(f"{r}\n" for r in runs))
    (tmp_path / "observations.csv").write_text(OBSERVATIONS_HEADER + "".join(f"{o}\n" for o in observations))
    return tmp_path


def table_row(summary: str, kind: str) -> str:
    return next(line for line in summary.splitlines() if line.startswith(f"| {kind} |"))


def test_each_kind_shows_how_long_after_the_sitting_its_items_first_appeared(tmp_path: Path) -> None:
    data = lag_log(
        tmp_path,
        runs=[
            "2026-12-20T00:07:00+05:30,schedule,6,6,0,",
            "2026-12-21T20:00:00+05:30,schedule,6,6,1,",
        ],
        observations=[
            # Published the evening before its Sitting: 15 hours before 11:00.
            "list_of_business,2026-12-22,2026-12-22,2026-12-21T20:00:00+05:30,https://sansad.in/a",
            # 7, 8 and 12 hours after 11:00 on their dates.
            "bulletin_2,2026-12-21,2026-12-21,2026-12-21T18:00:00+05:30,https://sansad.in/b",
            "bulletin_2,2026-12-22,2026-12-22,2026-12-22T19:00:00+05:30,https://sansad.in/c",
            "bulletin_2,2026-12-23,2026-12-23,2026-12-23T23:00:00+05:30,https://sansad.in/d",
            # Hourly slices count from the end of their hour: 0.5 and 5 hours.
            "uncorrected_debate,2026-12-22 11:00AM to 12:00PM,2026-12-22,2026-12-22T12:30:00+05:30,https://sansad.in/e",
            "uncorrected_debate,2026-12-22 4:00PM to 5:00PM,2026-12-22,2026-12-22T22:00:00+05:30,https://sansad.in/f",
            # The "Full Day" file counts from 11:00: 3 days later.
            "uncorrected_debate,2026-12-22 Full Day,2026-12-22,2026-12-25T11:00:00+05:30,https://sansad.in/g",
        ],
    )

    summary = summarize(data)

    assert table_row(summary, "list_of_business") == "| list_of_business | 1 | -15.0 h | -15.0 h | -15.0 h |"
    assert table_row(summary, "bulletin_2") == "| bulletin_2 | 3 | +7.0 h | +8.0 h | +12.0 h |"
    assert table_row(summary, "uncorrected_debate") == "| uncorrected_debate | 3 | +0.5 h | +5.0 h | +3.0 d |"


def test_items_already_published_when_logging_began_are_left_out(tmp_path: Path) -> None:
    data = lag_log(
        tmp_path,
        runs=["2026-12-18T09:15:15+05:30,workflow_dispatch,6,6,2,", "2026-12-20T00:07:00+05:30,schedule,6,6,1,"],
        observations=[
            "question_list,2026-12-21,2026-12-21,2026-12-18T09:15:15+05:30,https://sansad.in/a",
            "bulletin_2,2026-12-17,2026-12-17,2026-12-18T09:15:15+05:30,https://sansad.in/b",
            "question_list,2026-12-28,2026-12-28,2026-12-20T00:07:00+05:30,https://sansad.in/c",
        ],
    )

    summary = summarize(data)

    assert table_row(summary, "question_list") == "| question_list | 1 | -8.5 d | -8.5 d | -8.5 d |"
    assert "bulletin_2" not in summary.split("| Kind |")[1]
    assert "2 items already published when logging began (18 Dec 09:15 IST) are left out" in summary


def test_the_summary_says_how_precise_the_times_are_and_how_often_sansad_failed(tmp_path: Path) -> None:
    data = lag_log(
        tmp_path,
        runs=[
            "2026-12-20T00:07:00+05:30,schedule,6,6,0,",
            "2026-12-20T00:22:00+05:30,schedule,6,6,0,",
            "2026-12-20T00:37:00+05:30,schedule,6,0,0,monthly calendar: HTTP 503",
            "2026-12-20T01:37:00+05:30,schedule,6,5,0,bills by billIntroducedDate: HTTP 500",
        ],
        observations=[],
    )

    summary = summarize(data)

    assert "4 runs, 20 Dec 00:07 to 20 Dec 01:37 IST" in summary
    assert "median gap between runs 15 min, longest 60 min" in summary
    assert "sansad.in answered none of the requests in 1 of 4 runs; 2 runs had at least one failed request" in summary


def test_questions_whose_answer_file_never_appeared_are_counted(tmp_path: Path) -> None:
    data = lag_log(
        tmp_path,
        runs=["2026-12-20T00:07:00+05:30,schedule,6,6,0,"],
        observations=[
            "question,starred 1,2026-12-21,2026-12-21T12:00:00+05:30,https://sansad.in/q",
            "question,starred 2,2026-12-21,2026-12-21T12:00:00+05:30,https://sansad.in/q",
            "question,unstarred 1,2026-12-21,2026-12-21T12:00:00+05:30,https://sansad.in/q",
            "answer_file,starred 1,2026-12-21,2026-12-22T11:00:00+05:30,https://sansad.in/a1",
        ],
    )

    summary = summarize(data)

    assert table_row(summary, "answer_file") == "| answer_file | 1 | +24.0 h | +24.0 h | +24.0 h |"
    assert "2 of 3 Questions never had an answer file" in summary
