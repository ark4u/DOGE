// A Question: its subject, every MP who asked it, its Ministry, its type and the day it was
// answered, and links to the official question and answer in English and Hindi. The
// subject is shown; the question and answer are linked, never reproduced (ADR 0004).
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { findQuestion } from "@/lib/api";
import { formatDate, formatShortDate } from "@/lib/dates";
import { format, getMessages, list } from "@/lib/messages";
import { SourceNote } from "../../SourceNote";

const m = getMessages();

export async function generateMetadata(props: PageProps<"/questions/[question]">): Promise<Metadata> {
  const question = await findQuestion((await props.params).question);
  return { title: question ? question.subject : m.notFound.title };
}

export default async function QuestionPage(props: PageProps<"/questions/[question]">) {
  const question = await findQuestion((await props.params).question);
  if (!question) notFound();

  const type = m.question.types[question.type];
  const printed = question.askers_as_given;
  return (
    <>
      <p className="back">
        {question.at_sitting ? (
          <Link href={`/sittings/${question.answer_date}`}>
            {format(m.question.back, { date: formatShortDate(question.answer_date) })}
          </Link>
        ) : (
          <Link href={`/sessions/${question.session}`}>
            {format(m.question.backToSession, { session: question.session })}
          </Link>
        )}
      </p>
      <h1 className="title">{question.subject}</h1>
      <p className="sub">
        {format(m.question.title, { type, number: question.number })} ·{" "}
        <Link href={`/sessions/${question.session}`}>{format(m.question.session, { session: question.session })}</Link>
      </p>
      <dl className="facts">
        <dt>{m.question.askedBy}</dt>
        <dd>
          <ul>
            {question.askers.map((asker) => (
              <li key={asker.slug}>
                <Link href={`/members/${asker.slug}`}>{asker.name}</Link>
              </li>
            ))}
          </ul>
          {question.askers.length > 1 && <span className="note">{m.question.joint}</span>}
          {printed.length === 0 ? (
            <span className="note">{m.question.noNames}</span>
          ) : (
            printed.length !== question.askers.length && (
              <span className="note">{format(m.question.notMatched, { names: list(printed) })}</span>
            )
          )}
        </dd>
        <dt>{m.question.ministry}</dt>
        <dd>
          {question.ministry ? (
            <Link href={`/ministries/${question.ministry.slug}`}>{question.ministry.name}</Link>
          ) : (
            question.ministry_as_given
          )}
        </dd>
        <dt>{m.question.answered}</dt>
        <dd>
          {question.at_sitting ? (
            <Link href={`/sittings/${question.answer_date}`}>{formatDate(question.answer_date)}</Link>
          ) : (
            <>
              {formatDate(question.answer_date)}
              <span className="note">{m.question.notASitting}</span>
            </>
          )}
        </dd>
        <dt>{m.question.type}</dt>
        <dd>{m.question.typeNotes[question.type]}</dd>
        <dt>{m.question.official}</dt>
        <dd>
          {question.pdf_url || question.pdf_url_hindi ? (
            <ul>
              {question.pdf_url && (
                <li>
                  <a href={question.pdf_url}>{m.question.english}</a>
                </li>
              )}
              {question.pdf_url_hindi && (
                <li>
                  <a href={question.pdf_url_hindi} hrefLang="hi">
                    {m.question.hindi}
                  </a>
                </li>
              )}
            </ul>
          ) : (
            m.question.noLinks
          )}
          <span className="note">{m.question.linksNote}</span>
        </dd>
      </dl>
      <SourceNote source={question.source} fetchedAt={m.question.fetchedAt} />
    </>
  );
}
