"use client";

// A client component only so the link follows client-side navigation; it is rendered
// on the server too, so it works without JavaScript.
import { usePathname } from "next/navigation";
import { format } from "@/lib/messages";

const NEW_ISSUE = "https://github.com/ark4u/DOGE/issues/new";

type Props = { siteUrl: string; label: string; issueTitle: string; issueBody: string };

export function ReportErrorLink({ siteUrl, label, issueTitle, issueBody }: Props) {
  const pageUrl = new URL(usePathname(), siteUrl).toString();
  const href = new URL(NEW_ISSUE);
  href.searchParams.set("title", format(issueTitle, { url: pageUrl }));
  href.searchParams.set("body", format(issueBody, { url: pageUrl }));
  return <a href={href.toString()}>{label}</a>;
}
