// Bills: every Bill introduced in the 18th Lok Sabha, and every Bill from the Rajya Sabha
// it has taken up, newest first, Government Bills before Private Member's Bills.
import type { Metadata } from "next";
import { getBills } from "@/lib/api";
import { getMessages } from "@/lib/messages";
import { BillList } from "../BillList";
import { SourceNote } from "../SourceNote";

const m = getMessages();

export const metadata: Metadata = { title: m.bills.title };

export default async function BillsPage() {
  const { bills, source } = await getBills();
  const government = bills.filter((bill) => bill.kind === "government");
  const privateMembers = bills.filter((bill) => bill.kind === "private_member");
  return (
    <>
      <h1 className="title">{m.bills.title}</h1>
      <p className="sub">{m.bills.intro}</p>
      {source ? (
        <>
          <h2 className="section-title">{m.bills.government}</h2>
          <BillList bills={government} />
          <h2 className="section-title">{m.bills.privateMembers}</h2>
          <BillList bills={privateMembers} />
          <SourceNote source={source} fetchedAt={m.source.billsFetchedAt} />
        </>
      ) : (
        <p className="sub">{m.bills.notLoaded}</p>
      )}
    </>
  );
}
