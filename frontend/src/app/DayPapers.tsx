// A day's official papers and uncorrected debates, as links to the Secretariat's PDFs (ADR
// 0004), each with the time it was first seen. Today and the Sitting page show the same.
import type { DayPapers, Paper, PaperKind, Published } from "@/lib/api";
import { formatIstClock, formatIstTime } from "@/lib/dates";
import { format, getMessages } from "@/lib/messages";
import { SourceNote } from "./SourceNote";

// The hours a Sitting usually runs, 11:00 to 18:00, shown on Today before their debates are out.
const USUAL_HOURS = [11, 12, 13, 14, 15, 16, 17];

function paperName(kind: PaperKind, number: number | null): string {
  return format(getMessages().papers.kinds[kind], { number: number ?? "" });
}

function seenAt(file: Published): string {
  const m = getMessages();
  const time = formatIstTime(file.first_seen_at);
  return file.replaced_at
    ? format(m.papers.replaced, { time, replaced: formatIstTime(file.replaced_at) })
    : format(m.papers.firstSeen, { time });
}

/** The papers published so far as large link buttons, then, with `waiting`, those every
 * Sitting day has that are not published yet. */
export function PaperButtons({ papers, waiting }: { papers: DayPapers; waiting: boolean }) {
  const m = getMessages();
  return (
    <ul className="papers">
      {papers.papers.map((paper: Paper) => (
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
        papers.source &&
        papers.waiting.map((kind) => (
          <li key={kind} className="btn wait">
            <span>
              {paperName(kind, null)}
              <small>{format(m.papers.waiting, { time: formatIstTime(papers.source!.fetched_at) })}</small>
            </span>
          </li>
        ))}
    </ul>
  );
}

/** The hourly uncorrected debates as small buttons, each with the time it was first seen,
 * then the full day's. With `usualHours`, the hours of a usual Sitting not yet published are
 * shown greyed out. */
export function DebateHours({ papers, usualHours }: { papers: DayPapers; usualHours: boolean }) {
  const m = getMessages();
  const published = new Map(papers.debates.map((debate) => [debate.starts, debate]));
  const usual = usualHours ? USUAL_HOURS.map((h) => `${String(h).padStart(2, "0")}:00:00`) : [];
  const starts = [...new Set([...usual, ...published.keys()])].sort();
  return (
    <ul className="chips">
      {starts.map((start) => {
        const debate = published.get(start);
        return debate ? (
          <li key={start}>
            <a className="chip" href={debate.url}>
              {format(m.papers.hour, { starts: debate.starts.slice(0, 5), ends: debate.ends.slice(0, 5) })} ↗
              <small>{format(m.papers.seen, { time: formatIstClock(debate.first_seen_at, papers.date) })}</small>
            </a>
          </li>
        ) : (
          <li key={start} className="chip wait">
            {format(m.papers.hourWaiting, {
              starts: start.slice(0, 5),
              ends: `${String((Number(start.slice(0, 2)) + 1) % 24).padStart(2, "0")}${start.slice(2, 5)}`,
            })}
          </li>
        );
      })}
      {papers.full_day_debate && (
        <li>
          <a className="chip" href={papers.full_day_debate.url}>
            {m.papers.fullDay} ↗
            <small>
              {format(m.papers.seen, { time: formatIstClock(papers.full_day_debate.first_seen_at, papers.date) })}
            </small>
          </a>
        </li>
      )}
    </ul>
  );
}

/** Where the day's papers and debates were listed, and when they were last fetched. */
export function PaperSources({ papers }: { papers: DayPapers }) {
  const m = getMessages();
  return (
    <>
      {papers.source && <SourceNote source={papers.source} fetchedAt={m.source.papersFetchedAt} />}
      {papers.debates_source && <SourceNote source={papers.debates_source} fetchedAt={m.source.uncorrectedFetchedAt} />}
    </>
  );
}
