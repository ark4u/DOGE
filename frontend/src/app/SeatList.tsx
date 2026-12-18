// Constituencies, each with its sitting MP or marked vacant: two lines a row, so a
// row never has to squeeze two columns onto a phone. Search results lead with the MP;
// a state's list leads with the Constituency.
import Link from "next/link";
import type { Seat } from "@/lib/api";
import { format, getMessages } from "@/lib/messages";

export function SeatList({ seats, lead }: { seats: Seat[]; lead: "member" | "constituency" }) {
  const m = getMessages();
  return (
    <ul className="list seats">
      {seats.map(({ constituency, member }) => {
        const place = `${constituency.name}, ${constituency.state}`;
        const key = `${constituency.state_slug}/${constituency.name}`;
        if (!member) {
          return (
            <li key={key}>
              <span className="lead">{lead === "member" ? place : constituency.name}</span>
              <small className="vacant">{m.seat.vacant}</small>
            </li>
          );
        }
        const name = <Link href={`/members/${member.id}`}>{member.name}</Link>;
        return lead === "member" ? (
          <li key={key}>
            <span className="lead">{name}</span>
            <small>
              {format(m.seat.mpFor, { constituency: constituency.name, state: constituency.state })} ·{" "}
              {member.party.name}
            </small>
          </li>
        ) : (
          <li key={key}>
            <span className="lead">{constituency.name}</span>
            <small>
              {name} · {member.party.name}
            </small>
          </li>
        );
      })}
    </ul>
  );
}
