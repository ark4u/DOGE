// A Person's page: everyone who is or was a Member, and every Minister. It gathers their
// Memberships of the Lok Sabha, their Offices and the Bills in their charge. A Minister who
// sits in the Rajya Sabha has a page too (name, credited photo, Offices, Government Bills)
// but no Membership, so no Record.
import type { Metadata } from "next";
import Link from "next/link";
import { notFound, permanentRedirect } from "next/navigation";
import { findPerson } from "@/lib/api";
import { format, getMessages, ordinal } from "@/lib/messages";
import { BillList } from "../../BillList";
import { Formatted } from "../../Formatted";
import { Offices } from "../../Offices";
import { Photo } from "../../Photo";
import { SourceNote } from "../../SourceNote";

const m = getMessages();

export async function generateMetadata(props: PageProps<"/people/[person]">): Promise<Metadata> {
  const person = await findPerson((await props.params).person);
  return { title: person ? person.name : m.notFound.title };
}

export default async function PersonPage(props: PageProps<"/people/[person]">) {
  const slug = (await props.params).person;
  const person = await findPerson(slug);
  if (!person) notFound();
  // The address starts with their number; the name after it follows any change of name.
  if (slug !== person.slug) permanentRedirect(`/people/${person.slug}`);

  const rajyaSabha = person.house === "RS";
  return (
    <>
      <div className="entry">
        <Photo photoKey={person.slug} name={person.name} photo={person.photo} />
        <div>
          <h1 className="title">{person.name}</h1>
          {rajyaSabha && <p className="mp-for">{m.person.rajyaSabha}</p>}
          <dl>
            <dt>{m.member.contact}</dt>
            <dd>
              <a href={person.profile_url}>{m.member.profile}</a>
            </dd>
          </dl>
        </div>
      </div>
      {rajyaSabha ? (
        <p className="sub">{m.person.noRecord}</p>
      ) : (
        person.memberships.length > 0 && (
          <>
            <h2 className="section-title">{m.person.memberships}</h2>
            <ul className="list">
              {person.memberships.map((membership) => (
                <li key={membership.slug}>
                  <Link className="lead" href={`/members/${membership.slug}`}>
                    {format(m.person.lokSabha, { lokSabha: ordinal(membership.lok_sabha) })}
                  </Link>
                  <small>
                    <Formatted
                      message={membership.sitting ? m.constituency.mpFor : m.constituency.formerMpFor}
                      values={{ constituency: membership.constituency.name, state: membership.constituency.state }}
                    />
                  </small>
                </li>
              ))}
            </ul>
          </>
        )
      )}
      {person.offices.length > 0 && <Offices offices={person.offices} />}
      {person.bills_in_charge.length > 0 && (
        <>
          <h2 className="section-title">{m.person.billsInCharge}</h2>
          <BillList bills={person.bills_in_charge} />
        </>
      )}
      {person.source && (
        <SourceNote
          source={person.source}
          fetchedAt={rajyaSabha ? m.source.councilFetchedAt : m.source.membersFetchedAt}
        />
      )}
      {person.bills_in_charge.length > 0 && person.bills_source && (
        <SourceNote source={person.bills_source} fetchedAt={m.source.billsFetchedAt} />
      )}
    </>
  );
}
