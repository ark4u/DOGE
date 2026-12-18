// A Person's credited official photo, served from our own small copy (ADR 0004).
import type { Source } from "@/lib/api";
import { format, getMessages } from "@/lib/messages";
import { Formatted } from "./Formatted";

const m = getMessages();

/** `photoKey` is the Person's address, or the number it begins with: see the /photos route. */
export function Photo({ photoKey, name, photo }: { photoKey: string; name: string; photo: Source | null }) {
  return (
    <figure className="photo">
      {photo ? (
        // Our own small copy of the official photo; no resizing is needed.
        // eslint-disable-next-line @next/next/no-img-element
        <img src={`/photos/${photoKey}`} alt={format(m.member.photoAlt, { name })} width={76} height={94} />
      ) : (
        <div className="none">{m.member.noPhoto}</div>
      )}
      {photo && (
        <figcaption>
          <Formatted message={m.member.photoCredit} values={{ credit: <a href={photo.url}>{photo.credit}</a> }} />
        </figcaption>
      )}
    </figure>
  );
}
