# The loader's refresh schedule

The loader (`python -m doge.loader`, in the API's image) keeps the database current on two schedules. Times are IST, so the scheduler that runs them (#18) must run in `Asia/Kolkata` or convert.

| When | Command | What it does |
|---|---|---|
| Once a day | `python -m doge.loader` | The full refresh: every step, in order (sessions, members, offices, attendance, bills, papers, past-papers, video, questions, photos). |
| Every 15 minutes | `python -m doge.loader --sitting-days-only papers` | On a Sitting day, by the calendar the last full refresh loaded, reads the day's papers and uncorrected debates. On any other day it loads nothing and exits. |

As a crontab, with the scheduler's time zone set to IST:

```cron
# The full refresh, before the House meets.
30 5 * * *     python -m doge.loader
# Today's papers and uncorrected debates, every 15 minutes on Sitting days.
*/15 * * * *   python -m doge.loader --sitting-days-only papers
```

So the papers are read every 15 minutes on Sitting days and once a day otherwise (by the full refresh), as #11 asks. The two runs can overlap at 05:30: the papers step is safe to run twice at once, since each paper keeps the earliest time it was seen.

## What each papers run reads

The papers step reads, for each of these days, the calendar of papers (`api_ls/ppHome/DailyCalendar`) and, once the day has come, its list of uncorrected debates (`api_ls/debate/uncorrected-debate-pdfs`):

- today, if it is a Sitting day;
- the next Sitting day, whose List of Business comes out ahead of it;
- the Sitting days of the past week (`PAPERS_LOOK_BACK`), since a Sitting's Bulletin Part I and its full day's uncorrected debate can appear days after it.

On a Sitting day in the middle of a Session that is about 11 requests, 2 seconds apart; on other days, fewer.

## The back-fill

The past-papers step, in the daily refresh, reads each older Sitting whose papers were never read: the Sittings from before the first run. Each is read once, so the first run reads them all (about 320 requests, 2 seconds apart: some 11 minutes), and later runs read none. A day that fails is tried again the next day.

A paper found on the first read of its day, after the day, is *found late*: it may have been out for days or years, so its first-seen time is not shown. That is every back-filled paper, and the papers of the look-back week on the very first run.

## What each questions run reads

The questions step runs in the daily refresh only. It decides for itself what a run reads, by the calendar the sessions step loaded earlier in the same refresh, so the scheduler needs no calendar of its own:

| Run | What it reads | Cost (19 Dec 2026) |
|---|---|---|
| The first ever | Every Member's whole list of Questions | 545 requests, 2 seconds apart: 41 min, 54 MB archived |
| On a day of the Session underway (today in one of its Sitting periods) | Each Member's list of that Session only (`sessionNumber`), replacing only that Session's Questions | 545 requests, about 27 min (estimated: 12 timed requests of Session 8 lists took 1.0 s on average, plus 2 s between requests); at most about 7 MB for a Session the size of Session 8 |
| The first after a Session's last Sitting period ends | Every whole list again, once, to take in answers published after its last Sitting | As the first run |
| Any other day | Nothing | No requests |

So the Questions are read daily during a Session, plus once after it ends (decided on #8), and in a Session the daily refresh runs about half an hour longer. With the refresh at 05:30, a day's answers appear the next morning at the earliest; how soon sansad.in publishes them is unverified. With no calendar loaded, every run reads the whole lists.

## To revisit

The 15-minute cadence is a starting point. #12 sets it from what the Session 9 lag log (#2) observed, and records the choice in `docs/research/parliament-data-sources.md`. A List of Business published the evening before a Sitting is first seen by the 00:00 run on the Sitting day, unless the full refresh runs later than its publication.

Questions are read once a day. Whether that is soon enough for the Today page is for #12 to decide, from the answer lag the same log observes.
