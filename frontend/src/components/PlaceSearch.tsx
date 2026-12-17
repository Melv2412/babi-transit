"use client";

import { useEffect, useId, useState } from "react";
import { MapPin, Search, Route } from "lucide-react";
import { logChoice, looksLikePhrase, placeDetails, toEndpoint } from "@/lib/search";
import type { Endpoint, Place } from "@/lib/types";

interface Props {
  label: string;
  placeholder: string;
  near?: Endpoint | null;
  autoFocus?: boolean;
  /** Fond foncé (bloc vert de l'accueil) : étiquette en crème. */
  onDark?: boolean;
  onSelect: (p: Endpoint) => void;
  /** Saisie en forme de phrase (« de Yopougon à Treichville ») : propose de chercher le trajet entier. */
  onPhrase?: (text: string) => void;
}

/** Champ texte avec suggestions de lieux (F2) : arrêts du réseau et points d'intérêt (écoles, marchés, quartiers…). */
export default function PlaceSearch({ label, placeholder, near, autoFocus, onDark, onSelect, onPhrase }: Props) {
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
      <label htmlFor={id} className={`mb-1.5 block text-sm font-semibold ${onDark ? "text-cream" : "text-stone-700"}`}>
        {label}
      </label>
      <div className="relative">
      <Search aria-hidden className="pointer-events-none absolute top-1/2 left-4 size-5 -translate-y-1/2 text-stone-600" />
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
        className={`sticker min-h-[52px] w-full rounded-2xl bg-white py-3 pr-4 pl-12 text-base text-ink placeholder:text-stone-500 sm:text-lg ${onDark ? "focus-visible:outline-sun-400" : ""}`}
      />
      </div>
      {(shown || phrase) && (
        <ul id={`${id}-list`} role="listbox" className="absolute z-20 mt-2 w-full overflow-hidden rounded-2xl border-2 border-ink bg-white text-ink shadow-xl">
          {phrase && (
            <li role="option" aria-selected={active === 0}>
              <button
                type="button"
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => pick(0)}
                className={`flex w-full cursor-pointer items-start gap-3 px-4 py-3 text-left ${active === 0 ? "bg-brand-50" : "hover:bg-cream"}`}
              >
                <Route aria-hidden className="mt-0.5 size-5 shrink-0 text-brand-600" />
                <span>
                  <span className="font-semibold">Chercher le trajet « {phrase} »</span>
                  <span className="block text-xs text-stone-600">Départ et destination lus dans ta phrase</span>
                </span>
              </button>
            </li>
          )}
          {shown?.length === 0 && !phrase && (
            <li className="px-4 py-3 text-sm text-stone-600">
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
                  className={`flex w-full cursor-pointer items-start gap-3 border-t border-line px-4 py-3 text-left first:border-t-0 ${n === active ? "bg-brand-50" : "hover:bg-cream"}`}
                >
                  <MapPin aria-hidden className="mt-0.5 size-5 shrink-0 text-leaf-600" />
                  <span>
                    <span className="font-medium">{p.nom}</span>
                    <span className="block text-xs text-stone-600">{placeDetails(p)}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
