"use client";

import { useRef, useState } from "react";
import NeedAccount from "./NeedAccount";
import { deleteFare, sendFare, type Errors, type Sent } from "@/lib/fares";
import { fcfa } from "@/lib/format";
import { useSession } from "@/lib/session";
import type { FareTarget } from "@/lib/types";

// F7 : montant (boutons rapides + saisie libre), tronçon pré-rempli, heure du paiement modifiable sur 2 h.
const QUICK = [100, 150, 200, 250, 300, 500, 1000];
const WHEN = [
  { label: "À l'instant", minutes: 0 },
  { label: "Il y a 30 min", minutes: 30 },
  { label: "Il y a 1 h", minutes: 60 },
  { label: "Il y a 1 h 30", minutes: 90 },
  { label: "Il y a 2 h", minutes: 110 },
];

/** Bouton « Signaler le prix » et sa fenêtre. */
export default function FareReport({ target, label = "Signaler le prix", onSent }: {
  target: FareTarget;
  label?: string;
  onSent?: () => void;
}) {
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
        className="rounded-full border border-orange-300 bg-orange-50 px-3 py-1 text-sm font-medium text-orange-800 hover:bg-orange-100"
      >
        {label}
      </button>
      <dialog
        ref={dialog}
        onClose={() => setOpen(false)}
        className="m-auto w-[min(28rem,calc(100%-2rem))] rounded-2xl p-0 backdrop:bg-black/40"
      >
        {open && <Sheet target={target} close={() => dialog.current?.close()} onSent={onSent} />}
      </dialog>
    </>
  );
}

function Sheet({ target, close, onSent }: { target: FareTarget; close: () => void; onSent?: () => void }) {
  const user = useSession();
  const [amount, setAmount] = useState<number | null>(null);
  const [other, setOther] = useState("");
  const [when, setWhen] = useState(0);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [sent, setSent] = useState<Sent | null>(null);
  const [cancelled, setCancelled] = useState(false);
  const [queued, setQueued] = useState(false);

  const value = amount ?? (other ? Number(other) : null);

  async function submit() {
    if (!value) return;
    setBusy(true);
    setErrors({});
    try {
      const r = await sendFare(target, value, new Date(Date.now() - WHEN[when].minutes * 60_000));
      if (r.ok && r.queued) setQueued(true);
      else if (r.ok) {
        setSent(r.data);
        onSent?.();
      } else setErrors(r.errors);
    } catch {
      setErrors({ detail: "Pas de connexion internet. Réessaie quand tu as du réseau." });
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    if (!sent) return;
    setBusy(true);
    const err = await deleteFare(sent.id).catch(() => "Pas de connexion internet.");
    setBusy(false);
    if (err) setErrors({ detail: err });
    else {
      setCancelled(true);
      onSent?.();
    }
  }

  const header = (
    <div className="flex items-start justify-between gap-3 border-b border-stone-100 px-4 py-3">
      <div>
        <h2 className="font-semibold">Tu l&apos;as payé combien ?</h2>
        <p className="text-sm text-stone-600">{target.libelle}</p>
      </div>
      <button type="button" onClick={close} aria-label="Fermer" className="rounded-lg px-2 text-xl text-stone-500 hover:bg-stone-100">
        ×
      </button>
    </div>
  );

  if (user === undefined) return <>{header}<p className="p-4 text-sm text-stone-500">Chargement…</p></>;

  if (!user) {
    return (
      <>
        {header}
        <NeedAccount action="signaler un prix" />
      </>
    );
  }

  if (queued)
    return (
      <>
        {header}
        <div className="flex flex-col gap-3 p-4">
          <p className="rounded-xl bg-sky-50 px-3 py-2 text-sm text-sky-900">
            Pas de réseau : ton signalement est gardé sur ce téléphone et sera envoyé tout seul au retour du réseau.
          </p>
          <button type="button" onClick={close} className="rounded-xl bg-orange-600 px-4 py-3 font-semibold text-white">
            Fermer
          </button>
        </div>
      </>
    );

  if (sent) {
    const until = new Date(sent.supprimable_jusqu_a).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
    return (
      <>
        {header}
        <div className="flex flex-col gap-3 p-4">
          <p className={`rounded-xl px-3 py-2 text-sm ${cancelled ? "bg-stone-100 text-stone-700" : sent.statut === "valide" ? "bg-green-50 text-green-800" : "bg-amber-50 text-amber-900"}`}>
            {cancelled ? "Signalement annulé." : `${sent.message} (${fcfa(sent.montant_fcfa)} FCFA)`}
          </p>
          {errors.detail && <p className="text-sm text-red-700">{errors.detail}</p>}
          {!cancelled && (
            <button type="button" onClick={cancel} disabled={busy} className="text-sm text-stone-600 underline underline-offset-4 disabled:opacity-60">
              Annuler ce signalement (possible jusqu&apos;à {until})
            </button>
          )}
          <button type="button" onClick={close} className="rounded-xl bg-orange-600 px-4 py-3 font-semibold text-white">
            Fermer
          </button>
        </div>
      </>
    );
  }

  return (
    <>
      {header}
      <div className="flex flex-col gap-4 p-4">
        <fieldset>
          <legend className="mb-2 text-sm font-medium">Montant (FCFA)</legend>
          <div className="grid grid-cols-4 gap-2">
            {QUICK.map((q) => (
              <button
                key={q}
                type="button"
                aria-pressed={amount === q}
                onClick={() => {
                  setAmount(q);
                  setOther("");
                }}
                className={`rounded-xl border py-2.5 text-base font-medium ${amount === q ? "border-orange-600 bg-orange-600 text-white" : "border-stone-300 bg-white hover:bg-orange-50"}`}
              >
                {fcfa(q)}
              </button>
            ))}
            <input
              type="number"
              inputMode="numeric"
              min={50}
              max={5000}
              step={25}
              placeholder="Autre"
              aria-label="Autre montant en FCFA"
              value={other}
              onChange={(e) => {
                setOther(e.target.value);
                setAmount(null);
              }}
              className={`rounded-xl border px-2 py-2.5 text-center text-base outline-none focus:ring-2 focus:ring-orange-200 ${other ? "border-orange-600" : "border-stone-300"}`}
            />
          </div>
          {errors.montant_fcfa && <p className="mt-1 text-sm text-red-700">{errors.montant_fcfa}</p>}
        </fieldset>

        <label className="flex flex-col gap-1.5">
          <span className="text-sm font-medium">Payé</span>
          <select
            value={when}
            onChange={(e) => setWhen(Number(e.target.value))}
            className="rounded-xl border border-stone-300 bg-white px-3 py-2.5 text-base"
          >
            {WHEN.map((w, i) => (
              <option key={w.minutes} value={i}>
                {w.label}
              </option>
            ))}
          </select>
          {errors.paye_le && <span className="text-sm text-red-700">{errors.paye_le}</span>}
        </label>

        {(errors.detail || errors.ligne || errors.vers || errors.depuis) && (
          <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
            {errors.detail ?? errors.ligne ?? errors.vers ?? errors.depuis}
          </p>
        )}

        <button
          type="button"
          onClick={submit}
          disabled={!value || busy}
          className="rounded-xl bg-orange-600 px-4 py-3 font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
        >
          {busy ? "Envoi…" : value ? `Envoyer ${fcfa(value)} FCFA` : "Choisis un montant"}
        </button>
        <p className="text-xs text-stone-500">
          Publié sans ton nom, combiné aux autres signalements (CC BY-NC 4.0). Tu peux l&apos;annuler pendant 1 h.
        </p>
      </div>
    </>
  );
}
