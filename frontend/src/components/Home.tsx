"use client";

import Logo from "@/components/Logo";
import Link from "next/link";
import AccountLink from "@/components/AccountLink";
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
        <Logo />
        <nav className="flex items-center gap-4">
          <Link href="/lignes" className="text-sm text-stone-600 underline-offset-4 hover:underline">
            Toutes les lignes
          </Link>
          <AccountLink />
        </nav>
      </header>

      <section className="flex flex-col gap-3">
        <h1 className="text-3xl font-bold">Où vas-tu ?</h1>
        <PlaceSearch
          label="Destination"
          placeholder="Un lieu, ou « de Yop Sicogi à l'ESATIC »"
          near={from}
          onSelect={(p) => go(p)}
          onPhrase={searchPhrase}
        />
        {parseState === "attente" && <p className="text-sm text-stone-500">Lecture de ta phrase…</p>}
        {parseState === "erreur" && (
          <p className="text-sm text-red-700">Impossible de lire ta phrase (connexion ?). Cherche la destination seule.</p>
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
                      {meters(p.distance_m ?? 0)} · {p.nb_lignes} ligne{(p.nb_lignes ?? 0) > 1 ? "s" : ""}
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
        <Link href="/vehicules" className="underline underline-offset-2">
          Les véhicules
        </Link>{" "}
        ·{" "}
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
      <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
        {d ? <>Aucun lieu connu pour « {d.texte} ».</> : <>Je n&apos;ai pas trouvé de destination dans « {parsed.requete} ».</>}{" "}
        Essaie un nom d&apos;arrêt, de quartier ou de lieu connu.
        <button type="button" onClick={onCancel} className="ml-2 underline">
          Fermer
        </button>
      </div>
    );
  }

  const ready = dest && start !== undefined;
  return (
    <div className="flex flex-col gap-3 rounded-xl border border-stone-200 bg-white p-3">
      {s && (
        <Candidates
          title={`Départ : « ${s.texte} »`}
          side={s}
          value={start}
          onPick={setStart}
          extra={canUsePosition ? { label: "📍 Ma position", picked: start === null, onPick: () => setStart(null) } : undefined}
        />
      )}
      <Candidates title={`Destination : « ${d.texte} »`} side={d} value={dest} onPick={setDest} />
      <div className="flex gap-2">
        <button
          type="button"
          disabled={!ready}
          onClick={() => dest && start !== undefined && onDone(dest, start)}
          className="flex-1 rounded-xl bg-orange-600 py-2 font-semibold text-white disabled:opacity-40"
        >
          Voir les itinéraires
        </button>
        <button type="button" onClick={onCancel} className="rounded-xl border border-stone-300 px-3 py-2 text-stone-700">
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
    `w-full rounded-lg px-2 py-1.5 text-left ${picked ? "bg-orange-100" : "hover:bg-stone-50"}`;
  return (
    <div>
      <p className="mb-1 text-sm font-medium text-stone-700">{title}</p>
      {side.lieux.length === 0 && <p className="text-sm text-stone-500">Aucun lieu connu sous ce nom.</p>}
      <ul className="flex flex-col">
        {extra && (
          <li>
            <button type="button" onClick={extra.onPick} className={item(extra.picked)}>
              {extra.label}
            </button>
          </li>
        )}
        {side.lieux.map((p) => (
          <li key={`${p.type}-${p.slug ?? p.id}`}>
            <button type="button" onClick={() => onPick(p)} className={item(value === p)}>
              <span className="block">{p.nom}</span>
              <span className="block text-xs text-stone-500">{placeDetails(p)}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
