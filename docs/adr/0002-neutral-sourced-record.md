# A neutral, sourced Record: no scores, rankings or invented figures

DOGE shows what each Member did in the House as facts (Attendance, Questions, Bills and debate participation), each linked to its official source, with the House average beside it for context. It does not combine them into scores, grades or rankings, and it shows no figure without an official source. The working name suggests a watchdog, so readers may expect a scorecard; we rejected one because any ranking method is disputable and unfair to roles whose work these figures miss (Ministers ask no Questions; the Speaker joins no debates). A figure that does not apply to a Member's role says so instead of showing zero.

## Consequences

- The prototype's `backend/seed.py` attaches invented fund, project and sentiment figures to real, named MPs; it is deleted before anything is published.
- AI-written summaries stay out of v1, because a wrong summary of what a named Member said or asked would break the same rule.
