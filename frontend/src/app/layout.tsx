import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { getMessages } from "@/lib/messages";
import { ReportErrorLink } from "./ReportErrorLink";
import "./globals.css";

const m = getMessages();

export const metadata: Metadata = {
  title: { default: m.site.name, template: `%s · ${m.site.name}` },
  description: m.site.description,
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  // Read SITE_URL when the page is requested, not when it is built.
  await connection();
  const siteUrl = process.env.SITE_URL ?? "http://localhost:3000";
  return (
    <html lang="en">
      <body>
        <header className="site-header">
          <Link className="brand" href="/">
            {m.site.name}
          </Link>
          <span className="tagline">{m.site.tagline}</span>
          <nav>
            <Link href="/sessions">{m.nav.sessions}</Link>
            <Link href="/bills">{m.nav.bills}</Link>
            <Link href="/ministries">{m.nav.ministries}</Link>
            <Link className="find" href="/members">
              {m.nav.findYourMp}
            </Link>
          </nav>
        </header>
        <main>{children}</main>
        <footer className="site-footer">
          <p>{m.footer.credit}</p>
          <p>
            <ReportErrorLink
              siteUrl={siteUrl}
              label={m.footer.reportError}
              issueTitle={m.footer.issueTitle}
              issueBody={m.footer.issueBody}
            />
          </p>
        </footer>
      </body>
    </html>
  );
}
