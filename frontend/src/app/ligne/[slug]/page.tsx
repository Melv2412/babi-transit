import SiteHeader from "@/components/SiteHeader";
import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, CircleAlert } from "lucide-react";
import VehicleIcon from "@/components/VehicleIcon";
import { notFound } from "next/navigation";
import Corrections from "@/components/Corrections";
import FarePrice, { fareLabel } from "@/components/FarePrice";
import LineFareReport, { LastReport } from "@/components/LineFareReport";
import LineMap from "@/components/LineMap";
import { fcfa, lineName, range, vehicle, vehicleTone } from "@/lib/format";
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

/** Heure d'Abidjan (UTC+0) en heures décimales. */
function hourNow(): number {
  const d = new Date();
  return d.getUTCHours() + d.getUTCMinutes() / 60;
}

function hours(hhmm: string): number {
  const [h, m] = hhmm.split(":").map(Number);
  return h + m / 60;
}

/** La tranche qui contient l'heure donnée (une tranche peut passer minuit). */
function currentSlot(slots: Slot[], h: number): Slot | undefined {
  return slots.find((t) => {
    const de = hours(t.de);
    const a = hours(t.a);
    return de < a ? h >= de && h < a : h >= de || h < a;
  });
}

function hourLabel(hhmm: string): string {
  const [h, m] = hhmm.split(":");
  return m === "00" ? `${Number(h)} h` : `${Number(h)} h ${m}`;
}

export default async function Page({ params }: PageProps<"/ligne/[slug]">) {
  const r = await load((await params).slug);
  if (!r) notFound();
  const color = r.type === "gbaka" ? "#b8321c" : "#1f7a4d";
  const now = r.sens[0]?.tranches ? currentSlot(r.sens[0].tranches.attentes, hourNow()) : undefined;
  const linePrice = r.prix?.ligne;
  const known = linePrice ? fareLabel(linePrice, r.type) : null;
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-5 px-4 py-4 sm:py-6">
      <SiteHeader />
      <header className="flex flex-col gap-2">
        <p className="flex flex-wrap items-center gap-2 text-sm font-semibold text-stone-700">
          <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-bold ${vehicleTone(r.type)}`}>
            <VehicleIcon vehicule={r.type} className="size-4" />
            {vehicle(r.type)}
          </span>
          {r.statut !== "ok" ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-sun-100 px-2.5 py-1 text-xs font-bold text-ink">
              <CircleAlert aria-hidden className="size-3.5" />À vérifier
            </span>
          ) : (
            <span className="text-stone-600">{r.agence}</span>
          )}
        </p>
        <h1 className="text-3xl leading-tight font-extrabold">{lineName(r.nom)}</h1>
        {r.sens[0] && (
          <p className="text-sm text-stone-600">
            {r.sens[0].arrets[0]?.nom} ↔ {r.sens[0].arrets[r.sens[0].arrets.length - 1]?.nom}, {r.sens[0].arrets.length} arrêts.
          </p>
        )}
        {r.statut !== "ok" && (
          <p className="mt-1 rounded-xl bg-sun-100 p-3 text-sm text-ink">
            Ligne à vérifier : elle n&apos;est pas utilisée dans le calcul des itinéraires.
          </p>
        )}
      </header>

      <div className="grid grid-cols-2 gap-3">
        <div className="card p-4">
          <p className="text-xs text-stone-600">Prix habituel</p>
          {known ? (
            <>
              <p className="mt-1 font-titre text-2xl font-extrabold text-leaf-700">{known}</p>
              <p className="text-xs text-stone-600">
                {linePrice!.p25 !== null && linePrice!.p75 !== null && linePrice!.p25 !== linePrice!.p75
                  ? `${fcfa(linePrice!.p25)}–${fcfa(linePrice!.p75)} F · `
                  : ""}
                {linePrice!.nb_signalements} avis
              </p>
            </>
          ) : linePrice?.indicatif_fcfa ? (
            <>
              <p className="mt-1 font-titre text-2xl font-extrabold text-leaf-700">
                {fcfa(linePrice.indicatif_fcfa[0])}–{fcfa(linePrice.indicatif_fcfa[1])} F
              </p>
              <p className="text-xs text-stone-600">Indicatif, selon le trajet</p>
            </>
          ) : (
            <>
              <p className="mt-1 font-titre text-2xl font-extrabold">?</p>
              <p className="text-xs text-stone-600">
                {r.prix?.troncons.length ? "Selon le tronçon, voir plus bas" : "Pas encore signalé"}
              </p>
            </>
          )}
        </div>
        <div className="card p-4">
          <p className="text-xs text-stone-600">Attente maintenant</p>
          <p className="mt-1 font-titre text-2xl font-extrabold">
            {now?.fourchette_min ? range(now.fourchette_min) : "?"}
          </p>
          <p className="text-xs text-stone-600">
            {now?.fourchette_min ? `Créneau ${hourLabel(now.de)} – ${hourLabel(now.a)}` : "Pas d’information pour cette heure"}
          </p>
        </div>
      </div>

      <LineMap
        color={color}
        traces={r.sens.map((s) => s.trace ?? s.arrets.map((a) => [a.lon, a.lat] as [number, number]))}
        stops={r.sens.flatMap((s) => s.arrets)}
      />

      {r.sens.map((s) => (
        <DirectionBlock key={s.direction} sens={s} color={color} current={now?.de} />
      ))}

      {r.prix && r.prix.troncons.length > 0 && (
        <section className="card p-4">
          <h2 className="text-lg font-bold">Prix signalés</h2>
          <p className="text-sm text-stone-600">Sur les 60 derniers jours, selon l&apos;arrêt de montée et de descente.</p>
          <ul className="mt-2 divide-y divide-line text-sm">
            {r.prix.troncons.map((t) => (
              <li key={`${t.depuis.id}-${t.vers.id}`} className="py-2">
                <p className="flex flex-wrap items-center gap-1 font-semibold">
                  {t.depuis.nom} <ArrowRight aria-label="à" className="size-3.5 text-stone-500" /> {t.vers.nom}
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

      <p className="text-xs leading-relaxed text-stone-600">
        {r.tranches_source} Sans information pour une tranche, le temps indiqué est celui du GTFS Abidjan 2023 (CC BY-NC
        4.0). Prix : médiane des signalements des usagers sur 60 jours, à titre indicatif. Données version {r.version}.
      </p>
    </main>
  );
}

function DirectionBlock({ sens: s, color, current }: { sens: Direction; color: string; current?: string }) {
  const last = s.arrets[s.arrets.length - 1];
  return (
    <section className="flex flex-col gap-3">
      <div>
        <h2 className="text-lg font-bold">Direction {s.direction}</h2>
        <p className="text-sm text-stone-600">
          {s.arrets.length} arrêts ·{" "}
          {s.tranches
            ? `${s.tranches.duree_gtfs_min} min de bout en bout sans embouteillage (GTFS)`
            : `${Math.round(last?.minutes ?? 0)} min (GTFS)`}
        </p>
      </div>

      {s.tranches && (
        <div className="card flex flex-col gap-4 p-4">
          <SlotTable title="Attente selon l’heure" slots={s.tranches.attentes} current={current} />
          <SlotTable title="Durée de bout en bout" slots={s.tranches.durees} current={current} />
        </div>
      )}

      <details className="card p-4">
        <summary className="link inline-flex min-h-11 cursor-pointer items-center text-sm font-semibold">
          Voir les {s.arrets.length} arrêts
        </summary>
        <ol className="mt-2">
          {s.arrets.map((a, i) => {
            const end = i === 0 || i === s.arrets.length - 1;
            return (
              <li key={`${a.id}-${i}`} className="flex gap-3">
                <span aria-hidden className="relative flex w-4 shrink-0 flex-col items-center">
                  <span
                    className="mt-3.5 size-3 shrink-0 rounded-full border-[3px] bg-white"
                    style={{ borderColor: color, background: end ? color : undefined }}
                  />
                  {i < s.arrets.length - 1 && <span className="w-1 flex-1" style={{ background: color }} />}
                </span>
                <div className="flex min-h-10 min-w-0 flex-1 items-center justify-between gap-3 py-1.5 text-sm">
                  <span className="min-w-0">
                    <Link href={`/arret/${a.slug}`} className="font-semibold hover:text-brand-700 hover:underline">
                      {a.nom}
                    </Link>
                    {i === 0 && <span className="block text-xs text-stone-600">Départ</span>}
                    {i === s.arrets.length - 1 && <span className="block text-xs text-stone-600">Terminus</span>}
                  </span>
                  <span className="shrink-0 text-stone-600 tabular-nums">{Math.round(a.minutes)} min</span>
                </div>
              </li>
            );
          })}
        </ol>
      </details>
    </section>
  );
}

function SlotTable({ title, slots, current }: { title: string; slots: Slot[]; current?: string }) {
  const top = Math.max(1, ...slots.map((t) => (t.fourchette_min ? (t.fourchette_min[1] ?? t.fourchette_min[0] * 1.5) : 0)));
  return (
    <div>
      <h3 className="text-sm font-bold">{title}</h3>
      <table className="mt-1 w-full text-sm">
        <thead className="sr-only">
          <tr>
            <th scope="col">Tranche horaire</th>
            <td />
            <th scope="col">Écart entre deux véhicules</th>
          </tr>
        </thead>
        <tbody>
          {slots.map((t) => {
            const r = t.fourchette_min;
            const v = r ? (r[1] ?? r[0] * 1.5) : 0;
            const here = t.de === current;
            return (
              <tr key={t.de} className={`border-b border-line last:border-0 ${here ? "font-semibold" : ""}`}>
                <th scope="row" className="py-1.5 pr-2 text-left font-[inherit] whitespace-nowrap text-stone-600">
                  {hourLabel(t.de)} – {hourLabel(t.a)}
                  {here && <span className="sr-only"> (maintenant)</span>}
                </th>
                <td className="w-2/5 px-1" aria-hidden>
                  <div className="h-2 overflow-hidden rounded-full bg-cream-200">
                    <div
                      className={`h-full rounded-full ${here ? "bg-brand-600" : "bg-sun-400"}`}
                      style={{ width: `${Math.max(4, (v / top) * 100)}%` }}
                    />
                  </div>
                </td>
                <td className="py-1.5 text-right whitespace-nowrap tabular-nums">
                  {r ? range(r) : <span className="text-stone-500">pas d&apos;info</span>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
