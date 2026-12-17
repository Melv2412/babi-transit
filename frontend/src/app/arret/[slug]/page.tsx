import SiteHeader from "@/components/SiteHeader";
import type { Metadata } from "next";
import Link from "next/link";
import { ChevronRight, MapPin, Navigation, Route } from "lucide-react";
import VehicleIcon from "@/components/VehicleIcon";
import { notFound } from "next/navigation";
import Corrections from "@/components/Corrections";
import LineMap from "@/components/LineMap";
import { encodePoint, lineName, vehicle, vehicleTone } from "@/lib/format";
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
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-5 px-4 py-4 sm:py-6">
      <SiteHeader />
      <header className="flex items-start gap-3">
        <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-brand-100 text-brand-700">
          <MapPin aria-hidden className="size-6" />
        </span>
        <div className="min-w-0">
        <p className="text-sm font-semibold text-stone-600">Arrêt{p.commune ? ` · ${p.commune}` : ""}</p>
        <h1 className="text-2xl leading-tight font-extrabold sm:text-3xl">{p.nom}</h1>
        {p.alias && p.alias.length > 0 && <p className="text-sm text-stone-600">Aussi appelé : {p.alias.join(", ")}</p>}
        <p className="text-sm text-stone-600">
          {p.arrets.length > 1 ? `${p.arrets.length} points d'arrêt (un par sens) · ` : ""}
          {usable.length} ligne{usable.length > 1 ? "s" : ""}
        </p>
        </div>
      </header>

      <LineMap color="#b8321c" stops={p.arrets} highlight={{ lat: p.lat, lon: p.lon }} />

      <GoHere lat={p.lat} lon={p.lon} nom={p.nom} />

      <section className="flex flex-col gap-2">
        <h2 className="text-lg font-bold">Lignes qui passent ici</h2>
        {usable.length === 0 && <p className="text-sm text-stone-600">Aucune ligne connue ne dessert cet arrêt.</p>}
        <ul className="flex flex-col gap-2">
          {usable.map((l) => (
            <li key={l.slug}>
              <Link
                href={`/ligne/${l.slug}`}
                className="card group flex items-center gap-3 p-3 transition-colors duration-150 hover:border-line"
              >
                <span className={`grid size-10 shrink-0 place-items-center rounded-xl ${vehicleTone(l.type)}`}>
                  <VehicleIcon vehicule={l.type} className="size-5" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="text-xs font-semibold text-stone-600">{vehicle(l.type)}</span>
                  <span className="block font-semibold">{lineName(l.nom)}</span>
                  <span className="block text-sm text-stone-600">direction {l.directions.join(" ou ")}</span>
                </span>
                <ChevronRight aria-hidden className="size-5 shrink-0 text-stone-500 transition-transform duration-150 group-hover:translate-x-0.5" />
              </Link>
            </li>
          ))}
        </ul>
        {toCheck.length > 0 && (
          <p className="text-xs text-stone-600">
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
  // L'autre bout (ma position ou un lieu) se choisit sur l'accueil.
  const point = encodePoint({ lat, lon, nom });
  const to = new URLSearchParams({ vers: point, vn: nom });
  const from = new URLSearchParams({ de: point, dn: nom });
  return (
    <div className="grid grid-cols-2 gap-2">
      <Link href={`/?${to}`} className="btn-primary">
        <Navigation aria-hidden className="size-5" />
        Y aller
      </Link>
      <Link href={`/?${from}`} className="btn-secondary">
        <Route aria-hidden className="size-5" />
        Partir d&apos;ici
      </Link>
    </div>
  );
}
