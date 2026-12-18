// Today: whether the Lok Sabha sits today, in one of four states, and what is published for
// it. Each section is a citizen's question answered in plain words (the layout decided on
// #11). Nothing here says the House is sitting at this moment: the calendar cannot tell.
import Link from "next/link";
import type { Today } from "@/lib/api";
import { getToday } from "@/lib/api";
import { formatDate, formatIstTime, formatRange } from "@/lib/dates";
import { format, getMessages, plural } from "@/lib/messages";
import { DebateHours, PaperButtons, PaperSources } from "./DayPapers";
import { SansadTv } from "./SansadTv";
import { SourceNote } from "./SourceNote";

export default async function TodayPage() {
  const m = getMessages();
  const today = await getToday();

  if (!today.source) {
    return (
      <>
        <p className="question">{m.today.question}</p>
        <p className="sub">{m.today.notLoaded}</p>
      </>
    );
  }

  return (
    <>
      <p className="question">{m.today.question}</p>
      <p className={today.state === "sitting_day" ? "answer yes" : "answer"}>
        {format(m.today.answers[today.state], { session: today.session ?? "" })}
      </p>
      <DayLine today={today} />
      <p className="sub">{m.today.calendarNote}</p>

      {today.state === "sitting_day" ? <SittingDay today={today} /> : <NextSitting today={today} />}

      <SourceNote source={today.source} />
      {today.papers && <PaperSources papers={today.papers} />}
      {today.state !== "sitting_day" && today.next_sitting && <PaperSources papers={today.next_sitting.papers} />}
      {today.live_video && <SourceNote source={today.live_video.source} fetchedAt={m.source.videoFetchedAt} />}
    </>
  );
}

/** The date, and where it falls: its Session and Sitting day number, its Sitting period, or its Recess. */
function DayLine({ today }: { today: Today }) {
  const m = getMessages();
  const session = today.session && (
    <Link href={`/sessions/${today.session}`}>{format(m.session.name, { session: today.session })}</Link>
  );
  const period = today.sitting_period;
  const recess = today.recess;
  return (
    <>
      <p className="sub">
        {formatDate(today.date)}
        {session && <> · {session}</>}
        {today.sitting_day && <> · {format(m.today.sittingDay, today.sitting_day)}</>}
      </p>
      {period && today.state === "no_sitting" && (
        <p className="sub">
          {format(m.today.period, { number: period.number, range: formatRange(period.first_date, period.last_date) })}
        </p>
      )}
      {recess && (
        <p className="sub">
          {format(m.today.recess, {
            range: formatRange(recess.first_date, recess.last_date),
            before: recess.after_sitting_period,
            after: recess.after_sitting_period + 1,
          })}
        </p>
      )}
    </>
  );
}

/** A Sitting day: the live video, the day's papers, and its uncorrected debates so far. */
function SittingDay({ today }: { today: Today }) {
  const m = getMessages();
  const papers = today.papers;
  return (
    <>
      {today.live_video && (
        <>
          <SansadTv url={today.live_video.url} label={m.today.watch} title={m.today.watchTitle} />
          <p className="note">{m.today.watchNote}</p>
        </>
      )}

      <p className="question">{m.today.plannedQuestion}</p>
      {papers?.source ? (
        <PaperButtons papers={papers} waiting label={m.today.plannedQuestion} />
      ) : (
        <p className="sub">{m.today.notChecked}</p>
      )}

      {/* #12 adds "What will Ministers be asked?" here. */}

      <p className="question">{m.today.saidQuestion}</p>
      {papers?.uncorrected_debates_source ? (
        <>
          <DebateHours papers={papers} usualHours label={m.today.saidQuestion} />
          <p className="note">{m.today.saidNote}</p>
        </>
      ) : (
        <p className="sub">{m.papers.debatesNotChecked}</p>
      )}

      {/* #12 adds "Did any Bill move today?" here. */}
    </>
  );
}

/** Any other day: the next Sitting, or outside a Session the next Session, and what is
 * published for it so far. */
function NextSitting({ today }: { today: Today }) {
  const m = getMessages();
  const next = today.next_sitting;
  const nextSession = today.next_session;
  const away = next && plural(m.today.daysAway, next.days_away);
  return (
    <>
      <p className="question">{m.today.nextQuestion}</p>
      {next && nextSession ? (
        <>
          <p className="answer next">
            {format(m.today.nextSession, {
              session: nextSession.session,
              range: formatRange(nextSession.first_date, nextSession.last_date),
            })}
          </p>
          <p className="sub">{format(m.today.firstSitting, { date: formatDate(next.date), away: away ?? "" })}</p>
        </>
      ) : next ? (
        <>
          <p className="answer next">{formatDate(next.date)}</p>
          <p className="sub">{away}</p>
        </>
      ) : (
        <p className="sub">{m.today.noneAnnounced}</p>
      )}

      {next && (
        <>
          <p className="question">{m.today.knownQuestion}</p>
          {!next.papers.source ? (
            <p className="sub">{m.today.notChecked}</p>
          ) : next.papers.papers.length ? (
            <PaperButtons papers={next.papers} waiting={false} label={m.today.knownQuestion} />
          ) : (
            <p className="sub">{format(m.today.nothingYet, { time: formatIstTime(next.papers.source.fetched_at) })}</p>
          )}
        </>
      )}
    </>
  );
}
