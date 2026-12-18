// A Ministry's page: the Ministers who answer for it today, most senior first, each since
// the date the official record gives, and its Government Bills; then the Questions put to
// it and answered, counted by Session, with one Session's listed: the latest, or the one
// chosen.
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { findMinistry } from "@/lib/api";
import { formatShortDate } from "@/lib/dates";
import { format, getMessages, pluralCount } from "@/lib/messages";
import { officePeriod, officeTitle } from "@/lib/offices";
import { BillList, BillSources } from "../../BillList";
import { QuestionList } from "../../QuestionList";
import { SourceNote } from "../../SourceNote";

const m = getMessages();

export async function generateMetadata(props: PageProps<"/ministries/[ministry]">): Promise<Metadata> {
  const ministry = await findMinistry((await props.params).ministry);
  return { title: ministry ? ministry.name : m.notFound.title };
}

export default async function MinistryPage(props: PageProps<"/ministries/[ministry]">) {
  const { session } = await props.searchParams;
  const ministry = await findMinistry(
    (await props.params).ministry,
    typeof session === "string" && /^\d+$/.test(session) ? session : undefined,
  );
  if (!ministry) notFound();
  const questions = ministry.questions;
  const count = (n: number) => pluralCount(m.questions.count, n);

  return (
    <>
      <p className="back">
        <Link href="/ministries">{m.ministry.back}</Link>
      </p>
      <h1 className="title">{ministry.name}</h1>
      <h2 className="section-title">{m.ministry.ministers}</h2>
      {ministry.ministers.length > 0 ? (
        <ul className="list">
          {ministry.ministers.map((minister) => (
            <li key={minister.person.slug}>
              <Link className="lead" href={`/people/${minister.person.slug}`}>
                {minister.person.name}
              </Link>
              {officeTitle({ kind: "minister", level: minister.level })}
              <small>
                {officePeriod({ first_date: minister.first_date, last_date: null })} ·{" "}
                <a href={minister.source.url}>{format(m.source.link, { credit: minister.source.credit })}</a>
              </small>
            </li>
          ))}
        </ul>
      ) : (
        <p className="sub">{m.ministries.nobody}</p>
      )}
      {ministry.bills.length > 0 && <BillList title={m.ministry.bills} bills={ministry.bills} />}
      {ministry.source && <SourceNote source={ministry.source} fetchedAt={m.source.councilFetchedAt} />}
      {ministry.bills.length > 0 && <BillSources sources={ministry.bills_sources} />}

      <section className="figure">
        <h2 className="section-title">{m.questions.ministryTitle}</h2>
        {questions === null ? (
          <p className="note">{m.questions.notLoadedYet}</p>
        ) : questions.sessions.length === 0 ? (
          <p className="note">{m.questions.ministryNone}</p>
        ) : (
          <>
            <p className="note">{m.questions.ministryIntro}</p>
            <ul className="sessions-picked">
              {questions.sessions.map(({ session, answered }) => {
                const label = format(m.questions.ministrySession, { session, questions: count(answered) });
                return (
                  <li key={session}>
                    {session === questions.session ? (
                      <strong aria-current="page">{label}</strong>
                    ) : (
                      <Link href={`/ministries/${ministry.slug}?session=${session}`}>{label}</Link>
                    )}
                  </li>
                );
              })}
            </ul>
            {questions.session !== null && (
              <>
                <h3 className="listed">{format(m.questions.ministryListed, { session: questions.session })}</h3>
                <QuestionList questions={questions.questions} ministry={false} />
              </>
            )}
          </>
        )}
        {questions && (
          <>
            <p className="data-up-to">
              {format(m.questions.dataUpTo, { date: formatShortDate(questions.data_up_to) })}
            </p>
            <SourceNote source={questions.source} fetchedAt={m.questions.fetchedAt} />
          </>
        )}
      </section>
    </>
  );
}
