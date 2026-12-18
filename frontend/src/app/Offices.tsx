// A Person's Offices, those still held first, each with its dates and the page they come from.
import Link from "next/link";
import { Fragment } from "react";
import type { MinistryBrief, Office } from "@/lib/api";
import { format, getMessages } from "@/lib/messages";
import { officePeriod, officeTitle } from "@/lib/offices";

const m = getMessages();
const conjunction = new Intl.ListFormat(m.locale, { type: "conjunction" });

/** "Ministry of Defence and Ministry of Education", each a link to its page. */
function MinistryLinks({ ministries }: { ministries: MinistryBrief[] }) {
  let next = 0;
  return conjunction.formatToParts(ministries.map((ministry) => ministry.name)).map((part, i) => {
    if (part.type === "literal") return <Fragment key={i}>{part.value}</Fragment>;
    const ministry = ministries[next++];
    return (
      <Link key={i} href={`/ministries/${ministry.slug}`}>
        {ministry.name}
      </Link>
    );
  });
}

export function Offices({ offices }: { offices: Office[] }) {
  return (
    <>
      <h2 className="section-title">{m.office.title}</h2>
      <ul className="list offices">
        {offices.map((office, i) => (
          <li key={i}>
            <span className="lead">{officeTitle(office)}</span>
            {office.ministries.length > 0 && (
              <span className="ministries">
                <MinistryLinks ministries={office.ministries} />
              </span>
            )}
            <small>
              {officePeriod(office)} ·{" "}
              <a href={office.source.url}>{format(m.source.link, { credit: office.source.credit })}</a>
            </small>
          </li>
        ))}
      </ul>
    </>
  );
}
