"use client";

import { readErrors, type Errors } from "./fares";
import type { Correction, CorrectionTarget } from "./types";

// Signalements de correction (F8). Lecture publique via /api ; envoi et confirmation via le BFF /auth/api.

export interface CorrectionSent extends Correction {
  message: string;
}

export function targetQuery(target: CorrectionTarget): string {
  if (target.kind === "ligne") return `?ligne=${target.ligne}`;
  if (target.kind === "lieu") return `?lieu=${encodeURIComponent(target.lieu)}`;
  return "";
}

export async function openCorrections(target: CorrectionTarget): Promise<Correction[]> {
  const res = await fetch(`/api/corrections/open${targetQuery(target)}`, { cache: "no-store" });
  if (!res.ok) throw new Error(String(res.status));
  return ((await res.json()) as { signalements: Correction[] }).signalements;
}

export async function sendCorrection(body: Record<string, unknown>) {
  const res = await fetch("/auth/api/corrections", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  return res.ok
    ? { ok: true as const, data: data as CorrectionSent }
    : { ok: false as const, errors: readErrors(res.status, data) as Errors };
}

export async function confirmCorrection(id: number) {
  const res = await fetch(`/auth/api/corrections/${id}/confirm`, { method: "POST" });
  const data = await res.json().catch(() => null);
  return res.ok
    ? { ok: true as const, data: data as CorrectionSent }
    : { ok: false as const, error: readErrors(res.status, data).detail ?? "Confirmation impossible." };
}

export async function myCorrections(): Promise<Correction[]> {
  const res = await fetch("/auth/api/corrections/mine", { cache: "no-store" });
  if (!res.ok) throw new Error(String(res.status));
  return ((await res.json()) as { signalements: Correction[] }).signalements;
}
