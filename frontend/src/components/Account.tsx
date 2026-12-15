"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { logout, useSession } from "@/lib/session";
import MyCorrections from "./MyCorrections";
import MyFares from "./MyFares";

export default function Account() {
  const user = useSession();
  const router = useRouter();
  const [busy, setBusy] = useState(false);

  if (user === undefined) return <p className="text-sm text-stone-500">Chargement…</p>;
  if (!user)
    return (
      <div className="flex flex-col gap-3">
        <p className="text-stone-700">Tu n&apos;es pas connecté.</p>
        <Link href="/connexion?suite=/compte" className="rounded-xl bg-orange-600 px-4 py-3 text-center font-semibold text-white">
          Me connecter
        </Link>
      </div>
    );

  const since = new Date(user.inscrit_le).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
  return (
    <div className="flex flex-col gap-4">
      <dl className="divide-y divide-stone-100 rounded-2xl border border-stone-200 bg-white">
        <Row label="Pseudo" value={user.pseudo} />
        <Row label="Email" value={user.email} />
        <Row label="Inscrit depuis le" value={since} />
      </dl>
      <MyFares />
      <MyCorrections />
      <button
        type="button"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          await logout();
          router.replace("/");
        }}
        className="rounded-xl border border-stone-300 bg-white px-4 py-3 font-semibold text-stone-800 hover:bg-stone-100 disabled:opacity-60"
      >
        {busy ? "Déconnexion…" : "Me déconnecter"}
      </button>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 px-4 py-3">
      <dt className="text-sm text-stone-500">{label}</dt>
      <dd className="truncate text-right font-medium">{value}</dd>
    </div>
  );
}
