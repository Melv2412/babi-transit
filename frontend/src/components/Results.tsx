"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { ArrowLeft, Check, ChevronRight, Clock, Footprints, LoaderCircle, Share2, TriangleAlert } from "lucide-react";
import VehicleIcon from "./VehicleIcon";
import { totalText } from "./FarePrice";
import ItineraryDetail from "./ItineraryDetail";
import { encodePoint, fcfa, lineName, meters, minutes, nowHHMM, priceRange, vehicle, vehicleTone } from "@/lib/format";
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
      {/* Barre du haut (refonte V2) : retour, titre, partage. */}
      <div className="sticky top-0 z-10 -mx-4 -mt-4 flex min-h-[60px] items-center gap-2 bg-cream/90 px-4 backdrop-blur">
        <Link href="/" aria-label="Nouvelle recherche" className="-ml-2.5 grid size-11 shrink-0 place-items-center rounded-full hover:bg-cream-200">
          <ArrowLeft aria-hidden className="size-[22px]" />
        </Link>
        <p className="font-titre min-w-0 flex-1 truncate text-[1.05rem] font-bold">Itinéraires</p>
        <ShareButton title={`${from.nom} → ${to.nom}`} />
      </div>
      <header className="card flex flex-col gap-1.5 px-3.5 py-3 text-sm">
        <h1 className="sr-only">
          {from.nom} vers {to.nom}
        </h1>
        <p className="flex items-center gap-2.5 font-semibold">
          <span aria-hidden className="size-3 shrink-0 rounded-full border-[3px] border-leaf-700" />
          <span className="sr-only">Départ :</span>
          {from.nom}
        </p>
        <p className="flex items-center gap-2.5 font-semibold">
          <span aria-hidden className="size-3 shrink-0 rounded-full bg-brand-600" />
          <span className="sr-only">Arrivée :</span>
          {to.nom}
        </p>
        <p className="mt-1 flex items-center gap-1.5 border-t border-line pt-2 text-stone-600">
          <Clock aria-hidden className="size-4" />
          {state.status === "ok" ? `Départ à ${state.at}` : at ? `Départ à ${at}` : "Départ maintenant"}
          {state.status === "ok" && state.data.itineraires.length > 0 &&
            ` · ${state.data.itineraires.length} trajet${state.data.itineraires.length > 1 ? "s" : ""}`}
        </p>
        {state.status === "ok" && state.data.jour_type && (
          <p className="text-xs text-stone-600">
            {state.data.jour_type === "weekend"
              ? "Estimation de week-end : les temps viennent des signalements du week-end, sinon du temps du GTFS."
              : "Estimation de semaine."}
          </p>
        )}
      </header>

      {state.status === "chargement" && (
        <p role="status" className="flex items-center justify-center gap-2 py-10 text-stone-600">
          <LoaderCircle aria-hidden className="size-5 animate-spin text-brand-600" />
          Calcul des itinéraires…
        </p>
      )}

      {state.status === "erreur" && (
        <div role="alert" className="rounded-2xl border-2 border-red-800 bg-red-50 p-4 text-red-800">
          Le calcul n&apos;a pas abouti ({state.message}). Vérifie ta connexion et réessaie.
        </div>
      )}

      {state.status === "ok" && state.data.itineraires.length === 0 && (
        <div className="flex flex-col gap-3">
          <div className="card p-4">
            <p className="font-bold">Aucun itinéraire trouvé.</p>
            <p className="mt-1 text-sm text-stone-700">
              Le départ ou la destination est peut-être à plus de 800 m à pied d&apos;un arrêt connu, ou aucune ligne connue
              ne relie ces deux points. Essaie un arrêt proche comme point de départ.
            </p>
            {isLate(state.at) && (
              <p className="mt-3 flex gap-2 rounded-xl bg-sun-100 p-3 text-sm text-ink">
                <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-sun-500" />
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
              { ...to, color: "#b8321c", big: true },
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
                  <Summary itinerary={it} best={i === 0 && state.data.itineraires.length > 1} onOpen={() => setOpen(i)} />
                )}
              </li>
            ))}
          </ol>
          {state.data.a_pied && !walkFirst(state.data) && <WalkCard walk={state.data.a_pied} />}
          {state.data.taxi && <TaxiCard taxi={state.data.taxi} />}
          <p className="text-xs leading-relaxed text-stone-600">
            {state.data.jour_type === "weekend"
              ? "Temps et attentes du week-end : seulement d'après les signalements du week-end (3 contributeurs). Sans eux, le temps de trajet est celui du GTFS 2023, qui ignore les embouteillages, et l'attente est une valeur par défaut de 15 min."
              : "Temps et attentes estimés : un seul témoignage d'usager sur le corridor Grand-Bassam ↔ Treichville, par tranche horaire et par sens. Ailleurs ou sans information pour l'heure, le temps de trajet est celui du GTFS 2023, qui ignore les embouteillages."}{" "}
            Prix : signalés par les usagers, ou indicatifs en attendant.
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
    <div className="card flex items-center gap-3 p-4">
      <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-stone-200 text-ink">
        <Footprints aria-hidden className="size-5" />
      </span>
      <div>
        <p className="font-bold">À pied : {minutes(walk.duree_s)}</p>
        <p className="text-sm text-stone-600">Environ {meters(walk.distance_m)} · gratuit</p>
      </div>
    </div>
  );
}

/** Le trajet entier en course : taxi compteur (prix à négocier, H22) ou woro-woro dans Bassam (H23). */
function TaxiCard({ taxi }: { taxi: TaxiOption }) {
  const isTaxi = taxi.prix_a_negocier;
  return (
    <div className="card flex items-start gap-3 p-4">
      <span className={`grid size-11 shrink-0 place-items-center rounded-2xl ${vehicleTone(isTaxi ? "woro_woro_intercommunal" : "woro_bassam")}`}>
        <VehicleIcon vehicule={isTaxi ? "woro_woro_intercommunal" : "woro_bassam"} className="size-5" />
      </span>
      <div>
      <p className="font-bold">Tout le trajet en {isTaxi ? "taxi compteur" : "woro-woro de Bassam"}</p>
      <p className="mt-1 text-sm text-stone-700">
        Environ {minutes(taxi.duree_s)} hors embouteillages, {meters(taxi.distance_m)} par la route
      </p>
      <p className="text-sm text-stone-700">
        <strong className="font-semibold text-ink">
          {priceRange(taxi.prix_fcfa)} FCFA
        </strong>{" "}
        {isTaxi ? "· à négocier · prix indicatif selon la distance" : "· prix indicatif"}
      </p>
      </div>
    </div>
  );
}

/** Prix court pour la colonne de droite : « 500 F », « 400–600 F » ou « Prix ? ». */
function shortPrice(it: Itinerary): string {
  if (!it.etapes.some((s) => s.type === "vehicule" || s.type === "course")) return "Gratuit";
  const plus = it.prix_a_partir_de ? "dès " : "";
  if (it.prix_total_fcfa != null) return `${plus}${fcfa(it.prix_total_fcfa)} F`;
  if (it.prix_indicatif_fcfa) {
    const [low, high] = it.prix_indicatif_fcfa;
    return low === high || it.prix_a_partir_de ? `${plus}~${fcfa(low)} F` : `${fcfa(low)}–${fcfa(high)} F`;
  }
  return "Prix ?";
}

function Summary({ itinerary: it, best, onOpen }: { itinerary: Itinerary; best: boolean; onOpen: () => void }) {
  // Les marches de quelques mètres (« 0 m ») sont retirées après coup, pour garder le typage du filtre.
  const legs = it.etapes
    .filter((s) => s.type === "vehicule" || s.type === "course" || s.type === "marche")
    .filter((s) => !(s.type === "marche" && s.distance_m < 5));
  return (
    <button
      type="button"
      onClick={onOpen}
      className={`card group relative w-full cursor-pointer p-4 text-left transition-shadow duration-150 hover:shadow-lg ${best ? "mt-2 outline-2 outline-leaf-700" : ""}`}
    >
      {best && (
        <span className="absolute -top-3 left-4 rounded-full bg-leaf-700 px-2.5 py-0.5 text-xs font-bold text-white">Conseillé</span>
      )}
      <div className="flex items-start justify-between gap-3">
        <div>
          <span className="font-titre block text-[1.6rem] leading-none font-extrabold">{minutes(it.duree_s)}</span>
          <span className="mt-1 block text-xs text-stone-600 tabular-nums">
            {it.depart} → {it.arrivee} ·{" "}
            {it.correspondances === 0 ? "direct" : `${it.correspondances} changement${it.correspondances > 1 ? "s" : ""}`}
          </span>
        </div>
        <span className="font-titre flex items-center gap-1 text-right text-lg font-bold whitespace-nowrap text-leaf-700">
          {shortPrice(it)}
          <ChevronRight aria-hidden className="size-5 text-stone-400 transition-transform duration-150 group-hover:translate-x-0.5" />
        </span>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-1 text-[0.8rem]">
        {legs.map((s, j) => (
          <span key={j} className="flex items-center gap-1">
            {j > 0 && <ChevronRight aria-hidden className="size-3.5 text-stone-400" />}
            {s.type === "marche" ? (
              <span className={`inline-flex h-[26px] items-center gap-1 rounded-full px-2.5 font-bold ${vehicleTone("marche")}`}>
                <Footprints aria-hidden className="size-3.5" />
                {minutes(s.duree_s)}
              </span>
            ) : (
              <span className={`inline-flex h-[26px] items-center gap-1 rounded-full px-2.5 font-bold ${vehicleTone(s.vehicule)}`}>
                <VehicleIcon vehicule={s.vehicule} className="size-3.5" />
                {s.type === "course" ? vehicle(s.vehicule) : `${vehicle(s.vehicule)} ${shortLine(s.ligne)}`}
              </span>
            )}
          </span>
        ))}
      </div>
      <p className="mt-2.5 text-xs text-stone-600">{totalText(it)}</p>
      {(it.attente_sans_information || it.duree_trajet_sans_information) && (
        <p className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-sun-100 px-2 py-1 text-xs font-medium text-ink">
          <TriangleAlert aria-hidden className="size-3.5 text-sun-500" />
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
    <button type="button" onClick={share} className="inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-3 text-sm font-semibold hover:bg-cream-200">
      {copied ? <Check aria-hidden className="size-4" /> : <Share2 aria-hidden className="size-4" />}
      <span aria-live="polite">{copied ? "Lien copié" : "Partager"}</span>
    </button>
  );
}
