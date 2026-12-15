"use client";

import { useState } from "react";
import FarePrice from "./FarePrice";
import FareReport from "./FareReport";
import type { Direction, RouteDetail } from "@/lib/types";

/** Signaler un prix depuis la page d'une ligne : un prix par ligne en voiture 6 places, sinon par tronçon. */
export default function LineFareReport({ ligne, nom, type, sens, prix }: {
  ligne: number;
  nom: string;
  type: string;
  sens: Direction[];
  prix?: RouteDetail["prix"];
}) {
  const [dir, setDir] = useState(0);
  const [from, setFrom] = useState(0);
  const [to, setTo] = useState(-1);

  if (type === "woro_communal") return null;
  if (type === "voiture_6_places") {
    return (
      <section className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-stone-200 bg-white p-4">
        <div>
          <p className="text-sm text-stone-700">
            Prix de la ligne, quel que soit l&apos;arrêt : <FarePrice prix={prix?.ligne ?? undefined} vehicule={type} />
          </p>
          {prix?.ligne?.dernier_le && <LastReport at={prix.ligne.dernier_le} />}
        </div>
        <FareReport target={{ ligne, libelle: nom }} />
      </section>
    );
  }

  const arrets = sens[dir]?.arrets ?? [];
  if (arrets.length < 2) return null;
  const end = to > from ? to : arrets.length - 1;
  const a = arrets[from];
  const b = arrets[end];
  const known = prix?.troncons.find((t) => t.depuis.id === a.id && t.vers.id === b.id);
  const select = "w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-base";

  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4">
      <h2 className="text-lg font-semibold">Tu as pris cette ligne ?</h2>
      <p className="text-sm text-stone-600">Choisis où tu es monté et descendu, puis dis combien tu as payé.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        {sens.length > 1 && (
          <label className="flex flex-col gap-1 text-sm font-medium">
            Direction
            <select
              className={select}
              value={dir}
              onChange={(e) => {
                setDir(Number(e.target.value));
                setFrom(0);
                setTo(-1);
              }}
            >
              {sens.map((s, i) => (
                <option key={s.direction} value={i}>
                  {s.direction}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="flex flex-col gap-1 text-sm font-medium">
          Monté à
          <select
            className={select}
            value={from}
            onChange={(e) => {
              const i = Number(e.target.value);
              setFrom(i);
              if (to <= i) setTo(-1);
            }}
          >
            {arrets.slice(0, -1).map((s, i) => (
              <option key={`${s.id}-${i}`} value={i}>
                {s.nom}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Descendu à
          <select className={select} value={end} onChange={(e) => setTo(Number(e.target.value))}>
            {arrets.map((s, i) =>
              i > from ? (
                <option key={`${s.id}-${i}`} value={i}>
                  {s.nom}
                </option>
              ) : null,
            )}
          </select>
        </label>
      </div>
      <p className="mt-3 text-sm text-stone-600">
        {a.nom} → {b.nom} : <FarePrice prix={known} vehicule={type} />
      </p>
      <div className="mt-2">
        <FareReport target={{ ligne, depuis: a.id, vers: b.id, libelle: `${nom} · ${a.nom} → ${b.nom}` }} />
      </div>
    </section>
  );
}

export function LastReport({ at }: { at: string }) {
  const day = new Date(at).toLocaleDateString("fr-FR", { day: "numeric", month: "long" });
  return <p className="text-xs text-stone-500">Dernier signalement le {day}</p>;
}
