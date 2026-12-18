// The read API (FastAPI) is the only thing that reads the database; pages ask it on the server.
import { connection } from "next/server";

export type Source = { credit: string; url: string; fetched_at: string };

// A file the Secretariat published, linked rather than copied: when it was first seen listed
// (null when it was found late, on the first read of its day after the day), and when
// another file was last seen in its place.
export type Published = { url: string; first_seen_at: string | null; replaced_at: string | null };
export type PaperKind =
  | "list_of_business"
  | "revised_list_of_business"
  | "supplementary_list_of_business"
  | "bulletin_1"
  | "bulletin_2";
// `number` is a supplementary List of Business's number, or the place of a second or later
// file listed as the day's List of Business or revised list.
export type Paper = Published & { kind: PaperKind; number: number | null };
// An hour's uncorrected debate, by the hour it covers ("11:00:00" to "12:00:00", IST).
export type DebateHour = Published & { starts: string; ends: string };
export type DayPapers = {
  date: string;
  papers: Paper[];
  // Of the List of Business and the Bulletins Part I and II, those not seen yet.
  waiting: PaperKind[];
  uncorrected_debates: DebateHour[];
  uncorrected_full_day: Published | null;
  // The day's calendar of papers and list of uncorrected debates, as last fetched; null until first read.
  source: Source | null;
  uncorrected_debates_source: Source | null;
  // sansad.in's own page whose calendar lists each day's papers, for a day not read here.
  papers_page: string;
};
// Sansad TV 1, at the address sansad.in's own settings give.
export type LiveVideo = { url: string; source: Source };
// One of four, from the calendar: never whether the House is sitting at this moment.
export type DayState = "sitting_day" | "no_sitting" | "recess" | "outside_session";
export type Today = {
  date: string;
  state: DayState;
  session: number | null;
  sitting_period: SittingPeriod | null;
  recess: Recess | null;
  // On a Sitting day: its place among its Session's Sitting days, its papers so far and the live video.
  sitting_day: { number: number; of: number } | null;
  papers: DayPapers | null;
  live_video: LiveVideo | null;
  // The first Sitting day after today, with what is published for it so far.
  next_sitting: { date: string; session: number; days_away: number; papers: DayPapers } | null;
  // Outside any Session: the next one, once its Sitting days are announced.
  next_session: { session: number; first_date: string; last_date: string } | null;
  source: Source | null;
};

export type SittingPeriod = { number: number; first_date: string; last_date: string };
export type SessionSummary = {
  session: number;
  sitting_periods: SittingPeriod[];
  sittings: number;
  scheduled: number;
};
// The calendar schedules Sitting days; each Session's debate dates show its Sittings.
export type Sessions = { sessions: SessionSummary[]; source: Source | null; debates_source: Source | null };
export type Recess = { after_sitting_period: number; first_date: string; last_date: string };
export type Session = {
  session: number;
  first_date: string;
  last_date: string;
  sitting_periods: (SittingPeriod & { sittings: string[]; scheduled: string[] })[];
  recesses: Recess[];
  // Sitting days on which the House did not sit, by its debates.
  not_held: string[];
  source: Source | null;
  debates_source: Source | null;
  // How many Questions were answered in it; null until Questions are loaded.
  questions: (QuestionCounts & QuestionsSource) | null;
  // The Bills the Lok Sabha passed during the Session, in the order it passed them.
  bills_passed: BillBrief[];
  bills_sources: Source[];
};
// The register's codes, in the order of its legend.
export const attendanceCodes = ["S", "S*", "S#", "NS", "NS@", "NR"] as const;
export type AttendanceCode = (typeof attendanceCodes)[number];
export type SittingAttendanceEntry = { slug: string; name: string; constituency: string; code: AttendanceCode };
// How many Members signed the register (S, S*, S#, NS@), did not sign (NS) and were not
// required to sign (NR), counted by the read API, then every entry in legend order.
export type SittingAttendance = {
  signed: number;
  not_signed: number;
  not_required: number;
  entries: SittingAttendanceEntry[];
  source: Source;
};
export type Sitting = {
  date: string;
  session: number;
  sitting_period: SittingPeriod | null;
  source: Source | null;
  debates_source: Source | null;
  // The Bills introduced in or passed by the Lok Sabha that day, with those stages;
  // the Rajya Sabha's stages and assent are on each Bill's page.
  bills: { bill: BillBrief; stages: BillStage[] }[];
  bills_sources: Source[];
  // Every Member in the day's attendance list; null until it is loaded and published.
  attendance: SittingAttendance | null;
  // The Questions answered that day; null until Questions are loaded.
  questions: SittingQuestions | null;
  // The day's papers and uncorrected debates, as collected while it was watched.
  papers: DayPapers;
};

// "LS" is the Lok Sabha, "RS" the Rajya Sabha.
export type House = "LS" | "RS";
export type BillKind = "government" | "private_member";
// The Bills list's own words; null when its entries disagree and the Bill's dates do not settle them.
export type BillStatus =
  | "pending"
  | "passed"
  | "assented"
  | "withdrawn"
  | "negatived"
  | "removed"
  | "lapsed"
  | "repealed"
  | "part_discussed";
export type BillBrief = {
  slug: string;
  // The House it was introduced in, which numbers it: "158" in the Lok Sabha, "LIV" in the Rajya Sabha.
  house: House;
  number: string;
  year: number;
  title: string;
  kind: BillKind;
  status: BillStatus | null;
  introduced_date: string;
};
// house is null for the President's assent; date is null until reached, or when the source gives none.
export type BillStage = { stage: "introduced" | "passed" | "assented"; house: House | null; date: string | null };
export type BillDocumentKind =
  | "as_introduced"
  | "as_passed_by_lok_sabha"
  | "as_passed_by_rajya_sabha"
  | "as_passed_by_both_houses"
  | "errata"
  | "committee_report"
  | "gazette"
  | "synopsis";
// The Minister or Member in charge, as the source names them, and the Person that name matched (if exactly one).
export type InCharge = {
  as_given: string;
  person: PersonBrief | null;
  member_slug: string | null;
  source: Source;
};
export type Bill = BillBrief & {
  category: string | null;
  ministry: MinistryBrief | null;
  ministry_as_given: string | null;
  in_charge: InCharge | null;
  stages: BillStage[];
  act: { number: string; year: number | null } | null;
  documents: { kind: BillDocumentKind; url: string }[];
  source: Source;
};
export type Bills = { bills: BillBrief[]; sources: Source[] };

export type Party = { name: string; short_name: string };
export type Constituency = { name: string; state: string; state_slug: string; slug: string };
export type MemberBrief = { slug: string; name: string; party: Party };
// A Constituency with its sitting Member, or none while it is vacant.
export type ConstituencyWithMember = Constituency & { member: MemberBrief | null };
// Who holds each Constituency comes from the Member list; the vacant ones it cannot name, from the vacancy list.
export type ListSources = { members: Source; vacant_constituencies: Source | null };
export type Search = {
  query: string;
  near_spellings: boolean;
  results: ConstituencyWithMember[];
  sources: ListSources | null;
};
export type StateBrief = { name: string; slug: string; constituencies: number; vacant: number };
export type States = { states: StateBrief[]; sources: ListSources | null };
export type State = { name: string; slug: string; constituencies: ConstituencyWithMember[]; sources: ListSources | null };
export type OfficeKind = "minister" | "speaker" | "deputy_speaker" | "leader_of_the_opposition";
export type MinisterLevel =
  | "prime_minister"
  | "cabinet_minister"
  | "minister_of_state_independent_charge"
  | "minister_of_state";
export type MinistryBrief = { slug: string; name: string };
// A dated position a Person holds; last_date is null while it is still held, and when it is
// over but its last day is not published (end_not_published).
export type Office = {
  kind: OfficeKind;
  level: MinisterLevel | null;
  ministries: MinistryBrief[];
  first_date: string;
  last_date: string | null;
  end_not_published: boolean;
  source: Source;
};

// From the Member's first to their last Sitting in the attendance lists.
export type TimeInHouse = { first_sitting: string; last_sitting: string };
// Signed the register on `signed` of `sittings` Sittings; `sittings` is 0 when the figure
// applies on none of them. Sittings marked "not required" (NR) are in neither number:
// `not_required` puts them down to the Office held then (null: no Office explains them).
export type MemberAttendance = {
  signed: number;
  sittings: number;
  not_required: { office: Office | null; sittings: number }[];
  house_average: { share: number; members: number } | null;
  data_up_to: string;
  source: Source;
};

export type Member = {
  slug: string;
  mpsno: number;
  name: string;
  sitting: boolean;
  constituency: Constituency;
  party: Party & { as_of: string; recorded_since: string };
  lok_sabhas: number[];
  photo: Source | null;
  profile_url: string;
  source: Source;
  person_slug: string;
  offices: Office[];
  private_members_bills: BillBrief[];
  bills_sources: Source[];
  time_in_house: TimeInHouse | null;
  attendance: MemberAttendance | null;
  questions: MemberQuestions | null;
};

export type ConstituencyMember = {
  slug: string;
  name: string;
  party: Party;
  sitting: boolean;
  time_in_house: TimeInHouse | null;
};
// A run of Sittings at which no Member sat for the Constituency; `until` is the next
// Member's first Sitting, null while it lasts.
// From the day the seat fell vacant (as the former MP's position history publishes it,
// credited in `since_source`), or else from the first Sitting with no MP, until the next
// MP's first Sitting (null while it lasts); `sittings` with no MP within it.
export type Vacancy = { since: string; since_source: Source | null; until: string | null; sittings: number };
export type ConstituencyPage = Constituency & {
  member: MemberBrief | null;
  members: ConstituencyMember[];
  vacancies: Vacancy[];
  sources: ListSources | null;
  attendance_source: Source | null;
  data_up_to: string | null;
};

export type Membership = { slug: string; lok_sabha: number; constituency: Constituency; sitting: boolean };
// "RS" is a Minister who sits in the Rajya Sabha: no Lok Sabha Membership, so no Record.
export type Person = {
  slug: string;
  name: string;
  house: House;
  photo: Source | null;
  memberships: Membership[];
  offices: Office[];
  profile_url: string;
  source: Source | null;
  // Government Bills as Minister, Private Member's Bills as a Member.
  bills_in_charge: BillBrief[];
  bills_sources: Source[];
};

export type QuestionType = "STARRED" | "UNSTARRED";
// A Question as lists show it: its subject, never its text (ADR 0004). `ministry` is null
// when no Ministry of the name the source gives (`ministry_as_given`) is loaded. Every
// Member who asked it is in `askers`: each asker of a joint Question asked it.
export type QuestionBrief = {
  slug: string;
  session: number;
  type: QuestionType;
  number: number;
  answer_date: string;
  subject: string;
  ministry: MinistryBrief | null;
  ministry_as_given: string;
  askers: { slug: string; name: string }[];
};
// The askers' names as printed, and the official question and answer in English and Hindi.
export type Question = QuestionBrief & {
  // False when sansad.in dates the answer to a day that is not a Sitting: no Sitting page.
  at_sitting: boolean;
  // The names as the Question prints them, each once; empty when it prints none.
  askers_as_given: string[];
  pdf_url: string | null;
  pdf_url_hindi: string | null;
  source: Source;
};
export type QuestionCounts = { answered: number; starred: number; unstarred: number };
// Questions are "data up to" the latest Sitting at which loaded Questions were answered.
export type QuestionsSource = { data_up_to: string; source: Source };
// Starred first, each type in number order; empty for a Sitting after data_up_to.
export type SittingQuestions = QuestionCounts & QuestionsSource & { questions: QuestionBrief[] };
// Asked `asked` Questions, measured over `sittings` Sittings: those of their time in the
// House at which Questions were answered, less those on which they held an Office whose
// holders ask none (`not_applicable`); `sittings` is 0 when the figure applies on none of
// them. The count takes every Question answered in that time on a day they held no such
// Office, a Sitting or not. The House average is for as many Sittings as theirs.
export type MemberQuestions = {
  asked: number;
  starred: number;
  unstarred: number;
  joint: number;
  sittings: number;
  not_applicable: { office: Office | null; sittings: number }[];
  house_average: { asked: number; starred: number; unstarred: number; members: number } | null;
  questions: QuestionBrief[];
  data_up_to: string;
  source: Source;
};
// A Ministry's Questions per Session, latest first, and those of `session` listed.
export type MinistryQuestions = QuestionsSource & {
  sessions: { session: number; answered: number }[];
  session: number | null;
  questions: QuestionBrief[];
};

export type PersonBrief = { slug: string; name: string };
export type MinistryHolder = { person: PersonBrief; level: MinisterLevel; first_date: string; source: Source };
// Its Ministers today, most senior level first; the source is the Council of Ministers list.
export type Ministry = { slug: string; name: string; ministers: MinistryHolder[]; source: Source | null };
export type MinistryPage = Ministry & {
  bills: BillBrief[];
  bills_sources: Source[];
  questions: MinistryQuestions | null;
};
export type Ministries = { ministries: Ministry[]; source: Source | null };

export function apiUrl(): string {
  return process.env.API_URL ?? "http://localhost:8000";
}

/** The API's answer for a path, or null when it has no such record (404) or the path is malformed (422). */
async function find<T>(path: string): Promise<T | null> {
  // Render at request time: the answer depends on today's date and the latest load.
  await connection();
  const response = await fetch(`${apiUrl()}${path}`);
  if (response.status === 404 || response.status === 422) {
    return null;
  }
  if (!response.ok) {
    throw new Error(`The read API answered ${response.status} for ${path}`);
  }
  return (await response.json()) as T;
}

async function get<T>(path: string): Promise<T> {
  const found = await find<T>(path);
  if (found === null) {
    throw new Error(`The read API has nothing at ${path}`);
  }
  return found;
}

export function getToday(): Promise<Today> {
  return get<Today>("/today");
}

export function getSessions(): Promise<Sessions> {
  return get<Sessions>("/sessions");
}

export function findSession(session: string): Promise<Session | null> {
  return find<Session>(`/sessions/${encodeURIComponent(session)}`);
}

export function findSitting(date: string): Promise<Sitting | null> {
  return find<Sitting>(`/sittings/${encodeURIComponent(date)}`);
}

export function search(query: string): Promise<Search> {
  return get<Search>(`/search?${new URLSearchParams({ q: query })}`);
}

export function getStates(): Promise<States> {
  return get<States>("/states");
}

export function findState(slug: string): Promise<State | null> {
  return find<State>(`/states/${encodeURIComponent(slug)}`);
}

export function findMember(id: string): Promise<Member | null> {
  return find<Member>(`/members/${encodeURIComponent(id)}`);
}

export function findConstituency(slug: string): Promise<ConstituencyPage | null> {
  return find<ConstituencyPage>(`/constituencies/${encodeURIComponent(slug)}`);
}

export function findPerson(slug: string): Promise<Person | null> {
  return find<Person>(`/people/${encodeURIComponent(slug)}`);
}

export function getMinistries(): Promise<Ministries> {
  return get<Ministries>("/ministries");
}

/** A Ministry's page, with its Questions of `session`, or else of the latest Session. */
export function findMinistry(slug: string, session?: string): Promise<MinistryPage | null> {
  const query = session ? `?${new URLSearchParams({ session })}` : "";
  return find<MinistryPage>(`/ministries/${encodeURIComponent(slug)}${query}`);
}

export function findQuestion(slug: string): Promise<Question | null> {
  return find<Question>(`/questions/${encodeURIComponent(slug)}`);
}

export function getBills(): Promise<Bills> {
  return get<Bills>("/bills");
}

export function findBill(slug: string): Promise<Bill | null> {
  return find<Bill>(`/bills/${encodeURIComponent(slug)}`);
}
