# Indian Parliament data sources: what exists, in what form

Research date: 2026-12-18. Every source in the reference list at the end was accessed on 2026-12-18. Claims carry reference tags like [R12].

Scope: facts about what data the Lok Sabha (LS) and Rajya Sabha (RS) publish, in what format, how fresh, how far back, and under what terms. No product decisions.

## How this was checked

- **Primary sources first.** The official portal is now `sansad.in` ("Digital Sansad"). It hosts both Houses as Next.js single-page apps at `sansad.in/ls` and `sansad.in/rs`. I read the apps' public JavaScript bundles to find the JSON endpoints the browser calls [R1][R2]. Then I called a sample of the public GET endpoints, with no login and the same parameters the site uses, and recorded the fields that came back.
- **What I did not do.** I did not sign in, submit forms, or call member-portal or e-notice endpoints. I did not use the bearer token that the RS web app embeds in its bundle (see section 7). I downloaded two PDFs to verify claims: one RS debate PDF (divisions) and the GODL gazette (licence text). For other PDFs I read only the HTTP headers or the PDF metadata bytes (creation timestamps).
- **Legacy domains are gone.** `loksabha.nic.in`, `loksabhaph.nic.in`, `loksabhadocs.nic.in` and `eparlib.nic.in` return NXDOMAIN from NIC's own name servers [R56]. Older guides and scrapers that point there are dead. `rsdebate.nic.in` now redirects to `sansad.in/rs/debates/officials` [R57].
- **Unreachable from here.** `eparlib.sansad.in`, `rajyasabha.nic.in`, `sansadtv.nic.in`, `hls.media.nic.in` and `lokdhaba.ashoka.edu.in` timed out or refused connections from two networks (local curl and the WebFetch service) on 2026-12-18 [R68]. Anything that depends on them is marked unverified.
- **No session was sitting today.** On 2026-12-18 neither House is in session. Both official APIs list the next session's sittings as 21, 22, 23, 24, 28, 29 and 30 December 2026 [R9][R10]. That is the next chance to observe same-day publishing live.

**General caveat for all `sansad.in` APIs.** The endpoints below are undocumented internal APIs of the web app. I found no published API, no API terms, and no versioning. Parameter formats are inconsistent (`dd/mm/yyyy`, `yyyy/mm/dd`, `m/d/yyyy` and `dd.mm.yyyy` all appear). Some endpoints that appear in the bundles return 404 when called without the parameters the app uses. Treat them as scrape targets that can change without notice, not as a contract.

---

## Summary table

| Record type | Primary source (LS / RS) | Format | Freshness / lag (observed) | History depth (structured) | Reuse terms | Confidence |
|---|---|---|---|---|---|---|
| Members (current + past) | LS `sansad.in/api_ls/member` [R3]; RS `sansad.in/api_rs/member/sitting-members` [R8] | JSON (name, party, state, constituency, photo URL, contacts, DOB, terms). RS has term start/end dates; LS has none as fields | Records show `updatedAt` stamps from Oct–Nov 2026 | LS from 1st LS (1952) [R7]; RS current plus former via `member-list` [R8] | LS/RS copyright: all rights reserved; non-commercial research/news reuse allowed with attribution [R51][R52] | High |
| Sessions & sitting days | LS `api_ls/business/AllLoksabhaAndSessionDates` [R9]; RS `api_rs/business/sessionDates` [R10], `rsdoc.nic.in/membergetdata/getsession` [R11] | JSON lists of dates | Future sittings listed in advance (Dec 2026 session already present) | LS from 13th LS (1999); RS from session 1 (1952) | as above | High (dates); summons/prorogation dates not found as fields |
| Daily business papers (List of Business, Bulletin I/II, papers laid, question lists) | LS `api_ls/ppHome/DailyCalendar`, `MonthlyCalendar` [R12][R13]; RS `api_rs/business/itemsOfBusinessDateWise`, `api_rs/ppHome/MonthlyCalendar` [R16][R17] | JSON index pointing to PDFs | LS List of Business PDF made the evening before the sitting; LS Bulletin II same day; question lists out days ahead [R14][R12] | LS Bulletin I in eLibrary from 1952 (per-session volumes) [R74] | as above | Medium (lags from PDF timestamps) |
| Debates, uncorrected / floor version | LS `api_ls/debate/uncorrected-debate-pdfs` [R21]; RS `rsdoc.nic.in/business/BusinessVerbatim` [R26] | PDF, one per clock hour plus a full-day file | LS: officially "next day" [R19]; hourly PDFs created within hours [R14]. RS: hourly PDFs often published the same evening, full day 1–12 days later (publish timestamps in API) [R26] | LS uncorrected in eLibrary from Dec 2023 [R74] | LS debates: Speaker's permission needed to reproduce [R19][R51] | High |
| Debates, final edited + item index | LS `api_ls/debate/text-of-debate` (PDF), `debate-search` (JSON index), `debate-details` (HTML text) [R22][R24][R25]; RS archive API `integration.rajyasabha.digital/rsdebate/api/restv4` [R27] | PDF; JSON index with per-item participants + member IDs; HTML text with speaker anchors | LS: officially 10–15 days [R19]; observed > 15 days (30 Nov–3 Dec 2026 not out on 18 Dec). LS index: up to 12 Aug 2026 only. RS archive index: through early session 268 (Jul 2025) | LS full text 1952→ (eLibrary) [R33][R74]; RS 1952→2025 [R27] | as above | High |
| Synopsis of debates | LS `api_ls/debate/synopsis-debate-pdf` [R23]; RS via items-of-business [R17] | PDF | LS 3 Dec 2026 synopsis PDF created next morning [R14]; RS same evening to next day (Last-Modified) [R18] | unverified | as above | Medium |
| Questions & answers | LS `api_ls/question/qetFilteredQuestionsAns` [R29]; RS `rsdoc.nic.in/Question/Search_Questions` [R32]; archives: eLibrary (LS) [R34], RS archive API [R27] | JSON (number, type, date, ministry, askers, text/answer PDF/DOC links); RS JSON includes member code | Question lists published before the sitting (21–23 Dec 2026 lists visible on 18 Dec) [R12]; answer-publication lag unverified | LS API from 13th LS (1999); LS eLibrary from 1952 (1.16 M items); RS rsdoc from session 174; RS archive from 1952 | as above | High |
| Bills | `sansad.in/api_rs/legislation/getBills` (both Houses) [R37] | JSON with dates (introduced, passed LS, passed RS, assent), status, Act no., PDF links | Current: bills passed 1–3 Dec 2026 already show assent dated 12 Dec 2026 | 1952→ (10,102 records) | as above | High |
| Attendance | LS `api_ls/member/getMemberAttendanceDateWise` [R41]; RS `rsdoc.nic.in/MemberGetdata/GetMemberAttendanceDatewise` [R43] | JSON per member per sitting day (register signature codes) | 3 Dec 2026 sitting present on 18 Dec; exact lag unverified | LS from Feb 2007 (14th LS, session 10); RS from Nov 2007 (session 212) | as above | High |
| Divisions (recorded votes) | Names printed in the official debates of both Houses [R25][R28] | Text inside debate HTML/PDF only; no structured division API found [R1][R2] | Same as final debates (LS) / verbatim (RS) | as debates | as debates | High (exists); Low (machine-readable) |
| Live coverage | Sansad TV 1 (LS) and Sansad TV 2 (RS) YouTube live streams, linked from `sansad.in` CMS [R48][R49] | Video only | Live | n/a | YouTube / Sansad TV terms (not checked) | Medium; no official "current item" data feed found |
| Constituency boundaries | No official openly licensed file found. DataMeet `india_pc_2019` [R59][R60] | Shapefile; simplified GeoJSON | 2019 boundaries; known errors | n/a | Shapefile CC BY-SA 2.5 India; simplified GeoJSON CC0 [R60] | Medium |
| Open datasets | PRS (CC BY 4.0) [R45][R58]; TCPD (non-commercial, unverified) [R62]; data.gov.in (GODL, stale 2013–14 LS uploads) [R44][R54] | Web tables, CSV/XLS | PRS current; data.gov.in LS items last updated 2014 | varies | see section 12 | Medium |

---

## 1. Members

### Lok Sabha

- **List of current members.** The page is `sansad.in/ls/members`. The browser calls `GET https://sansad.in/api_ls/member?loksabha=18&size=600&page=1&locale=en&sitting=1` [R1][R3]. Pattern seen in the bundle: `api_ls/member?state=&party=&constituency=&gender=&ageFrom=&ageTo=&noOfTerms=&searchText=&locale=&loksabha=&...&memberStatus=&isNominated=` [R1].
  - The response is `{metaDatasDto:{totalElements,...}, membersDtoList:[...]}`. On 2026-12-18 it returned **539 sitting members** [R3].
  - Fields per member [R3]: `mpsno` (stable member ID), `initial`, `firstName`, `lastName`, `mpFirstLastName`, `gender`, `partyFname`, `partySname`, `stateName`, `constName`, `profession`, `profession2`, `presentFaddr`/`presentLaddr`, `permanentFaddr`/`permanentLaddr`, `delhiPhone`, `personalPhone`, `email` (array), `lastLoksabha`, `lsExpr` (all Lok Sabhas served, e.g. `"11,13,14,15,17,18"`), `age`, `dob`, `noOfTerms`, `status` (`"Sitting"`), `maritalStatus`, `imageUrl` (photo via `sansad.in/getFile/dms/fetch/...`), `qualification`, `freedom`, `categoryCode`, `createdAt`, `updatedAt`.
  - **Privacy flag:** the public response includes personal phone numbers, personal email addresses and home addresses. Republishing them needs a deliberate decision.
  - **Value quirks (full pull, 18 Dec 2026):** `categoryCode` is a padded string: `"    "` (408 members), `" (SC) "` (84), `" (ST) "` (46) and `" () "` (1). Kerala's members carry `stateName` `"Keralam"`. Some names contain double spaces (`"S  P Singh Baghel"`).
- **Vacancies.** `GET https://sansad.in/api_ls/member/vacantConstituency?loksabha=18&locale=en` returned 4 vacant seats: Basirhat, Shillong, Srinagar and Tamluk [R6]. That is consistent with 539 of 543 seats filled.
- **Former Members (checked 2026-12-18 for #6).** The same Member list asked for without `sitting=1` (or with `sitting=0`) returns **545** Members of the 18th Lok Sabha: the 539 sitting, 4 with `status` "Died" and 2 "Resigned", each with their Constituency and Party [R78]. They are Nanded (died 26 Aug 2024), Basirhat (died 25 Sep 2024), Shillong (died 19 Feb 2026), Nagaon (resigned w.e.f. 20 Mar 2026), Srinagar (resigned 3 Nov 2026) and Tamluk (died 1 Dec 2026), dated by their position histories. Rahul Gandhi, elected in June 2024 for both Rae Bareli and Wayanad, is listed once, for Rae Bareli: the list has no entry for a seat given up before the first Sitting.
- **Biography.** `GET https://sansad.in/api_ls/member/{mpsno}?locale=en` returns about 50 fields [R4]. They include parents, spouse, education, birth place, books, countries visited, social-media handles, `photoUrl` and `loksabhaExpr`.
- **Profile page.** The Members page links each Member to `https://sansad.in/ls/members/biography/{mpsno}?from=members` (read from its page bundle `members-*.js` on 2026-12-18; the page answered 200). Their contact details are there.
- **Term dates.** There is **no structured term start/end date** for LS members. The only date information is in `GET https://sansad.in/api_ls/member/positionHeld?mpCode={mpsno}` as free text, for example period "June 2024" with position "Elected to 18th Lok Sabha", plus committee memberships with "26-Sep-2024 onwards" style strings [R5]. By-election entry dates and resignation/death dates would have to be parsed from that text (unverified that they are always present).
  - On 2026-12-18 every Member whose time differs from the whole term had such a line [R5]. By-elections read "Elected in bye-election to 18th Lok Sabha" with a day ("23-Nov-2024 - ", "09 Oct 2026 onwards"). Deaths read "Passed away at …" and resignations "Resigned his seat from Nagaon Parliamentary Constituency of Assam, w.e.f 20-Mar-2026", each with its day as the period. One disagrees with the attendance lists: Nagaon's Member resigned w.e.f. 20 Mar 2026 but is listed (NS) on 23 Mar 2026.
- **Other endpoints in the bundle (not all tested):** `member/party-list`, `member/partyWiseRepresentation`, `member/getInCouncilOfMinisters`, `member/statistical-data`, `member/master/*` [R1].
- **Historical members.** `api_ls/member?loksabha=1` returns 542 members of the 1st Lok Sabha, with photos [R7]. The bundle also has an "all members" call with `size=6000` [R1].
- **Machine-readable elsewhere.** data.gov.in has older LS items (e.g. "Number of seats and Lok Sabha members by state"). They appear to be one-time uploads (section 12). AIKosh lists a "Member and Session details of Lok Sabha" dataset under "Open Government License, India". It is secondary and its update date is inconsistent [R66].

### Rajya Sabha (differences)

- `GET https://sansad.in/api_rs/member/sitting-members?mpFlag=1&page=1&size=300&locale=en` returned **244 sitting members** [R8].
- Fields [R8]: `mpsno`, `name`, `hname` (Hindi name), `gender`, `party`, `partyCode`, `state`, `emailID` (obfuscated `[at]`/`[dot]`), `imageUrl` (`sansad.in/getFile/newmembers/photos/P{mpsno}.jpg`), `localAdd`, `permanentAdd`, `localTele`, `permanentTele`, `age`, `dob`, `termCount`, `status`, `currentMinister`.
- **Term dates are structured** for RS: `term` ("2021-2027"), `notificationDate` and `expirationDate` [R8].
- The RS `mpsno` and LS `mpsno` look like separate ID spaces (unverified). A person who sat in both Houses would need to be linked by hand.
- `rsdoc.nic.in` (an older RS JSON service still called by the new site) has `membergetdata/GetAllMembers`, `GetPartlist`, `partyposition`, `GetStateList` and others [R2].

### Offices: Ministers, Speaker, Deputy Speaker, Leader of the Opposition (checked 2026-12-18 for #7)

- **Council of Ministers.** The page `sansad.in/ls/members/in-council-of-ministers` calls `GET https://sansad.in/api_ls/member/getInCouncilOfMinisters` [R75]. On 2026-12-18 it listed **67 Ministers**: 57 from the Lok Sabha and 10 from the Rajya Sabha (`house` "LS" or "RS"). Fields: `mpsno` (the Rajya Sabha number for an RS Minister), `fullName` (with titles such as "Smt."), `position` ("Prime Minister", "Cabinet Minister" or "Minister of State"), `house`, `lastLoksabha`, `photoUrl`, and personal `emailList`, `localPhoneList`, `permanentPhoneList`. It gives **no Ministries, no dates**, and does not tell a Minister of State (Independent Charge) from one under a Cabinet Minister. `api_rs/member/in-council-of-ministers?locale=en` and the RS `currentMinister` flag add nothing more.
- **Ministries and dates** are only in each Person's position history, as free text: LS `GET https://sansad.in/api_ls/member/positionHeld?mpCode={mpsno}` (`period`, `positionHeld`, e.g. "09-Jun-2024 - " :: "Union Cabinet Minister, Ministry of Defence") [R5]; RS `GET https://sansad.in/api_rs/member/position-held?mpCode={mpsno}&locale=en` (`period`, `position`, e.g. "30 May 2019 - 9 June 2024 and 9 June 2024 onwards" :: "Minister of Finance; and Minister of Corporate Affairs") [R76]. Date formats vary across entries (dd-Mon-yyyy, "30 May 2019", "Oct.1999", ordinals, dd/mm/yyyy, "onwards", year only). All 67 current Ministers' histories read cleanly: every current Office began on 9 Jun 2024 (one on 11 Jun 2024). Of all 539 sitting Members' histories, one more gives an 18th Lok Sabha ministerial Office: LS 3999's "Union Cabinet Minister of Education" from 09-Jun-2024 is left open although the Council list no longer names them, so its end date is not published there.
- **Speaker, Deputy Speaker, Leader of the Opposition.** The pages `https://sansad.in/ls/about/speaker`, `/ls/about/deputy-speaker` and `/ls/about/leader-of-opposition` carry their data in the page's `<script id="__NEXT_DATA__">` JSON, under `props.pageProps.present` and `former` [R77]. Each entry has `mpsno`, `name`, `officerType`, `period` (e.g. "26 June 2024 - Present<br>19 June 2019 - 24 June 2024<br>"), `remarks`, `profileUrl`, and personal `email`, `phoneLocal`, `phonePermanent`. On 2026-12-18 the Deputy Speaker's `present` entry was empty with the remark that the post "has been vacant since May 2019".
- **RS profile page.** A Rajya Sabha Member's profile is `https://sansad.in/rs/members/biography/{mpsno}` (answered 200).

## 2. Sessions and sittings

### Lok Sabha

- `GET https://sansad.in/api_ls/business/AllLoksabhaAndSessionDates` returns an array of `{loksabha, sessions:[{sessionNo, sessionPeriod:[...], dates:[...]}]}` for the **13th to 18th Lok Sabha only** (1999→) [R9].
  - Example: 18th LS session 8 has `sessionPeriod` `["20/07/2026 to 13/08/2026","30/11/2026 to 03/12/2026"]` and 23 dates.
  - Session 9 is listed as `21/12/2026 to 30/12/2026`, so future sittings appear before they happen [R9].
- **Data-quality notes [R9]:**
  - In old Lok Sabhas `dates` includes weekend days. For example, 13th LS session 1 lists every calendar day from 20 to 29 Oct 1999. So `dates` is not reliably "sitting days" for older data (unverified which years are clean).
  - Period and dates sometimes disagree. 18th LS session 1 has period ending 02/07/2024, but its dates include 03/07/2024.
- A second list of sitting days comes with the attendance feature: `GET https://sansad.in/api_ls/member/attendance/session-dates?loksabha=18&session=8` [R42].
- **Provisional calendar** (planned sittings) is a PDF: `GET https://sansad.in/api_ls/business/provisionalCalendar?loksabha=18&session=9&locale=en` returns a PDF URL [R15].
- **Summons date / adjournment sine die / prorogation date:** I found **no public structured field** for these. The LS e-notice bundle has `verify-summon-date` and `verify-prorogue-date` endpoints, but they belong to the member portal and were not called [R1]. These dates are normally announced in Bulletin Part II and press releases (unverified in this pass).
- Older Lok Sabhas (1st–12th): per-session Bulletin Part I volumes from 1952 are in eLibrary (section 10) [R74].

### Rajya Sabha

- `GET https://sansad.in/api_rs/business/sessionDates` returns `{session, sittingDates}` for **all 272 sessions, from session 1 (13/05/1952)** to the next session (272, 21–30 Dec 2026) [R10].
  - Data-quality note: duplicates occur. Session 271 lists 13/08/2026, 02/12/2026 and 03/12/2026 twice.
- `GET https://rsdoc.nic.in/membergetdata/getsession` gives `sessionno`, `sessionname` (e.g. "Monsoon Session"), `period` / `period2` (start/end), `period3` / `period4` (second part) and `totaldays`, back to session 212 (Nov 2007) [R11].
- Summons details appear only on an authenticated RS endpoint (`integration.rajyasabha.digital/api-ext/api/v1/summon/details`), which was not called [R2][R67].

## 3. Daily business (List of Business, Bulletins, papers)

### Lok Sabha

- **Index:** `GET https://sansad.in/api_ls/ppHome/MonthlyCalendar?month=12&year=2026&locale=en` [R12] returns, per month, which dates have each of:
  - `listOfBusinessDates` (types N = List of Business, R = Revised, S1–S3 = Supplementary)
  - `bulletin1Dates`, `bulletin2Dates`
  - `questionListDates`, `synopsisDates`, `papersToBeLaidDates`
  - `sessionDates`, `publicHolidayDates`
- **Documents:** `GET https://sansad.in/api_ls/ppHome/DailyCalendar?month=12&year=2026&day=3&locale=en` returns the URLs for one day. Every document is a **PDF** behind `sansad.in/getFile/dms/fetch/{uuid}` [R13].
- **Bulletin Part II** is issued on non-sitting days too: 1–17 Dec 2026 were all present [R12]. A structured "Bulletin II search" endpoint (`api_ls/business/bulletin2`) exists in the bundle but returned 404 to a public call [R1].
- **Timing evidence (PDF creation timestamps; publication can only be later) [R14]:**
  - List of Business for 3 Dec 2026: created 2 Dec 2026 20:06 IST, the evening before.
  - Bulletin II dated 3 Dec 2026: created 3 Dec 18:11 IST, the same day.
  - Synopsis for 3 Dec: created 4 Dec 11:37 IST.
  - Bulletin I for 3 Dec carried no timestamp. **Bulletin I lag: unverified.**
- **Question lists** come before the sitting. On 18 Dec the lists for 21, 22 and 23 Dec 2026 were already indexed [R12].
- **Papers laid:** statistics endpoints exist (`business/papers-laid/statistical-data-*`) [R1]; not tested.

### Rajya Sabha

- `GET https://sansad.in/api_rs/ppHome/MonthlyCalendar?month=12&year=2026` has the same shape. It adds `parliamentaryHolidayDates`, separate Starred/Unstarred question lists, and Synopsis plus Supplementary Synopsis 1–2 [R16].
- `GET https://sansad.in/api_rs/business/itemsOfBusinessDateWise?iobDay=3&iobMonth=12&iobYear=2026&locale=en` returns per-day URLs for List of Business (N/R/S1–S3), Bulletin Part I and II, question lists, synopsis, papers to be laid and statutory orders laid [R17]. These are PDFs, on `sansad.in/getFile/dms/...` or `cms.rajyasabha.nic.in/UploadedFiles/...`.
- **Timing:** `cms.rajyasabha.nic.in` returns `Last-Modified` headers [R18]:
  - Synopsis for 12 Aug 2026: 21:06 IST the same day.
  - 21 Jul 2026: 10:52 IST the next morning.
  - 3 Dec 2026: 19:52 IST the next day.
  - Papers laid for 3 Dec: 4 Dec 14:09 IST.
  - (Last-Modified is the last change, so first publication may be earlier.)

## 4. Debates

### Lok Sabha

- **Official statement on lag** [R19], from the LS CMS "Debates" introduction served through `sansad.in/cms/ls-pp/api/debate-introductions`:
  - Uncorrected debates are released on the homepage the next day.
  - Edited (final) debates generally take 10–15 days.
  - Members get their speeches the next morning and may make only minor corrections.
  - Three versions exist: Original (as spoken), Hindi and English.
- **Uncorrected debates:**
  - `GET https://sansad.in/api_ls/debate/uncorrected-session-dates?lsno=18&sessionNo=8&locale=en` lists dates [R20].
  - `GET https://sansad.in/api_ls/debate/uncorrected-debate-pdfs?lsno=18&sessionNo=8&debateDate=01/12/2026&locale=en` returns `[{fileName:"Full Day"|"11:00AM to 12:00PM"|..., fileType:"pdf", fileUrl}]` [R21]. **Format: PDF, sliced per clock hour.**
  - PDF creation times [R14]:
    - 1 Dec 2026, 11:00–12:00 slice: created 12:06 IST the same day.
    - 1 Dec, 16:00–17:00 slice: created 22:13 IST the same day.
    - 12 Aug 2026, 11:00–12:00 slice: created 12:09 IST the same day.
    - "Full Day" compilations: created the next day (12 Aug → 13 Aug 10:31 IST) or a week later (1 Dec → 9 Dec).
    - Some slices were regenerated 2–16 days later.
  - So hourly floor text can exist within about an hour of the slice ending. The **actual upload time is not exposed** (no `Last-Modified`; PDF creation is a lower bound).
- **Final (edited) debates, PDF per day:** `GET https://sansad.in/api_ls/debate/text-of-debate?loksabha=18&sessionNo=8&debateDate=8/13/2026&locale=en` → `{pdfUrl}` [R22].
  - On 18 Dec 2026 it returned a PDF for 13 Aug 2026.
  - It returned `{}` for 30 Nov and 3 Dec 2026. Observed lag therefore **exceeds 15 days** at least sometimes.
- **Structured debate index (JSON):** `GET https://sansad.in/api_ls/debate/debate-search?debateTypeId=&loksabha=18&sessionNumber=8&page=1&size=1000&house=LS` [R24].
  - Records: `{loksabha, session, dbSlno, debateTitle, debateType, debateTypeDesc (e.g. "GOVERNMENT BILLS", "MATTERS UNDER RULE-377", "ZERO HOUR"...), debateDate, memberName[], keywordUsed[], mpPartDetailList:[{mpName, mpCode, mpPartCode}]}`.
  - `mpCode` equals the member `mpsno`, checked on two members: 451 and 225 [R24][R3].
  - Session 8 had 754 items, indexed only up to **12 Aug 2026**. Neither 13 Aug nor the 30 Nov–3 Dec sittings were indexed by 18 Dec.
  - For Lok Sabhas 1–12 the site switches to `eparlib.sansad.in/restv3/fetch/all?collectionId=4` [R1], which was unreachable [R68].
- **Per-speaker attribution:**
  - `GET https://sansad.in/api_ls/debate/debate-details?loksabha=18&sessionNumber=4&dbSlNo=2038` returns `{contents, debateDesc (HTML of the edited debate text), debateDate, debateType, mpPartDetailList}` [R25].
  - The HTML marks each speech with an anchor `<A name="{mpCode}*{sequence}">` (e.g. `4716*1`, `5021*5`). So per-speaker segmentation is **semi-structured**: possible by parsing anchors, not a clean JSON of speeches. The Waqf Bill item was about 5 MB of HTML [R25].
- **Synopsis:** `GET https://sansad.in/api_ls/debate/synopsis-session-dates?lsno=18&sessionNo=8` [R23] and `synopsis-debate-pdf?lsno=&sessionNo=&synopsisDate=` (PDF) [R1]. The LS CMS says the synopsis is a gist and not an authoritative record [R19].
- **Other indexes in the bundle:** Zero Hour, Rule 377, Rule 193, statements by ministers, and member participation statistics (`business/mp-debate-statistics`) [R1]; not tested.

### Rajya Sabha

- **Verbatim (floor) debates with publish timestamps:** `GET https://rsdoc.nic.in/business/BusinessVerbatim?ses_no=271&ses_dt=02/12/2026` returns one record per file with `FileUrl` (hourly slices, "Full Day" and "Index"), `CreatedOn`, `PublishedOn` and `ApprovedOn` [R26]. Observed:
  - 12 Aug 2026: 11–12, 14–15 and 15–16 slices published 19:57–19:59 the same day; later slices and the full day at 19:14 the next day.
  - 10 Mar 2026: first slices published 20:50 the same day; full day the next afternoon.
  - 3 Dec 2026: first slices published 5 Dec; full day 15 Dec (12 days).
  - Timezone of timestamps unverified (likely IST).
- **Date-wise and verbatim views on sansad.in:** `api_rs/debate/verbatim-debate`, `date-wise-debate`, `date-wise-debate-dates` [R2]; not tested.
- **Indexed archive API (no auth needed):** `GET https://integration.rajyasabha.digital/rsdebate/api/restv4/fetch/all?collectionId={1|2}&start=0&rows=N` [R27].
  - Collection 1 holds Q&A with 648,162 records; collection 2 holds other debate items with 98,441 records.
  - Fields: `title`, `debateTitleSubject`, `date`, `type`, `sessionNo`, `questionNo`, `questionType`, `questioners[{id,name}]`, `members[]`, `ministerName[]`, `ministry[]`, `language[]`, `pageNoFromTo`, `files[]` (PDF in a public bucket).
  - Filters seen: `year`, `sessionNo`, `anyWhere`.
  - Coverage: **1952 to session 267 (Apr 2025) complete**. Session 268 had 8 items; sessions 269–271 had none on 2026-12-18.
- `rsdebate.nic.in`, the previous RS archive host, now redirects to `sansad.in/rs/debates/officials` [R57].

## 5. Questions

### Lok Sabha

- **Search API:** `GET https://sansad.in/api_ls/question/qetFilteredQuestionsAns?loksabhaNo=18&sessionNumber=8&pageNo=1&pageSize=N&locale=en` [R29]. The misspelling "qet" is in the real URL.
  - Optional parameters: `questionNumber`, `questionType` (STARRED/UNSTARRED), `ministryCode`, `memberCode`, `keyWord`, `answerdate=dd.mm.yyyy` [R1].
  - Response: `[{listOfQuestions:[...], totalRecordSize}]`. Session 8 had 4,500 questions.
  - Fields: `quesNo`, `subjects`, `lokNo`, `sessionNo`, `member[]` (names only), `ministry`, `type`, `date` (answer date), `questionText`/`answerText` (null for recent sessions; populated for 1999-era ones), and `questionsFilePath` / `questionsDocPath`, each in English and Hindi (PDF and DOC/DOCX of question plus answer).
- **Text as HTML:** `GET https://sansad.in/api_ls/question/question-html?qType=&quesNo=&lsno=&session=` → `{questionHtml, answerHtml}` [R30]. In my test it returned the unstarred Q360 text even when `qType=STARRED`, so the parameter did not disambiguate. Treat as unreliable.
- **Coverage:**
  - This API returns data from the **13th LS (1999)** with inline text, e.g. a 23 Dec 1999 question [R31]. 13th LS session 1 returned 0.
  - For LS ≤ 12 the site uses `eparlib.sansad.in/restv3/fetch/all?collectionId=3` [R1] (unreachable [R68]).
  - eLibrary holds **1,160,018** "Part 1 (Questions and Answers)" items from 19 May 1952 to 12 Aug 2026 [R34].
- **Freshness:** question lists for upcoming sittings are published ahead [R12]. On 18 Dec the API had 250 answers dated 12 Aug 2026 but none for 13 Aug or for 30 Nov–3 Dec 2026. Whether those sittings had a Question Hour is unverified, so **answer lag is unverified**.
- **Bulk download:** no official bulk file found. The options are paging the JSON API, harvesting eLibrary via its DSpace REST API or OAI-PMH (section 10), or third-party mirrors (section 12).
- **Askers by member ID (checked 2026-12-18/19 for #8).** `member[]` gives names only, but the search's own Member filter is by number: `memberCode={mpsno}` [R80], filled from `GET https://sansad.in/api_ls/question/getMembers?lkNo=18`, which lists the same 545 Members as the Member list as `{mpNo, mpName, mpNameHindi}` [R81]. Asked without `sessionNumber`, `memberCode` returns every Question of the 18th Lok Sabha on which that Member is named, alone or jointly, with its `totalRecordSize`; an unknown code returns 0. A joint Question is in each named asker's list: unstarred Q 2643 of Session 8 (Agriculture, 4 Aug 2026), named "Shri Mani A" and "Shri Navaskani K", is in the lists of 5814 and 4962. So the loader reads one list per Member and matches askers by number, never by name.
  - **One Session of a Member's list (checked 19 Dec 2026):** `sessionNumber={n}` with `memberCode` narrows the list to that Session, with its own `totalRecordSize`. 5814's Session 8 list gives their 18 Questions of Session 8 (27 KB, 1.0 s), and their Session 2 list gives 0 (they first asked in Session 3). So after its first whole read the loader reads only the Session underway, and every whole list once more after a Session ends (`docs/loader-schedule.md`).
  - **Totals by Session (19 Dec 2026):** Session 1: 0; 2: 3,499; 3: 4,749; 4: 6,250; 5: 5,248; 6: 3,499; 7: 6,975; 8: 4,500; 9: 0. All Sessions: 34,720. A starred and an unstarred Question can share a number in one Session (Session 2 has a starred and an unstarred Q 16), so a Question is known by Session, type and number.
  - **No Questions for 18th Lok Sabha LS 3999 (Dharmendra Pradhan), 4716 (Om Birla) or 4268 (Rajnath Singh)**: `totalRecordSize` 0 for each.
  - **Ministries:** `GET https://sansad.in/api_ls/question/getMinistry?lkNo=18` lists 56 `{minCode, minName, minNameHindi}` [R82], written as the Questions write them ("ATOMIC ENERGY", "FISHERIES, ANIMAL HUSBANDRY AND DAIRYING " with a trailing space). Reduced to letters and digits without "Ministry of"/"Department of", 55 are the Ministries the position histories name; "PRIME MINISTER" is not ("Prime Minister's Office" is), and no answered Question uses it. The Questions themselves use one name the list does not: 325 Questions of Sessions 2 to 5 are put to "COMMUNICATION" (77, 92, 83 and 73), while later ones, and the position histories, write "COMMUNICATIONS" (Session 5: 23, 6: 83, 7: 157, 8: 90). That Ministry was not renamed, so the loader takes "COMMUNICATION" as a spelling of it (decided on #8), unlike the old names of renamed Ministries in the Bills, which stay unlinked.
  - **What the whole set showed (live run of the questions step, 19 Dec 2026, 01:11–01:52 IST, 41 min 22 s):** 545 lists, one request each, all 200, none needing a second page (the longest answer 426,619 bytes; 64 MB in all as archived then, 54 MB cut down to the fields the loader now keeps). 34,720 Questions, 57,098 asker-Question pairs, 7,216 Questions in more than one list.
    - `member[]` sometimes prints a name twice ("Dr. Byreddy Shabari; Dr. Byreddy Shabari", in one list only); 30 Questions do. Counted once per name, the names printed agree with the lists that include a Question for all but four.
    - Four unstarred Questions of Session 4 (2482, 2511, 2524, 2525) print no names at all, yet Members' lists include them (Q 2482 is in the lists of 527, 3830 and 4467).
    - Answer dates: 139 days, 22 Jul 2024 to 12 Aug 2026. Three of them are not Sittings by the debates and are not in the calendar: 13 Mar 2025 (Session 4, between the Sittings of 12 and 17 Mar) and 19 and 20 Mar 2026 (Session 7, between 18 and 23 Mar), with 250 Questions each (20 starred, 230 unstarred). Why sansad.in dates them so is not published there.
    - No Member is named on a Question answered outside their time in the House, and no Member is named on one answered while sansad.in records them as a Minister.
  - **Questions admitted but not answered yet:** `api_ls/question/pendingQuestionsForUploadingStarredLokSabhaSessionNoWise?lsNo=18&sessionNo=9&locale=en` (and `…UnStarred…`) count each Ministry's Questions of a Session as `total`, `received` and `pending` answers [R83]. On 19 Dec 2026 Session 9 already had admitted Questions (Agriculture: 11 starred, all pending) while `qetFilteredQuestionsAns` listed none for Session 9: a Question appears in the search only once its answer is published.

### Rajya Sabha

- `GET https://rsdoc.nic.in/Question/Search_Questions?whereclause=ses_no=271 and qno='1' and qtype='STARRED'` is the exact pattern the RS site uses [R2][R32].
  - It returns `mp_code` (member ID), `name`, `qtitle`, `qtype`, `ans_date`, `min_name`, `min_code`, `qn_text` (HTML), `ans_text`, `status`, and English and Hindi PDF links.
  - The endpoint takes a raw `whereclause` string built in the browser. That is fragile and could be locked down at any time. I only used the site's own pattern.
- Session list for question search starts at RS session 174 (`rsdoc.nic.in/question/Get_sessionforQuestionSearch`) [R32].
- Archive: RS archive API collection 1 (1952→2025, with questioner IDs and minister names) [R27].

## 6. Bills

- **Official, both Houses:** `GET https://sansad.in/api_rs/legislation/getBills?loksabha=&sessionNo=&billName=&house=&ministryName=&billType=&billCategory=&billStatus=&introductionDateFrom=&introductionDateTo=&passedInLsDateFrom=&...&page=1&size=N&locale=en&sortOn=billIntroducedDate&sortBy=desc` [R37]. The LS site calls this RS-hosted API too, with `house=Lok sabha` [R1].
  - Totals on 2026-12-18: 10,102 bills (6,717 introduced in LS, 3,385 in RS), the oldest from 1952.
  - Fields: `billNumber`, `billName`, `billType` (Government/Private Member), `billCategory`, `ministryName`, `billYear`, `billIntroducedInHouse`, `billIntroducedBy`, `billIntroducedDate`, `billPassedInLSDate`, `billPassedInRSDate`, `referredToCommitteeDate`, `reportPresentedDate`, `billAssentedDate`, `actNo`, `actYear`, `status`, plus PDF links (as introduced, as passed in each House, gazette, synopsis, committee report).
  - Status vocabulary: Withdrawn, Negatived, Assented, Passed, Pending, Lapsed, Removed, Repealed, Part-discussed [R38].
- **Freshness:** three bills introduced in LS on 30 Nov 2026 already showed LS passage on 1 Dec, RS passage on 3 Dec and assent on 12 Dec 2026 [R37]. They were the Constitution (132nd Amendment) Bill, the Delimitation (Second) Bill and the Union Territories Laws (Amendment) Second Bill.
- **Duplicates and a lagging status (full pull, 18 Dec 2026).** `loksabha=18&billType=Government` returned 92 records but only 76 distinct Bill names. Some Bills appear twice with different statuses; for example the Mines and Minerals (Development and Regulation) Amendment Bill, 2026 has one record `Assented` and one `Passed`. The three Bills above carry `billAssentedDate` 12/12/2026 but `status` `Passed`. So the loader cannot take `status` at face value or treat a record as one Bill. `billAssentedDate` is `dd/mm/yyyy` while the other dates are `yyyy-mm-dd 00:00:00.0`.
- **RS extras:** `rsdoc.nic.in/bill/getbill_advance_search`, `GetBill_Sessionwise`, `GetAllBillIntroduced_Sessionwise`; RS weekly bill progress statements (`api_rs/business/weeklyProgressBillsStatement`, `billsPassedStatement`, `billsPendingStatement`) [R2]; not tested.
- **Secondary: PRS Bill Track** (`prsindia.org/billtrack`) [R39]:
  - Status filter values include Introduced, In Committee, Passed, Pending, Withdrawn, Lapsed, Ordinance and others.
  - Year filter runs 1993–2026. PRS adds bill summaries and analysis.
  - No download or API was visible in the part of the page I read.
  - Site licence: CC BY 4.0, as seen on PRS pages [R45][R58].
- **What the loader found (live run of the bills step, 18 Dec 2026):**
  - `loksabha=18` gives only the Bills introduced in the Lok Sabha: 294 records for 279 Bills (202 Private Member's, 77 Government). Records for one Bill differ only in `status`.
  - The Rajya Sabha's Bills that the 18th Lok Sabha took up need `house=Rajya Sabha` with `passedInLsDateFrom=24/06/2024`, and again with `passedInRsDateFrom=24/06/2024`. Each gave 11 records for the same 6 Bills. The date filters take `dd/mm/yyyy`.
  - `billIntroducedBy` is null on every Government Bill. On a Private Member's Bill it is the Member's name with the title last (`"Shashi Tharoor Dr."`), and it can differ from the Member list's name (`"Kanimozhi Karunanidhi Smt."`; the list has Kanimozhi Rajathi Karunanidhi).
  - No field names the Minister in charge. The back cover (last page) of the text as introduced prints it, e.g. "(Shri Amit Shah, Minister of Home Affairs and Cooperation)". 6 of the 83 Government texts are scans with no text to read (LS Bills 15, 34, 35, 37 and 38 of 2025, and 75 of 2024).
  - The file links contain literal spaces. `ministryName` keeps old names on older Bills (ENVIRONMENT AND FORESTS, LABOUR, SHIPPING, WATER RESOURCES). `referredToCommitteeDate` and `reportPresentedDate` were null on every record.

## 7. Attendance

### Lok Sabha: officially published, structured, per sitting

- Page: `sansad.in/ls/members/attendance`. API calls [R1][R40][R41][R42]:
  - `GET https://sansad.in/api_ls/member/getMemberAttendanceDateWise?loksabha=18&session=8&dateOfAttendance=2026/12/03&locale=en` → `[{mpsno, memberName, attendanceStatus, division}]`.
    - `division` is the member's division (seat) number.
    - 3 Dec 2026: 539 rows (390 S, 89 NS, 60 NR).
  - Also `getMemberAttendanceMemberWise`, `getMemberAttendanceByMpsno`, `getMemberAttendanceMonthWise` [R1] (not tested).
  - `GET https://sansad.in/api_ls/member/attendance-legends` [R40]:
    - S = member signed
    - S* = signed via Mobile Attendance Application
    - S# = signed via both register and app
    - NS = did not sign
    - NS@ = present but forgot to sign
    - NR = not required
- **What it measures:** signing the attendance register or app, not presence in the chamber. A Lok Sabha note on data.gov.in says that by practice Ministers, the Leader of the Opposition and the Deputy Speaker do not sign [R44]. They show as NR.
- **Depth:** empty for the 13th LS and 14th LS sessions 1–9. Data starts at **14th LS session 10 (27 Feb 2007)** and continues to Dec 2026 [R41].
- **Full pull of the 18th LS (18 Dec 2026), every listed date from 24 Jun 2024 to 3 Dec 2026, one request every 2 seconds:**
  - 159 dates are listed (by `AllLoksabhaAndSessionDates` and by `attendance/session-dates`), but **3 return an empty list**, also on a second request: 3 Jul 2024 (session 1), 12 Aug 2024 (session 2) and 2 Dec 2026 (session 8). The first two fall after their session's own end date (2 Jul and 9 Aug 2024), which fits the earlier note that `dates` can include days the House did not sit. 2 Dec 2026 falls inside session 8's period. Whether the House sat on any of the three is **unverified**.
  - Codes seen across all rows: S 64,547; NS 10,560; NR 9,316; NS@ 58. The app codes S* and S# never appeared.
  - The House average (each sitting member's signed ÷ (signed + NS) over their own listed days, NS@ counted as signed) was 85.8% over 539 members; 58 sitting members were NR on every day they were listed.
- **Every Sitting of the 18th LS (loaded on 2026-12-18 for #6):** the 157 Sittings from 24 Jun 2024 to 3 Dec 2026 each have a list of 539 to 542 rows. The 545 Members in them are exactly the 545 of the full Member list, and no Member is missing from a list between their first and last Sitting.
  - A by-election winner is listed from the first Sitting after the election, before taking the oath: Wayanad's from 25 Nov 2024, though she took the oath on 28 Nov.
  - Codes seen: S, NS, NR and NS@ (58 rows); S* and S# never.
  - The Speaker is coded NS, and the Leader of the Opposition S or NS, on every Sitting of Sessions 1 and 2; both are NR only from Session 3. 58 Members are NR on every Sitting: 57 Ministers and Dharmendra Pradhan, who stays NR after his resignation on 25 Jul 2026 (PIB release of that date, read only as search-result text [R79]).

### Rajya Sabha

- `GET https://rsdoc.nic.in/MemberGetdata/GetMemberAttendanceDatewise?session=271&date=03/12/2026` → `[{attendance, divno, name}]` [R43].
  - 3 Dec 2026: 244 rows. Codes seen: S, NS, M, LOP, HDC. Meaning of M/LOP/HDC is unverified; likely Minister, Leader of Opposition and Deputy Chairman.
  - **No member ID, only names.**
  - Data goes back to session 212 (Nov 2007) [R43].
- The RS attendance page on sansad.in calls `integration.rajyasabha.digital/api-ext/api/v1/attendance/*`. That API returns HTTP 401 without a bearer token [R67]. The public RS bundle ships a static bearer token for it [R2]. **I did not use it** and do not record it here. The unauthenticated `rsdoc.nic.in` endpoint above serves equivalent data.
- **Older secondary copy:** data.gov.in has one-time XLS files of session-total LS attendance. For example, 15th LS session 8 (Aug–Sep 2011) was published 2013 and last updated 17/04/2014 [R44].

## 8. Divisions (recorded votes)

- **Names are recorded and published, but only inside the debate text.**
  - **Lok Sabha.** The edited debate HTML for the Waqf (Amendment) Bill (2–3 Apr 2025) contains three blocks: "DIVISION No. 1 … AYES …", "Division No. 2 … AYES … NOES …" and "DIVISION No. 3 …" [R25]. Each lists members as "Surname, Title Given-name", with some names marked `*`. The meaning of `*` is unverified; probably votes recorded by slip.
  - **Rajya Sabha.** The printed debate of 3 Apr 2025 (pp. 205–324, from the RS archive bucket) contains "The House divided. Ayes: 92 Noes: 125" and "Ayes: 127 Noes: 95 Abstention: 00", each followed by full AYES and NOES name lists [R28].
- **No structured division data** (JSON/CSV) was found. Neither app bundle references any division or vote endpoint [R1][R2]. Name lists use display names, not member IDs, so matching to `mpsno` needs name reconciliation.
- **How often.** Most questions are decided by voice vote, which records no names. PRS counted 19 recorded votes on 179 bills passed in the 15th LS, and 8 of 248 in the 14th LS [R46]. Constitution amendment bills always get a recorded vote [R46]. PRS also wrote in 2019 that each of the last three Lok Sabhas had fewer than 50 recorded votes [R47].
- **Secondary.** PRS "recorded votes" pages give counts only (Ayes/Noes/Abstained/Absent), not names [R45].
  - News reports in Dec 2026 described MP-wise voting lists for the 1 Dec 2026 constitutional amendment and delimitation votes, e.g. a newspaper-hosted "delimitation bill voting list" PDF [R72].
  - I could not confirm an official same-day division list from the Secretariat. **Unverified.**
- **Lag:** names become machine-findable only when the debate is published. That is the uncorrected hourly PDF (if the division is in it; unverified) or the final edited text (10–15+ days, section 4).

## 9. Live coverage

- **Video.** The sansad.in CMS data embedded in the House home pages carries a `liveStreamingUrl` per House [R48]:
  - Lok Sabha: `https://www.youtube.com/embed/fXlNWqFc6q8` (updated 2026-10-28).
  - Rajya Sabha: `https://www.youtube.com/embed/drzF8Tldkik` (updated 2026-12-02).
  - RS Hindi locale: `https://hls.media.nic.in/hls/live/rstv/rstv.m3u8`.
- YouTube oEmbed identifies the first two as "Sansad TV 1 | LIVE" and "Sansad TV 2 | LIVE" on the channel `@SansadTV` [R49].
- The LS site also links `https://sansadtv.nic.in/live-tv` [R1]. That host, and the NIC HLS host, did not respond from here [R50]. **Their stream details are unverified.**
- The embed IDs are CMS values that staff update. Read them from the CMS rather than hard-coding.
- **"What is being taken up right now":** I found **no official public feed**. Neither bundle has a public endpoint for the current item or House status. "Today's business" exists only in the member portal (`/ls/memberPortal/todays-business`), which was not accessed [R1]. The nearest public signals are:
  - the List of Business plus Revised/Supplementary lists (PDF, published the evening before and during the day) [R12][R14];
  - hourly uncorrected debate PDFs (LS, created within hours [R14]; RS, often published the same evening [R26]);
  - the video stream itself.

## 10. Historical depth

| Record | Structured / searchable from | Source |
|---|---|---|
| LS members | 1st LS (1952), with photos | [R7] |
| LS sessions + dates (API) | 13th LS (1999) | [R9] |
| RS sitting dates | Session 1 (May 1952) | [R10] |
| LS debates (full text, PDF in eLibrary) | 13 May 1952 | [R74] |
| LS debate item index (`debate-search`) | 13th LS onward on sansad.in; ≤ 12th via eParlib (unreachable) | [R1][R24] |
| LS uncorrected debates (eLibrary) | Dec 2023 | [R74] |
| RS debates + Q&A (archive API) | 1952 → Apr 2025 | [R27] |
| LS questions (API with text) | 13th LS (1999); eLibrary from 1952 | [R31][R34] |
| RS questions (rsdoc) | Session 174 | [R32] |
| Bills | 1952 | [R37] |
| Attendance | LS Feb 2007; RS Nov 2007 | [R41][R43] |

**eLibrary Sansad (`elibrary.sansad.in`)** is a public DSpace 7.4 repository [R33][R36].

- **REST API without login:** `https://elibrary.sansad.in/server/api`.
  - Faceted search: `/server/api/discover/search/objects?query=&f.category=...,equals&f.loksabhanumber=18,equals&sort=dc.date.issued,DESC`.
  - Facets include `loksabhanumber` (01–18), `category`, `sessionnumber`, `members`, `ministry`, `debateType` and `dateIssued` [R34].
- **OAI-PMH:** enabled at `https://elibrary.sansad.in/server/oai/request` (`verb=Identify` works), with sets such as "Digital Business Document (eParlib)", "Council of States Debates", "Constituent Assembly … Debates" and "Bills" [R36].
- **Category counts:**

  | Category | Items |
  |---|---|
  | Questions & answers | 1,160,018 |
  | Other debate items | 142,042 |
  | Full-text debates | 16,147 |
  | Bills | 11,642 |
  | Historical debates | 5,032 |
  | Bulletin I | 284 |
  | Bulletin II | 274 |
  | Uncorrected | 191 |
  | Committee reports | several thousand |

- **Item metadata** example: `dc.contributor.members`, `dc.date.issued`, `dc.identifier.loksabhanumber`, `dc.identifier.sessionnumber`, `dc.type.debate`, `dc.title` [R35].
- **Ingest lag:**
  - 12 Aug 2026 Q&A were accessioned 29 Sep 2026.
  - 12 Aug 2026 full debates were accessioned 21 Oct 2026.
  - So eLibrary trails publication by weeks to months [R74].

## 11. Terms of use, copyright and robots.txt

### Lok Sabha (`sansad.in/ls`) [R51]

- The website policy page ("Copyright" tab) says all copyrights are reserved with the Lok Sabha Secretariat.
- Material may be reproduced **without formal permission for non-commercial research, private study, criticism, review and news reporting**, provided it is appropriately attributed. Any other re-use needs permission requested by email.
- **Debates are stricter.** Under section 2(k) of the Copyright Act, copyright in the debates and ancillary publications vests in the LS Secretariat. Reproduction requires **permission from the Speaker**, and the Editorial Branch examines requests [R19][R51].
- The terms add that content should not be construed as a statement of law [R51].

### Rajya Sabha [R52][R53]

- The RS copyright policy PDF (linked from the RS website-policies endpoint) reserves all copyright with the RS Secretariat. It allows the same non-commercial research, private study, review and news-reporting reuse with attribution.
- It adds that material must be reproduced accurately and not in a derogatory or misleading context.
- Third-party material is excluded [R52].
- The RS Terms and Conditions page says little else about reuse. It notes that machine translations (Bhashini) are not guaranteed [R53].

### data.gov.in: GODL-India [R54][R44]

- The Gazette notification (Feb 2017) grants a worldwide, royalty-free, non-exclusive licence to use, adapt and publish data "for all lawful commercial and non-commercial purposes".
- Users must publish an **attribution statement** naming provider, source and licence, with a DOI/URL/URI.
- Exemptions include personal information, logos and official symbols, data under other IP rights, identity documents and RTI-exempt data [R54].
- The data.gov.in footer says content there is licensed under GODL-India [R44].
- **Interpretation, not legal advice:** GODL covers data published under the open-data policy on data.gov.in. I found nothing applying GODL to content on `sansad.in`, which carries the Secretariats' own copyright terms above.

### robots.txt (fetched 2026-12-18)

| Host / path | robots.txt |
|---|---|
| `https://sansad.in/robots.txt` | 404, no rules at the host root [R55] |
| `https://sansad.in/rs/robots.txt`, `https://sansad.in/poi/robots.txt` | `User-agent: *` / `Disallow: /` [R55]. Crawlers read robots.txt only at the host root, but this signals intent for the RS and POI apps. |
| `https://sansad.in/ls/robots.txt` | 404 [R55] |
| `https://www.data.gov.in/robots.txt` | `User-agent: *` / `Disallow: /` [R55] |
| `https://elibrary.sansad.in/robots.txt` | No file; the SPA's HTML is served instead [R55] |
| `https://prsindia.org/robots.txt` | Drupal default: `Crawl-delay: 10`; disallows admin, search and user paths [R55] |
| `rajyasabha.nic.in`, `eparlib.sansad.in`, `sansadtv.nic.in` | Unreachable; **unverified** [R68] |

- No `<meta name="robots">` tags were present on the sampled sansad.in pages.
- No rate-limit headers were observed. Rate limits are **unverified**.

## 12. Existing open datasets and projects

- **PRS Legislative Research** (secondary; licence: "Creative Commons Attribution 4.0 International", shown on its pages) [R45][R58].
  - MP Track (`prsindia.org/mptrack`) shows per MP: debates, questions and private member bills, sortable by attendance. It covers the 15th–18th LS, with an RS toggle, and has a "Download Data" control (format not checked) [R58].
  - Methodology and update frequency: **unverified** (the methodology text did not load).
  - Bill Track [R39]; recorded-vote counts [R45]; "Vital Stats" session reports.
  - PRS disclaims accuracy and completeness [R45].
- **TCPD (Ashoka University):**
  - TCPD-IPD / Question Hour dataset: LS questions and answers from Winter 1999 to Winter 2019 with full text, sourced from the LS website [R62]. The codebook reportedly allows non-commercial use free of charge with citation (search snippet only; `qh.lokdhaba.ashoka.edu.in` refused connections). **Unverified.**
  - Lok Dhaba (election results; maps derived from DataMeet): software under Apache 2.0. No explicit data licence was found (search snippets only; the site was unreachable) [R63]. **Unverified.**
- **data.gov.in:**
  - The LS datasets I found are one-time uploads from 2013–2014, for example session-wise attendance XLS for the 15th LS published 2013 and updated 2014 [R44].
  - A full catalogue enumeration was not possible: robots.txt disallows everything, the pages are client-rendered, and the API needs a registered key. **Partial.**
- **GitHub (third party, unofficial)** [R64]:

  | Repository | What it does | Licence |
  |---|---|---|
  | `sammitjain/lok-sabha-dataset` | LS Q&A pulled from the sansad.in API, published to Hugging Face | README badge CC BY 4.0; GitHub reports NOASSERTION |
  | `rohan-c0de/indian-sansad` | Questions joined to stable member IDs | Code MIT; added data CC BY 4.0; its own README says upstream source terms are "not determined" |
  | `pranaykotas/parliamentwatch` and `indiavotes/parliamentwatch-data` | Committee reports from sansad.in | none stated |

  These show that the same endpoints are being scraped by others. None is an official mirror.
- **Others:** OpenSanctions `in_sansad` (current and historical members) requires a paid licence for business use (search snippet). AIKosh LS member dataset: "Open Government License, India" [R66].

### Lok Sabha constituency boundaries

- **No official, openly licensed boundary file from ECI or the Delimitation Commission was found** in this pass. A 2024 DataMeet thread says shapefiles were pulled from an "ECI mapserver", but the server URL and licence were not given [R61].
- **DataMeet `maps/parliamentary-constituencies/`** [R59][R60]:
  - `india_pc_2019` (shapefile) is "scraped from an Indian Government website" and licensed **CC BY-SA 2.5 India** by DataMeet Trust.
  - `india_pc_2019_simplified.geojson` (< 2 MB, corrected attributes, Hindi names) is **CC0** by Arun Ganesh.
  - The repository-level LICENSE is MIT (code).
  - The project page instead says CC BY 2.5 India. The per-folder README is the more specific statement.
  - Attributes: ST_NAME, PC_NAME, ST_CODE, PC_CODE, Res.
  - Known issues: pre-delimitation boundaries for J&K, Jharkhand, Assam, Manipur, Nagaland and Arunachal Pradesh; Telangana listed under Andhra Pradesh; some names wrong or missing; slight shifts [R59].
  - Last change to that folder: April 2019 [R60].
- **Boundaries have changed since 2019.** The 2024 DataMeet thread flags changed Assam PC boundaries and names [R61]. So the 2019 file does not match the 18th LS map for at least Assam (J&K is also likely; unverified here).
- The **Delimitation (Second) Bill, 2026** received assent on 12 Dec 2026 [R37]. Its effect on future constituency maps is **unverified**.

---

## Biggest unknowns and what to check next

1. **Exact publication times on sansad.in.** The LS document APIs expose no upload timestamps. Over the session starting 21 Dec 2026, poll `DailyCalendar` and `uncorrected-debate-pdfs` on a schedule to measure real lag for LOB, Bulletin I, uncorrected debates and Q&A answers.
2. **Official same-day division lists.** Check whether the uncorrected hourly PDFs or a Secretariat release contain the names. Look at the next recorded vote and at the 1 Dec 2026 votes in the uncorrected PDFs (not downloaded here).
3. **Reuse permission for a public website.** Both Secretariats allow non-commercial research and news reporting with attribution, but LS debates need the Speaker's permission. Whether a civic-tech site fits the allowed purposes, or needs written permission, is a legal question to put to the Secretariats.
4. **API stability and rate limits.** The APIs are undocumented, there are no terms, and limits are unknown. The RS app relies partly on a token-protected API.
5. **Unreachable hosts.** `eparlib.sansad.in` (LS ≤ 12 data), `rajyasabha.nic.in`, `sansadtv.nic.in` and Lok Dhaba/TCPD were not reachable on 2026-12-18. Retry from another network.
6. **Official boundary data** for the 2024 map, and the licence of the ECI map server.
7. **Meaning of RS attendance codes** M/LOP/HDC and of `*` in LS division lists.

---

## References (all accessed 2026-12-18)

- [R1] LS app bundles: build manifest `https://sansad.in/ls/_next/static/iL4IsI4cGVPY6mbNCvkxh/_buildManifest.js` and the chunks it lists under `https://sansad.in/ls/_next/static/chunks/` (endpoint strings and call patterns read from these). Page `https://sansad.in/ls/members/attendance`.
- [R2] RS app bundles: `https://sansad.in/rs/_next/static/fRLABQt_3Q74e7ERrqGnh/_buildManifest.js` and chunks under `https://sansad.in/rs/_next/static/chunks/`.
- [R3] `https://sansad.in/api_ls/member?loksabha=18&size=600&page=1&locale=en&sitting=1`
- [R4] `https://sansad.in/api_ls/member/5814?locale=en`
- [R5] `https://sansad.in/api_ls/member/positionHeld?mpCode=5814&locale=en`
- [R6] `https://sansad.in/api_ls/member/vacantConstituency?loksabha=18&locale=en`
- [R7] `https://sansad.in/api_ls/member?loksabha=1&size=1&page=1&locale=en`
- [R8] `https://sansad.in/api_rs/member/sitting-members?mpFlag=1&state=&party=&page=1&size=300&search=&locale=en&month=&sortBy=&sortOrder=`; former and sitting members: `https://sansad.in/api_rs/member/member-list?page=1&size=1` (returns `mpCode`, `name`, `partyCode`, `mpFlag` 0/1, `divisionNo`, `state`, `gender`)
- [R9] `https://sansad.in/api_ls/business/AllLoksabhaAndSessionDates`
- [R10] `https://sansad.in/api_rs/business/sessionDates`
- [R11] `https://rsdoc.nic.in/membergetdata/getsession`
- [R12] `https://sansad.in/api_ls/ppHome/MonthlyCalendar?month=12&year=2026&locale=en`
- [R13] `https://sansad.in/api_ls/ppHome/DailyCalendar?month=12&year=2026&day=3&locale=en`
- [R14] PDF metadata (first/last bytes only) of LS files from [R13] and [R21]:
  - LOB `https://sansad.in/getFile/dms/fetch/face35de-6271-45d2-af6d-b1ff586bf55e?source=dsp2`
  - Bulletin II `https://sansad.in/getFile/dms/fetch/f73dabcb-b29b-4a86-8f18-75f73f86df6e?source=dsp2`
  - Synopsis `https://sansad.in/getFile/dms/fetch/392cd23f-651e-4d63-b6c3-578b88a94e7b?source=dsp2`
  - Bulletin I `https://sansad.in/getFile/dms/fetch/69539d42-a75d-4c91-866d-01bdc5da9fe3?source=dsp2`
  - Uncorrected PDFs listed by `uncorrected-debate-pdfs` for 01/12/2026 and 12/08/2026
- [R15] `https://sansad.in/api_ls/business/provisionalCalendar?loksabha=18&session=9&locale=en`
- [R16] `https://sansad.in/api_rs/ppHome/MonthlyCalendar?month=12&year=2026`
- [R17] `https://sansad.in/api_rs/business/itemsOfBusinessDateWise?iobDay=3&iobMonth=12&iobYear=2026&locale=en`
- [R18] `Last-Modified` headers of `https://cms.rajyasabha.nic.in/UploadedFiles/Synopsis/SynopsisUpload/Session_271/English_{021226,031226,S031226,120826,110826,100826,210726}.pdf` and `https://cms.rajyasabha.nic.in/UploadedFiles/TableOffice/TableLaid/Session_271/English_031226.pdf`
- [R19] LS CMS, Debates introduction: `https://sansad.in/cms/ls-pp/api/debate-introductions?locale=en&populate=*` (sections "Debates on Internet", "Corrections by Members", "Synopsis of Debate", "Copyright in Debates")
- [R20] `https://sansad.in/api_ls/debate/uncorrected-session-dates?lsno=18&sessionNo=8&locale=en`
- [R21] `https://sansad.in/api_ls/debate/uncorrected-debate-pdfs?lsno=18&sessionNo=8&debateDate=01/12/2026&locale=en` (also `03/12/2026`, `12/08/2026`)
- [R22] `https://sansad.in/api_ls/debate/text-of-debate?loksabha=18&sessionNo=8&debateDate=8/13/2026&locale=en` (also `12/3/2026`, `11/30/2026` → `{}`; `sessionNo=7&debateDate=3/10/2026`)
- [R23] `https://sansad.in/api_ls/debate/synopsis-session-dates?lsno=18&sessionNo=8`
- [R24] `https://sansad.in/api_ls/debate/debate-search?debateTypeId=&loksabha=18&sessionNumber=8&fromDate=&toDate=&searchKeyword=&page=1&size=1000&mpCode=&sortBy&sortOrder&house=LS` (also `loksabha=13&sessionNumber=2` → 553 items from Dec 1999; `loksabha=15&sessionNumber=2` → 785 items)
- [R25] `https://sansad.in/api_ls/debate/debate-details?loksabha=18&sessionNumber=4&dbSlNo=2038` (Waqf (Amendment) Bill 2025, 2 Apr 2025); found via `https://sansad.in/api_ls/debate/debate-search?loksabha=18&sessionNumber=4&searchKeyword=Waqf&page=1&size=20&house=LS`
- [R26] `https://rsdoc.nic.in/business/BusinessVerbatim?ses_no=271&ses_dt=02/12/2026` (also `03/12/2026`, `12/08/2026`, `21/07/2026`; `ses_no=270&ses_dt=10/03/2026`)
- [R27] `https://integration.rajyasabha.digital/rsdebate/api/restv4/fetch/all?collectionId=1&start=0&rows=1` (also `collectionId=2`, `year=1952`, `sessionNo=268..271`, `anyWhere=Waqf&sessionNo=267`)
- [R28] RS debate, 3 Apr 2025, pp. 205–324: `https://bucketapi.rajyasabha.digital/public-bucket/rsdebate/assetstore/10/11/52/101152235251193710877226109007999595522?response-content-type=application%2Fpdf&response-content-disposition=inline%3B+filename%3D%22ID_267_03042025_01_p205-324_1.pdf%22` (downloaded and text-searched)
- [R29] `https://sansad.in/api_ls/question/qetFilteredQuestionsAns?loksabhaNo=18&sessionNumber=8&pageNo=1&pageSize=2&locale=en` (also with `answerdate=12.08.2026`, `13.08.2026`, `01.12.2026`, `30.11.2026`)
- [R30] `https://sansad.in/api_ls/question/question-html?qType=STARRED&quesNo=360&lsno=18&session=8`
- [R31] `https://sansad.in/api_ls/question/qetFilteredQuestionsAns?loksabhaNo=13&sessionNumber=2&pageNo=1&pageSize=1&locale=en` (and `sessionNumber=1` → 0)
- [R32] `https://rsdoc.nic.in/Question/Search_Questions?whereclause=ses_no=271%20and%20qno='1'%20and%20qtype='STARRED'`; `https://rsdoc.nic.in/question/Get_sessionforQuestionSearch`
- [R33] `https://elibrary.sansad.in/server/api`
- [R34] `https://elibrary.sansad.in/server/api/discover/facets/category?size=40`; `https://elibrary.sansad.in/server/api/discover/facets/loksabhanumber?size=30`; search sorted by `dc.date.issued` ASC/DESC per category
- [R35] `https://elibrary.sansad.in/server/api/discover/search/objects?query=&f.loksabhanumber=01,equals&f.category=Part%202(Other%20than%20Questions%20And%20Answers),equals&size=1&sort=dc.date.issued,ASC`
- [R36] `https://elibrary.sansad.in/server/oai/request?verb=Identify`; `https://elibrary.sansad.in/server/oai/request?verb=ListSets`
- [R37] `https://sansad.in/api_rs/legislation/getBills?loksabha=&sessionNo=&billName=&house=&ministryName=&billType=&billCategory=&billStatus=&introductionDateFrom=&introductionDateTo=&passedInLsDateFrom=&passedInLsDateTo=&passedInRsDateFrom=&passedInRsDateTo=&page=1&size=5&locale=en&sortOn=billIntroducedDate&sortBy=desc` (also `house=Lok%20Sabha`, `house=Rajya%20Sabha`)
- [R38] `https://sansad.in/api_rs/legislation/getBillStatus`
- [R39] `https://prsindia.org/billtrack`
- [R40] `https://sansad.in/api_ls/member/attendance-legends`
- [R41] `https://sansad.in/api_ls/member/getMemberAttendanceDateWise?loksabha=18&session=8&dateOfAttendance=2026/12/03&locale=en`; depth probes for 13th–16th LS (`loksabha=14&session=9&dateOfAttendance=2006/11/24` → `[]`; `loksabha=14&session=10&dateOfAttendance=2007/02/27` → 530 rows)
- [R42] `https://sansad.in/api_ls/member/attendance/session-dates?loksabha=18&session=8`
- [R43] `https://rsdoc.nic.in/MemberGetdata/GetMemberAttendanceDatewise?session=271&date=03/12/2026` (also `session=212&date=20/11/2007`, `session=230&date=17/12/2013`)
- [R44] `https://www.data.gov.in/resource/attendance-members-lok-sabha-15-session-8` (server-rendered metadata: published 2013, updated 17/04/2014, XLS, one-time; footer licence statement)
- [R45] `https://prsindia.org/sessiontrack/budget-session-2025/recorded-votes`
- [R46] `https://prsindia.org/articles-by-prs-team/recording-each-vote` (M R Madhavan, The Hindu, 22 Aug 2016)
- [R47] `https://prsindia.org/articles-by-prs-team/parliament-voting-ayes-vs-noes-and-road-from-manual-to-electronic-recording` (Chakshu Roy, 25 Jun 2019)
- [R48] `https://sansad.in/ls` and `https://sansad.in/rs` (server-rendered `__NEXT_DATA__`, CMS "assembly" entries with `liveStreamingUrl`)
- [R49] `https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v=fXlNWqFc6q8&format=json`; `https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v=drzF8Tldkik&format=json`
- [R50] `https://sansadtv.nic.in/live-tv`; `https://hls.media.nic.in/hls/live/rstv/rstv.m3u8` (both timed out)
- [R51] `https://sansad.in/ls/privacyPolicy` (website policy tabs: Copyright, Privacy Policy, Disclaimer)
- [R52] `https://sansad.in/api_rs/footer/website-policies?locale=en` → RS copyright policy `https://sansad.in/getFile/RSCMSNEW/careers_documents/1609857778468.37_copyright.pdf?source=rssecretariat`
- [R53] `https://sansad.in/api_rs/footer/terms-and-conditions?locale=en`
- [R54] GODL-India Gazette notification: `https://www.data.gov.in/sites/default/files/Gazette_Notification_OGDL.pdf` (downloaded and read)
- [R55] `https://sansad.in/robots.txt`, `https://sansad.in/ls/robots.txt`, `https://sansad.in/rs/robots.txt`, `https://sansad.in/poi/robots.txt`, `https://www.data.gov.in/robots.txt`, `https://elibrary.sansad.in/robots.txt`, `https://prsindia.org/robots.txt`
- [R56] `https://dns.google/resolve?name=loksabha.nic.in&type=A` (also `eparlib.nic.in`, `loksabhaph.nic.in`, `loksabhadocs.nic.in`): Status 3 (NXDOMAIN) from NIC name servers
- [R57] `https://rsdebate.nic.in/` → HTTP 302 to `https://sansad.in/rs/debates/officials`
- [R58] `https://prsindia.org/mptrack`
- [R59] `https://projects.datameet.org/maps/parliamentary-constituencies/`
- [R60] `https://github.com/datameet/maps/blob/master/parliamentary-constituencies/README.md`; repo metadata via GitHub API `repos/datameet/maps` (licence MIT, folder last commit 2019-04-16)
- [R61] `https://groups.google.com/g/datameet/c/RWFySS5Uos4`
- [R62] `https://arxiv.org/abs/2304.00235`; codebook `https://qh.lokdhaba.ashoka.edu.in/static/media/qh_codebook.712c9103.pdf` (connection refused; terms taken from a web-search snippet, unverified)
- [R63] `https://lokdhaba.ashoka.edu.in/about`, `https://lokdhaba.ashoka.edu.in/docs` (connection refused; web-search snippets only, unverified)
- [R64] `https://github.com/sammitjain/lok-sabha-dataset`, `https://github.com/rohan-c0de/indian-sansad`, `https://github.com/pranaykotas/parliamentwatch`, `https://github.com/indiavotes/parliamentwatch-data` (READMEs via GitHub API)
- [R66] `https://aikosh.indiaai.gov.in/home/datasets/details/member_and_session_details_of_lok_sabha.html`
- [R67] `https://integration.rajyasabha.digital/api-ext/api/v1/attendance/sessionlist` → HTTP 401 "Access token is missing or invalid"
- [R68] Timeouts on 2026-12-18 from local curl and the WebFetch service: `https://eparlib.sansad.in/`, `https://eparlib.sansad.in/robots.txt`, `https://rajyasabha.nic.in/`, `https://rajyasabha.nic.in/robots.txt`, `https://sansadtv.nic.in/`
- [R72] Secondary, not verified: web-search results listing `https://images.assettype.com/vijayavani-media/2026-12-02/ar8k2zmx/delimitation_bill_voting_list.pdf` and `https://www.business-standard.com/politics/sixteen-opposition-mps-cross-voted-absented-or-abstained-voting-data-126120201372_1.html` (Business Standard returned HTTP 403)
- [R74] eLibrary latest and earliest items per category, with `dc.date.accessioned`: `https://elibrary.sansad.in/server/api/discover/search/objects?query=&f.category={Lok%20Sabha%20Bulletin%20I|Uncorrected|Full%20Text|Part%201(Questions%20And%20Answers)},equals&size=4&sort=dc.date.issued,DESC` (and `ASC`)
- [R75] `https://sansad.in/api_ls/member/getInCouncilOfMinisters`; page `https://sansad.in/ls/members/in-council-of-ministers`
- [R76] `https://sansad.in/api_rs/member/position-held?mpCode=2288&locale=en`
- [R77] `https://sansad.in/ls/about/speaker`, `https://sansad.in/ls/about/deputy-speaker`, `https://sansad.in/ls/about/leader-of-opposition`
- [R78] `https://sansad.in/api_ls/member?loksabha=18&size=600&page=1&locale=en` (also `&sitting=0`; both 545 Members)
- [R79] PIB, "President accepts resignation of Dharmendra Pradhan…", PRID 2289455, posted 25 Jul 2026 8:35 PM: `https://www.pib.gov.in/PressReleasePage.aspx?PRID=2289455`. **HTTP 403 to WebFetch; not read.** Known only from web-search result text, which also says Pralhad Joshi was given additional charge of the Ministry of Education. The President's Secretariat site was not reachable either.
- [R80] `https://sansad.in/api_ls/question/qetFilteredQuestionsAns?loksabhaNo=18&memberCode=5814&pageNo=1&pageSize=1000&locale=en` (and `memberCode` 4962, 3999, 4716, 4268, 99999999), 2026-12-19
- [R81] `https://sansad.in/api_ls/question/getMembers?lkNo=18`, read from the Questions page bundle `ls/_next/static/chunks/pages/questions/questions-and-answers-*.js`, 2026-12-19
- [R82] `https://sansad.in/api_ls/question/getMinistry?lkNo=18`, 2026-12-19
- [R83] `https://sansad.in/api_ls/question/pendingQuestionsForUploadingStarredLokSabhaSessionNoWise?lsNo=18&sessionNo=9&locale=en`, 2026-12-19
