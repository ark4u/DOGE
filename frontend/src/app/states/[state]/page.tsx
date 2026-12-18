// A state's Constituencies, each with its sitting MP or marked vacant.
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { findState } from "@/lib/api";
import { format, getMessages, plural } from "@/lib/messages";
import { SeatList } from "../../SeatList";
import { SourceLine } from "../../SourceLine";

const m = getMessages();

export async function generateMetadata(props: PageProps<"/states/[state]">): Promise<Metadata> {
  const state = await findState((await props.params).state);
  return { title: state?.name ?? m.notFound.title };
}

export default async function StatePage(props: PageProps<"/states/[state]">) {
  const state = await findState((await props.params).state);
  if (!state) notFound();

  const vacant = state.seats.filter((seat) => seat.member === null).length;
  const constituencies = plural(m.state.summary, state.seats.length);
  return (
    <>
      <p className="crumb">
        <Link href="/members#states">{m.state.allStates}</Link>
      </p>
      <h1>{state.name}</h1>
      <p className="sub">{vacant ? format(m.state.summaryVacant, { constituencies, vacant }) : constituencies}</p>
      <SeatList seats={state.seats} lead="constituency" />
      {state.source && <SourceLine source={state.source} fetchedAt={m.source.membersFetchedAt} />}
    </>
  );
}
