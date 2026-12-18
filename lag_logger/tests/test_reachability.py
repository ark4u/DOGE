"""Whether sansad.in answered: recorded on every run, and loud when it answered nothing."""

from __future__ import annotations

from pathlib import Path

from conftest import Refusing, at, fixture, no_wait, rows, sitting_22_dec

from lag_logger import main


def test_a_run_that_sansad_refuses_says_so_and_fails(data_dir: Path) -> None:
    sansad = Refusing()
    code = main(
        ["--data-dir", str(data_dir), "--trigger", "workflow_dispatch", "--ignore-window"],
        transport=sansad,
        clock=lambda: at("2026-12-18 09:00"),
        sleep=no_wait,
    )

    assert code == 1
    [run] = rows(data_dir, "runs.csv")
    assert run["run_at_ist"] == "2026-12-18T09:00:00+05:30"
    assert run["trigger"] == "workflow_dispatch"
    assert int(run["requests"]) == len(sansad.requests) > 0
    assert run["answered"] == "0"
    assert "monthly calendar: HTTP 403" in run["failures"]
    assert rows(data_dir) == []


def test_a_changed_response_shape_fails_the_run_but_does_not_stop_the_other_requests(data_dir: Path) -> None:
    sansad = sitting_22_dec(slices=1, answered=set())
    sansad.on("api_ls/question/qetFilteredQuestionsAns", {"error": "new shape"}, answerdate="22.12.2026")

    code = main(["--data-dir", str(data_dir)], transport=sansad, clock=lambda: at("2026-12-22 12:15"), sleep=no_wait)

    assert code == 1
    recorded = {(r["kind"], r["item"]) for r in rows(data_dir)}
    assert ("uncorrected_debate", "2026-12-22 11:00AM to 12:00PM") in recorded
    assert not [key for key in recorded if key[0] == "question"]
    [run] = rows(data_dir, "runs.csv")
    assert run["answered"] == run["requests"]
    assert "questions 2026-12-22: unexpected response shape" in run["failures"]


def test_a_request_sansad_refuses_among_answered_ones_is_noted_without_failing_the_run(data_dir: Path) -> None:
    sansad = sitting_22_dec(slices=1, answered=set())
    sansad.routes = [r for r in sansad.routes if "getBills" not in r[0]]
    sansad.on("api_rs/legislation/getBills", fixture("bills-by-lok-sabha-passage.json"), sortOn="billIntroducedDate")
    sansad.on("api_rs/legislation/getBills", fixture("bills-by-lok-sabha-passage.json"), sortOn="billPassedInRSDate")

    code = main(["--data-dir", str(data_dir)], transport=sansad, clock=lambda: at("2026-12-22 12:15"), sleep=no_wait)

    assert code == 0
    [run] = rows(data_dir, "runs.csv")
    assert run["failures"] == "bills by billPassedInLSDate: HTTP 404"
