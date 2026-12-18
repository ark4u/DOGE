# Lok Sabha dates with empty attendance: did the House sit?

Research date: 2026-12-18. Every source in the reference list at the end was accessed on 2026-12-18. Claims carry reference tags like [R12].

Scope: three dates that the sansad.in calendar lists as 18th Lok Sabha sittings, but for which the attendance API returns an empty list. They are 3 Jul 2024 (Session 1), 12 Aug 2024 (Session 2) and 2 Dec 2026 (Session 8, second part). The question is whether the House actually sat on each. The scope is facts only, with no product decisions.

## Verdicts

| Date | Verdict | Deciding source |
|---|---|---|
| Wed 3 Jul 2024 (Session 1) | **did not sit** | Bulletin Part I No. 7 for 2 Jul 2024 closes "(Lok Sabha adjourned sine die at 6.37 P.M.)" [R10] |
| Mon 12 Aug 2024 (Session 2) | **did not sit** | Bulletin Part I No. 22 for 9 Aug 2024 closes "(Lok Sabha adjourned sine-die at 4.14 P.M.)" [R15] |
| Wed 2 Dec 2026 (Session 8) | **did not sit** | Bulletin Part II No. 6412 of 1 Dec 2026: "There will be no sitting of the House on Wednesday, the 2nd December, 2026." [R21] |

The earlier hypothesis that the House adjourned sine die on 2 Jul 2024 and on 9 Aug 2024 is **confirmed** by the Secretariat's own records [R10][R11][R15][R16]. For 2 Dec 2026 the cause is different. The session continued on 3 Dec, but the House did not sit on the 2nd.

## Sittings per session

| Session | Dates in the calendar API [R1] | Sittings according to the Secretariat | Sources |
|---|---|---|---|
| 1 (Jun–Jul 2024) | 8 | **7** | LS press release [R28]; Speaker's valedictory reference in the debates [R14]; the debates volume holds Nos. 1 to 7 [R14] |
| 2 (Jul–Aug 2024) | 16 | **15** | LS press release [R29]; valedictory reference, debate No. 15 [R19] |
| 8 (Jul–Aug and Nov–Dec 2026) | 23 | **22** (19 in the first part + 3 in the second) | LS press release [R30]; valedictory reference in the uncorrected debate of 3 Dec 2026 [R24] |

In each case the count is the calendar's count minus the one date in question.

## How this was checked

- **Primary sources:** sansad.in JSON endpoints called without login, plus the official PDFs those endpoints point to. The PDFs are Bulletins Part I and II, the final and uncorrected debates, provisional calendars and Lok Sabha Secretariat press releases. The press releases were found through the press-release index the LS site uses [R27]. I extracted the PDF text with `pdftotext` and read it. Requests were at least 1 second apart. No credentials or tokens were used.
- **eLibrary:** `elibrary.sansad.in` (the Lok Sabha digital library, DSpace) was used as an independent archive copy of the debates [R32]. `eparlib.nic.in` no longer resolves (see `parliament-data-sources.md`).
- **PIB:** all four `pib.gov.in` release pages I tried returned **HTTP 403** to the WebFetch service. I did not fetch them any other way. Statements attributed to PIB below come only from web-search result text, so they are **unverified** [R37].
- **Hindi passages:** the Speaker's valedictory references are "original in Hindi" [R10]. The translations are mine. Text extraction garbles some Devanagari conjuncts, but the numerals and key words are clear.

## 3 July 2024 (Session 1): did not sit

- **Bulletin Part I No. 7, Tuesday 2 Jul 2024** (the brief record of proceedings). It ends with the Speaker's valedictory reference on the conclusion of the First Session, the National Song, and the sine die adjournment at 6.37 P.M. [R10].
- **Bulletin Part II No. 220, 2 Jul 2024** (Table Office, headed "Lok Sabha Adjourned SINE DIE"). It says the Lok Sabha adjourned sine die that day, 2 Jul 2024 [R11].
- **Bulletin Part II No. 222, 4 Jul 2024.** The President prorogued the Lok Sabha on 4 Jul 2024 [R12].
- **Final debates for 2 Jul 2024** (Lok Sabha Debates, Eighteenth Series, Vol. I, No. 7; the title page says Vol. I contains Nos. 1 to 7). The sitting ends at 18.37 hrs, when the Lok Sabha adjourned sine die. In the valedictory reference the Speaker says the session had **seven sittings** lasting about 34 hours [R14].
- **Nothing exists on sansad.in for 3 Jul 2024**, as the checks below show:
  - The DailyCalendar for 3 Jul has no List of Business, Bulletin I, synopsis or papers laid [R9].
  - `text-of-debate` returns `{}` [R6].
  - The uncorrected-debate and synopsis date lists for Session 1 stop at 2 Jul and hold 7 dates [R4][R5].
  - Attendance returns `[]`, against 542 rows on 2 Jul [R2].
- **eLibrary** holds Session I full-text debates for 7 dates, 24 Jun to 2 Jul 2024, and none for 3 Jul [R32].
- **LS Secretariat press release, "First Session of 18th Lok Sabha Concludes"** (dated 2 Jul 2024, published 3 Jul). The first session, which began on 24 June, comprised 07 sittings [R28].
- **PIB (unverified, search text only).** The search text attributes two points to the release "Parliament Session Concludes as Both Houses Adjourn sine die" (PRID 2030448). First, the Lok Sabha adjourned sine die on 2 Jul and the Rajya Sabha on 3 Jul. Second, the Lok Sabha had 7 sittings of about 34 hours [R37].
- **The Rajya Sabha did sit on 3 Jul 2024.** RS session 264 lists 3 Jul 2024, and RS attendance for that day has 231 rows [R33][R34]. So 3 Jul was a sitting day of Parliament, but not of the Lok Sabha.

## 12 August 2024 (Session 2): did not sit

- **Bulletin Part I No. 22, Friday 9 Aug 2024.** It ends with the valedictory reference on the conclusion of the Second Session, the National Song, and the sine die adjournment at 4.14 P.M. [R15].
- **Bulletin Part II, 9 Aug 2024.** These items include two relevant notices [R16]:
  - No. 781 (Table Office) says the Lok Sabha adjourned sine die that day.
  - No. 790 (Question Branch) says that, because of the sine die adjournment on 9 Aug, the questions listed for oral and written answer on 12 Aug 2024 lapsed.
- **Bulletin Part II, 12 Aug 2024** (Nos. 791–793). A footnote restates that the Second Session was adjourned sine die on Friday 9 Aug 2024 [R17].
- **Final debates for 9 Aug 2024** (Eighteenth Series, Vol. III, No. 15). The sitting ends at 16.14 hrs, when the Lok Sabha adjourned sine die. In the valedictory reference the Speaker says the House held **15 sittings** lasting about 115 hours 21 minutes [R19].
- **Nothing exists on sansad.in for 12 Aug 2024 except Bulletin Part II.** Bulletin Part II is also issued on non-sitting days, so it is not evidence of a sitting. The checks:
  - There is no List of Business, Bulletin I or synopsis [R8][R9].
  - `text-of-debate` returns `{}` [R6].
  - The debate and synopsis date lists end at 9 Aug and hold 15 dates [R4][R5].
  - Attendance returns `[]`, against 542 rows on 9 Aug [R2].
- **eLibrary** holds Session II full-text debates for 15 dates, 22 Jul to 9 Aug 2024, and none for 12 Aug [R32].
- **LS Secretariat press release, "Second Session of Eighteenth Lok Sabha Concludes"** (9 Aug 2024). It says 15 sittings were held, lasting about 115 hours [R29].
- **PIB (unverified, search text only).** The search text attributes this to the release "Budget Session of Parliament Concludes as Both Houses Adjourned Sine Die" (PRID 2043862): the session began on 22 Jul 2024 and was adjourned sine die on Friday 9 Aug 2024. The search text did not give a sittings count [R37].
- The **Rajya Sabha** list for the parallel session 265 also ends on 9 Aug 2024 and does not include 12 Aug [R33].

## 2 December 2026 (Session 8, second part): did not sit

- **Bulletin Part I No. 156, Tuesday 1 Dec 2026.** The sitting ran late. It ends at 9.29 P.M. with the House adjourned until 4.00 P.M. on Thursday 3 Dec 2026 [R20].
- **Bulletin Part II No. 6412, 1 Dec 2026** (Table Office, headed "Sitting of Lok Sabha"). It says the next sitting, as announced in the House that day, would be on Thursday 3 Dec 2026 at 4 P.M. It adds that there would be no sitting on Wednesday 2 Dec 2026 [R21].
- **Bulletin Part I No. 157, Thursday 3 Dec 2026.** The sitting opens at 4:00 P.M. and ends with the Lok Sabha adjourned sine-die at 4.36 P.M. Nos. 156 and 157 are consecutive, so no Bulletin I was issued for 2 Dec [R23].
- **Uncorrected debates.** The list for 2 Dec 2026 is `[]`, while 3 Dec has a full-day file [R7].
  - In the valedictory reference in the 3 Dec text, the Speaker says the first part of the session had 19 sittings and the second part three. That makes **22 sittings** in all, lasting about 39 hours [R24].
  - The second part therefore had three sittings: 30 Nov, 1 Dec and 3 Dec.
  - This text is marked "Uncorrected / Not for publication". The final debates for 30 Nov to 3 Dec were not yet published on 18 Dec (`text-of-debate` returns `{}`) [R6].
- **LS Secretariat press release, "Eighth Session of 18th Lok Sabha Concludes"** (3 Dec 2026). It gives the same figures: 19 sittings in the first part, 3 in the second, 22 in total [R30].
- **Nothing exists on sansad.in for 2 Dec 2026 except Bulletin Part II** (Nos. 6413–6438, routine notices) [R22]. The other checks:
  - There is no List of Business, Bulletin I or synopsis [R8][R9].
  - The debate and synopsis date lists skip from 1 Dec to 3 Dec [R4][R5].
  - Attendance returns `[]`, against 539 rows on both 1 and 3 Dec [R2].
- **PIB: no release found for the second part.** Search returned only the PIB release on the first part (PRID 2298901). By the search text, that release says the Monsoon Session 2026 began on 20 Jul and was adjourned sine die on 13 Aug 2026, with 19 sittings (unverified [R37]).
  - The sine die date is confirmed by Bulletin Part I No. 154 of 13 Aug 2026, which ends with the Lok Sabha adjourned sine-die at 11.04 A.M. [R35].
  - The House was later recalled for a "Second Part of Eighth Session", from 30 Nov to 3 Dec 2026 [R21]. I did not look for the recall notice itself.
- **The Rajya Sabha did sit on 2 Dec 2026.** RS session 271 lists 2 Dec 2026, and RS attendance for that day has 244 rows [R33][R34].

## Why sansad.in lists the dates anyway

- **For all three dates, the calendar's `dates` list is exactly the provisional schedule fixed before the session:**
  - **Session 1:** Bulletin Part II No. 2 (12 Jun 2024) fixed sittings provisionally for 24–28 June and 1–3 July. That is eight dates, the same 8 as the API [R13].
  - **Session 2:** Bulletin Part II No. 229 (6 Jul 2024) fixed sittings provisionally for 22–26 and 29–31 July and for 1, 2, 5–9 and 12 August. That is 16 dates, the same 16 as the API [R18]. Notice No. 790 then lapsed the questions already listed for 12 Aug [R16].
  - **Session 8, second part:** the "Provisional Calendar of Sittings", Eighth Session Part II (PDF created 26 Nov 2026), lists Monday 30 Nov and Tuesday 1, Wednesday 2 and Thursday 3 Dec 2026 [R25]. The House changed this plan on 1 Dec [R21].
- **`sessionPeriod` was corrected but `dates` was not.** For Sessions 1 and 2, `sessionPeriod` ends at the actual last sitting (02/07/2024 and 09/08/2024), while `dates` still includes the cancelled day [R1]. For Session 8 the period ends correctly on 03/12/2026, and the skipped mid-period day is still in `dates`.
- **Inference, not stated by any source:** `dates` appears to carry the scheduled calendar rather than a record of sittings held. No sansad.in source says how the field is maintained.
- The attendance feature's own date list (`attendance/session-dates`) has the same 8, 16 and 23 dates, cancelled days included [R3].

## Signals that separate a held sitting from a scheduled one

Each signal below was checked against all three dates and against their neighbouring sitting days.

- `getMemberAttendanceDateWise` is non-empty (about 540 rows) on a sitting day and `[]` on these three dates [R2].
- `uncorrected-session-dates` and `synopsis-session-dates` include sitting days only [R4][R5]. sansad.in's page for the uncorrected debates is `/ls/debates/uncorrected` [R38].
- The DailyCalendar has a Bulletin Part I, and normally a List of Business, only on sitting days [R9]. Bulletin Part II alone is not evidence, because it is issued on non-sitting days too.
- Bulletin Part I numbers run consecutively across the whole 18th Lok Sabha: No. 7 (2 Jul 2024), No. 22 (9 Aug 2024), No. 135 (18 Apr 2026), No. 154 (13 Aug 2026), No. 156 (1 Dec 2026), No. 157 (3 Dec 2026) [R10][R15][R36][R35][R20][R23]. Each Bulletin I number equals the cumulative count of sittings.

## Not asked, found on the way: a sitting missing from the calendar

- I compared `dates` [R1] with `uncorrected-session-dates` [R4] for Sessions 1–8 of the 18th Lok Sabha.
- **Calendar-only dates:** the three dates above and no others.
- **One debate-only date: Saturday 18 Apr 2026 (Session 7).** It was a real sitting that the calendar's `dates` omits, although that session's `sessionPeriod` reads "16/04/2026 to 18/04/2026" [R1]. Evidence:
  - Bulletin Part I No. 135 is dated Saturday 18 Apr 2026 and ends with the Lok Sabha adjourned sine-die at 11.09 A.M. [R36].
  - Attendance returns 540 rows [R2], and the synopsis list includes the date [R5].
  - The LS press release "Seventh Session of Eighteenth Lok Sabha Concludes" reports 31 sittings, while `dates` holds 30 [R31].
  - `attendance/session-dates` for Session 7 also omits 18 Apr [R3].
- So the calendar both lists dates that were not sittings and leaves out one that was. The Bulletin I numbering adds up only with 18 Apr counted: 7 + 15 + (20 + 26 + 21 + 15) + 31 = 135.

## Sources that disagree

- **On the verdicts and sittings counts: none.** Every source I could read agrees (Bulletins I and II, debates, valedictory references, LS press releases and eLibrary). PIB could not be read.
- **Session 1 duration and productivity: the Secretariat's own documents disagree** [R28][R14].
  - The LS press release's English text gives about 30 hours 40 minutes and 103% productivity.
  - The Hindi headline of the same release gives 34 hours.
  - The Speaker's valedictory reference in the debates gives about 34 hours and about 105%.
  - The PIB search text also gives about 34 hours and 105% (unverified) [R37].
- **Session 2 press release:** its English headline says "Eleventh Session", but the body and the Hindi headline say the Second Session [R29]. This looks like a typo.

## Other data-quality notes

- `provisionalCalendar?loksabha=18&session=1` and `session=2` both return the same PDF, which is the **Session 5** (July–August 2025) calendar, not their own [R26]. The 2024 provisional dates were taken from Bulletin Part II instead [R13][R18].
- `synopsis-session-dates` for Session 2 includes three dates from other Lok Sabhas: 2023-07-25, 2023-07-26 and 2004-08-09 [R5].
- `MonthlyCalendar.sessionDates` is not a reliable sitting list either [R8]:
  - For August 2024 it lists 1–9 Aug, with no 12 Aug, which is correct.
  - For December 2026 it lists only the Session 9 dates, not 1 or 3 Dec.
  - For July 2024 it is empty.

---

## References (all accessed 2026-12-18)

- [R1] `https://sansad.in/api_ls/business/AllLoksabhaAndSessionDates` (18th LS, sessions 1–9)
- [R2] `https://sansad.in/api_ls/member/getMemberAttendanceDateWise?loksabha=18&session=1&dateOfAttendance=2024/07/03&locale=en` → `[]`. Also:
  - `session=1`, `2024/07/02` → 542 rows
  - `session=2`: `2024/08/12` → `[]`; `2024/08/09` → 542 rows
  - `session=8`: `2026/12/02` → `[]`; `2026/12/01` → 539 rows; `2026/12/03` → 539 rows
  - `session=7`, `2026/04/18` → 540 rows
- [R3] `https://sansad.in/api_ls/member/attendance/session-dates?loksabha=18&session=1` (also `session=2`, `7`, `8`)
- [R4] `https://sansad.in/api_ls/debate/uncorrected-session-dates?lsno=18&sessionNo=1&locale=en` (also `sessionNo=2` to `8`)
- [R5] `https://sansad.in/api_ls/debate/synopsis-session-dates?lsno=18&sessionNo=1` (also `sessionNo=2`, `7`, `8`)
- [R6] `https://sansad.in/api_ls/debate/text-of-debate?loksabha=18&sessionNo=1&debateDate=7/3/2024&locale=en` → `{}`. Also:
  - `7/2/2024` → PDF [R14]
  - `sessionNo=2`: `8/12/2024` → `{}`; `8/9/2024` → PDF [R19]
  - `sessionNo=8`: `12/1/2026`, `12/2/2026` and `12/3/2026` → `{}`
- [R7] `https://sansad.in/api_ls/debate/uncorrected-debate-pdfs?lsno=18&sessionNo=8&debateDate=02/12/2026&locale=en` → `[]` (also `03/12/2026` → "Full Day" and "4:00PM to 5:00PM" files)
- [R8] `https://sansad.in/api_ls/ppHome/MonthlyCalendar?month=7&year=2024&locale=en` (also `month=6&year=2024`, `month=8&year=2024`, `month=11&year=2026`, `month=12&year=2026`)
- [R9] `https://sansad.in/api_ls/ppHome/DailyCalendar?month=7&year=2024&day=3&locale=en`. Also:
  - 2 and 4 Jul 2024
  - 9 and 12 Aug 2024
  - 1, 2 and 3 Dec 2026
  - 12 Jun 2024, 6 Jul 2024, 13 Aug 2026 and 18 Apr 2026 (to find the bulletins below)
- [R10] Bulletin Part I No. 7, 2 Jul 2024: `https://sansad.in/getFile/dms/fetch/670d86a1-4db3-4adc-97f6-ccf32ff1f2cd?source=dsp2`
- [R11] Bulletin Part II Nos. 220–221, 2 Jul 2024: `https://sansad.in/getFile/dms/fetch/2698266d-582c-4430-b725-3fc4fe84d95d?source=dsp2`
- [R12] Bulletin Part II Nos. 222–223, 4 Jul 2024: `https://sansad.in/getFile/dms/fetch/b14881fb-ca78-4654-b1e3-29c47f58eafc?source=dsp2`
- [R13] Bulletin Part II Nos. 1–12, 12 Jun 2024 (Nos. 1 and 2: commencement and provisional sittings of the First Session): `https://sansad.in/getFile/dms/fetch/970e74ec-1b99-4b9e-a2b5-ff86a22bdcb0?source=dsp2`
- [R14] Lok Sabha Debates (Original Version), Eighteenth Series Vol. I No. 7, 2 Jul 2024, final (valedictory reference pp. 496–497): `https://sansad.in/getFile/dms/fetch/5c0b4c1b-cddc-42b6-bf35-c7c2c5ac8f79?source=dsp2`
- [R15] Bulletin Part I No. 22, 9 Aug 2024: `https://sansad.in/getFile/dms/fetch/92c2dc07-385b-4da7-9896-a2f3f4ec2ceb?source=dsp2`
- [R16] Bulletin Part II Nos. 781–790, 9 Aug 2024: `https://sansad.in/getFile/dms/fetch/663b647d-82cd-4805-bec1-31a98e9ff62e?source=dsp2`
- [R17] Bulletin Part II Nos. 791–793, 12 Aug 2024: `https://sansad.in/getFile/dms/fetch/f2763538-eed4-4dc3-9488-d1cd0f68aea7?source=dsp2`
- [R18] Bulletin Part II Nos. 228–262, 6 Jul 2024 (Nos. 228 and 229: commencement and provisional sittings of the Second Session): `https://sansad.in/getFile/dms/fetch/720416b1-9937-4f43-b85b-9ee12a5bee74?source=dsp2`
- [R19] Lok Sabha Debates (Original Version), Eighteenth Series Vol. III No. 15, 9 Aug 2024, final (valedictory reference pp. 1041–1043): `https://sansad.in/getFile/dms/fetch/bc36d8c6-4dce-4af1-b358-6cc52899d87c?source=dsp2`
- [R20] Bulletin Part I No. 156, 1 Dec 2026: `https://sansad.in/getFile/dms/fetch/27a169a4-bd59-4fcf-b923-4731ba0cc0c8?source=dsp2`
- [R21] Bulletin Part II Nos. 6387–6412, 1 Dec 2026 (No. 6412, "Sitting of Lok Sabha"): `https://sansad.in/getFile/dms/fetch/edd67b6b-dcd1-4b1b-b719-3fd3327521bd?source=dsp2`
- [R22] Bulletin Part II Nos. 6413–6438, 2 Dec 2026: `https://sansad.in/getFile/dms/fetch/7acf794a-2925-4ce4-b3b3-fe7798feddfe?source=dsp2`
- [R23] Bulletin Part I No. 157, 3 Dec 2026: `https://sansad.in/getFile/dms/fetch/69539d42-a75d-4c91-866d-01bdc5da9fe3?source=dsp2`
- [R24] Uncorrected debate, 3 Dec 2026, "4:00PM to 5:00PM" (valedictory reference pp. 30–31; PDF created 3 Dec 2026 20:10 IST): `https://sansad.in/getFile/dms/fetch/a4945537-4aaf-4283-90be-7e051cf7ce13?source=dsp2`
- [R25] `https://sansad.in/api_ls/business/provisionalCalendar?loksabha=18&session=8&locale=en` → "Provisional Calendar of Sittings, Eighth Session, Eighteenth Lok Sabha, Part-II (November and December, 2026)", PDF created 26 Nov 2026: `https://sansad.in/getFile/dms/fetch/0d870001-041d-4bac-acd0-c33c6cfbeaf6?source=dsp2`
- [R26] `https://sansad.in/api_ls/business/provisionalCalendar?loksabha=18&session=1&locale=en` and `session=2` → `https://sansad.in/getFile/dms/fetch/b908a68d-931e-4493-86d4-14d20e0df634?source=dsp2` and `https://sansad.in/getFile/dms/fetch/3604dcbe-4b52-435f-bc60-8b88f31faf41?source=dsp2`. Both are the same 7-page file, the Fifth Session (July–August 2025) calendar.
- [R27] LS press-release index: `https://sansad.in/api_ls/public/ppr/press-release?searchParam=&fromDate=01/07/2024&toDate=05/07/2024&sortOn&sortBy&locale=en&page=1&size=50`. Also the ranges `08/08/2024–13/08/2024`, `17/04/2026–20/04/2026` and `30/11/2026–05/12/2026`. The endpoint was found in `https://sansad.in/ls/_next/static/chunks/pages/pressRelease-0084b7a0f2e938e1.js`, via the build manifest `https://sansad.in/ls/_next/static/iL4IsI4cGVPY6mbNCvkxh/_buildManifest.js`.
- [R28] LS press release "First Session of 18th Lok Sabha Concludes" (id 1229, event date 2 Jul 2024, published 3 Jul 2024): `https://sansad.in/getFile/dms/fetch/06047dc2-fd62-4134-a58b-41299cef02ac?source=dsp2`
- [R29] LS press release "Second Session of Eighteenth Lok Sabha Concludes" (id 1247, 9 Aug 2024): `https://sansad.in/getFile/dms/fetch/e0c901f8-a0f8-4c21-b11a-5ad601262f40?source=dsp2`
- [R30] LS press release "Eighth Session of 18th Lok Sabha Concludes" (id 3302, 3 Dec 2026): `https://sansad.in/getFile/dms/fetch/9dde7051-de1b-4df2-a686-900d3b34f82c?source=dsp2`
- [R31] LS press release "Seventh Session of Eighteenth Lok Sabha Concludes" (id 3100, 18 Apr 2026): `https://sansad.in/getFile/dms/fetch/0b78b1a1-650b-4d29-818d-b7e3e4191347?source=dsp2`
- [R32] eLibrary full-text debates: `https://elibrary.sansad.in/server/api/discover/search/objects?query=&f.loksabhanumber=18,equals&f.sessionnumber=I,equals&f.category=Full%20Text,equals&size=60&sort=dc.date.issued,ASC` (also `f.sessionnumber=II`); facet `https://elibrary.sansad.in/server/api/discover/facets/sessionnumber?f.loksabhanumber=18,equals&f.category=Full%20Text,equals&size=20`
- [R33] `https://sansad.in/api_rs/business/sessionDates` (RS sessions 264, 265 and 271)
- [R34] `https://rsdoc.nic.in/MemberGetdata/GetMemberAttendanceDatewise?session=264&date=03/07/2024` (231 rows); `https://rsdoc.nic.in/MemberGetdata/GetMemberAttendanceDatewise?session=271&date=02/12/2026` (244 rows)
- [R35] Bulletin Part I No. 154, 13 Aug 2026: `https://sansad.in/getFile/dms/fetch/a83e3f9d-4390-43fd-8dd2-f844ec5b6a5c?source=dsp2`
- [R36] Bulletin Part I No. 135, 18 Apr 2026: `https://sansad.in/getFile/dms/fetch/48fba739-5a35-4f1b-9838-991ef85eb168?source=dsp2`
- [R37] PIB, Ministry of Parliamentary Affairs releases. **HTTP 403 to WebFetch; not read.** The statements cited above come from web-search result text only and are unverified:
  - `https://www.pib.gov.in/PressReleasePage.aspx?PRID=2030448` (first session concludes, Jul 2024)
  - `https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2024630` ("First Session of 18th Lok Sabha to be Held from 24th June to 3rd July, 2024")
  - `https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2043862` (Budget Session 2024 concludes)
  - `https://www.pib.gov.in/PressReleasePage.aspx?PRID=2298901` (Monsoon Session 2026 adjourns sine die)
  - Also listed by search but not fetched: Year End Review 2024, `https://www.pib.gov.in/PressReleasePage.aspx?PRID=2089335`
- [R38] `https://sansad.in/ls/debates/uncorrected` (HTTP 200; listed as `/debates/uncorrected` in the build manifest named in [R27])
