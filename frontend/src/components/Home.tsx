"use client";

import Link from "next/link";
import SiteHeader from "@/components/SiteHeader";
import {
  ArrowRight,
  Check,
  ChevronRight,
  CircleDollarSign,
  Clock,
  History,
  LoaderCircle,
  LocateFixed,
  Map as MapIcon,
  MapPin,
  MapPinned,
  Navigation,
  Star,
  X,
} from "lucide-react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import PlaceSearch from "./PlaceSearch";
import { itineraryHref, meters } from "@/lib/format";
import { loadDestinations, saveDestination } from "@/lib/recent";
import { logChoice, parseQuery, placeDetails, toEndpoint } from "@/lib/search";
import type { Endpoint, ParsedQuery, ParsedSide, Place } from "@/lib/types";
import { useGeolocation } from "@/lib/useGeolocation";

const MapView = dynamic(() => import("./MapView"), { ssr: false });

type Picking = "depart" | "destination" | null;

export default function Home({
  initialDestination,
  initialDepart = null,
}: {
  initialDestination: Endpoint | null;
  initialDepart?: Endpoint | null;
}) {
  const router = useRouter();
  const [geo, askGeo] = useGeolocation();
  const [depart, setDepart] = useState<Endpoint | null>(initialDepart); // null : ma position
  const [editDepart, setEditDepart] = useState(false);
  const [destination, setDestination] = useState<Endpoint | null>(initialDestination);
  const [heure, setHeure] = useState(""); // vide : maintenant
  const [picking, setPicking] = useState<Picking>(null);
  const [picked, setPicked] = useState<Endpoint | null>(null);
  const [saved, setSaved] = useState<ReturnType<typeof loadDestinations>>({ frequentes: [], recentes: [] });
  const [near, setNear] = useState<Place[] | null>(null);
  // Phrase « de X à Y » : les lieux proposés pour chaque moitié, tant que l'usager n'a pas choisi.
  const [parsed, setParsed] = useState<ParsedQuery | null>(null);
  const [parseState, setParseState] = useState<"" | "attente" | "erreur">("");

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

  async function searchPhrase(text: string) {
    setParseState("attente");
    setParsed(null);
    try {
      const r = await parseQuery(text, from);
      setParseState("");
      if (!r.destination?.lieux.length) return setParsed(r); // le panneau dit ce qui manque
      const dest = r.destination.auto ? r.destination.lieux[0] : null;
      const start = r.depart?.auto ? r.depart.lieux[0] : null;
      if (dest && (!r.depart || start)) finishPhrase(r, dest, r.depart ? start : null);
      else setParsed(r);
    } catch {
      setParseState("erreur");
    }
  }

  /** `start` null : partir de ma position. */
  function finishPhrase(r: ParsedQuery, dest: Place, start: Place | null) {
    logChoice(r.destination?.texte ?? r.requete, r.methode, r.destination?.lieux ?? [], dest);
    if (r.depart) logChoice(r.depart.texte, r.methode, r.depart.lieux, start);
    setParsed(null);
    if (start) {
      setDepart(toEndpoint(start));
      go(toEndpoint(dest), toEndpoint(start));
    } else go(toEndpoint(dest));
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
      <div className="fixed inset-0 z-30 flex flex-col bg-cream">
        <div className="flex items-center justify-between gap-3 border-b-2 border-ink bg-white p-4">
          <p className="flex items-center gap-2 font-semibold">
            <MapPinned aria-hidden className="size-5 text-brand-600" />
            {picking === "destination" ? "Touche ta destination sur la carte" : "Touche ton point de départ"}
          </p>
          <button type="button" onClick={() => setPicking(null)} className="btn-secondary min-h-11 border-line px-3 text-sm">
            <X aria-hidden className="size-4" />
            Annuler
          </button>
        </div>
        <MapView
          className="min-h-0 flex-1"
          points={picked ? [{ ...picked, color: "#b8321c", big: true }] : from ? [{ ...from, color: "#2563eb", big: true }] : []}
          onPick={(lon, lat) => setPicked({ lat, lon, nom: "Point sur la carte" })}
        />
        <div className="border-t-2 border-ink bg-white p-4">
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
            className="btn-primary w-full text-lg"
          >
            <Check aria-hidden className="size-5" />
            Valider ce point
          </button>
        </div>
      </div>
    );
  }

  return (
    <main className="mx-auto flex w-full max-w-xl flex-1 flex-col gap-5 px-4 py-4 sm:py-6">
      <SiteHeader size="md" />

      {/* Le « pare-brise » du gbaka : bloc vert, la question en crème, la recherche dedans (refonte V2). */}
      {/* Pas d'overflow-hidden ici : la liste des propositions doit pouvoir déborder du bloc vert. Seul le cercle
          décoratif est rogné, par son propre cadre. */}
      <section className="sticker relative z-10 -mx-4 flex flex-col gap-4 rounded-b-[28px] bg-leaf-700 px-4 pt-5 pb-6 text-cream sm:mx-0 sm:rounded-3xl sm:p-6">
        <span aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit]">
          <span className="absolute -top-8 -right-10 size-44 rounded-full bg-sun-400/15" />
        </span>
        <div className="relative">
          <h1 className="text-[2rem] leading-tight font-extrabold text-white sm:text-4xl">On va où ?</h1>
          <p className="mt-1 text-[0.95rem] text-leaf-100">
            Gbaka, woro-woro, taxi ou à pied, à Abidjan et jusqu&apos;à Bassam. Écris un quartier, un lieu connu ou une phrase.
          </p>
        </div>
        <PlaceSearch
          label="Destination"
          placeholder="Un lieu, ou « de Yopougon à Treichville »"
          near={from}
          onDark
          onSelect={(p) => go(p)}
          onPhrase={searchPhrase}
        />
        {parseState === "attente" && (
          <p role="status" className="flex items-center gap-2 text-sm text-leaf-100">
            <LoaderCircle aria-hidden className="size-4 animate-spin" />
            Lecture de ta phrase…
          </p>
        )}
        {parseState === "erreur" && (
          <p role="alert" className="rounded-xl bg-white px-3 py-2 text-sm text-red-800">
            Impossible de lire ta phrase (connexion ?). Cherche la destination seule.
          </p>
        )}
        {parsed && (
          <ParsedChoice
            key={parsed.requete}
            parsed={parsed}
            canUsePosition={geo.status === "ok"}
            onDone={(dest, start) => finishPhrase(parsed, dest, start)}
            onCancel={() => setParsed(null)}
          />
        )}
        <button
          type="button"
          onClick={() => setPicking("destination")}
          className="inline-flex min-h-11 cursor-pointer items-center gap-2 self-start rounded-full border-2 border-cream/70 px-4 text-sm font-semibold text-cream transition-colors duration-150 hover:bg-leaf-800"
        >
          <MapIcon aria-hidden className="size-4" />
          Choisir sur la carte
        </button>
      </section>

      <section aria-label="Raccourcis" className="flex flex-col gap-3">
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={showNear} aria-pressed={!!near} className={`chip ${near ? "border-brand-600 bg-brand-50 text-brand-800" : ""}`}>
            <LocateFixed aria-hidden className="size-4 text-brand-600" />
            Près de moi
          </button>
          {saved.frequentes.map((p) => (
            <button type="button" key={`f${p.lat}${p.lon}`} onClick={() => go(p)} className="chip">
              <Star aria-hidden className="size-4 fill-sun-400 text-sun-500" />
              {p.nom}
            </button>
          ))}
        </div>

        {saved.recentes.length > 0 && (
          <div className="flex flex-col gap-2">
            <h2 className="text-lg font-bold">Récents</h2>
            <ul className="card divide-y divide-line overflow-hidden p-0">
              {saved.recentes.map((p) => (
                <li key={`r${p.lat}${p.lon}`}>
                  <button
                    type="button"
                    onClick={() => go(p)}
                    className="flex min-h-14 w-full cursor-pointer items-center gap-3 px-4 py-2.5 text-left transition-colors duration-150 hover:bg-cream"
                  >
                    <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-cream-200 text-stone-600">
                      <History aria-hidden className="size-5" />
                    </span>
                    <span className="min-w-0 flex-1 truncate font-semibold">{p.nom}</span>
                    <ChevronRight aria-hidden className="size-4 text-stone-400" />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}

        {near && (
          <div className="card p-4">
            <p className="mb-1 text-sm font-semibold text-stone-700">Arrêts desservis près de toi</p>
            {near.length === 0 && <p className="text-sm text-stone-600">Aucun arrêt connu à moins de 2 km.</p>}
            <ul className="divide-y divide-line">
              {near.map((p) => (
                <li key={p.slug}>
                  <Link href={`/arret/${p.slug}`} className="flex min-h-12 items-center justify-between gap-3 py-2 hover:text-brand-700">
                    <span className="flex items-center gap-2 font-medium">
                      <MapPin aria-hidden className="size-4 text-leaf-600" />
                      {p.nom}
                    </span>
                    <span className="text-sm whitespace-nowrap text-stone-600">
                      {meters(p.distance_m ?? 0)} · {p.nb_lignes} ligne{(p.nb_lignes ?? 0) > 1 ? "s" : ""}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      <section aria-label="Départ et heure" className="card flex flex-col gap-4 p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-full bg-leaf-50 text-leaf-700">
              <Navigation aria-hidden className="size-4" />
            </span>
            <div>
              <p className="text-sm text-stone-600">Départ</p>
              <p className="font-semibold">
                {depart
                  ? depart.nom
                  : geo.status === "ok"
                    ? `Ma position (à ${meters(geo.precision_m)} près)`
                    : geo.status === "attente"
                      ? "Recherche de ta position…"
                      : "Position indisponible : indique ton départ"}
              </p>
            </div>
          </div>
          {!editDepart && (
            <button type="button" onClick={() => setEditDepart(true)} className="link min-h-11 px-1 text-sm">
              Changer
            </button>
          )}
        </div>
        {(editDepart || geo.status === "refusee" || geo.status === "indisponible") && !depart && (
          <div className="flex flex-col gap-2">
            <PlaceSearch label="D'où pars-tu ?" placeholder="Arrêt de départ" autoFocus={editDepart} onSelect={chooseDepart} />
            <div className="flex gap-4 text-sm">
              <button type="button" onClick={() => setPicking("depart")} className="link min-h-11">
                Choisir sur la carte
              </button>
              {geo.status !== "ok" && (
                <button type="button" onClick={askGeo} className="link min-h-11">
                  Réessayer le GPS
                </button>
              )}
            </div>
          </div>
        )}
        {depart && (
          <button type="button" onClick={() => setDepart(null)} className="link min-h-11 self-start text-sm">
            Revenir à ma position
          </button>
        )}
        <label className="flex items-center justify-between gap-3 border-t border-line pt-4">
          <span className="flex items-center gap-3">
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-sun-100 text-ink">
              <Clock aria-hidden className="size-4" />
            </span>
            <span className="text-sm text-stone-600">Heure de départ</span>
          </span>
          <span className="flex items-center gap-2">
            <input
              type="time"
              value={heure}
              onChange={(e) => setHeure(e.target.value)}
              className="min-h-11 rounded-xl border-2 border-line bg-white px-3 font-medium focus:border-ink"
            />
            {heure ? (
              <button type="button" onClick={() => setHeure("")} className="link min-h-11 text-sm">
                Maintenant
              </button>
            ) : (
              <span className="text-sm text-stone-600">maintenant</span>
            )}
          </span>
        </label>
        {destination && from && (
          <button type="button" onClick={() => go(destination)} className="btn-primary text-lg">
            Itinéraires vers {destination.nom}
            <ArrowRight aria-hidden className="size-5" />
          </button>
        )}
      </section>

      <p className="flex items-start gap-2.5 rounded-xl bg-sun-100 px-3.5 py-3 text-sm text-[#5a3d00]">
        <CircleDollarSign aria-hidden className="mt-0.5 size-5 shrink-0" />
        <span>
          Les prix viennent des voyageurs. Tu as payé un trajet ? Ouvre la ligne et{" "}
          <Link href="/lignes" className="font-semibold underline underline-offset-2">
            dis-nous combien
          </Link>
          .
        </span>
      </p>

      <footer className="mt-auto flex flex-col gap-2 border-t border-line pt-4 text-xs leading-relaxed text-stone-600">
        <nav aria-label="Pages d'information" className="flex flex-wrap gap-x-4 text-sm font-medium text-stone-700">
          <Link href="/vehicules" className="min-h-11 content-center hover:text-brand-700 hover:underline">
            Les véhicules
          </Link>
          <Link href="/lignes" className="min-h-11 content-center hover:text-brand-700 hover:underline">
            Toutes les lignes
          </Link>
          <Link href="/a-propos" className="min-h-11 content-center hover:text-brand-700 hover:underline">
            À propos
          </Link>
        </nav>
        <p>
          Informations indicatives : temps et attentes estimés, à vérifier sur place. Données : GTFS Abidjan 2023 (CC BY-NC 4.0),
          contributeurs OpenStreetMap.
        </p>
      </footer>
    </main>
  );
}

/** Phrase lue mais pas tranchée : l'usager choisit le bon lieu pour chaque moitié. */
function ParsedChoice({
  parsed,
  canUsePosition,
  onDone,
  onCancel,
}: {
  parsed: ParsedQuery;
  canUsePosition: boolean;
  onDone: (dest: Place, start: Place | null) => void;
  onCancel: () => void;
}) {
  const d = parsed.destination;
  const s = parsed.depart;
  const [dest, setDest] = useState<Place | null>(d?.auto ? d.lieux[0] : null);
  // undefined : pas encore choisi ; null : ma position.
  const [start, setStart] = useState<Place | null | undefined>(s ? (s.auto ? s.lieux[0] : undefined) : null);

  if (!d?.lieux.length) {
    return (
      <div role="alert" className="rounded-2xl border-2 border-ink bg-sun-100 p-3 text-sm text-ink">
        {d ? <>Aucun lieu connu pour « {d.texte} ».</> : <>Je n&apos;ai pas trouvé de destination dans « {parsed.requete} ».</>}{" "}
        Essaie un nom d&apos;arrêt, de quartier ou de lieu connu.
        <button type="button" onClick={onCancel} className="ml-2 cursor-pointer font-semibold underline">
          Fermer
        </button>
      </div>
    );
  }

  const ready = dest && start !== undefined;
  return (
    <div className="flex flex-col gap-3 rounded-2xl border-2 border-ink bg-white p-4 text-ink">
      {s && (
        <Candidates
          title={`Départ : « ${s.texte} »`}
          side={s}
          value={start}
          onPick={setStart}
          extra={canUsePosition ? { label: "Ma position", picked: start === null, onPick: () => setStart(null) } : undefined}
        />
      )}
      <Candidates title={`Destination : « ${d.texte} »`} side={d} value={dest} onPick={setDest} />
      <div className="flex gap-2">
        <button
          type="button"
          disabled={!ready}
          onClick={() => dest && start !== undefined && onDone(dest, start)}
          className="btn-primary flex-1"
        >
          Voir les itinéraires
        </button>
        <button type="button" onClick={onCancel} className="btn-secondary">
          Annuler
        </button>
      </div>
    </div>
  );
}

function Candidates({
  title,
  side,
  value,
  onPick,
  extra,
}: {
  title: string;
  side: ParsedSide;
  value: Place | null | undefined;
  onPick: (p: Place) => void;
  extra?: { label: string; picked: boolean; onPick: () => void };
}) {
  const item = (picked: boolean) =>
    `flex min-h-11 w-full cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-left ${picked ? "bg-brand-50 ring-2 ring-brand-600" : "hover:bg-cream"}`;
  return (
    <div>
      <p className="mb-1 text-sm font-semibold text-stone-700">{title}</p>
      {side.lieux.length === 0 && <p className="text-sm text-stone-600">Aucun lieu connu sous ce nom.</p>}
      <ul className="flex flex-col">
        {extra && (
          <li>
            <button type="button" onClick={extra.onPick} className={item(extra.picked)}>
              <LocateFixed aria-hidden className="size-4 text-brand-600" />
              {extra.label}
            </button>
          </li>
        )}
        {side.lieux.map((p) => (
          <li key={`${p.type}-${p.slug ?? p.id}`}>
            <button type="button" onClick={() => onPick(p)} className={item(value === p)}>
              <MapPin aria-hidden className="size-4 shrink-0 text-leaf-600" />
              <span>
                <span className="block font-medium">{p.nom}</span>
                <span className="block text-xs text-stone-600">{placeDetails(p)}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
