# The loader's refresh schedule

The loader (`python -m doge.loader`, in the API's image) keeps the database current. Times are IST, so the scheduler that runs it (#18) must run in `Asia/Kolkata` or convert.

## The questions step

Run it once a day, every day, as part of the daily refresh. The step decides for itself what a run reads, so the scheduler needs no calendar of its own:

| Run | What it reads | Cost (19 Dec 2026) |
|---|---|---|
| The first ever | Every Member's whole list of Questions | 545 requests, 2 seconds apart: 41 min, 54 MB archived |
| On a day of the Session underway (today in one of its Sitting periods) | Each Member's list of that Session only (`sessionNumber`), replacing only that Session's Questions | 545 requests, about 27 min (estimated: 12 timed requests of Session 8 lists took 1.0 s on average, plus 2 s between requests); at most about 7 MB for a Session the size of Session 8 |
| The first after a Session's last Sitting period ends | Every whole list again, once, to take in answers published after its last Sitting | As the first run |
| Any other day | Nothing | No requests |

So the Questions are read daily during a Session, plus once after it ends (decided on #8). With the run before the House meets, a day's answers appear the next day at the earliest; how soon sansad.in publishes them is unverified. Whether that is soon enough for the Today page is for #12 to decide, from the lag the Session 9 log (#2) observes.

The step reads the Sessions from the calendar the sessions step last loaded, so run the sessions step before it, as the daily refresh does. With no calendar loaded, every run reads the whole lists.
