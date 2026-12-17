"use client";

import Link from "next/link";
import { CircleUserRound } from "lucide-react";
import { useSession } from "@/lib/session";

/** Lien du compte dans l'en-tête : « Connexion », ou le pseudo une fois connecté. */
export default function AccountLink() {
  const user = useSession();
  const cls = "inline-flex min-h-11 items-center gap-1.5 rounded-full px-2 text-sm font-medium hover:bg-cream-200";
  if (user === undefined) return <span className="w-20" aria-hidden />;
  if (!user)
    return (
      <Link href="/connexion" className={`${cls} text-stone-700 hover:text-ink`}>
        <CircleUserRound aria-hidden className="size-5" />
        Connexion
      </Link>
    );
  return (
    <Link href="/compte" className={`${cls} font-semibold text-brand-700`}>
      <CircleUserRound aria-hidden className="size-5" />
      {user.pseudo}
    </Link>
  );
}
