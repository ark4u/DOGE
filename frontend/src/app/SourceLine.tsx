// Every fact is credited, with a link to where it came from and when it was fetched.
import type { Source } from "@/lib/api";
import { formatIstTime } from "@/lib/dates";
import { format, getMessages } from "@/lib/messages";

export function SourceLine({ source, fetchedAt }: { source: Source; fetchedAt: string }) {
  const m = getMessages();
  return (
    <p className="source">
      <a href={source.url}>{format(m.source.link, { credit: source.credit })}</a>
      <span>{format(fetchedAt, { time: formatIstTime(source.fetched_at) })}</span>
    </p>
  );
}
