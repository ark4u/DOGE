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

async function get<T>(path: string): Promise<T> {
  // Render at request time: the answer depends on today's date and the latest load.
  await connection();
  const apiUrl = process.env.API_URL ?? "http://localhost:8000";
  const response = await fetch(`${apiUrl}${path}`);
  if (!response.ok) {
    throw new Error(`The read API answered ${response.status} for ${path}`);
  }
  return (await response.json()) as T;
}

export function getToday(): Promise<Today> {
  return get<Today>("/today");
}
