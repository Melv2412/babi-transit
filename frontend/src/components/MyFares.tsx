"use client";

import { useEffect, useState } from "react";
import { deleteFare, myFares } from "@/lib/fares";
import { fcfa } from "@/lib/format";
import type { MyFare } from "@/lib/types";

const STATUTS: Record<MyFare["statut"], string> = {
  valide: "pris en compte",
  a_verifier: "en vérification",
  rejete: "rejeté",
  supprime: "annulé",
};

const TONS: Record<MyFare["statut"], string> = {
  valide: "bg-leaf-100 text-leaf-800",
  a_verifier: "bg-sun-100 text-ink",
  rejete: "bg-red-50 text-red-800",
  supprime: "bg-stone-200 text-ink",
};

/** Mes signalements des 30 derniers jours, annulables pendant 1 h (RG13). */
export default function MyFares() {
  const [fares, setFares] = useState<MyFare[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<number | null>(null);
  const [now, setNow] = useState(0);

  useEffect(() => {
    myFares()
      .then((f) => {
        setNow(Date.now());
        setFares(f);
      })
      .catch(() => setError("Impossible de charger tes signalements."));
  }, []);

  async function cancel(id: number) {
    setBusy(id);
    const err = await deleteFare(id).catch(() => "Pas de connexion internet.");
    setBusy(null);
    if (err) setError(err);
    else setFares((f) => f?.filter((x) => x.id !== id) ?? null);
  }

  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-lg font-bold">Mes prix signalés</h2>
      {error && <p className="text-sm text-red-700">{error}</p>}
      {fares === null && !error && <p className="text-sm text-stone-600">Chargement…</p>}
      {fares?.length === 0 && (
        <p className="text-sm text-stone-600">Aucun signalement ces 30 derniers jours. Après un trajet, ouvre l&apos;itinéraire ou la ligne et touche « Signaler le prix ».</p>
      )}
      {fares && fares.length > 0 && (
        <ul className="divide-y divide-line card">
          {fares.map((f) => (
            <li key={f.id} className="flex items-start justify-between gap-3 px-4 py-3">
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-2 font-semibold">
                  {fcfa(f.montant_fcfa)} FCFA
                  <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${TONS[f.statut]}`}>{STATUTS[f.statut]}</span>
                </p>
                <p className="truncate text-sm text-stone-600">{f.libelle}</p>
                <p className="text-xs text-stone-600">
                  {new Date(f.paye_le).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
                </p>
              </div>
              {new Date(f.supprimable_jusqu_a).getTime() > now && (
                <button
                  type="button"
                  disabled={busy === f.id}
                  onClick={() => cancel(f.id)}
                  className="shrink-0 text-sm text-stone-600 underline underline-offset-4 disabled:opacity-60"
                >
                  Annuler
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
