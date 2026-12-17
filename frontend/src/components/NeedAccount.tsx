"use client";

import Link from "next/link";

/** Invitation à se connecter avant de signaler (RG01), avec retour sur la page courante. */
export default function NeedAccount({ action }: { action: string }) {
  const suite = encodeURIComponent(window.location.pathname + window.location.search);
  return (
    <div className="flex flex-col gap-3 p-4">
      <p className="text-sm text-stone-700">
        Il faut un compte pour {action}. C&apos;est rapide, et ça aide les autres passagers.
      </p>
      <Link href={`/connexion?suite=${suite}`} className="btn-primary">
        Me connecter
      </Link>
      <Link href={`/inscription?suite=${suite}`} className="link min-h-11 content-center text-center text-sm">
        Créer un compte
      </Link>
    </div>
  );
}
