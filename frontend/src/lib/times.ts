"use client";

import { readErrors, type Errors } from "./fares";

// Appels du navigateur pour les temps signalés (attente, durée) : via le BFF /auth/api. Pas de file hors ligne :
// l'heure d'un signalement compte (tranche horaire), un envoi différé la fausserait.

export interface WaitTarget {
  kind: "attente";
  ligne: number;
  arret: number;
  direction: string;
  libelle: string;
}

export interface DurationTarget {
  kind: "duree";
  ligne: number;
  depuis: number;
  vers: number;
  direction: string;
  libelle: string;
}

export type TimeTarget = WaitTarget | DurationTarget;

export interface TimeSent {
  id: number;
  message: string;
  supprimable_jusqu_a: string;
}

type Result = { ok: true; data: TimeSent } | { ok: false; errors: Errors };

async function post(url: string, body: unknown): Promise<Result> {
  try {
    const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await res.json().catch(() => null);
    return res.ok ? { ok: true, data: data as TimeSent } : { ok: false, errors: readErrors(res.status, data) };
  } catch {
    return { ok: false, errors: { detail: "Pas de connexion internet. Réessaie quand tu as du réseau." } };
  }
}

export function sendWait(t: WaitTarget, minutes: number): Promise<Result> {
  return post("/auth/api/waits", { ligne: t.ligne, arret: t.arret, direction: t.direction, attente_min: minutes });
}

/** `arrive` : l'heure d'arrivée ; la montée en est déduite (arrivée moins la durée). */
export function sendDuration(t: DurationTarget, minutes: number, arrive: Date): Promise<Result> {
  const monte = new Date(arrive.getTime() - minutes * 60_000);
  return post("/auth/api/durations", {
    ligne: t.ligne,
    depuis: t.depuis,
    vers: t.vers,
    direction: t.direction,
    monte_le: monte.toISOString(),
    arrive_le: arrive.toISOString(),
  });
}

export async function deleteTime(kind: TimeTarget["kind"], id: number): Promise<string | null> {
  try {
    const res = await fetch(`/auth/api/${kind === "attente" ? "waits" : "durations"}/${id}`, { method: "DELETE" });
    if (res.ok) return null;
    const data = await res.json().catch(() => null);
    return readErrors(res.status, data).detail ?? "Suppression impossible.";
  } catch {
    return "Pas de connexion internet.";
  }
}
