import type { Endpoint, ParsedQuery, Place } from "./types";

/** Ligne d'information sous le nom d'un lieu : « Marché · Adjamé », « Arrêt · Cocody · 3 lignes ». */
export function placeDetails(p: Place): string {
  const parts = [p.categorie, p.quartier && p.quartier !== p.nom ? p.quartier : null, p.commune !== p.nom ? p.commune : null];
  if (p.type === "arret") {
    const n = p.nb_lignes ?? 0;
    parts.push(n === 0 ? "aucune ligne connue" : n === 1 ? "1 ligne" : `${n} lignes`);
  }
  return parts.filter(Boolean).join(" · ");
}

export function toEndpoint(p: Place): Endpoint {
  return { lat: p.lat, lon: p.lon, nom: p.nom };
}

/** La saisie ressemble-t-elle à une phrase « de X à Y » plutôt qu'à un nom de lieu ? */
export function looksLikePhrase(text: string): boolean {
  const t = ` ${text.toLowerCase().trim()} `;
  if (t.trim().split(/\s+/).length < 3 && !/->|→|=>/.test(t)) return false;
  return /->|→|=>| (à|a|au|aux|vers|depuis|jusqu'?|pour) /.test(t) || /^ (de|du|des|d') /.test(t);
}

export async function parseQuery(q: string, near?: Endpoint | null): Promise<ParsedQuery> {
  const res = await fetch("/api/query/parse", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(near ? { q, lat: near.lat, lng: near.lon } : { q }),
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}

/** Journal de recherche (F2) : ce qui a été proposé et ce que l'usager a choisi. Ni compte, ni position. */
export function logChoice(requete: string, methode: ParsedQuery["methode"] | "saisie", propositions: Place[], choix: Place | null) {
  const keep = (p: Place) => ({ type: p.type, slug: p.slug ?? undefined, id: p.id ?? undefined, nom: p.nom });
  fetch("/api/query/log", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ requete, methode, propositions: propositions.map(keep), choix: choix && keep(choix) }),
    keepalive: true,
  }).catch(() => {}); // hors ligne : tant pis, le journal n'est qu'une mesure
}
