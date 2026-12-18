# Load v1 data from the JSON behind sansad.in's own pages

sansad.in's pages fetch Members, Sitting dates, Attendance, Questions, Bills and a debate index as JSON from public but undocumented endpoints; v1 loads everything from those. The alternatives each broke something: PRS is openly licensed but secondary (ADR 0002 requires an official source), eLibrary is official and bulk-harvestable but trails by weeks to months, and data.gov.in's Lok Sabha data stops in 2014. Because the endpoints carry no contract, the loader keeps every raw response with its URL and fetch time, requests at a gentle pace, and fails loudly when a response's shape changes. Endpoint details are in `docs/research/parliament-data-sources.md`.

## Consequences

- The Lok Sabha data has no structured joining or leaving dates, so a Member's time in the House is taken from the daily attendance lists (first to last Sitting listed), checked against the free-text position history.
- The Member data gives only the current Party, so Party history is built from our own daily snapshots and starts when loading starts; earlier changes come only from an official notice.
- Sources lag by different amounts (the debate index stopped at 12 Aug 2026 while Attendance ran to 3 Dec), so every record type carries its own "data up to" date.
