// A Sitting: its date, Session and Sitting period, and the Bills that moved that day in
// either House. Later tickets add its papers, Questions, debate items and Attendance.
import Link from "next/link";
import { notFound } from "next/navigation";
import { findSitting } from "@/lib/api";
import { stageTitle } from "@/lib/bills";
import { formatDate, formatRange } from "@/lib/dates";
import { format, getMessages, list } from "@/lib/messages";
import { BillList } from "../../BillList";
import { SourceNote } from "../../SourceNote";

export default async function SittingPage({ params }: PageProps<"/sittings/[date]">) {
  const m = getMessages();
  const sitting = await findSitting((await params).date);
  if (!sitting) notFound();

  const period = sitting.sitting_period;
  return (
    <>
      <p className="back">
        <Link href={`/sessions/${sitting.session}`}>{format(m.sitting.back, { session: sitting.session })}</Link>
      </p>
      <h1 className="title">{formatDate(sitting.date)}</h1>
      <p className="sub">{format(m.session.name, { session: sitting.session })}</p>
      {period && (
        <p className="sub">
          {format(m.sitting.period, {
            number: period.number,
            range: formatRange(period.first_date, period.last_date),
          })}
        </p>
      )}
      {sitting.bills.length > 0 && (
        <>
          <h2 className="section-title">{m.sitting.bills}</h2>
          <BillList
            bills={sitting.bills.map((moved) => moved.bill)}
            detail={(bill) =>
              list(sitting.bills.find((moved) => moved.bill.slug === bill.slug)?.stages.map(stageTitle) ?? [])
            }
          />
        </>
      )}
      {sitting.source && <SourceNote source={sitting.source} />}
      {sitting.debates_source && <SourceNote source={sitting.debates_source} fetchedAt={m.source.debatesFetchedAt} />}
      {sitting.bills.length > 0 && sitting.bills_source && (
        <SourceNote source={sitting.bills_source} fetchedAt={m.source.billsFetchedAt} />
      )}
    </>
  );
}
