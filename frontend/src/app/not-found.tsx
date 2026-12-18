import Link from "next/link";
import { getMessages } from "@/lib/messages";

export default function NotFound() {
  const m = getMessages();
  return (
    <>
      <h1>{m.notFound.title}</h1>
      <p className="sub">
        {m.notFound.body} <Link href="/members">{m.find.title}</Link>
      </p>
    </>
  );
}
