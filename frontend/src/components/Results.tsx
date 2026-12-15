"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { totalText } from "./FarePrice";
import ItineraryDetail from "./ItineraryDetail";
import { encodePoint, fcfa, lineName, meters, minutes, nowHHMM, vehicle } from "@/lib/format";
import type { Endpoint, ItinerariesResponse, Itinerary, TaxiOption } from "@/lib/types";

const MapView = dynamic(() => import("./MapView"), { ssr: false });

type State =
  | { status: "chargement" }
  | { status: "ok"; data: ItinerariesResponse; at: string }
  | { status: "erreur"; message: string };

/** Heure où les gbakas du corridor ne roulent plus dans au moins un sens (moteur : SERVICE_HOURS). */
function isLate(hhmm: string): boolean {
  const [h, m] = hhmm.split(":").map(Number);
  const hour = h + m / 60;
  return hour >= 22 || hour < 5;
}

export default function Results({ from, to, at }: { from: Endpoint; to: Endpoint; at?: string }) {
  const [state, setState] = useState<State>({ status: "chargement" });
  const [open, setOpen] = useState<number | null>(null);

  useEffect(() => {
    const when = at ?? nowHHMM();
    const ctrl = new AbortController();
    const q = new URLSearchParams({ from: encodePoint(from), to: encodePoint(to), at: when });
    fetch(`/api/itineraries?${q}`, { signal: ctrl.signal })
      .then(async (res) => {
        const body = await res.json();
        if (!res.ok) throw new Error(Object.values(body.erreurs ?? {}).join(", ") || `erreur ${res.status}`);
        setState({ status: "ok", data: body, at: when });
        setOpen(body.itineraires.length === 1 ? 0 : null);
      })
      .catch((e: Error) => {
        if (e.name !== "AbortError") setState({ status: "erreur", message: e.message });
      });
    return () => ctrl.abort();
  }, [from, to, at]);

  return (
    <main className="mx-auto flex w-full max-w-xl flex-1 flex-col gap-4 px-4 py-4">
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <Link href="/" className="text-sm text-orange-700">
            ← Nouvelle recherche
          </Link>
          <h1 className="mt-1 text-xl font-bold leading-snug">
            {from.nom} → {to.nom}
          </h1>
          <p className="text-sm text-stone-600">
            {state.status === "ok" ? `Départ à ${state.at}` : at ? `Départ à ${at}` : "Départ maintenant"}
          </p>
        </div>
        <ShareButton title={`${from.nom} → ${to.nom}`} />
      </header>

      {state.status === "chargement" && <p className="py-10 text-center text-stone-500">Calcul des itinéraires…</p>}

      {state.status === "erreur" && (
        <div className="rounded-2xl bg-red-50 p-4 text-red-800">
          Le calcul n&apos;a pas abouti ({state.message}). Vérifie ta connexion et réessaie.
        </div>
      )}

      {state.status === "ok" && state.data.itineraires.length === 0 && (
        <div className="flex flex-col gap-3">
          <div className="rounded-2xl bg-stone-100 p-4">
            <p className="font-medium">Aucun itinéraire trouvé.</p>
            <p className="mt-1 text-sm text-stone-700">
              Le départ ou la destination est peut-être à plus de 800 m à pied d&apos;un arrêt connu, ou aucune ligne connue
              ne relie ces deux points. Essaie un arrêt proche comme point de départ.
            </p>
            {isLate(state.at) && (
              <p className="mt-2 text-sm text-amber-800">
                Il est tard : les gbakas du corridor ne roulent plus vers Abidjan après 22 h, ni vers Grand-Bassam après
                minuit. Ils reprennent vers 4 h 30 – 5 h.
              </p>
            )}
          </div>
          {state.data.a_pied && <WalkCard walk={state.data.a_pied} />}
          {state.data.taxi && <TaxiCard taxi={state.data.taxi} />}
          <MapView
            points={[
              { ...from, color: "#2563eb", big: true },
              { ...to, color: "#dc2626", big: true },
            ]}
          />
        </div>
      )}

      {state.status === "ok" && state.data.itineraires.length > 0 && (
        <>
          {state.data.a_pied && walkFirst(state.data) && <WalkCard walk={state.data.a_pied} />}
          <ol className="flex flex-col gap-3">
            {state.data.itineraires.map((it, i) => (
              <li key={i}>
                {open === i ? (
                  <ItineraryDetail itinerary={it} from={from} to={to} onClose={() => setOpen(null)} />
                ) : (
                  <Summary itinerary={it} onOpen={() => setOpen(i)} />
                )}
              </li>
            ))}
          </ol>
          {state.data.a_pied && !walkFirst(state.data) && <WalkCard walk={state.data.a_pied} />}
          {state.data.taxi && <TaxiCard taxi={state.data.taxi} />}
          <p className="text-xs leading-relaxed text-stone-500">
            Temps et attentes estimés : un seul témoignage d&apos;usager sur le corridor Grand-Bassam ↔ Treichville, par
            tranche horaire et par sens. Ailleurs ou sans information pour l&apos;heure, le temps de trajet est celui du
            GTFS 2023, qui ignore les embouteillages. Prix : signalés par les usagers, ou indicatifs en attendant.
          </p>
        </>
      )}
    </main>
  );
}

/** À pied en premier s'il va au moins aussi vite que le meilleur itinéraire (H24). */
function walkFirst(data: ItinerariesResponse): boolean {
  return !!data.a_pied && data.a_pied.duree_s <= Math.min(...data.itineraires.map((it) => it.duree_s));
}

/** Le trajet entier à pied, quand c'est tout près (H24). */
function WalkCard({ walk }: { walk: { distance_m: number; duree_s: number } }) {
  return (
    <div className="rounded-2xl border border-sky-200 bg-sky-50 p-4">
      <p className="font-medium text-sky-900">🚶 À pied : {minutes(walk.duree_s)}</p>
      <p className="mt-1 text-sm text-stone-700">Environ {meters(walk.distance_m)} · gratuit</p>
    </div>
  );
}

/** Le trajet entier en course : taxi compteur (prix à négocier, H22) ou woro-woro dans Bassam (H23). */
function TaxiCard({ taxi }: { taxi: TaxiOption }) {
  const isTaxi = taxi.prix_a_negocier;
  return (
    <div className="rounded-2xl border border-violet-200 bg-violet-50 p-4">
      <p className="font-medium text-violet-900">🚕 Tout le trajet en {isTaxi ? "taxi compteur" : "woro-woro de Bassam"}</p>
      <p className="mt-1 text-sm text-stone-700">
        Environ {minutes(taxi.duree_s)} hors embouteillages, {meters(taxi.distance_m)} par la route
      </p>
      <p className="text-sm text-stone-700">
        <strong className="font-semibold text-stone-900">
          {fcfa(taxi.prix_fcfa[0])} à {fcfa(taxi.prix_fcfa[1])} FCFA
        </strong>{" "}
        {isTaxi ? "· à négocier · prix indicatif selon la distance" : "· prix indicatif"}
      </p>
    </div>
  );
}

function Summary({ itinerary: it, onOpen }: { itinerary: Itinerary; onOpen: () => void }) {
  const rides = it.etapes.filter((s) => s.type === "vehicule" || s.type === "course");
  return (
    <button
      type="button"
      onClick={onOpen}
      className="w-full rounded-2xl border border-stone-200 bg-white p-4 text-left shadow-sm transition hover:border-orange-300 hover:shadow"
    >
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-2xl font-bold">{minutes(it.duree_s)}</span>
        <span className="text-sm text-stone-600">
          {it.depart} → {it.arrivee}
        </span>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-1.5 text-sm">
        {rides.map((s, j) => (
          <span key={j} className="flex items-center gap-1.5">
            {j > 0 && <span className="text-stone-400">›</span>}
            <span
              className={`rounded-lg px-2 py-0.5 font-medium ${s.type === "course" ? "bg-violet-100 text-violet-800" : s.vehicule === "gbaka" ? "bg-orange-100 text-orange-800" : "bg-green-100 text-green-800"}`}
            >
              {s.type === "course" ? vehicle(s.vehicule) : `${vehicle(s.vehicule)} ${shortLine(s.ligne)}`}
            </span>
          </span>
        ))}
      </div>
      <p className="mt-2 text-sm text-stone-600">
        {it.correspondances === 0 ? "Direct" : `${it.correspondances} correspondance${it.correspondances > 1 ? "s" : ""}`}
        {" · "}
        {totalText(it)}
      </p>
      {(it.attente_sans_information || it.duree_trajet_sans_information) && (
        <p className="mt-1 text-xs text-amber-700">
          {it.attente_sans_information ? "Attente inconnue à cette heure" : "Durée sans information à cette heure"}
        </p>
      )}
    </button>
  );
}

function shortLine(nom: string): string {
  const name = lineName(nom);
  return name.length > 32 ? `${name.slice(0, 30)}…` : name;
}

function ShareButton({ title }: { title: string }) {
  const [copied, setCopied] = useState(false);
  async function share() {
    const url = window.location.href;
    if (navigator.share) {
      try {
        await navigator.share({ title, url });
        return;
      } catch {
        // partage annulé : on copie le lien
      }
    }
    await navigator.clipboard?.writeText(url);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }
  return (
    <button type="button" onClick={share} className="shrink-0 rounded-full border border-stone-300 bg-white px-3 py-1.5 text-sm">
      {copied ? "Lien copié" : "Partager"}
    </button>
  );
}
