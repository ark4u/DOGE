# lag-log: Session 9 publishing delays

Data only. The scheduled workflow `.github/workflows/lag-logger.yml` on `master` runs `lag_logger` every 15 minutes from 20 to 31 Dec 2026 (IST) and commits here:

- `observations.csv`: one row the first time each Lok Sabha item is seen on sansad.in (kind, item, the date it belongs to, first-seen time in IST, source URL).
- `runs.csv`: one row per run, saying how many requests sansad.in answered.

The columns are described in `lag_logger/README.md` on `master`. Issue: https://github.com/ark4u/DOGE/issues/2. The items are facts and links to sansad.in, credited to the Lok Sabha Secretariat; no document is copied here (ADR 0004).
