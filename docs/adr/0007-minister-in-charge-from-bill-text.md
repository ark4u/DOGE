# Read the Minister in charge of a Government Bill from its text as introduced

sansad.in's list of Bills names the Member who introduced a Private Member's Bill, but no one for a Government Bill. The back cover (last page) of the Bill's text as introduced prints its Minister in charge, as in "(Shri Amit Shah, Minister of Home Affairs and Cooperation)". So the loader fetches that text once, reads its last page with `pypdf`, and keeps only that page's text, in the database and in the raw archive; the PDF itself is never kept. We rejected leaving the Minister blank, which would leave a Bill with no one answering for it and a Minister's page with no Bills, and PRS Bill Track, which names the Minister but is secondary, not official (ADR 0002).

This departs from ADR 0003, which loads from the JSON behind sansad.in's pages: the Bill text is a PDF that the list's page data links to, not JSON. It keeps to ADR 0004: the Bill page shows only the line that names the Minister, quoted as printed, credits its Secretariat and links to the official text, and the PDF is never re-hosted.

## Consequences

- A text that is a scan has nothing to read, so its Bill shows no Minister (6 of the 83 Government texts on 18 Dec 2026). The loader reports each one and does not try OCR.
- The back cover names the Minister when the Bill was introduced. A later change of charge is not shown.
- The printed name is often shorter than the Member list's ("Shri Piyush Goyal" for Piyush Vedprakash Goyal). When the whole name matches no Person, the loader links the one Person with the same first and last names, and reports each such link.
- Each text is fetched once and kept. The first load made 86 requests in 3 min 22 s; later loads fetch only texts they have not read.
