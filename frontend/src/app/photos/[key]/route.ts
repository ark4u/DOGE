// Our own copy of a Person's official photo (ADR 0004), passed on from the read API,
// which the browser cannot reach. The key is their Lok Sabha number, or "rs-" and their
// Rajya Sabha number for a Minister who sits in the Rajya Sabha.
import { apiUrl } from "@/lib/api";

export async function GET(_request: Request, ctx: RouteContext<"/photos/[key]">) {
  const { key } = await ctx.params;
  if (!/^(rs-)?\d+$/.test(key)) {
    return new Response(null, { status: 404 });
  }
  const photo = await fetch(`${apiUrl()}/people/${key}/photo`);
  if (!photo.ok) {
    return new Response(null, { status: photo.status === 404 ? 404 : 502 });
  }
  return new Response(photo.body, {
    headers: {
      "Content-Type": photo.headers.get("content-type") ?? "application/octet-stream",
      "Cache-Control": "public, max-age=86400",
    },
  });
}
