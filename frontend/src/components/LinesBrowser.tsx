"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { ChevronRight, Search } from "lucide-react";
import VehicleIcon from "./VehicleIcon";
import { lineName, vehicle, vehicleTone } from "@/lib/format";

export interface LineItem {
  slug: string;
  nom: string;
  type: string;
}

/** Lignes affichées d'emblée par type : la page complète pesait ~6 700 éléments (Lighthouse). */
const FIRST = 20;

const fold = (s: string) =>
  s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

/** Liste des lignes : recherche et filtre par type de véhicule. */
export default function LinesBrowser({ lines, order }: { lines: LineItem[]; order: string[] }) {
  const [q, setQ] = useState("");
  const [type, setType] = useState<string | null>(null);
  const [open, setOpen] = useState<string[]>([]); // types dépliés en entier
  const types = useMemo(() => order.filter((t) => lines.some((l) => l.type === t)), [lines, order]);

  const groups = useMemo(() => {
    const words = fold(q).split(/\s+/).filter(Boolean);
    const shown = lines.filter(
      (l) => (!type || l.type === type) && words.every((w) => fold(lineName(l.nom)).includes(w)),
    );
    return types.map((t) => ({ type: t, lines: shown.filter((l) => l.type === t) })).filter((g) => g.lines.length);
  }, [lines, q, type, types]);

  return (
    <>
      <div className="flex items-center gap-2 rounded-2xl border-[1.5px] border-line bg-white px-3.5 focus-within:border-ink">
        <Search aria-hidden className="size-5 shrink-0 text-stone-500" />
        <label htmlFor="q" className="sr-only">
          Chercher une ligne
        </label>
        <input
          id="q"
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Quartier, gare ou numéro"
          className="min-h-12 w-full bg-transparent text-base outline-none"
        />
      </div>

      <div role="group" aria-label="Type de véhicule" className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1">
        <button type="button" className="chip shrink-0" aria-pressed={type === null} onClick={() => setType(null)}>
          Toutes
        </button>
        {types.map((t) => (
          <button
            key={t}
            type="button"
            className="chip shrink-0"
            aria-pressed={type === t}
            onClick={() => setType(type === t ? null : t)}
          >
            {vehicle(t)} · {lines.filter((l) => l.type === t).length}
          </button>
        ))}
      </div>

      {groups.length === 0 && (
        <p className="card p-4 text-sm text-stone-600">Aucune ligne ne correspond à « {q} ».</p>
      )}

      {groups.map((g) => {
        // Une recherche montre tout ce qu'elle trouve ; sinon on déplie à la demande.
        const all = q.trim() !== "" || open.includes(g.type);
        const visible = all ? g.lines : g.lines.slice(0, FIRST);
        const rest = g.lines.length - visible.length;
        return (
        <section key={g.type} className="flex flex-col gap-2">
          <h2 className="text-sm font-bold text-stone-600" style={{ fontFamily: "var(--font-jakarta)" }}>
            {vehicle(g.type)} ({g.lines.length})
          </h2>
          <ul className="card divide-y divide-line overflow-hidden p-0">
            {visible.map((l) => (
              <li key={l.slug}>
                <Link
                  href={`/ligne/${l.slug}`}
                  className="flex min-h-14 items-center gap-3 px-3 py-2.5 transition-colors duration-150 hover:bg-cream"
                >
                  <span className={`grid size-10 shrink-0 place-items-center rounded-xl ${vehicleTone(l.type)}`}>
                    <VehicleIcon vehicule={l.type} className="size-5" />
                  </span>
                  <span className="min-w-0 flex-1 font-semibold">{lineName(l.nom)}</span>
                  <ChevronRight aria-hidden className="size-4 shrink-0 text-stone-500" />
                </Link>
              </li>
            ))}
          </ul>
          {rest > 0 && (
            <button
              type="button"
              className="btn-secondary self-start"
              onClick={() => setOpen([...open, g.type])}
            >
              Voir les {rest} autres
            </button>
          )}
        </section>
        );
      })}
    </>
  );
}
