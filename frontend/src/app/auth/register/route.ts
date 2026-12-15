import type { NextRequest } from "next/server";
import { openSession } from "@/lib/authRoute";

export function POST(request: NextRequest) {
  return openSession(request, "/api/auth/register/", ["pseudo", "email", "password", "accepte_licence"]);
}
