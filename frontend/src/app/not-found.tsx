import SiteHeader from "@/components/SiteHeader";
import Image from "next/image";
import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto flex w-full max-w-xl flex-1 flex-col gap-4 px-4 py-4 sm:py-6">
      <SiteHeader />
      <div className="flex flex-1 flex-col items-center justify-center gap-3 py-8 text-center">
        <Image src="/logo/bus.png" alt="" width={199} height={160} className="h-24 w-auto opacity-50 grayscale" />
        <h1 className="text-3xl font-extrabold">Page introuvable</h1>
        <p className="max-w-sm text-stone-700">Cette ligne ou cet arrêt n&apos;existe pas, ou son nom a changé.</p>
        <Link href="/" className="btn-primary mt-2">
          Retour à l&apos;accueil
        </Link>
        <Link href="/lignes" className="link text-sm">
          Voir toutes les lignes
        </Link>
      </div>
    </main>
  );
}
