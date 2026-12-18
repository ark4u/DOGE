# Session 9 publishing-delay logger

Records when each Lok Sabha item first appears on sansad.in during Session 9 (Sittings 21–30 Dec 2026), so the Today page can be designed around observed publishing delays (issue #2). It is a standalone script with no dependencies beyond Python 3.10+. The scheduled workflow `.github/workflows/lag-logger.yml` runs it every 15 minutes from 20 to 31 Dec 2026 (IST) and saves its CSV files on the `lag-log` branch.

## What one run asks

Requests go one at a time, 2 seconds apart, with a User-Agent naming this project. At most 10 a run:

| Request | What it records |
|---|---|
| Monthly papers calendar for this month | Every paper it lists (List of Business, revised and supplementary lists, Bulletin Part I and II, question lists, synopsis, papers to be laid) for any date, and the month's Sitting days |
| Daily papers calendar for today and for the next Sitting day | The same papers, with their PDF links |
| Uncorrected debate PDFs for today (if a Sitting day) and one earlier Sitting day of the month | Each hourly slice and the "Full Day" file |
| Questions by answer date, for the same days | Each Question when it is listed, and again when its answer file is present |
| Bills, three times: newest first by introduction, by Lok Sabha passage and by Rajya Sabha passage | Each stage a Bill reached on or after 20 Dec 2026 (introduced, passed by each House, referred to or reported by a committee, assented) |

The earlier Sitting day changes from run to run, so every past Sitting of the month is checked every few runs: Full Day files, Bulletin Part I and answers can come days later. Session 9 ends on 30 Dec and the next Session sits weeks later, so the month's calendar is enough to find the next Sitting day.

## The files on the `lag-log` branch

`observations.csv`, one row the first time an item is seen, never repeated:

| Column | Meaning |
|---|---|
| `kind` | `list_of_business`, `revised_list_of_business`, `supplementary_list_of_business_1`–`3`, `bulletin_1`, `bulletin_2`, `question_list`, `synopsis`, `papers_to_be_laid`, `uncorrected_debate`, `question`, `answer_file`, or a Bill stage: `bill_introduced`, `bill_passed_lok_sabha`, `bill_passed_rajya_sabha`, `bill_referred_to_committee`, `bill_committee_report`, `bill_assented` |
| `item` | The item within its kind: a date for papers, `2026-12-22 11:00AM to 12:00PM` for a debate slice, `starred 360` for a Question, `Lok Sabha Bill 158 of 2026` for a Bill |
| `for_date` | The date the item belongs to: its Sitting for papers, debates and Questions (a paper such as Bulletin Part II can be dated on a day the House does not sit); the stage's date for a Bill |
| `first_seen_ist` | The time of the run that first saw it, in IST |
| `source_url` | The PDF when sansad.in gives one; otherwise the sansad.in address that lists the item |

`runs.csv`, one row per run: its time, what started it, how many requests were made and answered, how many new items it found, and any failures. A run fails the workflow, so GitHub emails the maintainer, when sansad.in answered none of its requests, or when an answer was not shaped as expected (the endpoints are undocumented and can change, ADR 0003); the other requests still run and their items are still saved. A request that fails on its own is only noted, since the next run asks again.

First-seen times are upper bounds: an item can appear up to 15 minutes (or a GitHub scheduling delay) before the run that sees it. Items seen by the very first run were already there, so their delay is unknown. An item is recorded once, so a paper re-issued under the same date and kind (a new PDF for the same Bulletin, say) is not recorded again. Unlike the loader ADR 0003 describes, the logger keeps no raw responses: it records only what it saw and when.

## Running it

```bash
python3 -m lag_logger --data-dir ../DOGE-lag-log --ignore-window
```

Without `--ignore-window`, a run outside 20–31 Dec 2026 (IST) does nothing. Tests replay saved sansad.in responses with an injected clock:

```bash
uv run --no-project --with pytest python -m pytest lag_logger/tests
```

### If GitHub's runners are refused

Stop the workflow, so it no longer pushes its failed runs to `lag-log`, and run the logger every 15 minutes from the maintainer's machine instead, saving to the same branch. From the repo root:

```bash
gh workflow disable lag-logger.yml && git fetch origin lag-log && git worktree add ../DOGE-lag-log lag-log
```

Then leave this running (stop it with Ctrl-C):

```bash
while true; do python3 -m lag_logger --data-dir ../DOGE-lag-log --trigger local; (cd ../DOGE-lag-log && git add observations.csv runs.csv && git commit -qm "Lag log run (local)" && git pull -q --rebase origin lag-log && git push -q origin HEAD:lag-log); sleep 900; done
```

## After Session 9

Disable the workflow (`gh workflow disable lag-logger.yml`), then print the summary of observed delays from a checkout of `lag-log`:

```bash
python3 -m lag_logger.summary --data-dir ../DOGE-lag-log
```

It gives each kind of item's earliest, median and latest delay, counted from 11:00 IST (when the Lok Sabha sits) on the item's date, or from the end of the hour for an hourly debate slice. It leaves out items that were already published when logging began, and says how far apart the runs were and how often sansad.in failed. Add it, with a line or two on what it means for the Today page, to `docs/research/parliament-data-sources.md`.
