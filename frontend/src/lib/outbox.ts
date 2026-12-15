"use client";

import { readErrors } from "./fares";

// F9 : signalements faits sans réseau (prix, corrections, confirmations).
// Gardés dans le téléphone (localStorage) et envoyés au retour du réseau, dans l'ordre.
// Le jeton reste dans le cookie : l'envoi passe par le BFF /auth/api comme d'habitude.

export interface Pending {
  id: string;
  url: string;
  body: unknown;
  libelle: string;
  cree_le: string;
}

export interface Outcome {
  envoyes: number;
  refus: { libelle: string; raison: string }[];
  /** Session expirée : la file attend la reconnexion. */
  session: boolean;
}

const KEY = "bt-outbox";
const EVENT = "bt-outbox";

function read(): Pending[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(raw) ? raw : [];
  } catch {
    return [];
  }
}

function write(items: Pending[]) {
  localStorage.setItem(KEY, JSON.stringify(items));
  window.dispatchEvent(new Event(EVENT));
}

export function pending(): Pending[] {
  return typeof window === "undefined" ? [] : read();
}

export function onOutboxChange(listener: () => void) {
  window.addEventListener(EVENT, listener);
  window.addEventListener("storage", listener);
  return () => {
    window.removeEventListener(EVENT, listener);
    window.removeEventListener("storage", listener);
  };
}

function enqueue(url: string, body: unknown, libelle: string) {
  const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  write([...read(), { id, url, body, libelle, cree_le: new Date().toISOString() }]);
}

/** Sans réseau, fetch lève une TypeError : on distingue ce cas d'un refus du serveur. */
export type Posted = { queued: true } | { queued: false; res: Response };

/**
 * POST JSON via le BFF. Hors ligne (ou réseau coupé pendant l'envoi), la requête est mise
 * de côté et renvoyée plus tard : l'appelant affiche « envoyé au retour du réseau ».
 */
export async function post(url: string, body: unknown, libelle: string): Promise<Posted> {
  if (typeof navigator !== "undefined" && !navigator.onLine) {
    enqueue(url, body, libelle);
    return { queued: true };
  }
  try {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    return { queued: false, res };
  } catch {
    enqueue(url, body, libelle);
    return { queued: true };
  }
}

let flushing: Promise<Outcome> | null = null;

/**
 * Envoie la file dans l'ordre. S'arrête au premier échec réseau, ou si la session a expiré
 * (401 : on garde tout jusqu'à la reconnexion). Un refus du serveur (400, 404, 409…) retire
 * le signalement et est rapporté : le renvoyer donnerait le même refus.
 */
export function flush(): Promise<Outcome> {
  flushing ??= (async () => {
    const out: Outcome = { envoyes: 0, refus: [], session: false };
    for (const item of read()) {
      let res: Response;
      try {
        res = await fetch(item.url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: item.body === undefined ? undefined : JSON.stringify(item.body),
        });
      } catch {
        break;
      }
      if (res.status === 401) {
        out.session = true;
        break;
      }
      if (res.status === 429 || res.status >= 500) break;
      if (!res.ok) {
        const data = await res.json().catch(() => null);
        const errors = readErrors(res.status, data);
        out.refus.push({ libelle: item.libelle, raison: Object.values(errors)[0] ?? "refusé" });
      } else out.envoyes += 1;
      write(read().filter((p) => p.id !== item.id));
    }
    return out;
  })().finally(() => (flushing = null));
  return flushing;
}
