// The read API (FastAPI) is the only thing that reads the database; pages ask it on the server.
import { connection } from "next/server";

export type SittingDay = { date: string; lok_sabha: number; session: number };
export type Source = { credit: string; url: string; fetched_at: string };
export type Today = {
  date: string;
  is_sitting_day: boolean;
  next_sitting_day: SittingDay | null;
  source: Source | null;
};

export type Party = { name: string; short_name: string };
export type Constituency = { name: string; state: string; state_slug: string };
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
};

export function apiUrl(): string {
  return process.env.API_URL ?? "http://localhost:8000";
}

async function ask(path: string): Promise<Response> {
  // Render at request time: the answer depends on today's date and the latest load.
  await connection();
  return fetch(`${apiUrl()}${path}`);
}

/** The answer, or null when there is no such thing (404). */
async function find<T>(path: string): Promise<T | null> {
  const response = await ask(path);
  if (response.status === 404) return null;
  if (!response.ok) {
    throw new Error(`The read API answered ${response.status} for ${path}`);
  }
  return (await response.json()) as T;
}

async function get<T>(path: string): Promise<T> {
  const answer = await find<T>(path);
  if (answer === null) {
    throw new Error(`The read API answered 404 for ${path}`);
  }
  return answer;
}

export function getToday(): Promise<Today> {
  return get<Today>("/today");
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
