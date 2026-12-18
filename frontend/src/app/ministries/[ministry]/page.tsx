// A Ministry's page: the Ministers who answer for it today, most senior first, each since
// the date the official record gives, and its Government Bills.
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { findMinistry } from "@/lib/api";
import { format, getMessages } from "@/lib/messages";
import { officePeriod, officeTitle } from "@/lib/offices";
import { BillList } from "../../BillList";
import { SourceNote } from "../../SourceNote";

const m = getMessages();

export async function generateMetadata(props: PageProps<"/ministries/[ministry]">): Promise<Metadata> {
  const ministry = await findMinistry((await props.params).ministry);
  return { title: ministry ? ministry.name : m.notFound.title };
}

export default async function MinistryPage(props: PageProps<"/ministries/[ministry]">) {
  const ministry = await findMinistry((await props.params).ministry);
  if (!ministry) notFound();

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
      {ministry.bills.length > 0 && (
        <>
          <h2 className="section-title">{m.ministry.bills}</h2>
          <BillList bills={ministry.bills} />
        </>
      )}
      {ministry.source && <SourceNote source={ministry.source} fetchedAt={m.source.councilFetchedAt} />}
      {ministry.bills.length > 0 && ministry.bills_source && (
        <SourceNote source={ministry.bills_source} fetchedAt={m.source.billsFetchedAt} />
      )}
    </>
  );
}
