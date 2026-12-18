// A Constituency: who held it over the 18th Lok Sabha and when, with its Vacancies. Each
// MP's dates are their first and last Sitting in the attendance lists; a Vacancy is a run
// of Sittings at which none of its MPs sat.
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
  // MPs and Vacancies in date order; an MP not yet in any attendance list comes last.
  const rows: Row[] = [
    ...found.members.map((member) => ({ first: member.time_in_house?.first_sitting ?? null, member })),
    ...found.vacancies.map((vacancy) => ({ first: vacancy.first_sitting, vacancy })),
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
          <span className="vacant">{m.constituency.vacant}</span>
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
                <small>
                  {row.vacancy.until
                    ? format(m.constituency.vacancyUntil, {
                        sittings: sittings(row.vacancy.sittings),
                        range: formatRange(row.vacancy.first_sitting, row.vacancy.last_sitting),
                        until: formatShortDate(row.vacancy.until),
                      })
                    : format(m.constituency.vacancyOpen, {
                        sittings: sittings(row.vacancy.sittings),
                        range: formatRange(row.vacancy.first_sitting, row.vacancy.last_sitting),
                      })}
                </small>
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
