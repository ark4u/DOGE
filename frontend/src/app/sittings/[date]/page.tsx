// A Sitting: its date, Session and Sitting period, and its Attendance. Later tickets add
// its papers, Questions, Bills and debate items.
import Link from "next/link";
import { notFound } from "next/navigation";
import { findSitting } from "@/lib/api";
import { formatDate, formatRange } from "@/lib/dates";
import { format, getMessages } from "@/lib/messages";
import { SittingAttendance } from "../../SittingAttendance";
import { SourceNote } from "../../SourceNote";

export default async function SittingPage({ params }: PageProps<"/sittings/[date]">) {
  const m = getMessages();
  const sitting = await findSitting((await params).date);
  if (!sitting) notFound();

  const period = sitting.sitting_period;
  return (
    <>
      <p className="back">
        <Link href={`/sessions/${sitting.session}`}>{format(m.sitting.back, { session: sitting.session })}</Link>
      </p>
      <h1 className="title">{formatDate(sitting.date)}</h1>
      <p className="sub">{format(m.session.name, { session: sitting.session })}</p>
      {period && (
        <p className="sub">
          {format(m.sitting.period, {
            number: period.number,
            range: formatRange(period.first_date, period.last_date),
          })}
        </p>
      )}
      {sitting.source && <SourceNote source={sitting.source} />}
      {sitting.debates_source && <SourceNote source={sitting.debates_source} fetchedAt={m.source.debatesFetchedAt} />}
      {sitting.attendance ? (
        <SittingAttendance attendance={sitting.attendance} />
      ) : (
        <>
          <h2 className="section-title">{m.attendance.sittingTitle}</h2>
          <p className="note">{m.attendance.sittingNotLoaded}</p>
        </>
      )}
    </>
  );
}
