import SiteHeader from "@/components/SiteHeader";
import { WifiOff } from "lucide-react";
import Link from "next/link";

export const metadata = { title: "Hors ligne" };

export default function Offline() {
  return (
    <main className="mx-auto flex w-full max-w-xl flex-1 flex-col gap-4 px-4 py-4 sm:py-6">
      <SiteHeader />
      <div className="flex flex-1 flex-col items-center justify-center gap-3 py-8 text-center">
        <span className="grid size-24 place-items-center rounded-full bg-cream-200 text-stone-500">
          <WifiOff aria-hidden className="size-12" />
        </span>
        <h1 className="text-3xl font-extrabold">Pas de connexion</h1>
        <p className="max-w-sm text-stone-700">
          Cette page n&apos;a pas encore été ouverte sur ce téléphone, elle n&apos;est donc pas disponible hors ligne. Les
          lignes, arrêts et itinéraires déjà consultés restent lisibles.
        </p>
        <p className="max-w-sm text-sm text-stone-600">
          Tu peux quand même signaler un prix ou une correction : il est gardé sur ce téléphone et envoyé tout seul au
          retour du réseau.
        </p>
        <Link href="/" className="btn-primary mt-2">
          Retour à l&apos;accueil
        </Link>
      </div>
    </main>
  );
}
