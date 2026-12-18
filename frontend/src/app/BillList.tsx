// A list of Bills, each a link to its page with its number, kind and status. `detail`
// replaces the line with its introduction date and status, as on a Sitting's page, where
// it says what the Bill did that day.
import Link from "next/link";
import type { ReactNode } from "react";
import type { BillBrief } from "@/lib/api";
import { billNumber, billStatus } from "@/lib/bills";
import { formatShortDate } from "@/lib/dates";
import { format, getMessages } from "@/lib/messages";

const m = getMessages();

export function BillList({ bills, detail }: { bills: BillBrief[]; detail?: (bill: BillBrief) => ReactNode }) {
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
