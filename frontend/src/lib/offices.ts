// How an Office is named in the interface, and the "not applicable" wording every figure
// of a Member's Record uses for the periods it does not apply (see GLOSSARY.md).
import type { Office } from "./api";
import { formatRange, formatShortDate } from "./dates";
import { format, getMessages } from "./messages";

const m = getMessages();

/** "Cabinet Minister", "Minister of State (Independent Charge)", "Speaker". */
export function officeTitle(office: Pick<Office, "kind" | "level">): string {
  if (office.kind === "minister") {
    if (office.level === null) throw new Error("A Minister's Office has no level");
    return m.office.levels[office.level];
  }
  return m.office.kinds[office.kind];
}

/** "Since 9 Jun 2024", or "9 Jun 2024 – 30 Apr 2025" once it is over, or "From 9 Jun 2024;
 * end date not published" when it is over but no last day is published. */
export function officePeriod(
  office: Pick<Office, "first_date" | "last_date"> & Partial<Pick<Office, "end_not_published">>,
): string {
  const first = formatShortDate(office.first_date);
  if (office.end_not_published) return format(m.office.endNotPublished, { date: first });
  return office.last_date === null
    ? format(m.office.since, { date: first })
    : formatRange(office.first_date, office.last_date);
}

/** What a figure shows for a period it does not apply, in place of zero: "Not applicable
 * while Speaker". The figure leaves those periods out, and the House average leaves out
 * a Member it never applies to (backend/doge/record.py). */
export function notApplicable(office: Pick<Office, "kind" | "level">): string {
  return format(m.record.notApplicable, { office: officeTitle(office) });
}
