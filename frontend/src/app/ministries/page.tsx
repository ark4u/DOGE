// Ministries: every Ministry of the Union government, and every department that answers to
// no ministry, with the Ministers who answer for it today.
import type { Metadata } from "next";
import Link from "next/link";
import { getMinistries, type MinistryHolder } from "@/lib/api";
import { getMessages, list } from "@/lib/messages";
import { officeTitle } from "@/lib/offices";
import { SourceNote } from "../SourceNote";

const m = getMessages();

export const metadata: Metadata = { title: m.ministries.title };

/** "Rajnath Singh (Cabinet Minister) and Sanjay Seth (Minister of State)" */
function ministersLabel(ministers: MinistryHolder[]): string {
  if (ministers.length === 0) return m.ministries.nobody;
  return list(
    ministers.map((minister) => `${minister.person.name} (${officeTitle({ kind: "minister", level: minister.level })})`),
  );
}

export default async function MinistriesPage() {
  const { ministries, source } = await getMinistries();
  return (
    <>
      <h1 className="title">{m.ministries.title}</h1>
      <p className="sub">{m.ministries.intro}</p>
      {source ? (
        <>
          <ul className="rows">
            {ministries.map((ministry) => (
              <li key={ministry.slug}>
                <Link href={`/ministries/${ministry.slug}`}>
                  <span className="row-title">{ministry.name}</span>
                  <span className="row-sub">{ministersLabel(ministry.ministers)}</span>
                </Link>
              </li>
            ))}
          </ul>
          <SourceNote source={source} fetchedAt={m.source.councilFetchedAt} />
        </>
      ) : (
        <p className="sub">{m.ministries.notLoaded}</p>
      )}
    </>
  );
}
