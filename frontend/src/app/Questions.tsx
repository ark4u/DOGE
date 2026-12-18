// A Member's Questions: how many they asked, starred and unstarred, a joint Question
// counting for every MP named on it, over the Sittings of their own time in the House at
// which Questions were answered, beside the House average for as many Sittings, with its
// own "data up to" date and its source. While they hold an Office whose holders ask no
// Questions (a Minister), the figure is "not applicable while <Office>", never zero; with no
// Sitting of their time at which Questions were answered, or none published yet, it says
// so. Then every Question they are named on, folded until opened.
import type { MemberQuestions, TimeInHouse } from "@/lib/api";
import { formatRange, formatShortDate } from "@/lib/dates";
import { format, formatWhole, getMessages, list, pluralCount } from "@/lib/messages";
import { notApplicable, officeTitle } from "@/lib/offices";
import { QuestionList } from "./QuestionList";
import { SourceNote } from "./SourceNote";

const m = getMessages();

export function Questions({
  questions,
  time,
  memberSlug,
}: {
  questions: MemberQuestions;
  time: TimeInHouse;
  memberSlug: string;
}) {
  const sittings = (count: number) => pluralCount(m.questions.sittings, count);
  const count = (n: number) => pluralCount(m.questions.count, n);
  const explained = questions.not_applicable.flatMap((n) => (n.office ? [{ ...n, office: n.office }] : []));
  const unexplained = questions.not_applicable.filter((n) => n.office === null);
  const leftOut = questions.not_applicable.reduce((total, n) => total + n.sittings, 0);
  const average = questions.house_average;
  const applies = questions.sittings > 0;
  // No Sitting of their time had Questions answered, or none published yet: no Office is why.
  const noneAnswered = !applies && questions.not_applicable.length === 0;
  const range = formatRange(time.first_sitting, time.last_sitting);

  return (
    <section className="figure">
      <h2 className="section-title">{m.questions.title}</h2>
      {applies ? (
        <p className="headline">
          {format(m.questions.asked, { questions: count(questions.asked) })}
          <span className="note">
            {format(m.questions.split, {
              starred: formatWhole(questions.starred),
              unstarred: formatWhole(questions.unstarred),
            })}
          </span>
        </p>
      ) : noneAnswered ? (
        <p className="headline">
          {format(questions.data_up_to < time.first_sitting ? m.questions.noneAnsweredYet : m.questions.noneAnswered, {
            range,
          })}
        </p>
      ) : (
        <>
          {/* The figure applies on none of their Sittings: say why, never zero. */}
          <p className="headline">
            {explained.length > 0
              ? list(explained.map((n) => notApplicable(n.office)))
              : format(m.questions.allLeftOut, { sittings: sittings(leftOut) })}
          </p>
          {explained.length > 0 && (
            <p className="note">{format(m.questions.allLeftOut, { sittings: sittings(leftOut) })}</p>
          )}
        </>
      )}
      {applies && questions.joint > 0 && (
        <p className="note">{format(m.questions.joint, { joint: formatWhole(questions.joint) })}</p>
      )}
      {average && (
        <p>
          {format(m.questions.houseAverage, {
            asked: formatWhole(average.asked),
            starred: formatWhole(average.starred),
            unstarred: formatWhole(average.unstarred),
            members: formatWhole(average.members),
          })}
        </p>
      )}
      {applies &&
        [
          ...explained.map((n) =>
            format(m.questions.leftOutWhile, { sittings: sittings(n.sittings), office: officeTitle(n.office) }),
          ),
          ...unexplained.map((n) => format(m.questions.leftOut, { sittings: sittings(n.sittings) })),
        ].map((text, i) => (
          <p key={i} className="note">
            {text}
          </p>
        ))}
      {applies && (
        <p className="note">
          {format(m.questions.measuredOver, {
            sittings: sittings(questions.sittings),
            range,
          })}
        </p>
      )}
      <p className="note">{m.questions.types}</p>
      <p className="data-up-to">{format(m.questions.dataUpTo, { date: formatShortDate(questions.data_up_to) })}</p>
      <SourceNote source={questions.source} fetchedAt={m.questions.memberFetchedAt} />
      {questions.questions.length > 0 && (
        <details className="register">
          <summary>{format(m.questions.all, { questions: count(questions.questions.length) })}</summary>
          <QuestionList questions={questions.questions} asker={memberSlug} />
        </details>
      )}
    </section>
  );
}
