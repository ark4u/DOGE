// A state's Constituencies, each with its sitting MP or marked vacant.
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { findState } from "@/lib/api";
import { getMessages } from "@/lib/messages";
import { ConstituencyList, ListSourceNotes, constituencyCount } from "../../ConstituencyList";

const m = getMessages();

export async function generateMetadata(props: PageProps<"/states/[state]">): Promise<Metadata> {
  const state = await findState((await props.params).state);
  return { title: state?.name ?? m.notFound.title };
}

export default async function StatePage(props: PageProps<"/states/[state]">) {
  const state = await findState((await props.params).state);
  if (!state) notFound();

  const vacant = state.constituencies.filter((c) => c.member === null).length;
  return (
    <>
      <p className="back">
        <Link href="/members#states">{m.state.allStates}</Link>
      </p>
      <h1 className="title">{state.name}</h1>
      <p className="sub">{constituencyCount(state.constituencies.length, vacant)}</p>
      <ConstituencyList constituencies={state.constituencies} lead="constituency" />
      {state.sources && <ListSourceNotes sources={state.sources} />}
    </>
  );
}
