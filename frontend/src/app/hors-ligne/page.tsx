import Link from "next/link";

export const metadata = { title: "Hors ligne" };

export default function Offline() {
  return (
    <main className="mx-auto flex max-w-xl flex-1 flex-col gap-4 px-4 py-10">
      <h1 className="text-2xl font-bold">Pas de connexion</h1>
      <p className="text-stone-700">
        Cette page n&apos;a pas encore été ouverte sur ce téléphone, elle n&apos;est donc pas disponible hors ligne. Les
        lignes, arrêts et itinéraires déjà consultés restent lisibles.
      </p>
      <p className="text-stone-700">
        Tu peux quand même signaler un prix ou une correction : il est gardé sur ce téléphone et envoyé tout seul au
        retour du réseau.
      </p>
      <Link href="/" className="self-start rounded-2xl bg-orange-600 px-5 py-3 font-semibold text-white">
        Retour à l&apos;accueil
      </Link>
    </main>
  );
}
