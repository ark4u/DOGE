import Link from "next/link";
import { getMessages } from "@/lib/messages";
import { Formatted } from "./Formatted";

export default function NotFound() {
  const m = getMessages();
  return (
    <>
      <h1>{m.notFound.title}</h1>
      <p className="sub">
        <Formatted message={m.notFound.body} values={{ find: <Link href="/members">{m.find.title}</Link> }} />
      </p>
    </>
  );
}
