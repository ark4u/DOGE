// Bills: every Bill introduced in the 18th Lok Sabha, and every Bill from the Rajya Sabha
// it has taken up, newest first, Government Bills before Private Member's Bills.
import type { Metadata } from "next";
import { getBills } from "@/lib/api";
import { getMessages } from "@/lib/messages";
import { BillList, BillSources } from "../BillList";

const m = getMessages();

export const metadata: Metadata = { title: m.bills.title };

export default async function BillsPage() {
  const { bills, sources } = await getBills();
  const government = bills.filter((bill) => bill.kind === "government");
  const privateMembers = bills.filter((bill) => bill.kind === "private_member");
  return (
    <>
      <h1 className="title">{m.bills.title}</h1>
      <p className="sub">{m.bills.intro}</p>
      {sources.length > 0 ? (
        <>
          <BillList title={m.bills.government} bills={government} />
          <BillList title={m.bills.privateMembers} bills={privateMembers} />
          <BillSources sources={sources} />
        </>
      ) : (
        <p className="sub">{m.bills.notLoaded}</p>
      )}
    </>
  );
}
