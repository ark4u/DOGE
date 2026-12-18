// A list of Bills under its title, each a link to its page with its number, kind and
// status, and the notes crediting the Bills lists it comes from. `detail` replaces the
// line with its introduction date and status, as on a Sitting's page, where it says what
// the Bill did that day.
import Link from "next/link";
import type { ReactNode } from "react";
import type { BillBrief, Source } from "@/lib/api";
import { billNumber, billStatus } from "@/lib/bills";
import { formatShortDate } from "@/lib/dates";
import { format, getMessages } from "@/lib/messages";
import { SourceNote } from "./SourceNote";

const m = getMessages();

/** With no Bills, only the title shows, as for a Session in which none passed. */
export function BillList({
  title,
  bills,
  detail,
}: {
  title: string;
  bills: BillBrief[];
  detail?: (bill: BillBrief) => ReactNode;
}) {
  return (
    <>
      <h2 className="section-title">{title}</h2>
      {bills.length > 0 && <Rows bills={bills} detail={detail} />}
    </>
  );
}

function Rows({ bills, detail }: { bills: BillBrief[]; detail?: (bill: BillBrief) => ReactNode }) {
  return (
    <ul className="rows bills">
      {bills.map((bill) => (
        <li key={bill.slug}>
          <Link href={`/bills/${bill.slug}`}>
            <span className="row-title">{bill.title}</span>
            <span className="row-sub">
              {billNumber(bill)} · {m.bill.kinds[bill.kind]}
            </span>
            <span className="row-sub">
              {detail
                ? detail(bill)
                : `${format(m.bill.introduced, { date: formatShortDate(bill.introduced_date) })} · ${billStatus(bill)}`}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** Credits each House's Bills list that a list of Bills comes from (ADR 0004). */
export function BillSources({ sources }: { sources: Source[] }) {
  return sources.map((source) => (
    <SourceNote key={source.url} source={source} fetchedAt={m.source.billsFetchedAt} />
  ));
}
