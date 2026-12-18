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
        const key = `${c.state_slug}/${c.name}`;
        if (!c.member) {
          return (
            <li key={key}>
              <span className="lead">{lead === "member" ? `${c.name}, ${c.state}` : c.name}</span>
              <small className="vacant">{m.constituency.vacant}</small>
            </li>
          );
        }
        const name = <Link href={`/members/${c.member.slug}`}>{c.member.name}</Link>;
        const mpFor = format(m.constituency.mpFor, { constituency: c.name, state: c.state });
        return (
          <li key={key}>
            <span className="lead">{lead === "member" ? name : c.name}</span>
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
