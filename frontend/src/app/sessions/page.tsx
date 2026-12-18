// Sessions: every Session of the 18th Lok Sabha, newest first, with its Sitting periods.
import Link from "next/link";
import { getSessions, type SessionSummary } from "@/lib/api";
import { formatRange } from "@/lib/dates";
import { format, getMessages, list, plural } from "@/lib/messages";
import { SourceNote } from "../SourceNote";

const m = getMessages();

/** "23 Sittings", "7 Sitting days scheduled", or both while some are still to come. */
function sittingsLabel(session: SessionSummary): string {
  const sittings = plural(m.sessions.sittings, session.sittings);
  const scheduled = plural(m.sessions.scheduled, session.scheduled);
  if (session.scheduled === 0) return sittings;
  if (session.sittings === 0) return scheduled;
  return format(m.sessions.heldAndScheduled, { sittings, scheduled });
}

export default async function SessionsPage() {
  const { sessions, source, debates_source } = await getSessions();
  return (
    <>
      <h1 className="title">{m.sessions.title}</h1>
      <p className="sub">{m.sessions.intro}</p>
      {source ? (
        <>
          <ul className="rows">
            {sessions.map((session) => (
              <li key={session.session}>
                <Link href={`/sessions/${session.session}`}>
                  <span className="row-title">{format(m.session.name, { session: session.session })}</span>
                  <span className="row-sub">
                    {list(session.sitting_periods.map((p) => formatRange(p.first_date, p.last_date)))}
                  </span>
                  <span className="row-sub">{sittingsLabel(session)}</span>
                </Link>
              </li>
            ))}
          </ul>
          <SourceNote source={source} />
          {debates_source && <SourceNote source={debates_source} fetchedAt={m.source.debatesFetchedAt} />}
        </>
      ) : (
        <p className="sub">{m.sessions.notLoaded}</p>
      )}
    </>
  );
}
