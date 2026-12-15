import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Corrections from "@/components/Corrections";
import LineMap from "@/components/LineMap";
import { encodePoint, lineName, vehicle } from "@/lib/format";
import { backend } from "@/lib/server";
import type { PlaceDetail } from "@/lib/types";

async function load(slug: string) {
  return backend<PlaceDetail>(`/api/stops/${encodeURIComponent(slug)}/`);
}

export async function generateMetadata({ params }: PageProps<"/arret/[slug]">): Promise<Metadata> {
  const p = await load((await params).slug);
  if (!p) return { title: "Arrêt inconnu" };
  return {
    title: `Arrêt ${p.nom}`,
    description: `Gbaka et woro-woro qui passent à ${p.nom}${p.commune ? ` (${p.commune})` : ""}, à Abidjan.`,
    alternates: { canonical: `/arret/${p.slug}` },
  };
}

export default async function Page({ params }: PageProps<"/arret/[slug]">) {
  const p = await load((await params).slug);
  if (!p) notFound();
  const usable = p.lignes.filter((l) => l.statut === "ok");
  const toCheck = p.lignes.filter((l) => l.statut !== "ok");
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-5 px-4 py-4">
      <nav className="text-sm">
        <Link href="/" className="text-orange-700">
          ← Accueil
        </Link>
      </nav>
      <header>
        <p className="text-sm text-stone-600">Arrêt{p.commune ? ` · ${p.commune}` : ""}</p>
        <h1 className="text-2xl font-bold">{p.nom}</h1>
        {p.alias && p.alias.length > 0 && <p className="text-sm text-stone-600">Aussi appelé : {p.alias.join(", ")}</p>}
        <p className="text-sm text-stone-600">
          {p.arrets.length > 1 ? `${p.arrets.length} points d'arrêt (un par sens) · ` : ""}
          {usable.length} ligne{usable.length > 1 ? "s" : ""}
        </p>
      </header>

      <LineMap color="#ea580c" stops={p.arrets} highlight={{ lat: p.lat, lon: p.lon }} />

      <GoHere lat={p.lat} lon={p.lon} nom={p.nom} />

      <section className="flex flex-col gap-2">
        <h2 className="text-lg font-semibold">Lignes qui passent ici</h2>
        {usable.length === 0 && <p className="text-sm text-stone-600">Aucune ligne connue ne dessert cet arrêt.</p>}
        <ul className="flex flex-col gap-2">
          {usable.map((l) => (
            <li key={l.slug}>
              <Link href={`/ligne/${l.slug}`} className="block rounded-2xl border border-stone-200 bg-white p-3 hover:border-orange-300">
                <span className={`text-xs font-medium ${l.type === "gbaka" ? "text-orange-700" : "text-green-700"}`}>
                  {vehicle(l.type)}
                </span>
                <span className="block font-medium">{lineName(l.nom)}</span>
                <span className="block text-sm text-stone-600">direction {l.directions.join(" ou ")}</span>
              </Link>
            </li>
          ))}
        </ul>
        {toCheck.length > 0 && (
          <p className="text-xs text-stone-500">
            {toCheck.length} autre{toCheck.length > 1 ? "s" : ""} ligne{toCheck.length > 1 ? "s" : ""} à vérifier passe
            {toCheck.length > 1 ? "nt" : ""} ici : {toCheck.map((l) => lineName(l.nom)).join(", ")}.
          </p>
        )}
      </section>

      <Corrections target={{ kind: "lieu", lieu: p.slug, nom: p.nom, lat: p.lat, lon: p.lon }} />
    </main>
  );
}

function GoHere({ lat, lon, nom }: { lat: number; lon: number; nom: string }) {
  // Le départ (ma position) n'est connu que dans le navigateur : l'accueil s'en charge.
  const params = new URLSearchParams({ vers: encodePoint({ lat, lon, nom }), vn: nom });
  return (
    <Link href={`/?${params}`} className="self-start rounded-2xl bg-orange-600 px-5 py-3 font-semibold text-white">
      Y aller
    </Link>
  );
}
