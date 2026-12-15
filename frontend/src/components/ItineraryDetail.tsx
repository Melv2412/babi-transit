"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import FarePrice, { totalText } from "./FarePrice";
import FareReport from "./FareReport";
import type { MapLine, MapPoint } from "./MapView";
import { fcfa, lineName, meters, minutes, range, vehicle } from "@/lib/format";
import type { Endpoint, Itinerary, Step } from "@/lib/types";

const MapView = dynamic(() => import("./MapView"), { ssr: false });

const COLORS = { gbaka: "#ea580c", woro: "#16a34a", course: "#7c3aed", marche: "#57534e" };

function rideColor(vehicule: string) {
  return vehicule === "gbaka" ? COLORS.gbaka : COLORS.woro;
}

/** Les morceaux du trajet sur la carte, de bout en bout. */
function mapData(it: Itinerary, from: Endpoint, to: Endpoint): { lines: MapLine[]; points: MapPoint[] } {
  const lines: MapLine[] = [];
  const points: MapPoint[] = [
    { ...from, color: "#2563eb", big: true },
    { ...to, color: "#dc2626", big: true },
  ];
  for (const s of it.etapes) {
    if (s.type === "vehicule") {
      lines.push({ coords: s.arrets.map((a) => [a.lon, a.lat]), color: rideColor(s.vehicule) });
      points.push({ ...s.montee, color: rideColor(s.vehicule) }, { ...s.descente, color: rideColor(s.vehicule) });
    } else if (s.type === "marche") {
      const a = s.de ?? from;
      const b = s.vers ?? to;
      lines.push({ coords: [[a.lon, a.lat], [b.lon, b.lat]], color: COLORS.marche, dashed: true });
    } else if (s.type === "course") {
      lines.push({ coords: [[s.de.lon, s.de.lat], [to.lon, to.lat]], color: COLORS.course, dashed: true });
    }
  }
  return { lines, points };
}

export default function ItineraryDetail({
  itinerary: it,
  from,
  to,
  onClose,
}: {
  itinerary: Itinerary;
  from: Endpoint;
  to: Endpoint;
  onClose: () => void;
}) {
  const { lines, points } = mapData(it, from, to);
  return (
    <article className="overflow-hidden rounded-2xl border border-orange-300 bg-white shadow">
      <MapView lines={lines} points={points} animate className="h-64 w-full" />
      <div className="p-4">
        <div className="flex items-baseline justify-between">
          <span className="text-2xl font-bold">{minutes(it.duree_s)}</span>
          <button type="button" onClick={onClose} className="text-sm text-stone-600">
            Réduire
          </button>
        </div>
        <p className="text-sm text-stone-600">
          Départ {it.depart} · arrivée vers {it.arrivee}
        </p>
        <p className="text-sm text-stone-600">{totalText(it)}</p>
        <ol className="mt-4 flex flex-col">
          {it.etapes.map((s, i) => (
            <StepRow key={i} step={s} from={from} to={to} last={i === it.etapes.length - 1} />
          ))}
        </ol>
      </div>
    </article>
  );
}

function StepRow({ step: s, from, to, last }: { step: Step; from: Endpoint; to: Endpoint; last: boolean }) {
  let icon = "🚶";
  let color = COLORS.marche;
  let body: React.ReactNode;

  if (s.type === "marche") {
    body = (
      <>
        <p className="font-medium">
          Marche {meters(s.distance_m)} jusqu&apos;à {s.vers ? <StopLink stop={s.vers} /> : to.nom}
        </p>
        <p className="text-sm text-stone-600">
          environ {minutes(s.duree_s)}
          {!s.de && from.nom !== "Ma position" ? ` depuis ${from.nom}` : ""}
        </p>
      </>
    );
  } else if (s.type === "attente") {
    icon = "⏳";
    body = (
      <>
        <p className="font-medium">
          Attends à <StopLink stop={s.arret} />
        </p>
        <p className="text-sm text-stone-600">
          {s.fourchette_min ? `attente estimée : ${range(s.fourchette_min)}` : "attente inconnue à cette heure"}
        </p>
      </>
    );
  } else if (s.type === "vehicule") {
    icon = s.vehicule === "gbaka" ? "🚐" : "🚕";
    color = rideColor(s.vehicule);
    body = (
      <>
        <p className="font-medium">
          {vehicle(s.vehicule)}{" "}
          {s.ligne_slug ? (
            <Link href={`/ligne/${s.ligne_slug}`} className="underline decoration-stone-300 underline-offset-4">
              {lineName(s.ligne)}
            </Link>
          ) : (
            lineName(s.ligne)
          )}
        </p>
        <p className="text-sm text-stone-700">direction {s.direction}</p>
        <p className="text-sm text-stone-700">
          Monte à <StopLink stop={s.montee} />, descends à <StopLink stop={s.descente} /> ({s.arrets.length - 1} arrêt
          {s.arrets.length > 2 ? "s" : ""})
        </p>
        <p className="text-sm text-stone-600">
          {s.fourchette_duree_min
            ? `trajet estimé : ${range(s.fourchette_duree_min)}`
            : `environ ${minutes(s.duree_s)} (GTFS 2023, sans information pour cette heure)`}
        </p>
        <p className="text-sm text-stone-600">
          <FarePrice prix={s.prix} vehicule={s.vehicule} />
        </p>
        <div className="mt-2">
          <FareReport
            target={{
              ligne: s.ligne_id,
              depuis: s.montee.id,
              vers: s.descente.id,
              libelle: `${lineName(s.ligne)} · ${s.montee.nom} → ${s.descente.nom}`,
            }}
          />
        </div>
      </>
    );
  } else {
    icon = "🚕";
    color = COLORS.course;
    body = (
      <>
        <p className="font-medium">
          {vehicle(s.vehicule)} jusqu&apos;à {to.nom}
        </p>
        <p className="text-sm text-stone-700">
          {meters(s.distance_m)}, environ {minutes(s.duree_s)}
        </p>
        <p className="text-sm text-stone-600">
          {fcfa(s.prix_fcfa[0])} à {fcfa(s.prix_fcfa[1])} FCFA{s.prix_a_negocier ? " · à négocier · prix indicatif selon la distance" : " · prix indicatif"}
        </p>
      </>
    );
  }

  return (
    <li className="flex gap-3">
      <div className="flex flex-col items-center">
        <span className="flex h-8 w-8 items-center justify-center rounded-full text-base" style={{ background: `${color}22` }}>
          {icon}
        </span>
        {!last && <span className="w-0.5 flex-1" style={{ background: color, opacity: 0.4 }} />}
      </div>
      <div className="pb-4">{body}</div>
    </li>
  );
}

function StopLink({ stop }: { stop: { slug: string; nom: string } }) {
  if (!stop.slug) return <>{stop.nom}</>;
  return (
    <Link href={`/arret/${stop.slug}`} className="underline decoration-stone-300 underline-offset-4">
      {stop.nom}
    </Link>
  );
}
