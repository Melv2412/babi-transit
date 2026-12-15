import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Corrections from "@/components/Corrections";
import FarePrice from "@/components/FarePrice";
import LineFareReport, { LastReport } from "@/components/LineFareReport";
import LineMap from "@/components/LineMap";
import { lineName, range, vehicle } from "@/lib/format";
import { backend } from "@/lib/server";
import type { Direction, RouteDetail, Slot } from "@/lib/types";

async function load(slug: string) {
  return backend<RouteDetail>(`/api/routes/${encodeURIComponent(slug)}/`);
}

export async function generateMetadata({ params }: PageProps<"/ligne/[slug]">): Promise<Metadata> {
  const r = await load((await params).slug);
  if (!r) return { title: "Ligne inconnue" };
  const title = `${vehicle(r.type)} ${lineName(r.nom)}`;
  return {
    title,
    description: `${title} : arrêts, tracé, attente et durée estimées par tranche horaire.`,
    alternates: { canonical: `/ligne/${r.slug}` },
  };
}

export default async function Page({ params }: PageProps<"/ligne/[slug]">) {
  const r = await load((await params).slug);
  if (!r) notFound();
  const color = r.type === "gbaka" ? "#ea580c" : "#16a34a";
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-5 px-4 py-4">
      <nav className="flex justify-between text-sm">
        <Link href="/" className="text-orange-700">
          ← Accueil
        </Link>
        <Link href="/lignes" className="text-orange-700">
          Toutes les lignes
        </Link>
      </nav>
      <header>
        <p className="text-sm font-medium" style={{ color }}>
          {vehicle(r.type)} · {r.agence}
        </p>
        <h1 className="text-2xl font-bold leading-snug">{lineName(r.nom)}</h1>
        {r.statut !== "ok" && (
          <p className="mt-2 rounded-xl bg-amber-50 p-3 text-sm text-amber-800">
            Ligne à vérifier : elle n&apos;est pas utilisée dans le calcul des itinéraires.
          </p>
        )}
      </header>

      <LineMap
        color={color}
        traces={r.sens.map((s) => s.trace ?? s.arrets.map((a) => [a.lon, a.lat] as [number, number]))}
        stops={r.sens.flatMap((s) => s.arrets)}
      />

      {r.sens.map((s) => (
        <DirectionBlock key={s.direction} sens={s} />
      ))}

      {r.prix && r.prix.troncons.length > 0 && (
        <section className="rounded-2xl border border-stone-200 bg-white p-4">
          <h2 className="text-lg font-semibold">Prix signalés</h2>
          <p className="text-sm text-stone-600">Sur les 60 derniers jours, selon l&apos;arrêt de montée et de descente.</p>
          <ul className="mt-2 divide-y divide-stone-100 text-sm">
            {r.prix.troncons.map((t) => (
              <li key={`${t.depuis.id}-${t.vers.id}`} className="py-2">
                <p className="font-medium">
                  {t.depuis.nom} → {t.vers.nom}
                </p>
                <p className="text-stone-600">
                  <FarePrice prix={t} vehicule={r.type} />
                </p>
                {t.dernier_le && <LastReport at={t.dernier_le} />}
              </li>
            ))}
          </ul>
        </section>
      )}

      <LineFareReport ligne={r.id} nom={lineName(r.nom)} type={r.type} sens={r.sens} prix={r.prix} />

      <Corrections
        target={{
          kind: "ligne",
          ligne: r.id,
          nom: `${vehicle(r.type)} ${lineName(r.nom)}`,
          stops: r.sens.flatMap((s) => s.arrets.map((a) => ({ lat: a.lat, lon: a.lon }))),
        }}
      />

      <p className="text-xs leading-relaxed text-stone-500">
        {r.tranches_source} Sans information pour une tranche, le temps indiqué est celui du GTFS Abidjan 2023 (CC BY-NC
        4.0). Prix : médiane des signalements des usagers sur 60 jours, à titre indicatif. Données version {r.version}.
      </p>
    </main>
  );
}

function DirectionBlock({ sens: s }: { sens: Direction }) {
  const last = s.arrets[s.arrets.length - 1];
  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4">
      <h2 className="text-lg font-semibold">Direction {s.direction}</h2>
      <p className="text-sm text-stone-600">
        {s.arrets.length} arrêts · {s.tranches ? `${s.tranches.duree_gtfs_min} min de bout en bout sans embouteillage (GTFS)` : `${Math.round(last?.minutes ?? 0)} min (GTFS)`}
      </p>

      {s.tranches && (
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <SlotTable title="Attente" slots={s.tranches.attentes} />
          <SlotTable title="Durée de bout en bout" slots={s.tranches.durees} />
        </div>
      )}

      <details className="mt-3">
        <summary className="cursor-pointer text-sm font-medium text-orange-700">Voir les {s.arrets.length} arrêts</summary>
        <ol className="mt-2 border-l-2 border-stone-200 pl-4 text-sm">
          {s.arrets.map((a, i) => (
            <li key={`${a.id}-${i}`} className="flex justify-between gap-3 py-1">
              <Link href={`/arret/${a.slug}`} className="hover:underline">
                {a.nom}
              </Link>
              <span className="shrink-0 text-stone-500">{Math.round(a.minutes)} min</span>
            </li>
          ))}
        </ol>
      </details>
    </section>
  );
}

function SlotTable({ title, slots }: { title: string; slots: Slot[] }) {
  return (
    <div>
      <h3 className="text-sm font-medium text-stone-700">{title}</h3>
      <table className="mt-1 w-full text-sm">
        <tbody>
          {slots.map((t) => (
            <tr key={t.de} className="border-b border-stone-100 last:border-0">
              <td className="py-1 pr-2 text-stone-600">
                {t.de}–{t.a}
              </td>
              <td className="py-1 text-right">{t.fourchette_min ? range(t.fourchette_min) : <span className="text-stone-400">pas d&apos;information</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
