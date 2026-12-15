"use client";

import Link from "next/link";
import AccountLink from "@/components/AccountLink";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import PlaceSearch from "./PlaceSearch";
import { itineraryHref, meters } from "@/lib/format";
import { loadDestinations, saveDestination } from "@/lib/recent";
import type { Endpoint, Place } from "@/lib/types";
import { useGeolocation } from "@/lib/useGeolocation";

const MapView = dynamic(() => import("./MapView"), { ssr: false });

type Picking = "depart" | "destination" | null;

export default function Home({ initialDestination }: { initialDestination: Endpoint | null }) {
  const router = useRouter();
  const [geo, askGeo] = useGeolocation();
  const [depart, setDepart] = useState<Endpoint | null>(null); // null : ma position
  const [editDepart, setEditDepart] = useState(false);
  const [destination, setDestination] = useState<Endpoint | null>(initialDestination);
  const [heure, setHeure] = useState(""); // vide : maintenant
  const [picking, setPicking] = useState<Picking>(null);
  const [picked, setPicked] = useState<Endpoint | null>(null);
  const [saved, setSaved] = useState<ReturnType<typeof loadDestinations>>({ frequentes: [], recentes: [] });
  const [near, setNear] = useState<Place[] | null>(null);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- localStorage n'existe que dans le navigateur
    setSaved(loadDestinations());
  }, []);

  const from = depart ?? (geo.status === "ok" ? geo.position : null);

  function go(to: Endpoint, start = from) {
    setDestination(to);
    if (!start) {
      setEditDepart(true);
      return;
    }
    saveDestination(to);
    router.push(itineraryHref(start, to, heure || undefined));
  }

  function chooseDepart(p: Endpoint) {
    setDepart(p);
    setEditDepart(false);
    if (destination) go(destination, p);
  }

  async function showNear() {
    if (near) return setNear(null);
    if (geo.status !== "ok") return askGeo();
    const { lat, lon } = geo.position;
    const res = await fetch(`/api/places/resolve?lat=${lat}&lng=${lon}&limit=5`);
    setNear((await res.json()).lieux ?? []);
  }

  if (picking) {
    return (
      <div className="fixed inset-0 z-30 flex flex-col bg-white">
        <div className="flex items-center justify-between gap-3 p-4">
          <p className="font-medium">
            {picking === "destination" ? "Touche ta destination sur la carte" : "Touche ton point de départ"}
          </p>
          <button type="button" onClick={() => setPicking(null)} className="rounded-full px-3 py-1 text-stone-600 hover:bg-stone-100">
            Annuler
          </button>
        </div>
        <MapView
          className="min-h-0 flex-1"
          points={picked ? [{ ...picked, color: "#ea580c", big: true }] : from ? [{ ...from, color: "#2563eb", big: true }] : []}
          onPick={(lon, lat) => setPicked({ lat, lon, nom: "Point sur la carte" })}
        />
        <div className="p-4">
          <button
            type="button"
            disabled={!picked}
            onClick={() => {
              if (!picked) return;
              setPicking(null);
              setPicked(null);
              if (picking === "destination") go(picked);
              else chooseDepart(picked);
            }}
            className="w-full rounded-2xl bg-orange-600 py-3 text-lg font-semibold text-white disabled:bg-stone-300"
          >
            Valider ce point
          </button>
        </div>
      </div>
    );
  }

  return (
    <main className="mx-auto flex w-full max-w-xl flex-1 flex-col gap-6 px-4 py-6">
      <header className="flex items-center justify-between">
        <span className="text-xl font-bold text-orange-600">Babi Transit</span>
        <nav className="flex items-center gap-4">
          <Link href="/lignes" className="text-sm text-stone-600 underline-offset-4 hover:underline">
            Toutes les lignes
          </Link>
          <AccountLink />
        </nav>
      </header>

      <section className="flex flex-col gap-3">
        <h1 className="text-3xl font-bold">Où vas-tu ?</h1>
        <PlaceSearch label="Destination" placeholder="Un arrêt, un quartier… ex. Gare de Bassam" near={from} onSelect={(p) => go(p)} />

        <div className="flex flex-wrap gap-2">
          <Chip onClick={showNear} active={!!near}>
            📍 Près de moi
          </Chip>
          {saved.frequentes.map((p) => (
            <Chip key={`f${p.lat}${p.lon}`} onClick={() => go(p)}>
              ★ {p.nom}
            </Chip>
          ))}
          {saved.recentes.map((p) => (
            <Chip key={`r${p.lat}${p.lon}`} onClick={() => go(p)}>
              🕘 {p.nom}
            </Chip>
          ))}
        </div>

        {near && (
          <div className="rounded-2xl border border-stone-200 bg-white p-3">
            <p className="mb-2 text-sm text-stone-600">Arrêts desservis près de toi</p>
            {near.length === 0 && <p className="text-sm text-stone-500">Aucun arrêt connu à moins de 2 km.</p>}
            <ul className="divide-y divide-stone-100">
              {near.map((p) => (
                <li key={p.slug}>
                  <Link href={`/arret/${p.slug}`} className="flex justify-between py-2">
                    <span>{p.nom}</span>
                    <span className="text-sm text-stone-500">
                      {meters(p.distance_m ?? 0)} · {p.nb_lignes} ligne{p.nb_lignes > 1 ? "s" : ""}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}

        <button
          type="button"
          onClick={() => setPicking("destination")}
          className="self-start rounded-full border border-stone-300 px-4 py-2 text-sm font-medium text-stone-700 hover:bg-stone-50"
        >
          🗺️ Choisir sur la carte
        </button>
      </section>

      <section className="flex flex-col gap-3 rounded-2xl bg-stone-100 p-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-sm text-stone-600">Départ</p>
            <p className="font-medium">
              {depart
                ? depart.nom
                : geo.status === "ok"
                  ? `Ma position (à ${meters(geo.precision_m)} près)`
                  : geo.status === "attente"
                    ? "Recherche de ta position…"
                    : "Position indisponible : indique ton départ"}
            </p>
          </div>
          {!editDepart && (
            <button type="button" onClick={() => setEditDepart(true)} className="text-sm font-medium text-orange-700">
              Changer
            </button>
          )}
        </div>
        {(editDepart || geo.status === "refusee" || geo.status === "indisponible") && !depart && (
          <div className="flex flex-col gap-2">
            <PlaceSearch label="D'où pars-tu ?" placeholder="Arrêt de départ" autoFocus={editDepart} onSelect={chooseDepart} />
            <div className="flex gap-3 text-sm">
              <button type="button" onClick={() => setPicking("depart")} className="font-medium text-orange-700">
                Choisir sur la carte
              </button>
              {geo.status !== "ok" && (
                <button type="button" onClick={askGeo} className="font-medium text-orange-700">
                  Réessayer le GPS
                </button>
              )}
            </div>
          </div>
        )}
        {depart && (
          <button type="button" onClick={() => setDepart(null)} className="self-start text-sm font-medium text-orange-700">
            Revenir à ma position
          </button>
        )}
        <label className="flex items-center justify-between gap-3">
          <span className="text-sm text-stone-600">Heure de départ</span>
          <span className="flex items-center gap-2">
            <input
              type="time"
              value={heure}
              onChange={(e) => setHeure(e.target.value)}
              className="rounded-xl border border-stone-300 bg-white px-3 py-1.5"
            />
            {heure ? (
              <button type="button" onClick={() => setHeure("")} className="text-sm text-orange-700">
                Maintenant
              </button>
            ) : (
              <span className="text-sm text-stone-500">maintenant</span>
            )}
          </span>
        </label>
        {destination && from && (
          <button
            type="button"
            onClick={() => go(destination)}
            className="rounded-2xl bg-orange-600 py-3 text-lg font-semibold text-white"
          >
            Itinéraires vers {destination.nom}
          </button>
        )}
      </section>

      <p className="mt-auto text-xs leading-relaxed text-stone-500">
        Informations indicatives : temps et attentes estimés, à vérifier sur place. Données : GTFS Abidjan 2023
        (CC BY-NC 4.0), contributeurs OpenStreetMap.{" "}
        <Link href="/a-propos" className="underline underline-offset-2">
          À propos
        </Link>
      </p>
    </main>
  );
}

function Chip({ children, onClick, active }: { children: React.ReactNode; onClick: () => void; active?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-full border px-3 py-1.5 text-sm ${active ? "border-orange-500 bg-orange-50 text-orange-800" : "border-stone-300 bg-white text-stone-700"}`}
    >
      {children}
    </button>
  );
}
