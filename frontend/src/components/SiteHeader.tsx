import Link from "next/link";
import { Info } from "lucide-react";
import Logo from "@/components/Logo";

/** En-tête commun : le logo (retour à l'accueil) et « À propos ». Les lignes, véhicules et compte sont dans la barre du bas. */
export default function SiteHeader({ size = "sm" }: { size?: "sm" | "md" }) {
  return (
    <header className="flex items-center justify-between gap-3">
      <Logo size={size} />
      <Link
        href="/a-propos"
        aria-label="À propos"
        className="-mr-2 grid size-11 place-items-center rounded-full text-ink transition-colors duration-150 hover:bg-cream-200"
      >
        <Info aria-hidden className="size-[22px]" />
      </Link>
    </header>
  );
}
