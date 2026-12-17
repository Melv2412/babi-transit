import { NextResponse, type NextRequest } from "next/server";
import { asUser, sameOrigin } from "@/lib/auth";

// Les routes Django qui demandent un compte, appelées par le navigateur via /auth/api/… : le jeton reste
// dans le cookie httpOnly et c'est ce serveur qui l'ajoute.
const ALLOWED = /^((fares|waits|durations)(\/mine|\/\d+)?|corrections(\/mine|\/\d+\/confirm)?)$/;

async function proxy(request: NextRequest, ctx: RouteContext<"/auth/api/[...path]">) {
  const path = (await ctx.params).path.join("/");
  if (!ALLOWED.test(path)) return NextResponse.json({ detail: "Introuvable." }, { status: 404 });
  if (request.method !== "GET" && !sameOrigin(request)) {
    return NextResponse.json({ detail: "Origine refusée." }, { status: 403 });
  }
  const init: RequestInit = { method: request.method };
  if (request.method === "POST") {
    init.body = await request.text();
    init.headers = { "Content-Type": "application/json" };
  }
  let res: Response | null;
  try {
    res = await asUser(request, `/api/${path}/${request.nextUrl.search}`, init);
  } catch {
    return NextResponse.json({ detail: "Le serveur ne répond pas, réessaie." }, { status: 502 });
  }
  if (!res) return NextResponse.json({ detail: "Connecte-toi pour continuer." }, { status: 401 });
  const headers = { "Cache-Control": "private, no-store" };
  if (res.status === 204) return new NextResponse(null, { status: 204, headers });
  const data = await res.json().catch(() => ({ detail: "Erreur du serveur, réessaie." }));
  return NextResponse.json(data, { status: res.status, headers });
}

export const GET = proxy;
export const POST = proxy;
export const DELETE = proxy;
