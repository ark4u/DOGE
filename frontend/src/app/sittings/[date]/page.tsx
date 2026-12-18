// A Sitting: its date, Session and Sitting period, the Bills introduced in or passed by
// the Lok Sabha that day, its official papers and uncorrected debates (as Today listed
// them), its Attendance and the Questions answered that day. Later tickets add its
// debate items.
import Link from "next/link";
import { notFound } from "next/navigation";
import { findSitting } from "@/lib/api";
import { stageTitle } from "@/lib/bills";
import { formatDate, formatIstTime, formatRange } from "@/lib/dates";
import { format, getMessages, list } from "@/lib/messages";
import { BillList, BillSources } from "../../BillList";
import { DebateHours, PaperButtons, PaperSources } from "../../DayPapers";
import { Formatted } from "../../Formatted";
import { SittingAttendance } from "../../SittingAttendance";
import { SittingQuestions } from "../../SittingQuestions";
import { SourceNote } from "../../SourceNote";

export default async function SittingPage({ params }: PageProps<"/sittings/[date]">) {
  const m = getMessages();
  const sitting = await findSitting((await params).date);
  if (!sitting) notFound();

  const period = sitting.sitting_period;
  const papers = sitting.papers;
  const stagesToday = new Map(sitting.bills.map((moved) => [moved.bill.slug, moved.stages]));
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
      {sitting.bills.length > 0 && (
        <BillList
          title={m.sitting.bills}
          bills={sitting.bills.map((moved) => moved.bill)}
          detail={(bill) => list((stagesToday.get(bill.slug) ?? []).map(stageTitle))}
        />
      )}
      {sitting.source && <SourceNote source={sitting.source} />}
      {sitting.debates_source && <SourceNote source={sitting.debates_source} fetchedAt={m.source.debatesFetchedAt} />}
      {sitting.bills.length > 0 && <BillSources sources={sitting.bills_sources} />}

      <h2 className="section-title">{m.papers.title}</h2>
      {papers.source ? (
        <PaperButtons papers={papers} waiting label={m.papers.title} />
      ) : (
        <p className="sub">
          <Formatted
            message={m.papers.notCollected}
            values={{ calendar: <a href={papers.papers_page}>{m.papers.calendar}</a> }}
          />
        </p>
      )}
      {papers.uncorrected_debates_source && (
        <>
          <h2 className="section-title">{m.papers.debatesTitle}</h2>
          {papers.uncorrected_debates.length || papers.uncorrected_full_day ? (
            <DebateHours papers={papers} usualHours={false} label={m.papers.debatesTitle} />
          ) : (
            <p className="sub">
              {format(m.papers.noDebates, { time: formatIstTime(papers.uncorrected_debates_source.fetched_at) })}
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
      {sitting.questions ? (
        <SittingQuestions date={sitting.date} questions={sitting.questions} />
      ) : (
        <>
          <h2 className="section-title">{m.questions.sittingTitle}</h2>
          <p className="note">{m.questions.notLoadedYet}</p>
        </>
      )}
    </>
  );
}
