// A Member's Attendance: "signed the register on X of Y Sittings" over their own time in
// the House, beside the House average, with its own "data up to" date and its source. The
// register's own codes decide it: Sittings marked "not required" are left out of both
// numbers, and a Member with none left is "not applicable while <Office>", never zero.
import type { MemberAttendance, TimeInHouse } from "@/lib/api";
import { formatRange, formatShortDate } from "@/lib/dates";
import { format, getMessages, list, plural } from "@/lib/messages";
import { notApplicable, officeTitle } from "@/lib/offices";
import { SourceNote } from "./SourceNote";

const m = getMessages();
const percent = new Intl.NumberFormat(m.locale, { style: "percent", maximumFractionDigits: 0 });

export function Attendance({ attendance, time }: { attendance: MemberAttendance; time: TimeInHouse }) {
  const sittings = (count: number) => plural(m.attendance.sittings, count);
  const explained = attendance.not_required.flatMap((n) => (n.office ? [{ ...n, office: n.office }] : []));
  const unexplained = attendance.not_required.filter((n) => n.office === null);
  const notRequired = attendance.not_required.reduce((total, n) => total + n.sittings, 0);
  const average = attendance.house_average;

  return (
    <section className="figure">
      <h2 className="section-title">{m.attendance.title}</h2>
      {attendance.sittings > 0 ? (
        <p className="headline">
          {format(m.attendance.signed, { signed: attendance.signed, sittings: sittings(attendance.sittings) })}
          <span className="note">
            {format(m.attendance.share, { share: percent.format(attendance.signed / attendance.sittings) })}
          </span>
        </p>
      ) : (
        <>
          {/* The figure applies on none of their Sittings: say why, never zero. */}
          <p className="headline">
            {explained.length > 0
              ? list(explained.map((n) => notApplicable(n.office)))
              : format(m.attendance.allNotRequired, { sittings: sittings(notRequired) })}
          </p>
          {explained.length > 0 && (
            <p className="note">{format(m.attendance.allNotRequired, { sittings: sittings(notRequired) })}</p>
          )}
        </>
      )}
      {average && (
        <p>
          {format(m.attendance.houseAverage, { share: percent.format(average.share), members: average.members })}
        </p>
      )}
      {attendance.sittings > 0 &&
        explained.map((n, i) => (
          <p key={i} className="note">
            {format(m.attendance.notRequiredWhile, { sittings: sittings(n.sittings), office: officeTitle(n.office) })}
          </p>
        ))}
      {attendance.sittings > 0 &&
        unexplained.map((n, i) => (
          <p key={i} className="note">
            {format(m.attendance.notRequired, { sittings: sittings(n.sittings) })}
          </p>
        ))}
      <p className="note">
        {format(m.attendance.timeInHouse, { range: formatRange(time.first_sitting, time.last_sitting) })}
      </p>
      <p className="note">{m.attendance.measures}</p>
      <p className="data-up-to">{format(m.attendance.dataUpTo, { date: formatShortDate(attendance.data_up_to) })}</p>
      <SourceNote source={attendance.source} fetchedAt={m.attendance.fetchedAt} />
    </section>
  );
}
