"use client";

import { useEffect, useState } from "react";
import { myCorrections } from "@/lib/corrections";
import type { Correction } from "@/lib/types";

const STATUTS: Record<Correction["statut"], string> = {
  en_attente: "en attente de vérification",
  valide: "validée, merci !",
  fusionne: "déjà signalée par d'autres, prise en compte",
  rejete: "non retenue",
};

/** Mes signalements de correction des 90 derniers jours (F8), avec leur statut. */
export default function MyCorrections() {
  const [list, setList] = useState<Correction[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    myCorrections()
      .then(setList)
      .catch(() => setError("Impossible de charger tes corrections."));
  }, []);

  if (list?.length === 0) return null; // rien à montrer : la section des prix suffit
  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-lg font-semibold">Mes corrections</h2>
      {error && <p className="text-sm text-red-700">{error}</p>}
      {list === null && !error && <p className="text-sm text-stone-500">Chargement…</p>}
      {list && list.length > 0 && (
        <ul className="divide-y divide-stone-100 rounded-2xl border border-stone-200 bg-white">
          {list.map((c) => (
            <li key={c.id} className="px-4 py-3">
              <p className="font-medium">{c.resume}</p>
              <p className="truncate text-sm text-stone-600">{c.libelle}</p>
              <p className="text-xs text-stone-500">
                {new Date(c.cree_le).toLocaleDateString("fr-FR", { day: "numeric", month: "short" })} · {c.corrigee ? "corrigée sur la carte, merci !" : STATUTS[c.statut]}
                {c.nb_confirmations > 0 ? ` · confirmée par ${c.nb_confirmations}` : ""}
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
