// Today: the first sliver of the Today page (#11 adds the rest). Each section is a
// citizen's question answered in plain words (the design chosen on #11).
import { getToday } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { format, getMessages } from "@/lib/messages";
import { SourceLine } from "./SourceLine";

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

  const next = today.next_sitting_day;
  return (
    <>
      <p className="question">{m.today.question}</p>
      <p className="answer">{today.is_sitting_day ? m.today.yes : m.today.no}</p>
      <p className="sub">{format(m.today.calendarNote, { date: formatDate(today.date) })}</p>

      <p className="question">{m.today.nextQuestion}</p>
      {next ? (
        <>
          <p className="answer next">{formatDate(next.date)}</p>
          <p className="sub">{format(m.today.session, { session: next.session })}</p>
        </>
      ) : (
        <p className="sub">{m.today.noneScheduled}</p>
      )}

      <SourceLine source={today.source} fetchedAt={m.source.fetchedAt} />
    </>
  );
}
