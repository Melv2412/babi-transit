import "server-only";
import { NextResponse, type NextRequest } from "next/server";
import { django, sameOrigin, saveSession, type Tokens } from "./auth";

/** Connexion et inscription : transmet le formulaire à Django et, si c'est bon, ouvre la session. */
export async function openSession(request: NextRequest, path: string, fields: string[]) {
  if (!sameOrigin(request)) return NextResponse.json({ detail: "Origine refusée." }, { status: 403 });
  let input: Record<string, unknown>;
  try {
    input = await request.json();
  } catch {
    return NextResponse.json({ detail: "Requête invalide." }, { status: 400 });
  }
  const body = Object.fromEntries(fields.map((f) => [f, input?.[f]]));
  let res: Response;
  try {
    res = await django(path, body, request);
  } catch {
    return NextResponse.json({ detail: "Le serveur ne répond pas, réessaie." }, { status: 502 });
  }
  const data = await res.json().catch(() => ({ detail: "Erreur du serveur, réessaie." }));
  if (!res.ok) return NextResponse.json(data, { status: res.status });
  await saveSession(request, data as Tokens);
  return NextResponse.json({ user: (data as Tokens).user }, { status: res.status });
}
