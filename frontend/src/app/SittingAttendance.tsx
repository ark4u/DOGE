// A Sitting's attendance list: how many Members signed the register, did not sign, or
// were not required to sign, then every Member under their code, in the order of the
// register's legend. Each code's list folds away, so the page stays short on a phone.
import Link from "next/link";
import { attendanceCodes, type SittingAttendance as DayAttendance } from "@/lib/api";
import { format, getMessages, plural } from "@/lib/messages";
import { SourceNote } from "./SourceNote";

const m = getMessages();

export function SittingAttendance({ attendance }: { attendance: DayAttendance }) {
  const members = (count: number) => plural(m.attendance.members, count);
  return (
    <section className="figure">
      <h2 className="section-title">{m.attendance.sittingTitle}</h2>
      <p>
        {format(m.attendance.sittingSummary, {
          signed: members(attendance.signed),
          notSigned: members(attendance.not_signed),
          notRequired: members(attendance.not_required),
        })}
      </p>
      {attendanceCodes.map((code) => {
        const entries = attendance.entries.filter((e) => e.code === code);
        if (entries.length === 0) return null;
        return (
          <details key={code} className="register">
            <summary>
              {m.attendance.codes[code]} <span className="code">{code}</span> · {entries.length}
            </summary>
            <ul className="list">
              {entries.map((e) => (
                <li key={e.slug}>
                  <Link href={`/members/${e.slug}`}>{e.name}</Link>
                  <small>{e.constituency}</small>
                </li>
              ))}
            </ul>
          </details>
        );
      })}
      <SourceNote source={attendance.source} fetchedAt={m.attendance.dayFetchedAt} />
    </section>
  );
}
