// Every page credits its source and links to it (ADR 0004), with the time it was fetched.
import type { Source } from "@/lib/api";
import { formatIstTime } from "@/lib/dates";
import { format, getMessages } from "@/lib/messages";

/** `fetchedAt` names what was fetched, with a {time}; the calendar unless given. */
export function SourceNote({ source, fetchedAt }: { source: Source; fetchedAt?: string }) {
  const m = getMessages();
  return (
    <p className="source">
      <a href={source.url}>{format(m.source.link, { credit: source.credit })}</a>
      <span>{format(fetchedAt ?? m.source.fetchedAt, { time: formatIstTime(source.fetched_at) })}</span>
    </p>
  );
}
