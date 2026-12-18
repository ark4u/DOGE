// A list of Questions: each one's subject, linked to its page, then its type and number,
// and what the list does not already say: its Ministry, its answer date, its askers. The
// subject is shown; the question and answer are linked from its page (ADR 0004).
import Link from "next/link";
import type { QuestionBrief } from "@/lib/api";
import { formatShortDate } from "@/lib/dates";
import { format, getMessages, list } from "@/lib/messages";

const m = getMessages();

export function QuestionList({
  questions,
  ministry = true,
  date = true,
  asker,
}: {
  questions: QuestionBrief[];
  ministry?: boolean;
  date?: boolean;
  /** On a Member's own list: their page, so that only the other askers are named. */
  asker?: string;
}) {
  return (
    <ul className="list questions">
      {questions.map((q) => {
        const others = q.askers.filter((a) => a.slug !== asker).map((a) => a.name);
        const details = [
          format(m.question.short, { type: m.question.types[q.type], number: q.number }),
          ...(ministry ? [q.ministry?.name ?? q.ministry_as_given] : []),
          ...(date ? [formatShortDate(q.answer_date)] : []),
        ];
        return (
          <li key={q.slug}>
            <Link className="lead" href={`/questions/${q.slug}`}>
              {q.subject}
            </Link>
            <small>{details.join(" · ")}</small>
            {others.length > 0 && (
              <small>{asker ? format(m.questions.with, { names: list(others) }) : list(others)}</small>
            )}
          </li>
        );
      })}
    </ul>
  );
}
