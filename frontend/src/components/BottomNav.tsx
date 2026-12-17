"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bus, CircleUserRound, Route, Rows3 } from "lucide-react";

const ITEMS = [
  { href: "/", label: "Itinéraire", Icon: Route, match: (p: string) => p === "/" || p.startsWith("/itineraire") },
  { href: "/lignes", label: "Lignes", Icon: Rows3, match: (p: string) => /^\/(lignes|ligne|arret)(\/|$)/.test(p) },
  { href: "/vehicules", label: "Véhicules", Icon: Bus, match: (p: string) => p.startsWith("/vehicules") },
  {
    href: "/compte",
    label: "Compte",
    Icon: CircleUserRound,
    match: (p: string) => /^\/(compte|connexion|inscription|mot-de-passe)/.test(p),
  },
];

/** Barre du bas (refonte V2) : quatre entrées, l'active en rouge dans une pastille. */
export default function BottomNav() {
  const path = usePathname() ?? "/";
  return (
    <nav
      aria-label="Navigation principale"
      className="fixed inset-x-0 bottom-0 z-20 transform-gpu border-t border-line bg-white pb-[env(safe-area-inset-bottom)] print:hidden"
    >
      <ul className="mx-auto grid h-[68px] max-w-xl grid-cols-4">
        {ITEMS.map(({ href, label, Icon, match }) => {
          const active = match(path);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={`flex h-full flex-col items-center justify-center gap-0.5 text-xs font-semibold transition-colors duration-150 ${
                  active ? "text-brand-600" : "text-stone-600 hover:text-ink"
                }`}
              >
                <span className={`grid h-[30px] w-14 place-items-center rounded-full transition-colors duration-200 ${active ? "bg-brand-100" : ""}`}>
                  <Icon aria-hidden className="size-[22px]" />
                </span>
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
