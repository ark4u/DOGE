"""Whether sansad.in answered: recorded on every run, and loud when it answered nothing."""

from __future__ import annotations

from pathlib import Path

from conftest import Refusing, at, rows
from test_run import CONFIG, no_wait, sitting_22_dec

from lag_logger import main, run_once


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


def test_one_endpoint_changing_shape_does_not_stop_the_others(data_dir: Path) -> None:
    sansad = sitting_22_dec(slices=1, answered=set())
    sansad.routes.insert(0, ("api_ls/question/qetFilteredQuestionsAns", {"answerdate": "22.12.2026"}, {"error": "new shape"}))

    result = run_once(sansad, lambda: at("2026-12-22 12:15"), data_dir, config=CONFIG, sleep=no_wait)

    assert result.answered == result.requests
    assert any(f.startswith("questions 2026-12-22: unexpected response") for f in result.failures)
    recorded = {(r["kind"], r["item"]) for r in rows(data_dir)}
    assert ("uncorrected_debate", "2026-12-22 11:00AM to 12:00PM") in recorded
    assert not [k for k in recorded if k[0] == "question"]
    [run] = rows(data_dir, "runs.csv")
    assert "questions 2026-12-22: unexpected response" in run["failures"]
