import { fcfa } from "@/lib/format";
import type { FareEstimate, Itinerary } from "@/lib/types";

/** Libellé d'un prix signalé (F4, RG03, RG04). */
export function fareLabel(p: FareEstimate, vehicule = ""): string | null {
  if (p.prix_mis_en_avant === null) return null;
  const amount = `${fcfa(p.prix_mis_en_avant)} FCFA`;
  if (vehicule === "woro_woro_intercommunal") return `à partir de ${amount}`;
  return amount;
}

export default function FarePrice({ prix, vehicule = "" }: { prix?: FareEstimate; vehicule?: string }) {
  if (prix?.statut === "inconnu" && prix.indicatif_fcfa) {
    const [low, high] = prix.indicatif_fcfa;
    return (
      <span>
        <strong className="font-semibold text-stone-900">
          {fcfa(low)} à {fcfa(high)} FCFA
        </strong>{" "}
        selon le trajet · prix indicatif, tu l&apos;as payé combien ?
      </span>
    );
  }
  if (!prix || prix.statut === "inconnu") return <span>Prix inconnu — tu l&apos;as payé combien ?</span>;
  if (prix.statut === "en_verification") return <span>Prix en cours de vérification</span>;
  const spread = prix.p25 !== null && prix.p75 !== null && prix.p25 !== prix.p75;
  return (
    <span>
      <strong className="font-semibold text-stone-900">{fareLabel(prix, vehicule)}</strong>
      {spread && ` · souvent payé ${fcfa(prix.p25!)} à ${fcfa(prix.p75!)}`}
      {vehicule === "woro_woro_intercommunal" && " · à négocier"}
      {" · "}
      <span className={prix.statut === "confirme" ? "text-green-700" : "text-amber-700"}>
        {prix.statut === "confirme" ? "confirmé" : "non confirmé"}
      </span>
    </span>
  );
}

/** Prix total de l'itinéraire (F4) : somme des tronçons si tous ont un prix ; « à partir de » avec une course. */
export function totalText(it: Itinerary): string {
  if (!it.etapes.some((s) => s.type === "vehicule" || s.type === "course")) return "À pied, gratuit";
  if (it.prix_total_fcfa == null && it.prix_indicatif_fcfa) {
    const [low, high] = it.prix_indicatif_fcfa;
    const range = low === high ? `${fcfa(low)} FCFA` : `${fcfa(low)} à ${fcfa(high)} FCFA`;
    return it.prix_a_partir_de ? `À partir d’environ ${fcfa(low)} FCFA (course à négocier)` : `Environ ${range} au total`;
  }
  if (it.prix_total_fcfa == null) return it.avec_course ? "Prix inconnu + course 500–1000 FCFA à négocier" : "Prix inconnu";
  const total = `${fcfa(it.prix_total_fcfa)} FCFA`;
  return it.prix_a_partir_de ? `À partir de ${total} (course à négocier)` : `${total} au total`;
}
