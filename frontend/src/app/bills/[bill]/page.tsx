// A Bill's page: its number, kind, status and Ministry; the Minister in charge of a
// Government Bill or the Member in charge of a Private Member's Bill, linked when their
// name matches one Person; its stages in both Houses, each with its own date; and links
// to its official texts on sansad.in, which DOGE does not copy (ADR 0004).
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { Bill, InCharge } from "@/lib/api";
import { findBill } from "@/lib/api";
import { billNumber, billStatus, stageDate, stageTitle } from "@/lib/bills";
import { format, getMessages } from "@/lib/messages";
import { SourceNote } from "../../SourceNote";

const m = getMessages();

export async function generateMetadata(props: PageProps<"/bills/[bill]">): Promise<Metadata> {
  const bill = await findBill((await props.params).bill);
  return { title: bill ? bill.title : m.notFound.title };
}

/** "Assented · Act 23 of 2026" */
function statusLabel(bill: Bill): string {
  const status = billStatus(bill);
  if (!bill.act) return status;
  const act =
    bill.act.year === null
      ? format(m.bill.actNoYear, { number: bill.act.number })
      : format(m.bill.act, { number: bill.act.number, year: bill.act.year });
  return `${status} · ${act}`;
}

/** The Minister or Member in charge, linked to their page when the name matched one Person,
 * with the name as the source gives it and where it comes from: the Bill's text as
 * introduced, for a Minister, or the Bills list, for a Member. */
function InChargeLine({ bill, inCharge }: { bill: Bill; inCharge: InCharge }) {
  const government = bill.kind === "government";
  const { person } = inCharge;
  const href = person && (!government && inCharge.member_slug ? `/members/${inCharge.member_slug}` : `/people/${person.slug}`);
  return (
    <>
      {person && href ? <Link href={href}>{person.name}</Link> : government ? null : inCharge.as_given}
      {government && <span className="note">{format(m.bill.asPrinted, { line: inCharge.as_given })}</span>}
      <SourceNote
        source={inCharge.source}
        fetchedAt={government ? m.source.billTextFetchedAt : m.source.billsFetchedAt}
      />
    </>
  );
}

export default async function BillPage(props: PageProps<"/bills/[bill]">) {
  const bill = await findBill((await props.params).bill);
  if (!bill) notFound();

  const government = bill.kind === "government";
  return (
    <>
      <p className="back">
        <Link href="/bills">{m.bill.back}</Link>
      </p>
      <h1 className="title">{bill.title}</h1>
      <p className="sub">
        {billNumber(bill)} · {m.bill.kinds[bill.kind]}
      </p>
      <dl className="facts">
        <dt>{m.bill.status}</dt>
        <dd>{statusLabel(bill)}</dd>
        {bill.category && (
          <>
            <dt>{m.bill.category}</dt>
            <dd>{bill.category}</dd>
          </>
        )}
        {(bill.ministry || bill.ministry_as_given) && (
          <>
            <dt>{m.bill.ministry}</dt>
            <dd>
              {bill.ministry ? (
                <Link href={`/ministries/${bill.ministry.slug}`}>{bill.ministry.name}</Link>
              ) : (
                bill.ministry_as_given
              )}
            </dd>
          </>
        )}
        <dt>{government ? m.bill.minister : m.bill.member}</dt>
        <dd>{bill.in_charge ? <InChargeLine bill={bill} inCharge={bill.in_charge} /> : m.bill.noMinister}</dd>
      </dl>

      <h2 className="section-title">{m.bill.stages}</h2>
      <ol className="list stages">
        {bill.stages.map((stage, i) => (
          <li key={i} className={stage.date === null ? "undated" : undefined}>
            <span className="lead">{stageTitle(stage)}</span>
            <small>{stageDate(bill.stages, i)}</small>
          </li>
        ))}
      </ol>

      {bill.documents.length > 0 && (
        <>
          <h2 className="section-title">{m.bill.texts}</h2>
          <ul className="list">
            {bill.documents.map((document) => (
              <li key={document.kind}>
                <a href={document.url}>{format(m.bill.document, { label: m.bill.documents[document.kind] })}</a>
              </li>
            ))}
          </ul>
        </>
      )}

      <SourceNote source={bill.source} fetchedAt={m.source.billsFetchedAt} />
    </>
  );
}
