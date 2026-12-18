# Saved sansad.in responses

Tests and the browser test replay these instead of asking sansad.in. Each file holds a response's URL, fetch time, status and body. Tests build earlier or later states by editing a loaded copy in the test itself, so every edit is visible where it is used.

| File | URL (all `https://sansad.in/`) | Captured |
|---|---|---|
| `session-dates-2026-12-18.json` | `api_ls/business/AllLoksabhaAndSessionDates` | 18 Dec 2026, 09:24 IST |
| `debate-dates-session-1-2026-12-18.json` … `-9-` | `api_ls/debate/uncorrected-session-dates?lsno=18&sessionNo=N&locale=en`, one per Session (Session 9's is empty) | 18 Dec 2026, 20:24 IST |
| `members-2026-12-18.json` | `api_ls/member?loksabha=18&size=600&page=1&locale=en` (545 Members: 539 sitting, 4 who died and 2 who resigned) | 18 Dec 2026, 22:00 IST |
| `vacant-constituencies-2026-12-18.json` | `api_ls/member/vacantConstituency?loksabha=18&locale=en` (Basirhat, Shillong, Srinagar, Tamluk) | 18 Dec 2026, 10:17 IST |
| `photo-5814-stand-in.json` | the official photo address of Mani A (Dharmapuri) | not captured |
| `council-of-ministers-2026-12-18.json` | `api_ls/member/getInCouncilOfMinisters` (67 Ministers: 57 Lok Sabha, 10 Rajya Sabha) | 18 Dec 2026, 19:09 IST |
| `positions-held-2026-12-18.json` | `api_ls/member/positionHeld?mpCode=…` for each of the 539 sitting Members, and `api_rs/member/position-held?mpCode=…&locale=en` for the 10 Rajya Sabha Ministers: one answer per line; then the 6 former Members' histories | 18 Dec 2026, 19:09–19:28 IST; the former Members' 22:00–22:25 IST |
| `attendance-2026-12-18.json` | `api_ls/member/getMemberAttendanceDateWise?loksabha=18&session=N&dateOfAttendance=YYYY/MM/DD&locale=en` for each of the 157 Sittings (24 Jun 2024 to 3 Dec 2026): one answer per line, in date order | 18 Dec 2026, 22:19–22:24 IST |
| `speaker-2026-12-18.json`, `deputy-speaker-2026-12-18.json`, `leader-of-opposition-2026-12-18.json` | `ls/about/speaker`, `ls/about/deputy-speaker`, `ls/about/leader-of-opposition` | 18 Dec 2026, 19:09 IST |
| `photo-rs-2288-stand-in.json` | the official photo address of Nirmala Sitharaman (Rajya Sabha) | not captured |
| `bills-lok-sabha-2026-12-18.json` | `api_rs/legislation/getBills?loksabha=18&…&page=1&size=500&locale=en&sortOn=billIntroducedDate&sortBy=desc` (294 entries for 279 Bills introduced in the Lok Sabha) | 18 Dec 2026, 22:03 IST |
| `bills-rajya-sabha-2026-12-18.json` | the same list with `house=Rajya Sabha` and `passedInLsDateFrom=24/06/2024`, then `passedInRsDateFrom=24/06/2024` (11 entries for the same 6 Bills each): one answer per line | 18 Dec 2026, 22:03 IST |
| `bill-texts-2026-12-18.json` | `getFile/BillsTexts/…/Asintroduced/…` for each of the 83 Government Bills: one answer per line | 18 Dec 2026, 21:59–22:02 IST |
| `questions-2026-12-19.json.gz` | `api_ls/question/qetFilteredQuestionsAns?loksabhaNo=18&memberCode=…&pageNo=1&pageSize=1000&locale=en` for each of the 545 Members, in Member number order: one answer per line, gzipped | 19 Dec 2026, 01:11–01:52 IST |
| `day-papers-2026-12-19.json` | `api_ls/ppHome/DailyCalendar?month=M&year=YYYY&day=D&locale=en` for 21 and 22 Dec 2026 (Session 9, none of their papers out yet), 30 Nov, 1 and 3 Dec 2026 (Session 8) and 10 Mar 2025 (Session 4); then `api_ls/debate/uncorrected-debate-pdfs?lsno=18&sessionNo=N&debateDate=DD/MM/YYYY&locale=en` for 21 Dec 2026 (empty), 30 Nov and 1 Dec 2026; then the calendars of papers for 31 Jan, 1 Feb and 3 Feb 2025 and the uncorrected debates of 31 Jan and 1 Feb 2025 (Session 4); then the calendar of papers and the uncorrected debates of 2 Dec 2026, a Sitting day of Session 8 on which the House did not sit; then the uncorrected debates of 3 Dec 2026: one answer per line | 19 Dec 2026, 01:06–01:07 IST; the 2025 answers 01:28 IST; 2 Dec 2026's at 01:29 IST; 3 Dec 2026's debates at 02:10 IST |
| `lok-sabha-home-2026-12-19.json` | `ls`, the Lok Sabha's home page, whose settings give Sansad TV 1's address | 19 Dec 2026, 01:07 IST |

The Member list holds values only for the fields in `doge.sansad.MEMBER_FIELDS`. sansad.in's answer also carries personal phone numbers, email addresses, home addresses and family details; none of them are in this repository (ADR 0004). It was captured by a live run of the loader and is saved as the loader archived it: every other field keeps its name with a null value, so a changed answer can be seen. Tests that need the personal fields add made-up ones (`test_personal_details.py`). It is asked for without `sitting=1`, so it also lists the Members who died or resigned, with their `status`.

The attendance lists were captured by the same live run (sessions, members, offices and attendance steps, 18 Dec 2026 from 22:00 IST) and hold only the fields in `ATTENDANCE_FIELDS`, which are all public: each Member's number, name, code and seat number.

The Office answers were captured by a live run of the members and offices steps and are saved as the loader archived them: the Council of Ministers list keeps only the fields in `COUNCIL_FIELDS`, the position histories those in `POSITION_FIELDS`, and each Office page only its page data (`OFFICE_PAGE_FIELDS`), under `body_text`. Their personal email addresses and phone numbers are null.

The Bill answers were captured by a live run of the bills step and are saved as the loader archived them. The Bills lists are whole; they carry no personal details. Each Bill's text is a PDF, and only the text of its last page, the back cover that names the Minister in charge, is kept, as `{"back_cover": …}`; six of the texts are scans with no text, so theirs is null.

The two Rajya Sabha lists were asked for on 18 Dec 2026 with the slashes of `24/06/2024` escaped (`24%2F06%2F2024`). The client now sends dates with their slashes unescaped, as sansad.in's own pages do. On 19 Dec 2026 both lists, asked for that way, gave the same 11 entries with the same values as the saved answers. So the saved addresses are written the way the client now asks for them, and the answers are unchanged.

The Members' lists of Questions were captured by a live run of the questions step (after the earlier steps were replayed from the files above) and are saved cut down to the fields the loader keeps (`sansad.QUESTION_FIELDS`), as it now archives them: they carry no personal details, and no question or answer text. They are gzipped because together they are about 54 MB of JSON (4.2 MB gzipped); `SavedResponse.from_file` reads a `.gz` file through gzip. A Question is in the list of every Member named on it, so a joint Question appears once per asker.

`photo-5814-stand-in.json` and `photo-rs-2288-stand-in.json` are the responses that are not real: each body (`body_base64`) is the same plain grey 78×96 JPEG made for the tests, standing in for the official photo, so that no Person's photo is copied into the repository.

The day papers were captured with a plain HTTP client, 2 seconds apart, and are saved as sansad.in sent them: they hold no personal details. The home page is saved as the loader archives it: cut down to its page data, with values only for the fields in `HOME_PAGE_FIELDS` (each assembly's name, locale, address and live video), under `body_text`; the rest of the page, such as the Speaker's profile, is null.
