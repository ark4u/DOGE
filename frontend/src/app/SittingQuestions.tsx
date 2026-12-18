// The Questions answered at a Sitting: how many, starred and unstarred, then each type's
// Questions in number order, folded until opened, with their Ministries and askers.
import type { QuestionCounts, SittingQuestions as DayQuestions } from "@/lib/api";
import { formatShortDate } from "@/lib/dates";
import { format, formatWhole, getMessages, pluralCount } from "@/lib/messages";
import { QuestionList } from "./QuestionList";
import { SourceNote } from "./SourceNote";

const m = getMessages();

/** "250 Questions answered: 20 starred and 230 unstarred." for a Sitting or a Session. */
export function AnsweredCounts({ counts }: { counts: QuestionCounts }) {
  return (
    <p>
      {format(m.questions.answered, {
        questions: pluralCount(m.questions.count, counts.answered),
        split: format(m.questions.split, {
          starred: formatWhole(counts.starred),
          unstarred: formatWhole(counts.unstarred),
        }),
      })}
    </p>
  );
}

export function SittingQuestions({ date, questions }: { date: string; questions: DayQuestions }) {
  const starred = questions.questions.filter((q) => q.type === "STARRED");
  const unstarred = questions.questions.filter((q) => q.type === "UNSTARRED");
  return (
    <section className="figure">
      <h2 className="section-title">{m.questions.sittingTitle}</h2>
      {questions.answered > 0 ? (
        <AnsweredCounts counts={questions} />
      ) : (
        <p className="note">
          {date > questions.data_up_to ? m.questions.sittingNotPublished : m.questions.sittingNone}
        </p>
      )}
      {starred.length > 0 && (
        <details className="register">
          <summary>{format(m.questions.starredList, { count: formatWhole(starred.length) })}</summary>
          <QuestionList questions={starred} date={false} />
        </details>
      )}
      {unstarred.length > 0 && (
        <details className="register">
          <summary>{format(m.questions.unstarredList, { count: formatWhole(unstarred.length) })}</summary>
          <QuestionList questions={unstarred} date={false} />
        </details>
      )}
      <p className="data-up-to">{format(m.questions.dataUpTo, { date: formatShortDate(questions.data_up_to) })}</p>
      <SourceNote source={questions.source} fetchedAt={m.questions.fetchedAt} />
    </section>
  );
}
