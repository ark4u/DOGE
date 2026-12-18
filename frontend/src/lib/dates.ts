// All dates and times are shown in IST.
import { format, getMessages } from "./messages";

const m = getMessages();

const longDate = new Intl.DateTimeFormat(m.locale, {
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC", // a calendar date from the API, written YYYY-MM-DD, with no time of day
});

const shortDate = new Intl.DateTimeFormat(m.locale, {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC", // as for longDate
});

const istTime = new Intl.DateTimeFormat(m.locale, {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "Asia/Kolkata",
});

/** "2026-12-21" → "Monday, 21 December 2026" */
export function formatDate(isoDate: string): string {
  return longDate.format(new Date(`${isoDate}T00:00:00Z`));
}

/** "2026-12-18" → "18 Dec 2026" */
export function formatShortDate(isoDate: string): string {
  return shortDate.format(new Date(`${isoDate}T00:00:00Z`));
}

/** "2026-12-18T09:00:00+05:30" → "18 Dec 2026, 09:00 IST" */
export function formatIstTime(isoTime: string): string {
  return format(m.time.ist, { time: istTime.format(new Date(isoTime)) });
}
