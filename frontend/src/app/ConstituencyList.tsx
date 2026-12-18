// Constituencies, each with its sitting MP or marked vacant: two lines a row, so a
// row never has to squeeze two columns onto a phone. Search results lead with the MP;
// a state's list leads with the Constituency.
import Link from "next/link";
import type { ConstituencyWithMember, ListSources } from "@/lib/api";
import { format, getMessages, plural } from "@/lib/messages";
import { Formatted } from "./Formatted";
import { SourceNote } from "./SourceNote";

type Props = { constituencies: ConstituencyWithMember[]; lead: "member" | "constituency" };

export function ConstituencyList({ constituencies, lead }: Props) {
  const m = getMessages();
  return (
    <ul className="list constituencies">
      {constituencies.map((c) => {
        const key = c.slug;
        const page = `/constituencies/${c.slug}`;
        if (!c.member) {
          return (
            <li key={key}>
              <Link className="lead" href={page}>
                {lead === "member" ? `${c.name}, ${c.state}` : c.name}
              </Link>
              <small className="vacant">{m.constituency.vacant}</small>
            </li>
          );
        }
        const name = <Link href={`/members/${c.member.slug}`}>{c.member.name}</Link>;
        const mpFor = (
          <Formatted
            message={m.constituency.mpFor}
            values={{ constituency: <Link href={page}>{c.name}</Link>, state: c.state }}
          />
        );
        return (
          <li key={key}>
            <span className="lead">
              {lead === "member" ? (
                name
              ) : (
                <Link href={page}>{c.name}</Link>
              )}
            </span>
            <small>
              <Formatted
                message={m.constituency.withParty}
                values={{ who: lead === "member" ? mpFor : name, party: c.member.party.name }}
              />
            </small>
          </li>
        );
      })}
    </ul>
  );
}

/** "42 Constituencies, 2 vacant" */
export function constituencyCount(total: number, vacant: number): string {
  const m = getMessages();
  const constituencies = plural(m.constituency.count, total);
  return vacant ? format(m.constituency.withVacant, { constituencies, vacant }) : constituencies;
}

/** The credits under a list of Constituencies: the Member list, and the vacancy list. */
export function ListSourceNotes({ sources }: { sources: ListSources }) {
  const m = getMessages();
  return (
    <>
      <SourceNote source={sources.members} fetchedAt={m.source.membersFetchedAt} />
      {sources.vacant_constituencies && (
        <SourceNote source={sources.vacant_constituencies} fetchedAt={m.source.vacanciesFetchedAt} />
      )}
    </>
  );
}
