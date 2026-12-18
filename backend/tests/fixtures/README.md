# Saved sansad.in responses

Tests and the browser test replay these instead of asking sansad.in. Each file holds a response's URL, fetch time, status and body. Tests build earlier or later states by editing a loaded copy in the test itself, so every edit is visible where it is used.

| File | URL (all `https://sansad.in/`) | Captured |
|---|---|---|
| `session-dates-2026-12-18.json` | `api_ls/business/AllLoksabhaAndSessionDates` | 18 Dec 2026, 09:24 IST |
| `debate-dates-session-1-2026-12-18.json` … `-9-` | `api_ls/debate/uncorrected-session-dates?lsno=18&sessionNo=N&locale=en`, one per Session (Session 9's is empty) | 18 Dec 2026, 20:24 IST |
| `members-2026-12-18.json` | `api_ls/member?loksabha=18&size=600&page=1&locale=en&sitting=1` (539 sitting Members) | 18 Dec 2026, 10:17 IST |
| `vacant-constituencies-2026-12-18.json` | `api_ls/member/vacantConstituency?loksabha=18&locale=en` (Basirhat, Shillong, Srinagar, Tamluk) | 18 Dec 2026, 10:17 IST |
| `photo-5814-stand-in.json` | the official photo address of Mani A (Dharmapuri) | not captured |
| `council-of-ministers-2026-12-18.json` | `api_ls/member/getInCouncilOfMinisters` (67 Ministers: 57 Lok Sabha, 10 Rajya Sabha) | 18 Dec 2026, 19:09 IST |
| `positions-held-2026-12-18.json` | `api_ls/member/positionHeld?mpCode=…` for each of the 539 sitting Members, and `api_rs/member/position-held?mpCode=…&locale=en` for the 10 Rajya Sabha Ministers: one answer per line | 18 Dec 2026, 19:09–19:28 IST |
| `speaker-2026-12-18.json`, `deputy-speaker-2026-12-18.json`, `leader-of-opposition-2026-12-18.json` | `ls/about/speaker`, `ls/about/deputy-speaker`, `ls/about/leader-of-opposition` | 18 Dec 2026, 19:09 IST |
| `photo-rs-2288-stand-in.json` | the official photo address of Nirmala Sitharaman (Rajya Sabha) | not captured |
| `bills-lok-sabha-2026-12-18.json` | `api_rs/legislation/getBills?loksabha=18&…&page=1&size=500&locale=en&sortOn=billIntroducedDate&sortBy=desc` (294 entries for 279 Bills introduced in the Lok Sabha) | 18 Dec 2026, 22:03 IST |
| `bills-rajya-sabha-2026-12-18.json` | the same list with `house=Rajya Sabha` and `passedInLsDateFrom=24/06/2024`, then `passedInRsDateFrom=24/06/2024` (11 entries for the same 6 Bills each): one answer per line | 18 Dec 2026, 22:03 IST |
| `bill-texts-2026-12-18.json` | `getFile/BillsTexts/…/Asintroduced/…` for each of the 83 Government Bills: one answer per line | 18 Dec 2026, 21:59–22:02 IST |

The Member list holds only the fields in `doge.sansad.MEMBER_FIELDS`. sansad.in's answer also carries personal phone numbers, email addresses, home addresses and family details; none of them are in this repository (ADR 0004). When this file was captured the other fields were dropped whole; the loader now keeps their names with null values in the raw archive, so a changed answer can be seen. Tests that need the personal fields add made-up ones (`test_personal_details.py`).

The Office answers were captured by a live run of the members and offices steps and are saved as the loader archived them: the Council of Ministers list keeps only the fields in `COUNCIL_FIELDS`, the position histories those in `POSITION_FIELDS`, and each Office page only its page data (`OFFICE_PAGE_FIELDS`), under `body_text`. Their personal email addresses and phone numbers are null.

The Bill answers were captured by a live run of the bills step and are saved as the loader archived them. The Bills lists are whole; they carry no personal details. Each Bill's text is a PDF, and only the text of its last page, the back cover that names the Minister in charge, is kept, as `{"back_cover": …}`; six of the texts are scans with no text, so theirs is null.

`photo-5814-stand-in.json` and `photo-rs-2288-stand-in.json` are the responses that are not real: each body (`body_base64`) is the same plain grey 78×96 JPEG made for the tests, standing in for the official photo, so that no Person's photo is copied into the repository.
