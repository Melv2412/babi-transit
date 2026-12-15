import "server-only";
import { cookies } from "next/headers";
import type { NextRequest } from "next/server";
import type { User } from "./types";

// BFF des comptes : le navigateur parle à /auth/* sur le domaine du site ; ces routes appellent
// Django et gardent les jetons JWT dans des cookies httpOnly, que le JavaScript de la page ne lit jamais.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8100";
const BFF_SECRET = process.env.BFF_SECRET ?? "";

const ACCESS = "bt_access";
const REFRESH = "bt_refresh";
const ACCESS_AGE = 15 * 60; // = SIMPLE_JWT ACCESS_TOKEN_LIFETIME
const REFRESH_AGE = 30 * 24 * 3600; // = REFRESH_TOKEN_LIFETIME

export interface Tokens {
  access: string;
  refresh: string;
  user: User;
}

/** Bloque les requêtes envoyées depuis un autre site (CSRF) : l'Origin doit être le site lui-même. */
export function sameOrigin(request: NextRequest): boolean {
  const origin = request.headers.get("origin");
  if (!origin) return false;
  try {
    return new URL(origin).host === request.headers.get("host");
  } catch {
    return false;
  }
}

/** POST vers l'API Django, avec l'adresse du visiteur pour la limitation de débit (comptes/throttling.py). */
export async function django(path: string, body: unknown, request?: NextRequest): Promise<Response> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const ip = request?.headers.get("x-forwarded-for")?.split(",")[0].trim();
  if (BFF_SECRET && ip) {
    headers["X-BT-BFF"] = BFF_SECRET;
    headers["X-BT-Client-IP"] = ip;
  }
  return fetch(`${BACKEND_URL}${path}`, { method: "POST", headers, body: JSON.stringify(body), cache: "no-store" });
}

export async function saveSession(request: NextRequest, t: Pick<Tokens, "access" | "refresh">) {
  const store = await cookies();
  const base = { httpOnly: true, sameSite: "lax" as const, secure: request.nextUrl.protocol === "https:" };
  store.set(ACCESS, t.access, { ...base, path: "/", maxAge: ACCESS_AGE });
  // Le jeton long ne sert qu'aux routes /auth : le navigateur ne l'envoie nulle part ailleurs.
  store.set(REFRESH, t.refresh, { ...base, path: "/auth", maxAge: REFRESH_AGE });
}

export async function clearSession() {
  const store = await cookies();
  store.delete({ name: ACCESS, path: "/" });
  store.delete({ name: REFRESH, path: "/auth" });
}

export async function refreshToken(): Promise<string | undefined> {
  return (await cookies()).get(REFRESH)?.value;
}

/** Renouvelle les jetons avec le cookie de rafraîchissement ; null si la session est finie. */
async function renew(request: NextRequest): Promise<Tokens | null> {
  const refresh = (await cookies()).get(REFRESH)?.value;
  if (!refresh) return null;
  const res = await django("/api/auth/refresh/", { refresh }, request);
  if (!res.ok) {
    if (res.status === 401) await clearSession();
    return null;
  }
  const t = (await res.json()) as Tokens;
  await saveSession(request, t);
  return t;
}

/**
 * Appel à Django au nom du contributeur connecté. Si le jeton d'accès manque ou a expiré, la session est
 * renouvelée une fois. null : pas (ou plus) de session.
 */
export async function asUser(request: NextRequest, path: string, init: RequestInit = {}): Promise<Response | null> {
  const call = (access: string) =>
    fetch(`${BACKEND_URL}${path}`, {
      ...init,
      headers: { ...init.headers, Authorization: `Bearer ${access}` },
      cache: "no-store",
    });
  const access = (await cookies()).get(ACCESS)?.value;
  if (access) {
    const res = await call(access);
    if (res.status !== 401) return res;
  }
  const t = await renew(request);
  return t ? call(t.access) : null;
}

/** Le contributeur connecté, en renouvelant les jetons si l'accès a expiré ; null sinon. */
export async function currentUser(request: NextRequest): Promise<User | null> {
  const res = await asUser(request, "/api/auth/me/");
  if (!res) return null;
  if (!res.ok) throw new Error(`API /api/auth/me/ : ${res.status}`);
  return (await res.json()) as User;
}
