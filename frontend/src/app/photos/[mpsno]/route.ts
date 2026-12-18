// Our own copy of a Member's official photo (ADR 0004), passed on from the read API,
// which the browser cannot reach.
import { apiUrl } from "@/lib/api";

export async function GET(_request: Request, ctx: RouteContext<"/photos/[mpsno]">) {
  const { mpsno } = await ctx.params;
  if (!/^\d+$/.test(mpsno)) {
    return new Response(null, { status: 404 });
  }
  const photo = await fetch(`${apiUrl()}/people/${mpsno}/photo`);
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
