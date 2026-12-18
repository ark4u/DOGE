// A Constituency: who held it over the 18th Lok Sabha and when, with its Vacancies. Each
// MP's dates are their first and last Sitting in the attendance lists; a Vacancy runs from
// the day the seat fell vacant, as the former MP's position history gives it, or else from
// the first Sitting with no MP, until the next MP's first Sitting.
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { findConstituency, type ConstituencyMember, type Vacancy } from "@/lib/api";
import { formatRange, formatShortDate } from "@/lib/dates";
import { format, getMessages, plural } from "@/lib/messages";
import { ListSourceNotes } from "../../ConstituencyList";
import { Formatted } from "../../Formatted";
import { SourceNote } from "../../SourceNote";

const m = getMessages();

export async function generateMetadata(props: PageProps<"/constituencies/[constituency]">): Promise<Metadata> {
  const found = await findConstituency((await props.params).constituency);
  if (!found) return { title: m.notFound.title };
  return { title: format(m.constituency.page, { constituency: found.name, state: found.state }) };
}

type Row = { first: string | null; member?: ConstituencyMember; vacancy?: Vacancy };
// Sorts after every date: an MP not yet in any attendance list.
const NOT_YET_SAT = "9999-12-31";

export default async function ConstituencyPage(props: PageProps<"/constituencies/[constituency]">) {
  const found = await findConstituency((await props.params).constituency);
  if (!found) notFound();

  const sittings = (count: number) => plural(m.attendance.sittings, count);
  const describe = (vacancy: Vacancy) => {
    const date = formatShortDate(vacancy.since);
    const since = vacancy.since_source
      ? format(m.constituency.sinceVacated, { date })
      : format(m.constituency.sinceSitting, { date });
    const missed = vacancy.sittings
      ? format(m.constituency.missedSittings, { sittings: sittings(vacancy.sittings) })
      : m.constituency.noSittingMissed;
    return vacancy.until
      ? format(m.constituency.vacancyUntil, { since, until: formatShortDate(vacancy.until), missed })
      : format(m.constituency.vacancyOpen, { since, missed });
  };
  // The Vacancy that lasts now, if any: the page says since when.
  const open = found.member ? undefined : found.vacancies.find((vacancy) => vacancy.until === null);
  // MPs and Vacancies in date order; an MP not yet in any attendance list comes last.
  const rows: Row[] = [
    ...found.members.map((member) => ({ first: member.time_in_house?.first_sitting ?? null, member })),
    ...found.vacancies.map((vacancy) => ({ first: vacancy.since, vacancy })),
  ].sort((a, b) => (a.first ?? NOT_YET_SAT).localeCompare(b.first ?? NOT_YET_SAT));

  return (
    <>
      <p className="back">
        <Link href={`/states/${found.state_slug}`}>{found.state}</Link>
      </p>
      <h1 className="title">{found.name}</h1>
      <p className="sub">
        {found.member ? (
          <Formatted
            message={m.constituency.held}
            values={{ name: <Link href={`/members/${found.member.slug}`}>{found.member.name}</Link> }}
          />
        ) : (
          <span className="vacant">
            {open ? format(m.constituency.vacantSince, { date: formatShortDate(open.since) }) : m.constituency.vacant}
          </span>
        )}
      </p>

      <h2 className="section-title">{m.constituency.members}</h2>
      <ul className="list constituencies tenures">
        {rows.map((row, i) =>
          row.member ? (
            <li key={row.member.slug}>
              <Link className="lead" href={`/members/${row.member.slug}`}>
                {row.member.name}
              </Link>
              <small>
                {row.member.time_in_house
                  ? format(m.constituency.memberDates, {
                      party: row.member.party.name,
                      range: formatRange(row.member.time_in_house.first_sitting, row.member.time_in_house.last_sitting),
                    })
                  : format(m.constituency.noDates, { party: row.member.party.name })}
                {!row.member.sitting && ` · ${m.constituency.former}`}
              </small>
            </li>
          ) : (
            row.vacancy && (
              <li key={`vacancy-${i}`}>
                <span className="lead vacant">{m.constituency.vacancy}</span>
                <small>{describe(row.vacancy)}</small>
                {row.vacancy.since_source && (
                  <SourceNote source={row.vacancy.since_source} fetchedAt={m.constituency.vacatedFetchedAt} />
                )}
              </li>
            )
          ),
        )}
      </ul>
      <p className="note">{m.constituency.datesNote}</p>
      {found.data_up_to && (
        <p className="data-up-to">{format(m.attendance.dataUpTo, { date: formatShortDate(found.data_up_to) })}</p>
      )}
      {found.sources && <ListSourceNotes sources={found.sources} />}
      {found.attendance_source && <SourceNote source={found.attendance_source} fetchedAt={m.attendance.fetchedAt} />}
    </>
  );
}
