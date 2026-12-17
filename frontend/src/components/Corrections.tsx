"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { confirmCorrection, openCorrections, sendCorrection, type CorrectionSent } from "@/lib/corrections";
import type { Errors } from "@/lib/fares";
import { useSession } from "@/lib/session";
import type { Correction, CorrectionTarget, CorrectionType } from "@/lib/types";
import NeedAccount from "./NeedAccount";

const MapView = dynamic(() => import("./MapView"), {
  ssr: false,
  loading: () => <div className="h-56 w-full animate-pulse rounded-xl bg-cream-200" />,
});

// F8 : ce que l'on peut corriger, selon la page.
const CHOICES: Record<CorrectionTarget["kind"], { type: CorrectionType; label: string }[]> = {
  ligne: [
    { type: "arret_manquant", label: "Il manque un arrêt" },
    { type: "ligne_modifiee", label: "Le trajet a changé" },
    { type: "ligne_inexistante", label: "Cette ligne n'existe plus" },
  ],
  lieu: [
    { type: "nom_arret", label: "On l'appelle aussi autrement" },
    { type: "arret_deplace", label: "Il est mal placé sur la carte" },
  ],
  reseau: [{ type: "nouvelle_ligne", label: "Une ligne manque" }],
};

const VEHICULES = [
  { value: "gbaka", label: "Gbaka" },
  { value: "voiture_6_places", label: "Voiture 6 places (woro-woro banalisé)" },
  { value: "woro_communal", label: "Woro-woro communal" },
];

const TITLES: Record<CorrectionTarget["kind"], string> = {
  ligne: "Une erreur sur cette ligne ?",
  lieu: "Une erreur sur cet arrêt ?",
  reseau: "Une ligne manque ?",
};

/** Corrections d'une ligne, d'un arrêt ou du réseau : celles en attente (à confirmer) et le bouton pour signaler. */
export default function Corrections({ target }: { target: CorrectionTarget }) {
  const [list, setList] = useState<Correction[] | null>(null);
  const key = JSON.stringify(target);

  useEffect(() => {
    let live = true;
    openCorrections(target)
      .then((l) => live && setList(l))
      .catch(() => live && setList([]));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  return (
    <section className="card p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold">{TITLES[target.kind]}</h2>
          <p className="text-sm text-stone-600">Dis-le : chaque correction est vérifiée avant d&apos;être appliquée.</p>
        </div>
        <ReportButton target={target} onSent={(c) => setList((l) => [c, ...(l ?? [])])} />
      </div>
      {list && list.length > 0 && (
        <div className="mt-3">
          <h3 className="text-sm font-medium text-stone-700">Déjà signalé, en attente de vérification</h3>
          <ul className="mt-1 divide-y divide-line">
            {list.map((c) => (
              <OpenItem key={c.id} c={c} onChange={(n) => setList((l) => l?.map((x) => (x.id === n.id ? n : x)) ?? null)} />
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function OpenItem({ c, onChange }: { c: Correction; onChange: (c: Correction) => void }) {
  const user = useSession();
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [done, setDone] = useState(false);

  async function confirm() {
    setBusy(true);
    setNote("");
    const r = await confirmCorrection(c.id, c.resume);
    setBusy(false);
    if (r.ok && r.queued) {
      setNote("Pas de réseau : ta confirmation partira au retour du réseau.");
      setDone(true);
    } else if (r.ok) {
      onChange(r.data);
      setDone(true);
    } else setNote(r.error);
  }

  const suite = typeof window === "undefined" ? "" : encodeURIComponent(window.location.pathname);
  return (
    <li className="flex flex-wrap items-start justify-between gap-2 py-2 text-sm">
      <div className="min-w-0">
        <p className="font-medium">{c.resume}</p>
        {c.description && <p className="text-stone-600">{c.description}</p>}
        <p className="text-xs text-stone-600">
          {c.nb_confirmations > 0
            ? `Confirmé par ${c.nb_confirmations} autre${c.nb_confirmations > 1 ? "s" : ""} passager${c.nb_confirmations > 1 ? "s" : ""}`
            : "Pas encore confirmé"}
        </p>
        {note && <p className="text-xs text-red-700">{note}</p>}
      </div>
      {user === null ? (
        <Link href={`/connexion?suite=${suite}`} className="link min-h-10 shrink-0 content-center text-sm">
          Me connecter pour confirmer
        </Link>
      ) : (
        <button
          type="button"
          onClick={confirm}
          disabled={busy || done || user === undefined}
          className="btn-secondary min-h-10 shrink-0 rounded-full px-3 py-1 text-sm"
        >
          {done ? "Confirmé" : busy ? "…" : "Je confirme"}
        </button>
      )}
    </li>
  );
}

function ReportButton({ target, onSent }: { target: CorrectionTarget; onSent: (c: Correction) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => {
          setOpen(true);
          dialog.current?.showModal();
        }}
        className="chip border-brand-300 bg-brand-50 font-semibold text-brand-800 hover:border-brand-700"
      >
        {target.kind === "reseau" ? "Proposer une ligne" : "Signaler une correction"}
      </button>
      <dialog
        ref={dialog}
        onClose={() => setOpen(false)}
        className="m-auto w-[min(32rem,calc(100%-2rem))] rounded-3xl border-2 border-ink p-0 backdrop:bg-ink/50"
      >
        {open && <Sheet target={target} close={() => dialog.current?.close()} onSent={onSent} />}
      </dialog>
    </>
  );
}

function Sheet({ target, close, onSent }: { target: CorrectionTarget; close: () => void; onSent: (c: Correction) => void }) {
  const user = useSession();
  const choices = CHOICES[target.kind];
  const [type, setType] = useState<CorrectionType>(choices[0].type);
  const [fields, setFields] = useState<Record<string, string>>({});
  const [point, setPoint] = useState<{ lat: number; lon: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [sent, setSent] = useState<CorrectionSent | null>(null);
  const [queued, setQueued] = useState(false);

  const field = (name: string) => ({
    value: fields[name] ?? "",
    onChange: (e: { target: { value: string } }) => setFields((f) => ({ ...f, [name]: e.target.value })),
  });
  const needsPoint = type === "arret_manquant" || type === "arret_deplace";

  async function submit() {
    setBusy(true);
    setErrors({});
    const body: Record<string, unknown> = { type, ...fields };
    if (target.kind === "ligne") body.ligne = target.ligne;
    if (target.kind === "lieu") body.lieu = target.lieu;
    if (needsPoint && point) body.position = point;
    try {
      const r = await sendCorrection(body, `${CHOICES[target.kind].find((c) => c.type === type)?.label ?? "Correction"}${"nom" in target ? ` · ${target.nom}` : ""}`);
      if (r.ok && r.queued) setQueued(true);
      else if (r.ok) {
        setSent(r.data);
        onSent(r.data);
      } else setErrors(r.errors);
    } catch {
      setErrors({ detail: "Pas de connexion internet. Réessaie quand tu as du réseau." });
    } finally {
      setBusy(false);
    }
  }

  const header = (
    <div className="flex items-start justify-between gap-3 border-b border-line bg-cream px-4 py-3">
      <div>
        <h2 className="font-semibold">{target.kind === "reseau" ? "Proposer une nouvelle ligne" : "Signaler une correction"}</h2>
        {target.kind !== "reseau" && <p className="text-sm text-stone-600">{target.nom}</p>}
      </div>
      <button type="button" onClick={close} aria-label="Fermer" className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-full text-stone-700 hover:bg-cream-200">
        <X aria-hidden className="size-5" />
      </button>
    </div>
  );

  if (user === undefined) return <>{header}<p className="p-4 text-sm text-stone-600">Chargement…</p></>;
  if (!user) return <>{header}<NeedAccount action="signaler une correction" /></>;

  if (queued)
    return (
      <>
        {header}
        <div className="flex flex-col gap-3 p-4">
          <p className="rounded-xl bg-sky-50 px-3 py-2 text-sm text-sky-900">
            Pas de réseau : ton signalement est gardé sur ce téléphone et sera envoyé tout seul au retour du réseau.
          </p>
          <button type="button" onClick={close} className="btn-primary">
            Fermer
          </button>
        </div>
      </>
    );

  if (sent)
    return (
      <>
        {header}
        <div className="flex flex-col gap-3 p-4">
          <p className="rounded-xl bg-leaf-50 px-3 py-2 text-sm text-leaf-800">{sent.message}</p>
          <button type="button" onClick={close} className="btn-primary">
            Fermer
          </button>
        </div>
      </>
    );

  const input = "min-h-12 rounded-xl border-2 border-line bg-white px-3 py-2.5 text-base focus:border-ink";
  const err = (k: string) => errors[k] && <span className="text-sm text-red-700">{errors[k]}</span>;
  const center = target.kind === "lieu" ? [{ lat: target.lat, lon: target.lon, color: "#b8321c", big: true }] : [];
  const stops = target.kind === "ligne" ? target.stops.map((s) => ({ ...s, color: "#b8321c" })) : [];

  return (
    <>
      {header}
      <div className="flex max-h-[75vh] flex-col gap-4 overflow-y-auto p-4">
        {choices.length > 1 && (
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-1 text-sm font-semibold">Qu&apos;est-ce qui ne va pas ?</legend>
            {choices.map((c) => (
              <label key={c.type} className="flex min-h-11 cursor-pointer items-center gap-3 rounded-xl px-2 text-base hover:bg-cream">
                <input
                  type="radio"
                  name="type"
                  checked={type === c.type}
                  onChange={() => {
                    setType(c.type);
                    setErrors({});
                  }}
                  className="size-5 accent-brand-600"
                />
                {c.label}
              </label>
            ))}
          </fieldset>
        )}

        {type === "arret_manquant" && (
          <label className="flex flex-col gap-1.5">
            <span className="text-sm font-semibold">Nom de l&apos;arrêt, comme on le dit</span>
            <input className={input} maxLength={100} placeholder="ex. Carrefour Chien" {...field("nom")} />
            {err("nom")}
          </label>
        )}
        {type === "nom_arret" && (
          <label className="flex flex-col gap-1.5">
            <span className="text-sm font-semibold">L&apos;autre nom de « {target.kind === "lieu" ? target.nom : ""} »</span>
            <input className={input} maxLength={100} placeholder="ex. Carrefour Motar" {...field("alias")} />
            {err("alias")}
          </label>
        )}
        {type === "nouvelle_ligne" && (
          <>
            <label className="flex flex-col gap-1.5">
              <span className="text-sm font-semibold">Véhicule</span>
              <select className={input} {...field("vehicule")}>
                <option value="">Choisis…</option>
                {VEHICULES.map((v) => (
                  <option key={v.value} value={v.value}>
                    {v.label}
                  </option>
                ))}
              </select>
              {err("vehicule")}
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="flex flex-col gap-1.5">
                <span className="text-sm font-semibold">Départ</span>
                <input className={input} maxLength={100} placeholder="ex. Adjamé Liberté" {...field("depart")} />
                {err("depart")}
              </label>
              <label className="flex flex-col gap-1.5">
                <span className="text-sm font-semibold">Arrivée</span>
                <input className={input} maxLength={100} placeholder="ex. Anyama" {...field("arrivee")} />
                {err("arrivee")}
              </label>
            </div>
            <label className="flex flex-col gap-1.5">
              <span className="text-sm font-semibold">Arrêts connus (facultatif)</span>
              <textarea className={input} rows={2} maxLength={1000} {...field("arrets")} />
            </label>
          </>
        )}

        {needsPoint && (
          <div className="flex flex-col gap-1.5">
            <span className="text-sm font-semibold">
              {type === "arret_deplace" ? "Touche la carte là où se trouve vraiment l'arrêt" : "Touche la carte là où se trouve l'arrêt"}
            </span>
            <MapView
              className="h-56 w-full overflow-hidden rounded-xl"
              points={[...stops, ...center, ...(point ? [{ ...point, color: "#2563eb", big: true }] : [])]}
              onPick={(lon, lat) => setPoint({ lat: Math.round(lat * 1e6) / 1e6, lon: Math.round(lon * 1e6) / 1e6 })}
            />
            <span className="text-xs text-stone-600">
              {point ? "Point placé (en bleu). Touche ailleurs pour le déplacer." : "Aucun point placé."}
            </span>
            {err("position")}
          </div>
        )}

        <label className="flex flex-col gap-1.5">
          <span className="text-sm font-semibold">
            {type === "ligne_modifiee" ? "Qu'est-ce qui a changé ?" : "Précisions (facultatif)"}
          </span>
          <textarea className={input} rows={2} maxLength={1000} {...field("description")} />
          {err("description")}
        </label>

        {(errors.detail || errors.type || errors.ligne || errors.lieu) && (
          <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
            {errors.detail ?? errors.type ?? errors.ligne ?? errors.lieu}
          </p>
        )}

        <button
          type="button"
          onClick={submit}
          disabled={busy || (needsPoint && !point)}
          className="btn-primary"
        >
          {busy ? "Envoi…" : needsPoint && !point ? "Place le point sur la carte" : "Envoyer"}
        </button>
        <p className="text-xs text-stone-600">
          Rien n&apos;est modifié sans vérification. Ton pseudo n&apos;est pas montré aux autres passagers.
        </p>
      </div>
    </>
  );
}
