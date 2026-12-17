import SiteHeader from "@/components/SiteHeader";
import type { Metadata } from "next";
import Link from "next/link";
import LinesBrowser from "@/components/LinesBrowser";
import Corrections from "@/components/Corrections";
import { backend } from "@/lib/server";

export const metadata: Metadata = {
  title: "Toutes les lignes",
  description: "Les lignes de gbaka et de woro-woro connues à Abidjan.",
};

interface RouteFeature {
  properties: { slug: string; nom: string; type: string; statut: string };
}

const ORDER = ["gbaka", "voiture_6_places", "woro_communal", "woro_bassam", "autre"];

export default async function Page() {
  const data = await backend<{ features: RouteFeature[] }>("/api/routes/?trace=0");
  const lines = (data?.features ?? []).map((f) => f.properties).filter((p) => p.statut === "ok");
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-5 px-4 py-4 sm:py-6">
      <SiteHeader />
      <div className="flex flex-col gap-1">
        <h1 className="text-3xl font-extrabold">Les lignes</h1>
        <p className="text-stone-600">
          {lines.length} lignes de gbaka et de woro-woro, avec les arrêts et les prix connus.
        </p>
      </div>
      <LinesBrowser lines={lines.map(({ slug, nom, type }) => ({ slug, nom, type }))} order={ORDER} />
      <Corrections target={{ kind: "reseau" }} />
      <p className="text-xs text-stone-600">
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
