"use client";

import Link from "next/link";
import { useSession } from "@/lib/session";

/** Lien du compte dans l'en-tête : « Connexion », ou le pseudo une fois connecté. */
export default function AccountLink() {
  const user = useSession();
  const cls = "text-sm text-stone-600 underline-offset-4 hover:underline";
  if (user === undefined) return <span className="w-16" aria-hidden />;
  if (!user)
    return (
      <Link href="/connexion" className={cls}>
        Connexion
      </Link>
    );
  return (
    <Link href="/compte" className={`${cls} font-medium text-orange-700`}>
      {user.pseudo}
    </Link>
  );
}
