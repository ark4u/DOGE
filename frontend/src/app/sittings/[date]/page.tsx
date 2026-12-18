// A Sitting: its date, Session and Sitting period, its official papers and uncorrected
// debates (as Today listed them), and its Attendance. Later tickets add its Questions, Bills
// and debate items.
import Link from "next/link";
import { notFound } from "next/navigation";
import { findSitting } from "@/lib/api";
import { formatDate, formatIstTime, formatRange } from "@/lib/dates";
import { format, getMessages } from "@/lib/messages";
import { DebateHours, PaperButtons, PaperSources } from "../../DayPapers";
import { Formatted } from "../../Formatted";
import { SittingAttendance } from "../../SittingAttendance";
import { SourceNote } from "../../SourceNote";

// sansad.in's Lok Sabha home page, whose calendar lists each day's papers.
const SANSAD_PAPERS = "https://sansad.in/ls";

export default async function SittingPage({ params }: PageProps<"/sittings/[date]">) {
  const m = getMessages();
  const sitting = await findSitting((await params).date);
  if (!sitting) notFound();

  const period = sitting.sitting_period;
  const papers = sitting.papers;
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

      <h2 className="section-title">{m.papers.title}</h2>
      {papers.source ? (
        <PaperButtons papers={papers} waiting />
      ) : (
        <p className="sub">
          <Formatted
            message={m.papers.notCollected}
            values={{ calendar: <a href={SANSAD_PAPERS}>{m.papers.calendar}</a> }}
          />
        </p>
      )}
      {papers.debates_source && (
        <>
          <h2 className="section-title">{m.papers.debatesTitle}</h2>
          {papers.debates.length || papers.full_day_debate ? (
            <DebateHours papers={papers} usualHours={false} />
          ) : (
            <p className="sub">
              {format(m.papers.noDebates, { time: formatIstTime(papers.debates_source.fetched_at) })}
            </p>
          )}
        </>
      )}
      <PaperSources papers={papers} />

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
