"use client";

import { useEffect, useId, useState } from "react";
import { logChoice, looksLikePhrase, placeDetails, toEndpoint } from "@/lib/search";
import type { Endpoint, Place } from "@/lib/types";

interface Props {
  label: string;
  placeholder: string;
  near?: Endpoint | null;
  autoFocus?: boolean;
  onSelect: (p: Endpoint) => void;
  /** Saisie en forme de phrase (« de Yop Sicogi à l'ESATIC ») : propose de chercher le trajet entier. */
  onPhrase?: (text: string) => void;
}

/** Champ texte avec suggestions de lieux (F2) : arrêts du réseau et points d'intérêt (écoles, marchés, quartiers…). */
export default function PlaceSearch({ label, placeholder, near, autoFocus, onSelect, onPhrase }: Props) {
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

  const q = text.trim();
  const shown = q.length >= 2 ? results : null;
  const phrase = onPhrase && looksLikePhrase(q) ? q : null;
  const count = (phrase ? 1 : 0) + (shown?.length ?? 0);

  function choose(p: Place) {
    logChoice(q, "saisie", shown ?? [], p);
    setText(p.nom);
    setResults(null);
    onSelect(toEndpoint(p));
  }

  function pick(i: number) {
    if (phrase && i === 0) {
      setResults(null);
      onPhrase?.(phrase);
    } else if (shown) choose(shown[i - (phrase ? 1 : 0)]);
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
        aria-expanded={count > 0}
        aria-controls={`${id}-list`}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (!count) return;
          if (e.key === "ArrowDown") setActive((a) => Math.min(a + 1, count - 1));
          else if (e.key === "ArrowUp") setActive((a) => Math.max(a - 1, 0));
          else if (e.key === "Enter") pick(Math.min(active, count - 1));
          else return;
          e.preventDefault();
        }}
        className="w-full rounded-2xl border border-stone-300 bg-white px-4 py-3 text-lg shadow-sm outline-none focus:border-orange-500 focus:ring-2 focus:ring-orange-200"
      />
      {(shown || phrase) && (
        <ul id={`${id}-list`} role="listbox" className="absolute z-20 mt-1 w-full overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-lg">
          {phrase && (
            <li role="option" aria-selected={active === 0}>
              <button
                type="button"
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => pick(0)}
                className={`block w-full px-4 py-3 text-left ${active === 0 ? "bg-orange-50" : ""}`}
              >
                <span className="font-medium">🔎 Chercher le trajet « {phrase} »</span>
                <span className="block text-xs text-stone-500">Départ et destination lus dans ta phrase</span>
              </button>
            </li>
          )}
          {shown?.length === 0 && !phrase && (
            <li className="px-4 py-3 text-sm text-stone-500">
              Aucun lieu connu sous ce nom. Essaie un autre nom, ou choisis le point sur la carte.
            </li>
          )}
          {shown?.map((p, i) => {
            const n = i + (phrase ? 1 : 0);
            return (
              <li key={p.slug ?? p.id} role="option" aria-selected={n === active}>
                <button
                  type="button"
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={() => pick(n)}
                  className={`block w-full px-4 py-3 text-left ${n === active ? "bg-orange-50" : ""}`}
                >
                  <span className="font-medium">{p.nom}</span>
                  <span className="block text-xs text-stone-500">{placeDetails(p)}</span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
