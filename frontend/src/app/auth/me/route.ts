import { NextResponse, type NextRequest } from "next/server";
import { currentUser } from "@/lib/auth";

export async function GET(request: NextRequest) {
  try {
    const user = await currentUser(request);
    return NextResponse.json({ user }, { headers: { "Cache-Control": "private, no-store" } });
  } catch {
    return NextResponse.json({ detail: "Le serveur ne répond pas." }, { status: 502 });
  }
}
