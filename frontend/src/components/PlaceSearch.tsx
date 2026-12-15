"use client";

import { useEffect, useId, useState } from "react";
import type { Endpoint, Place } from "@/lib/types";

interface Props {
  label: string;
  placeholder: string;
  near?: Endpoint | null;
  autoFocus?: boolean;
  onSelect: (p: Endpoint) => void;
}

/** Champ texte avec suggestions de lieux (arrêts, F2 simple). */
export default function PlaceSearch({ label, placeholder, near, autoFocus, onSelect }: Props) {
  const id = useId();
  const [text, setText] = useState("");
  const [results, setResults] = useState<Place[] | null>(null);
  const [active, setActive] = useState(0);

  useEffect(() => {
    const q = text.trim();
    if (q.length < 2) return;
    const ctrl = new AbortController();
    const timer = setTimeout(async () => {
      const params = new URLSearchParams({ q, limit: "6" });
      if (near) {
        params.set("lat", String(near.lat));
        params.set("lng", String(near.lon));
      }
      try {
        const res = await fetch(`/api/places/resolve?${params}`, { signal: ctrl.signal });
        const data = await res.json();
        setResults(data.lieux ?? []);
        setActive(0);
      } catch {
        // requête annulée ou hors ligne
      }
    }, 200);
    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
  }, [text, near]);

  const shown = text.trim().length >= 2 ? results : null;

  function choose(p: Place) {
    setText(p.nom);
    setResults(null);
    onSelect({ lat: p.lat, lon: p.lon, nom: p.nom });
  }

  return (
    <div className="relative">
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-stone-600">
        {label}
      </label>
      <input
        id={id}
        type="search"
        autoComplete="off"
        autoFocus={autoFocus}
        value={text}
        placeholder={placeholder}
        role="combobox"
        aria-expanded={!!shown?.length}
        aria-controls={`${id}-list`}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (!shown?.length) return;
          if (e.key === "ArrowDown") setActive((a) => Math.min(a + 1, shown.length - 1));
          else if (e.key === "ArrowUp") setActive((a) => Math.max(a - 1, 0));
          else if (e.key === "Enter") {
            e.preventDefault();
            choose(shown[active]);
          } else return;
          e.preventDefault();
        }}
        className="w-full rounded-2xl border border-stone-300 bg-white px-4 py-3 text-lg shadow-sm outline-none focus:border-orange-500 focus:ring-2 focus:ring-orange-200"
      />
      {shown && (
        <ul id={`${id}-list`} role="listbox" className="absolute z-20 mt-1 w-full overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-lg">
          {shown.length === 0 && (
            <li className="px-4 py-3 text-sm text-stone-500">
              Aucun arrêt connu sous ce nom. Essaie un autre nom, ou choisis le point sur la carte.
            </li>
          )}
          {shown.map((p, i) => (
            <li key={p.slug} role="option" aria-selected={i === active}>
              <button
                type="button"
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => choose(p)}
                className={`block w-full px-4 py-3 text-left ${i === active ? "bg-orange-50" : ""}`}
              >
                <span className="font-medium">{p.nom}</span>
                <span className="block text-xs text-stone-500">
                  {p.commune ? `${p.commune} · ` : ""}
                  {p.nb_lignes === 0 ? "aucune ligne connue" : p.nb_lignes === 1 ? "1 ligne" : `${p.nb_lignes} lignes`}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
