"use client";

import { CloudUpload, WifiOff, X } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { flush, onOutboxChange, pending, type Outcome } from "@/lib/outbox";
import { useSession } from "@/lib/session";

// F9 : bandeau du bas. Hors ligne, il le dit ; il compte les signalements en attente et les envoie
// au retour du réseau (événement online, ouverture de l'app, retour sur l'onglet).

function subscribeOnline(cb: () => void) {
  window.addEventListener("online", cb);
  window.addEventListener("offline", cb);
  return () => {
    window.removeEventListener("online", cb);
    window.removeEventListener("offline", cb);
  };
}

let snapshot: { raw: string; count: number } = { raw: "", count: 0 };
function pendingCount() {
  const raw = typeof localStorage === "undefined" ? "" : (localStorage.getItem("bt-outbox") ?? "");
  if (raw !== snapshot.raw) snapshot = { raw, count: pending().length };
  return snapshot.count;
}

export default function NetworkStatus() {
  const online = useSyncExternalStore(subscribeOnline, () => navigator.onLine, () => true);
  const count = useSyncExternalStore(onOutboxChange, pendingCount, () => 0);
  const [result, setResult] = useState<Outcome | null>(null);
  const user = useSession();

  const send = useCallback(async () => {
    if (!navigator.onLine || pending().length === 0) return;
    const r = await flush();
    setResult(r.envoyes || r.refus.length || r.session ? r : null);
  }, []);

  useEffect(() => {
    // Différé d'un tour : setResult n'est pas appelé pendant l'effet lui-même.
    const t = setTimeout(send, 0);
    const visible = () => document.visibilityState === "visible" && send();
    window.addEventListener("online", send);
    document.addEventListener("visibilitychange", visible);
    return () => {
      clearTimeout(t);
      window.removeEventListener("online", send);
      document.removeEventListener("visibilitychange", visible);
    };
  }, [send]);

  // Après une reconnexion, on renvoie ce qui attendait la session.
  useEffect(() => {
    if (!user) return;
    const t = setTimeout(send, 0);
    return () => clearTimeout(t);
  }, [user, send]);

  const s = (n: number) => (n > 1 ? "s" : "");
  const lines: React.ReactNode[] = [];
  if (!online) lines.push("Hors ligne : tu vois les pages déjà consultées sur ce téléphone.");
  if (count > 0 && !result?.session)
    lines.push(`${count} signalement${s(count)} en attente, envoyé${s(count)} au retour du réseau.`);
  if (result?.envoyes) lines.push(`${result.envoyes} signalement${s(result.envoyes)} en attente envoyé${s(result.envoyes)}, merci !`);
  for (const r of result?.refus ?? []) lines.push(`Non retenu : ${r.libelle} (${r.raison})`);
  if (result?.session && count > 0)
    lines.push(
      <>
        {count} signalement{s(count)} en attente : ta session a expiré,{" "}
        <Link href="/connexion" className="font-semibold underline underline-offset-2">
          reconnecte-toi
        </Link>{" "}
        pour les envoyer.
      </>,
    );
  if (!lines.length) return null;

  return (
    <div role="status" className="fixed inset-x-0 bottom-0 z-50 p-2">
      <div className="mx-auto flex max-w-xl items-start gap-3 rounded-2xl border-2 border-ink bg-leaf-800 px-4 py-3 text-sm text-white shadow-lg">
        {online ? <CloudUpload aria-hidden className="mt-0.5 size-4 shrink-0 text-sun-400" /> : <WifiOff aria-hidden className="mt-0.5 size-4 shrink-0 text-sun-400" />}
        <div className="min-w-0 flex-1 space-y-1">
          {lines.map((l, i) => (
            <p key={i}>{l}</p>
          ))}
        </div>
        {result && (
          <button type="button" onClick={() => setResult(null)} aria-label="Fermer" className="-m-2 grid size-10 shrink-0 cursor-pointer place-items-center rounded-full text-leaf-100 hover:bg-leaf-700 hover:text-white">
            <X aria-hidden className="size-4" />
          </button>
        )}
      </div>
    </div>
  );
}
