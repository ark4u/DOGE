// A Member's page. This is its register entry (the design chosen on #4, prototype
// variant D): the credited official photo, the name and Constituency, then Party "as of",
// Lok Sabhas and the official profile. Later tickets add Offices and the Record.
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { findMember } from "@/lib/api";
import { formatShortDate } from "@/lib/dates";
import { format, getMessages, list, ordinal } from "@/lib/messages";
import { Formatted } from "../../Formatted";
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
        <figure className="photo">
          {photo ? (
            // Our own small copy of the official photo (ADR 0004); no resizing is needed.
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={`/photos/${member.mpsno}`}
              alt={format(m.member.photoAlt, { name: member.name })}
              width={76}
              height={94}
            />
          ) : (
            <div className="none">{m.member.noPhoto}</div>
          )}
          {photo && (
            <figcaption>
              <Formatted message={m.member.photoCredit} values={{ credit: <a href={photo.url}>{photo.credit}</a> }} />
            </figcaption>
          )}
        </figure>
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
      <SourceNote source={member.source} fetchedAt={m.source.membersFetchedAt} />
    </>
  );
}
