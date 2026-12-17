"use client";

import { useRef, useState } from "react";
import { X } from "lucide-react";
import NeedAccount from "./NeedAccount";
import type { Errors } from "@/lib/fares";
import { useSession } from "@/lib/session";
import { deleteTime, sendDuration, sendWait, type TimeSent, type TimeTarget } from "@/lib/times";

// F8 : temps d'attente (minutes avant d'avoir une place) et durée de trajet (durée + heure d'arrivée).
const WAIT_QUICK = [0, 5, 10, 15, 20, 30, 45, 60, 90, 120];
const DURATION_QUICK = [10, 15, 20, 30, 45, 60, 90, 120];
const ARRIVED = [
  { label: "À l'instant", minutes: 0 },
  { label: "Il y a 15 min", minutes: 15 },
  { label: "Il y a 30 min", minutes: 30 },
  { label: "Il y a 1 h", minutes: 60 },
  { label: "Il y a 2 h", minutes: 120 },
  { label: "Il y a 4 h", minutes: 240 },
];

const TEXT = {
  attente: {
    button: "Signaler l'attente",
    title: "Tu as attendu combien de temps ?",
    hint: "Minutes écoulées avant d'avoir eu une place dans un véhicule de cette ligne.",
    action: "signaler une attente",
  },
  duree: {
    button: "Signaler la durée",
    title: "Le trajet a duré combien de temps ?",
    hint: "De la montée dans le véhicule jusqu'à la descente.",
    action: "signaler une durée",
  },
};

function label(min: number): string {
  if (min === 0) return "0 min";
  if (min < 60) return `${min} min`;
  return min % 60 ? `${Math.floor(min / 60)} h ${min % 60}` : `${min / 60} h`;
}

/** Bouton « Signaler l'attente » ou « Signaler la durée » et sa fenêtre. */
export default function TimeReport({ target }: { target: TimeTarget }) {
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
        {TEXT[target.kind].button}
      </button>
      <dialog
        ref={dialog}
        onClose={() => setOpen(false)}
        className="m-auto w-[min(28rem,calc(100%-2rem))] rounded-3xl border-2 border-ink p-0 backdrop:bg-ink/50"
      >
        {open && <Sheet target={target} close={() => dialog.current?.close()} />}
      </dialog>
    </>
  );
}

function Sheet({ target, close }: { target: TimeTarget; close: () => void }) {
  const user = useSession();
  const text = TEXT[target.kind];
  const quick = target.kind === "attente" ? WAIT_QUICK : DURATION_QUICK;
  const [minutes, setMinutes] = useState<number | null>(null);
  const [other, setOther] = useState("");
  const [arrived, setArrived] = useState(0);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [sent, setSent] = useState<TimeSent | null>(null);
  const [cancelled, setCancelled] = useState(false);

  const value = minutes ?? (other !== "" ? Number(other) : null);
  const min = target.kind === "attente" ? 0 : 1;

  async function submit() {
    if (value === null || Number.isNaN(value)) return;
    setBusy(true);
    setErrors({});
    const r =
      target.kind === "attente"
        ? await sendWait(target, value)
        : await sendDuration(target, value, new Date(Date.now() - ARRIVED[arrived].minutes * 60_000));
    setBusy(false);
    if (r.ok) setSent(r.data);
    else setErrors(r.errors);
  }

  async function cancel() {
    if (!sent) return;
    setBusy(true);
    const err = await deleteTime(target.kind, sent.id);
    setBusy(false);
    if (err) setErrors({ detail: err });
    else setCancelled(true);
  }

  const header = (
    <div className="flex items-start justify-between gap-3 border-b border-line bg-cream px-4 py-3">
      <div>
        <h2 className="font-semibold">{text.title}</h2>
        <p className="text-sm text-stone-600">{target.libelle}</p>
      </div>
      <button type="button" onClick={close} aria-label="Fermer" className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-full text-stone-700 hover:bg-cream-200">
        <X aria-hidden className="size-5" />
      </button>
    </div>
  );

  if (user === undefined) return <>{header}<p className="p-4 text-sm text-stone-600">Chargement…</p></>;
  if (!user) return <>{header}<NeedAccount action={text.action} /></>;

  if (sent) {
    const until = new Date(sent.supprimable_jusqu_a).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
    return (
      <>
        {header}
        <div className="flex flex-col gap-3 p-4">
          <p className={`rounded-xl px-3 py-2 text-sm ${cancelled ? "bg-cream-200 text-stone-700" : "bg-leaf-50 text-leaf-800"}`}>
            {cancelled ? "Signalement annulé." : `${sent.message} (${label(value ?? 0)})`}
          </p>
          {errors.detail && <p className="text-sm text-red-700">{errors.detail}</p>}
          {!cancelled && (
            <button type="button" onClick={cancel} disabled={busy} className="text-sm text-stone-600 underline underline-offset-4 disabled:opacity-60">
              Annuler ce signalement (possible jusqu&apos;à {until})
            </button>
          )}
          <button type="button" onClick={close} className="btn-primary">
            Fermer
          </button>
        </div>
      </>
    );
  }

  const fieldError = errors.attente_min ?? errors.arrive_le ?? errors.monte_le;
  return (
    <>
      {header}
      <div className="flex flex-col gap-4 p-4">
        <fieldset>
          <legend className="mb-1 text-sm font-medium">{target.kind === "attente" ? "Attente" : "Durée"}</legend>
          <p className="mb-2 text-xs text-stone-600">{text.hint}</p>
          <div className="grid grid-cols-4 gap-2">
            {quick.map((q) => (
              <button
                key={q}
                type="button"
                aria-pressed={minutes === q}
                onClick={() => {
                  setMinutes(q);
                  setOther("");
                }}
                className={`min-h-12 cursor-pointer rounded-xl border-2 text-base font-semibold transition-colors duration-150 ${minutes === q ? "border-ink bg-brand-600 text-white" : "border-line bg-white hover:border-ink"}`}
              >
                {label(q)}
              </button>
            ))}
            <input
              type="number"
              inputMode="numeric"
              min={min}
              max={target.kind === "attente" ? 240 : 360}
              placeholder="Autre"
              aria-label="Autre durée en minutes"
              value={other}
              onChange={(e) => {
                setOther(e.target.value);
                setMinutes(null);
              }}
              className={`min-h-12 rounded-xl border-2 px-2 text-center text-base focus:border-ink ${other ? "border-brand-600" : "border-line"}`}
            />
          </div>
          {fieldError && <p className="mt-1 text-sm text-red-700">{fieldError}</p>}
        </fieldset>

        {target.kind === "duree" && (
          <label className="flex flex-col gap-1.5">
            <span className="text-sm font-medium">Arrivé</span>
            <select
              value={arrived}
              onChange={(e) => setArrived(Number(e.target.value))}
              className="min-h-12 rounded-xl border-2 border-line bg-white px-3 py-2.5 text-base focus:border-ink"
            >
              {ARRIVED.map((a, i) => (
                <option key={a.minutes} value={i}>
                  {a.label}
                </option>
              ))}
            </select>
          </label>
        )}

        {(errors.detail || errors.ligne || errors.arret || errors.direction || errors.vers || errors.depuis) && (
          <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
            {errors.detail ?? errors.ligne ?? errors.arret ?? errors.direction ?? errors.vers ?? errors.depuis}
          </p>
        )}

        <button type="button" onClick={submit} disabled={value === null || Number.isNaN(value) || busy} className="btn-primary">
          {busy ? "Envoi…" : value !== null && !Number.isNaN(value) ? `Envoyer ${label(value)}` : "Choisis une durée"}
        </button>
        <p className="text-xs text-stone-600">
          Publié sans ton nom, combiné aux autres signalements (CC BY-NC 4.0). Tu peux l&apos;annuler pendant 1 h.
        </p>
      </div>
    </>
  );
}
