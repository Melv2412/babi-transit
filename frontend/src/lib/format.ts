import type { Endpoint, Range } from "./types";

export function minutes(seconds: number): string {
  const m = Math.max(1, Math.round(seconds / 60));
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  const r = m % 60;
  return r ? `${h} h ${String(r).padStart(2, "0")}` : `${h} h`;
}

/** [5, 10] -> « 5 à 10 min » ; [130, null] -> « au moins 2 h 10 ». */
export function range(r: Range): string {
  const [lo, hi] = r;
  if (hi === null) return `au moins ${minutes(lo * 60)}`;
  if (lo === hi) return minutes(lo * 60);
  if (hi < 60) return `${lo} à ${hi} min`;
  return `${minutes(lo * 60)} à ${minutes(hi * 60)}`;
}

export function meters(m: number): string {
  return m < 1000 ? `${Math.round(m / 10) * 10} m` : `${(m / 1000).toFixed(1).replace(".", ",")} km`;
}

export function fcfa(n: number): string {
  return n.toLocaleString("fr-FR").replace(/ | /g, " ");
}

/** « 250 » pour un prix unique, « 2 000 à 3 000 » pour une fourchette. */
export function priceRange([low, high]: [number, number]): string {
  return low === high ? fcfa(low) : `${fcfa(low)} à ${fcfa(high)}`;
}

const VEHICLES: Record<string, string> = {
  gbaka: "Gbaka",
  voiture_6_places: "Woro-woro",
  woro_woro_intercommunal: "Taxi compteur",
  woro_communal: "Woro-woro communal",
  woro_bassam: "Woro-woro de Bassam",
  autre: "Transport",
};

/** Couleurs du badge d'un véhicule (refonte V2) : gbaka rouge, woro-woro jaune, taxi orange, marche gris. */
const TONES: Record<string, string> = {
  gbaka: "bg-brand-600 text-white",
  voiture_6_places: "bg-sun-400 text-[#3b2a00]",
  woro_communal: "bg-sun-300/60 text-[#3b2a00]",
  woro_bassam: "bg-leaf-100 text-leaf-800",
  woro_woro_intercommunal: "bg-orange-700 text-white",
  marche: "bg-stone-200 text-ink",
};

export function vehicleTone(type: string): string {
  return TONES[type] ?? "bg-stone-200 text-ink";
}

export function vehicle(type: string): string {
  return VEHICLES[type] ?? "Transport";
}

/** Nom de ligne GTFS « gbaka : A ↔ B » -> « A ↔ B ». */
export function lineName(nom: string): string {
  return nom.replace(/^[^:]+:\s*/, "");
}

export function nowHHMM(): string {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

// --- Points dans l'URL : « 5.21362,-3.78797 » + nom à part ---

export function encodePoint(p: Endpoint): string {
  return `${p.lat.toFixed(5)},${p.lon.toFixed(5)}`;
}

export function decodePoint(value: string | undefined, nom: string | undefined): Endpoint | null {
  if (!value) return null;
  const [lat, lon] = value.split(",").map(Number);
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
  return { lat, lon, nom: nom || "Point sur la carte" };
}

export function itineraryHref(from: Endpoint, to: Endpoint, at?: string): string {
  const q = new URLSearchParams({ de: encodePoint(from), dn: from.nom, vers: encodePoint(to), vn: to.nom });
  if (at) q.set("a", at);
  return `/itineraire?${q}`;
}
