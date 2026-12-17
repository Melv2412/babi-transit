"use client";

import { post } from "./outbox";
import type { FareTarget, MyFare } from "./types";

// Appels du navigateur pour les prix : via le BFF /auth/api, qui ajoute le jeton du cookie.

export type Errors = Record<string, string>;

export function readErrors(status: number, data: unknown): Errors {
  if (status === 401) return { detail: "Ta session a expiré : reconnecte-toi." };
  const out: Errors = {};
  if (data && typeof data === "object") {
    for (const [k, v] of Object.entries(data)) {
      const msg = Array.isArray(v) ? v.join(" ") : typeof v === "string" ? v : "";
      if (msg) out[k] = msg;
    }
  }
  return Object.keys(out).length ? out : { detail: "Erreur inattendue, réessaie." };
}

export interface Sent extends MyFare {
  message: string;
}

export async function sendFare(target: FareTarget, montant: number, payeLe: Date) {
  const body = {
    ...(target.course ?? { ligne: target.ligne, depuis: target.depuis, vers: target.vers }),
    montant_fcfa: montant,
    paye_le: payeLe.toISOString(),
  };
  const p = await post("/auth/api/fares", body, `Prix ${montant} FCFA · ${target.libelle}`);
  if (p.queued) return { ok: true as const, queued: true as const };
  const res = p.res;
  const data = await res.json().catch(() => null);
  return res.ok ? { ok: true as const, queued: false as const, data: data as Sent } : { ok: false as const, errors: readErrors(res.status, data) };
}

export async function deleteFare(id: number): Promise<string | null> {
  const res = await fetch(`/auth/api/fares/${id}`, { method: "DELETE" });
  if (res.ok) return null;
  const data = await res.json().catch(() => null);
  return readErrors(res.status, data).detail ?? "Suppression impossible.";
}

export async function myFares(): Promise<MyFare[]> {
  const res = await fetch("/auth/api/fares/mine", { cache: "no-store" });
  if (!res.ok) throw new Error(String(res.status));
  return ((await res.json()) as { signalements: MyFare[] }).signalements;
}
