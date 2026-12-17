"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ChevronRight, Info, LogOut } from "lucide-react";
import { logout, useSession } from "@/lib/session";
import MyCorrections from "./MyCorrections";
import MyFares from "./MyFares";

export default function Account() {
  const user = useSession();
  const router = useRouter();
  const [busy, setBusy] = useState(false);

  if (user === undefined) return <p className="text-sm text-stone-600">Chargement…</p>;
  if (!user)
    return (
      <div className="card flex flex-col gap-3 p-5 text-center">
        <p className="font-titre text-xl font-extrabold">Mon compte</p>
        <p className="text-stone-700">Tu n&apos;es pas connecté. Un compte sert à signaler les prix et les erreurs.</p>
        <Link href="/connexion?suite=/compte" className="btn-primary">
          Me connecter
        </Link>
      </div>
    );

  const since = new Date(user.inscrit_le).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
  return (
    <div className="flex flex-col gap-5">
      <div className="flex items-center gap-3.5">
        <span
          aria-hidden
          className="grid size-14 shrink-0 place-items-center rounded-full bg-leaf-700 font-titre text-2xl font-extrabold text-white uppercase"
        >
          {user.pseudo.charAt(0)}
        </span>
        <div className="min-w-0">
          <p className="truncate font-titre text-2xl leading-tight font-extrabold">{user.pseudo}</p>
          <p className="truncate text-sm text-stone-600">{user.email}</p>
        </div>
      </div>
      <div className="card divide-y divide-line p-0">
        <dl>
          <Row label="Inscrit depuis le" value={since} />
        </dl>
        <p className="px-4 py-3 text-sm text-stone-600">Ton email n&apos;est jamais montré aux autres ; seul ton pseudo l&apos;est.</p>
      </div>
      <MyFares />
      <MyCorrections />
      <ul className="card divide-y divide-line overflow-hidden p-0">
        <li>
          <Link href="/a-propos" className="flex min-h-13 items-center gap-3 px-4 hover:bg-cream">
            <Info aria-hidden className="size-5 text-stone-600" />
            <span className="flex-1 font-medium">À propos et données</span>
            <ChevronRight aria-hidden className="size-4 text-stone-500" />
          </Link>
        </li>
        <li>
          <button
            type="button"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              await logout();
              router.replace("/");
            }}
            className="flex min-h-13 w-full cursor-pointer items-center gap-3 px-4 text-left font-semibold text-brand-700 hover:bg-cream disabled:opacity-60"
          >
            <LogOut aria-hidden className="size-5" />
            {busy ? "Déconnexion…" : "Me déconnecter"}
          </button>
        </li>
      </ul>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 px-4 py-3">
      <dt className="text-sm text-stone-600">{label}</dt>
      <dd className="truncate text-right font-medium">{value}</dd>
    </div>
  );
}
