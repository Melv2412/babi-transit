import { NextResponse, type NextRequest } from "next/server";
import { clearSession, django, refreshToken, sameOrigin } from "@/lib/auth";

export async function POST(request: NextRequest) {
  if (!sameOrigin(request)) return NextResponse.json({ detail: "Origine refusée." }, { status: 403 });
  const refresh = await refreshToken();
  // Révoque le jeton côté serveur ; si Django ne répond pas, les cookies sont effacés quand même.
  if (refresh) await django("/api/auth/logout/", { refresh }, request).catch(() => null);
  await clearSession();
  return new NextResponse(null, { status: 204 });
}
