"""Summarise the lag log: how long after its Sitting each kind of item first appeared on sansad.in.

    python -m lag_logger.summary --data-dir ../DOGE-lag-log

Prints Markdown for the research note (`docs/research/parliament-data-sources.md`).
"""

from __future__ import annotations

import argparse
import statistics
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from pathlib import Path

from lag_logger.logger import IST, read_rows

# The Lok Sabha usually sits at 11:00, so delays count from then on the item's date.
SITTING_TIME = time(11, 0)

# Table order: the day's papers, then debates and Questions, then Bills; any other kind after.
KIND_ORDER = [
    "list_of_business",
    "revised_list_of_business",
    "supplementary_list_of_business_1",
    "supplementary_list_of_business_2",
    "supplementary_list_of_business_3",
    "question_list",
    "papers_to_be_laid",
    "bulletin_1",
    "bulletin_2",
    "synopsis",
    "uncorrected_debate",
    "question",
    "answer_file",
    "bill_introduced",
    "bill_passed_lok_sabha",
    "bill_passed_rajya_sabha",
    "bill_referred_to_committee",
    "bill_committee_report",
    "bill_assented",
]


def counted_from(kind: str, item: str, for_date: date) -> datetime:
    """When an item's delay starts: the end of an hourly debate slice, else 11:00 on its date."""
    if kind == "uncorrected_debate" and " to " in item:  # "2026-12-22 11:00AM to 12:00PM"
        end = datetime.strptime(item.rsplit(" to ", 1)[1], "%I:%M%p").time()
        return datetime.combine(for_date, end, IST)
    return datetime.combine(for_date, SITTING_TIME, IST)


def format_delay(delay: timedelta) -> str:
    hours = delay.total_seconds() / 3600
    return f"{hours:+.1f} h" if abs(hours) < 48 else f"{hours / 24:+.1f} d"


def median(delays: list[timedelta]) -> timedelta:
    return timedelta(seconds=statistics.median(d.total_seconds() for d in delays))


def format_moment(moment: datetime) -> str:
    moment = moment.astimezone(IST)
    return f"{moment.day} {moment:%b %H:%M}"


def summarize(data_dir: Path) -> str:
    runs = read_rows(data_dir / "runs.csv")
    observations = read_rows(data_dir / "observations.csv")
    run_times = sorted(datetime.fromisoformat(r["run_at_ist"]) for r in runs)
    if not run_times:
        return "No runs recorded."
    first_run = run_times[0]

    delays: dict[str, list[timedelta]] = defaultdict(list)
    already_published = 0
    for o in observations:
        seen = datetime.fromisoformat(o["first_seen_ist"])
        if seen == first_run:
            already_published += 1
            continue
        delays[o["kind"]].append(seen - counted_from(o["kind"], o["item"], date.fromisoformat(o["for_date"])))

    lines = [
        "## Observed publishing delays, Session 9",
        "",
        "From the lag logger's data on the `lag-log` branch. A delay runs from 11:00 IST (when the Lok Sabha sits)"
        " on the date an item belongs to until a run first saw it; an hourly uncorrected debate slice counts from"
        " the end of its hour. A negative delay means the item was out before then.",
        "",
    ]
    runs_line = f"{len(run_times)} run{'s' if len(run_times) > 1 else ''}, {format_moment(first_run)} to {format_moment(run_times[-1])} IST"
    gaps = [round((b - a).total_seconds() / 60) for a, b in zip(run_times, run_times[1:])]
    if gaps:
        runs_line += (
            f"; median gap between runs {statistics.median(gaps):.0f} min, longest {max(gaps)} min,"
            " so a first-seen time can be up to that late"
        )
    lines.append(runs_line + ".")
    if already_published:
        lines.append(
            f"{already_published} items already published when logging began ({format_moment(first_run)} IST)"
            " are left out, since their delay is unknown."
        )

    lines += ["", "| Kind | Items | Earliest | Median | Latest |", "|---|---|---|---|---|"]
    kinds = [k for k in KIND_ORDER if k in delays] + sorted(k for k in delays if k not in KIND_ORDER)
    for kind in kinds:
        d = delays[kind]
        lines.append(
            f"| {kind} | {len(d)} | {format_delay(min(d))} | {format_delay(median(d))}"
            f" | {format_delay(max(d))} |"
        )
    lines.append("")

    questions = {o["item"] for o in observations if o["kind"] == "question"}
    answered = {o["item"] for o in observations if o["kind"] == "answer_file"}
    if questions:
        lines.append(f"{len(questions - answered)} of {len(questions)} Questions never had an answer file by the last run.")
    refused = sum(1 for r in runs if r["answered"] == "0")
    failing = sum(1 for r in runs if r["failures"])
    lines.append(
        f"sansad.in answered none of the requests in {refused} of {len(runs)} runs;"
        f" {failing} runs had at least one failed request."
    )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lag_logger.summary", description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path, help="a checkout of the lag-log branch")
    args = parser.parse_args(argv)
    print(summarize(args.data_dir), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
