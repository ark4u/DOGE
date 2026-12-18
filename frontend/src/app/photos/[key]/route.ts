// Our own copy of a Person's official photo (ADR 0004), passed on from the read API,
// which the browser cannot reach. The key is a Person's address ("4022-d-purandeswari",
// "rs-2288-nirmala-sitharaman") or the number it begins with.
import { apiUrl } from "@/lib/api";

export async function GET(_request: Request, ctx: RouteContext<"/photos/[key]">) {
  const { key } = await ctx.params;
  if (!/^(rs-)?\d+(-[a-z0-9-]+)?$/.test(key)) {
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
