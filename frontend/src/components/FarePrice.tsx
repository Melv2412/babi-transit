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
        <strong className="font-semibold text-ink">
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
      <strong className="font-semibold text-ink">{fareLabel(prix, vehicule)}</strong>
      {spread && ` · souvent payé ${fcfa(prix.p25!)} à ${fcfa(prix.p75!)}`}
      {vehicule === "woro_woro_intercommunal" && " · à négocier"}
      {" "}
      <span
        className={`ml-0.5 inline-block rounded-md px-1.5 py-px text-xs font-semibold ${prix.statut === "confirme" ? "bg-leaf-100 text-leaf-800" : "bg-sun-100 text-ink"}`}
      >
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
    return it.prix_a_partir_de ? `À partir d’environ ${fcfa(low)} FCFA (selon la course)` : `Environ ${range} au total`;
  }
  if (it.prix_total_fcfa == null) return it.avec_course ? "Prix inconnu + course" : "Prix inconnu";
  const total = `${fcfa(it.prix_total_fcfa)} FCFA`;
  return it.prix_a_partir_de ? `À partir de ${total} (selon la course)` : `${total} au total`;
}
