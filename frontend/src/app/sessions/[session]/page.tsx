// A Session: its Sitting periods, the Recesses between them, its Sittings, the Bills the
// Lok Sabha passed during it, and how many Questions were answered in it.
import Link from "next/link";
import { notFound } from "next/navigation";
import { Fragment } from "react";
import { findSession } from "@/lib/api";
import { formatRange, formatShortDate, formatShortDay } from "@/lib/dates";
import { format, getMessages, list, plural } from "@/lib/messages";
import { BillList, BillSources } from "../../BillList";
import { AnsweredCounts } from "../../SittingQuestions";
import { SourceNote } from "../../SourceNote";


export default async function SessionPage({ params }: PageProps<"/sessions/[session]">) {
  const m = getMessages();
  const session = await findSession((await params).session);
  if (!session) notFound();

  const sittings = session.sitting_periods.reduce((total, period) => total + period.sittings.length, 0);
  return (
    <>
      <p className="back">
        <Link href="/sessions">{m.sessionPage.back}</Link>
      </p>
      <h1 className="title">{format(m.session.name, { session: session.session })}</h1>
      <p className="sub">{formatRange(session.first_date, session.last_date)}</p>
      <p className="sub">{plural(m.sessions.sittings, sittings)}</p>

      {session.sitting_periods.map((period) => {
        const recess = session.recesses.find((r) => r.after_sitting_period === period.number);
        return (
          <Fragment key={period.number}>
            <section className="period">
              <h2>
                {format(m.sessionPage.sittingPeriod, { number: period.number })}
                <span>{formatRange(period.first_date, period.last_date)}</span>
              </h2>
              <ul className="days">
                {period.sittings.map((date) => (
                  <li key={date}>
                    <Link href={`/sittings/${date}`}>{formatShortDay(date)}</Link>
                  </li>
                ))}
                {period.scheduled.map((date) => (
                  <li key={date} className="scheduled">
                    {formatShortDay(date)} <span>{m.sessionPage.scheduled}</span>
                  </li>
                ))}
              </ul>
            </section>
            {recess && (
              <p className="recess">
                {format(m.sessionPage.recess, { range: formatRange(recess.first_date, recess.last_date) })}
              </p>
            )}
          </Fragment>
        );
      })}

      {session.not_held.length > 0 && (
        <p className="not-held">
          {format(m.sessionPage.notHeld, {
            // Each day kept on one line: "Wed, 2 Dec".
            days: list(session.not_held.map((date) => formatShortDay(date).replaceAll(" ", "\u00a0"))),
          })}
        </p>
      )}

      {session.bills_sources.length > 0 && (
        <BillList title={plural(m.sessionPage.billsPassed, session.bills_passed.length)} bills={session.bills_passed} />
      )}

      {session.source && <SourceNote source={session.source} />}
      {session.debates_source && (
        <SourceNote source={session.debates_source} fetchedAt={m.source.debatesFetchedAt} />
      )}
      <BillSources sources={session.bills_sources} />

      <section className="figure">
        <h2 className="section-title">{m.questions.title}</h2>
        {session.questions ? (
          <>
            {session.questions.answered > 0 ? (
              <AnsweredCounts counts={session.questions} />
            ) : (
              <p className="note">
                {session.first_date > session.questions.data_up_to
                  ? m.questions.sessionNotPublished
                  : m.questions.sessionNone}
              </p>
            )}
            <p className="note">{m.questions.types}</p>
            <p className="data-up-to">
              {format(m.questions.dataUpTo, { date: formatShortDate(session.questions.data_up_to) })}
            </p>
            <SourceNote source={session.questions.source} fetchedAt={m.questions.fetchedAt} />
          </>
        ) : (
          <p className="note">{m.questions.notLoadedYet}</p>
        )}
      </section>
    </>
  );
}
