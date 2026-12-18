// A Member's page. This is its register entry (the design chosen on #4, prototype
// variant D): the credited official photo, the name and Constituency, then Party "as of",
// Lok Sabhas and the official profile, then the Offices they hold or held this term and
// a link to their Person page, and the Private Member's Bills they introduced. Later
// tickets add the rest of the Record.
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { findMember } from "@/lib/api";
import { formatShortDate } from "@/lib/dates";
import { format, getMessages, list, ordinal } from "@/lib/messages";
import { BillList } from "../../BillList";
import { Formatted } from "../../Formatted";
import { Offices } from "../../Offices";
import { Photo } from "../../Photo";
import { SourceNote } from "../../SourceNote";

const m = getMessages();

export async function generateMetadata(props: PageProps<"/members/[member]">): Promise<Metadata> {
  const member = await findMember((await props.params).member);
  if (!member) return { title: m.notFound.title };
  return { title: format(m.member.title, { name: member.name, constituency: member.constituency.name }) };
}

export default async function MemberPage(props: PageProps<"/members/[member]">) {
  const member = await findMember((await props.params).member);
  if (!member) notFound();

  const { constituency, party, photo } = member;
  return (
    <>
      <div className="entry">
        <Photo photoKey={String(member.mpsno)} name={member.name} photo={photo} />
        <div>
          <h1 className="title">{member.name}</h1>
          <p className="mp-for">
            <Formatted
              message={member.sitting ? m.constituency.mpFor : m.constituency.formerMpFor}
              values={{
                constituency: constituency.name,
                state: <Link href={`/states/${constituency.state_slug}`}>{constituency.state}</Link>,
              }}
            />
          </p>
          {!member.sitting && <p className="note">{m.member.notSitting}</p>}
          <dl>
            <dt>{m.member.party}</dt>
            <dd>
              {format(m.member.partyName, { name: party.name, short_name: party.short_name })}
              <span className="note">
                {format(m.member.partyAsOf, {
                  date: formatShortDate(party.as_of),
                  since: formatShortDate(party.recorded_since),
                })}
              </span>
            </dd>
            <dt>{m.member.lokSabhas}</dt>
            <dd>{list(member.lok_sabhas.map(ordinal))}</dd>
            <dt>{m.member.contact}</dt>
            <dd>
              <a href={member.profile_url}>{m.member.profile}</a>
            </dd>
          </dl>
        </div>
      </div>
      {member.offices.length > 0 && <Offices offices={member.offices} />}
      {member.private_members_bills.length > 0 && (
        <>
          <h2 className="section-title">{m.member.privateMembersBills}</h2>
          <BillList bills={member.private_members_bills} />
        </>
      )}
      <p className="more">
        <Link href={`/people/${member.person_slug}`}>{m.member.person}</Link>
      </p>
      <SourceNote source={member.source} fetchedAt={m.source.membersFetchedAt} />
      {member.private_members_bills.length > 0 && member.bills_source && (
        <SourceNote source={member.bills_source} fetchedAt={m.source.billsFetchedAt} />
      )}
    </>
  );
}
