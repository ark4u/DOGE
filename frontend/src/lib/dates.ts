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

const istTime = new Intl.DateTimeFormat(m.locale, {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "Asia/Kolkata",
});

const shortDate = new Intl.DateTimeFormat(m.locale, {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

const shortDay = new Intl.DateTimeFormat(m.locale, {
  weekday: "short",
  day: "numeric",
  month: "short",
  timeZone: "UTC",
});

function calendarDate(isoDate: string): Date {
  return new Date(`${isoDate}T00:00:00Z`);
}

/** "2026-12-21" → "Monday, 21 December 2026" */
export function formatDate(isoDate: string): string {
  return longDate.format(calendarDate(isoDate));
}

/** "2026-12-01" → "Tue, 1 Dec" */
export function formatShortDay(isoDate: string): string {
  return shortDay.format(calendarDate(isoDate));
}

/** ("2026-07-20", "2026-08-13") → "20 Jul – 13 Aug 2026"; ("2026-12-21", "2026-12-30") → "21–30 Dec 2026" */
export function formatRange(firstDate: string, lastDate: string): string {
  return shortDate.formatRange(calendarDate(firstDate), calendarDate(lastDate));
}

/** "2026-12-18" → "18 Dec 2026" */
export function formatShortDate(isoDate: string): string {
  return shortDate.format(calendarDate(isoDate));
}

const istClock = new Intl.DateTimeFormat(m.locale, {
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "Asia/Kolkata",
});

// The IST date of a time, written YYYY-MM-DD as the API writes dates (en-CA's own format).
const istDay = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" });

const istDayAndClock = new Intl.DateTimeFormat(m.locale, {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "Asia/Kolkata",
});

/** A time, short, beside something of the day `isoDate`: ("2026-12-21T12:20:00+05:30",
 * "2026-12-21") → "12:20 IST"; on another day, "22 Dec, 09:15 IST". */
export function formatIstClock(isoTime: string, isoDate: string): string {
  const time = new Date(isoTime);
  const short = istDay.format(time) === isoDate ? istClock.format(time) : istDayAndClock.format(time);
  return format(m.time.ist, { time: short });
}

/** "2026-12-18T09:00:00+05:30" → "18 Dec 2026, 09:00 IST" */
export function formatIstTime(isoTime: string): string {
  return format(m.time.ist, { time: istTime.format(new Date(isoTime)) });
}
