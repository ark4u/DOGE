// A day's official papers and uncorrected debates, as links to the Secretariat's PDFs (ADR
// 0004), each with the time it was first seen. Today and the Sitting page show the same.
import type { DayPapers, PaperKind, Published } from "@/lib/api";
import { formatIstClock, formatIstTime } from "@/lib/dates";
import { format, getMessages } from "@/lib/messages";
import { SourceNote } from "./SourceNote";

// The hours a Sitting ordinarily runs, 11:00 to 18:00, unless the Speaker directs otherwise
// (rule 12 of the Rules of Procedure and Conduct of Business in Lok Sabha). Today shows
// them before their uncorrected debates are out.
const USUAL_HOURS = ["11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00"];

/** A paper's name: a supplementary list by its number, and a second or later file listed
 * as the day's List of Business or revised list by its place. */
function paperName(kind: PaperKind, number: number | null): string {
  const m = getMessages();
  const name = format(m.papers.kinds[kind], { number: number ?? "" });
  return number !== null && kind !== "supplementary_list_of_business"
    ? format(m.papers.anotherFile, { name, number })
    : name;
}

function seenAt(file: Published): string {
  const m = getMessages();
  const seen = file.first_seen_at
    ? format(m.papers.firstSeen, { time: formatIstTime(file.first_seen_at) })
    : m.papers.foundLate;
  return file.replaced_at ? format(m.papers.replaced, { seen, replaced: formatIstTime(file.replaced_at) }) : seen;
}

/** A debate's small line: when it was first seen, short, or that it was found late. */
function seenShort(file: Published, isoDate: string): string {
  const m = getMessages();
  return file.first_seen_at
    ? format(m.papers.seen, { time: formatIstClock(file.first_seen_at, isoDate) })
    : m.papers.seenLate;
}

/** Hours in the order a Sitting runs them: one that starts before 06:00 is in the night after its day. */
function inSittingOrder(a: string, b: string): number {
  const key = (start: string) => `${start < "06:00" ? 1 : 0}${start}`;
  return key(a).localeCompare(key(b));
}

/** "11:00" → "12:00" */
function hourAfter(start: string): string {
  return `${String((Number(start.slice(0, 2)) + 1) % 24).padStart(2, "0")}${start.slice(2)}`;
}

/** The papers published so far as large link buttons, then, with `waiting`, those every
 * Sitting day has that are not published yet. */
export function PaperButtons({ papers, waiting, label }: { papers: DayPapers; waiting: boolean; label: string }) {
  const m = getMessages();
  const checked = papers.source;
  return (
    <ul className="papers" aria-label={label}>
      {papers.papers.map((paper) => (
        <li key={`${paper.kind}-${paper.number ?? ""}`}>
          <a className="btn" href={paper.url}>
            <span>
              {paperName(paper.kind, paper.number)}
              <small>{seenAt(paper)}</small>
            </span>
            <span className="go" aria-hidden="true">
              ↗
            </span>
          </a>
        </li>
      ))}
      {waiting &&
        checked &&
        papers.waiting.map((kind) => (
          <li key={kind} className="btn wait">
            <span>
              {paperName(kind, null)}
              <small>{format(m.papers.waiting, { time: formatIstTime(checked.fetched_at) })}</small>
            </span>
          </li>
        ))}
    </ul>
  );
}

/** The hourly uncorrected debates as small buttons, each with the time it was first seen,
 * then the full day's. With `usualHours`, the hours a Sitting ordinarily runs that are not
 * published yet are shown greyed out. */
export function DebateHours({ papers, usualHours, label }: { papers: DayPapers; usualHours: boolean; label: string }) {
  const m = getMessages();
  const published = new Map(papers.uncorrected_debates.map((debate) => [debate.starts.slice(0, 5), debate]));
  const starts = [...new Set([...(usualHours ? USUAL_HOURS : []), ...published.keys()])].sort(inSittingOrder);
  const fullDay = papers.uncorrected_full_day;
  return (
    <ul className="chips" aria-label={label}>
      {starts.map((start) => {
        const debate = published.get(start);
        return debate ? (
          <li key={start}>
            <a className="chip" href={debate.url}>
              {format(m.papers.hour, { starts: start, ends: debate.ends.slice(0, 5) })} ↗
              <small>{seenShort(debate, papers.date)}</small>
            </a>
          </li>
        ) : (
          <li key={start} className="chip wait">
            {format(m.papers.hourWaiting, { starts: start, ends: hourAfter(start) })}
          </li>
        );
      })}
      {fullDay && (
        <li>
          <a className="chip" href={fullDay.url}>
            {m.papers.fullDay} ↗<small>{seenShort(fullDay, papers.date)}</small>
          </a>
        </li>
      )}
    </ul>
  );
}

/** Where the day's papers and uncorrected debates were listed, and when they were last fetched. */
export function PaperSources({ papers }: { papers: DayPapers }) {
  const m = getMessages();
  return (
    <>
      {papers.source && <SourceNote source={papers.source} fetchedAt={m.source.papersFetchedAt} />}
      {papers.uncorrected_debates_source && (
        <SourceNote source={papers.uncorrected_debates_source} fetchedAt={m.source.uncorrectedFetchedAt} />
      )}
    </>
  );
}
