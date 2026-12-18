import Link from "next/link";
import { getMessages } from "@/lib/messages";

export default function NotFound() {
  const m = getMessages();
  return (
    <>
      <h1 className="title">{m.notFound.title}</h1>
      <p className="sub">{m.notFound.text}</p>
      <p className="back">
        <Link href="/">{m.notFound.home}</Link>
      </p>
    </>
  );
}
