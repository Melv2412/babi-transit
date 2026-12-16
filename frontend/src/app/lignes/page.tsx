import Logo from "@/components/Logo";
import type { Metadata } from "next";
import Link from "next/link";
import Corrections from "@/components/Corrections";
import { lineName, vehicle } from "@/lib/format";
import { backend } from "@/lib/server";

export const metadata: Metadata = {
  title: "Toutes les lignes",
  description: "Les lignes de gbaka et de woro-woro connues à Abidjan.",
};

interface RouteFeature {
  properties: { slug: string; nom: string; type: string; statut: string };
}

const ORDER = ["gbaka", "voiture_6_places", "woro_communal", "autre"];

export default async function Page() {
  const data = await backend<{ features: RouteFeature[] }>("/api/routes/?trace=0");
  const lines = (data?.features ?? []).map((f) => f.properties).filter((p) => p.statut === "ok");
  const groups = ORDER.map((type) => ({ type, lines: lines.filter((l) => l.type === type) })).filter((g) => g.lines.length);
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-5 px-4 py-4">
      <nav className="text-sm">
        <Logo size="sm" />
      </nav>
      <h1 className="text-2xl font-bold">Toutes les lignes</h1>
      {groups.map((g) => (
        <section key={g.type}>
          <h2 className="mb-2 text-lg font-semibold">
            {vehicle(g.type)} <span className="text-sm font-normal text-stone-500">({g.lines.length})</span>
          </h2>
          <ul className="divide-y divide-stone-100 rounded-2xl border border-stone-200 bg-white">
            {g.lines.map((l) => (
              <li key={l.slug}>
                <Link href={`/ligne/${l.slug}`} className="block px-4 py-2.5 hover:bg-orange-50">
                  {lineName(l.nom)}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
      <Corrections target={{ kind: "reseau" }} />
      <p className="text-xs text-stone-500">
        Les lignes à vérifier ne sont pas listées. Données : GTFS Abidjan 2023 (CC BY-NC 4.0).{" "}
        <Link href="/vehicules" className="underline underline-offset-2">
          Les véhicules
        </Link>{" "}
        ·{" "}
        <Link href="/a-propos" className="underline underline-offset-2">
          À propos
        </Link>
      </p>
    </main>
  );
}
