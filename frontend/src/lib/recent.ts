import type { Endpoint } from "./types";

// Destinations choisies, sur l'appareil seulement (rien n'est envoyé au serveur).
const KEY = "babi-transit:destinations";
const MAX = 20;

interface Saved extends Endpoint {
  n: number; // nombre de recherches
  t: number; // dernière recherche (ms)
}

function load(): Saved[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(raw) ? raw : [];
  } catch {
    return [];
  }
}

const same = (a: Endpoint, b: Endpoint) =>
  a.nom === b.nom && Math.abs(a.lat - b.lat) < 1e-4 && Math.abs(a.lon - b.lon) < 1e-4;

export function saveDestination(p: Endpoint): void {
  const all = load();
  const old = all.find((q) => same(q, p));
  const next = [{ ...p, n: (old?.n ?? 0) + 1, t: Date.now() }, ...all.filter((q) => !same(q, p))]
    .sort((a, b) => b.t - a.t)
    .slice(0, MAX);
  try {
    localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    // stockage plein ou désactivé : tant pis
  }
}

/** Fréquentes : cherchées au moins 3 fois ; récentes : les autres, de la plus récente à la plus ancienne. */
export function loadDestinations(): { frequentes: Endpoint[]; recentes: Endpoint[] } {
  const all = load();
  const frequentes = all.filter((p) => p.n >= 3).sort((a, b) => b.n - a.n).slice(0, 3);
  const recentes = all.filter((p) => !frequentes.includes(p)).slice(0, 4);
  const strip = ({ lat, lon, nom }: Saved): Endpoint => ({ lat, lon, nom });
  return { frequentes: frequentes.map(strip), recentes: recentes.map(strip) };
}
