// Find your MP: search by an MP's name or a Constituency's name, or browse by state.
// A plain GET form, so it works without JavaScript.
import type { Metadata } from "next";
import Link from "next/link";
import { getStates, search } from "@/lib/api";
import { format, getMessages, plural } from "@/lib/messages";
import { SeatList } from "../SeatList";
import { SourceLine } from "../SourceLine";

const m = getMessages();

export const metadata: Metadata = { title: m.find.title };

export default async function FindPage(props: PageProps<"/members">) {
  const { q } = await props.searchParams;
  const query = (typeof q === "string" ? q : "").trim();
  const [found, states] = await Promise.all([query ? search(query) : null, getStates()]);

  if (!states.source) {
    return (
      <>
        <h1>{m.find.title}</h1>
        <p className="sub">{m.find.notLoaded}</p>
      </>
    );
  }
  return (
    <>
      <h1>{m.find.title}</h1>
      <form className="search" action="/members" method="get" role="search">
        <label htmlFor="q">{m.find.label}</label>
        <div>
          <input id="q" name="q" type="search" defaultValue={query} autoComplete="off" enterKeyHint="search" />
          <button type="submit">{m.find.button}</button>
        </div>
      </form>

      {found && (
        <section aria-live="polite">
          {found.results.length === 0 ? (
            <p className="sub">{format(m.find.none, { query })}</p>
          ) : (
            <>
              <p className="sub">
                {found.near_spellings
                  ? format(m.find.near, { query })
                  : plural(m.find.found, found.results.length, { query })}
              </p>
              <SeatList seats={found.results} lead="member" />
            </>
          )}
        </section>
      )}

      <h2 id="states">{m.find.browse}</h2>
      <ul className="list states">
        {states.states.map((state) => {
          const seats = plural(m.find.seats, state.seats);
          return (
            <li key={state.slug}>
              <Link href={`/states/${state.slug}`}>{state.name}</Link>
              <small>{state.vacant ? format(m.find.vacantSeats, { seats, vacant: state.vacant }) : seats}</small>
            </li>
          );
        })}
      </ul>

      <SourceLine source={states.source} fetchedAt={m.source.membersFetchedAt} />
    </>
  );
}
