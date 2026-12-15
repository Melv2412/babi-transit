import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto flex max-w-xl flex-1 flex-col gap-4 px-4 py-10">
      <h1 className="text-2xl font-bold">Page introuvable</h1>
      <p className="text-stone-700">Cette ligne ou cet arrêt n&apos;existe pas, ou son nom a changé.</p>
      <Link href="/" className="self-start rounded-2xl bg-orange-600 px-5 py-3 font-semibold text-white">
        Retour à l&apos;accueil
      </Link>
    </main>
  );
}
