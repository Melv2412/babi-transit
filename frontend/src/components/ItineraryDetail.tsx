"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { ChevronUp, Hourglass } from "lucide-react";
import VehicleIcon from "./VehicleIcon";
import FarePrice, { totalText } from "./FarePrice";
import FareReport from "./FareReport";
import TimeReport from "./TimeReport";
import type { MapLine, MapPoint } from "./MapView";
import { lineName, meters, minutes, priceRange, range, vehicle, vehicleTone } from "@/lib/format";
import type { Endpoint, Itinerary, Step } from "@/lib/types";

const MapView = dynamic(() => import("./MapView"), { ssr: false });

const COLORS = { gbaka: "#b8321c", woro: "#1f7a4d", course: "#7c3aed", marche: "#57534e" };

function rideColor(vehicule: string) {
  return vehicule === "gbaka" ? COLORS.gbaka : COLORS.woro;
}

/** Les morceaux du trajet sur la carte, de bout en bout. */
function mapData(it: Itinerary, from: Endpoint, to: Endpoint): { lines: MapLine[]; points: MapPoint[] } {
  const lines: MapLine[] = [];
  const points: MapPoint[] = [
    { ...from, color: "#2563eb", big: true },
    { ...to, color: "#b8321c", big: true },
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
      const a = s.de ?? from; // course de bout en bout : depuis le départ
      lines.push({ coords: [[a.lon, a.lat], [to.lon, to.lat]], color: COLORS.course, dashed: true });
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
  const walk = it.etapes.reduce((t, s) => t + (s.type === "marche" ? s.duree_s : 0), 0);
  // Une marche de quelques mètres (« Marche 0 m ») n'apprend rien : on ne l'affiche pas.
  const steps = it.etapes.filter((s) => !(s.type === "marche" && s.distance_m < 5));
  return (
    <article className="card overflow-hidden p-0">
      {/* Hauteur réservée avant le chargement de la carte : sinon le détail saute vers le bas (CLS). */}
      <div className="h-64 border-b border-line bg-cream-200">
        <MapView lines={lines} points={points} animate className="size-full" />
      </div>
      <div className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <span className="font-titre block text-[2.2rem] leading-none font-extrabold">{minutes(it.duree_s)}</span>
            <p className="mt-1 text-sm text-stone-600">
              Départ {it.depart} · arrivée vers {it.arrivee}
            </p>
          </div>
          <button type="button" onClick={onClose} className="link inline-flex min-h-11 shrink-0 items-center gap-1 text-sm">
            Réduire
            <ChevronUp aria-hidden className="size-4" />
          </button>
        </div>
        <p className="mt-2 text-sm font-semibold text-leaf-700">{totalText(it)}</p>
        <dl className="mt-3 grid grid-cols-3 gap-2 border-t border-line pt-3">
          <div>
            <dt className="text-xs text-stone-600">Marche</dt>
            <dd className="font-titre text-[1.05rem] font-bold">{walk ? minutes(walk) : "aucune"}</dd>
          </div>
          <div>
            <dt className="text-xs text-stone-600">Changements</dt>
            <dd className="font-titre text-[1.05rem] font-bold">{it.correspondances}</dd>
          </div>
          <div>
            <dt className="text-xs text-stone-600">Arrivée</dt>
            <dd className="font-titre text-[1.05rem] font-bold tabular-nums">{it.arrivee}</dd>
          </div>
        </dl>
        <h2 className="mt-5 mb-3 text-lg font-bold">Étapes</h2>
        <ol className="flex flex-col">
          {steps.map((s, i) => (
            <StepRow key={i} step={s} from={from} to={to} last={i === steps.length - 1} />
          ))}
        </ol>
      </div>
    </article>
  );
}

function StepRow({ step: s, from, to, last }: { step: Step; from: Endpoint; to: Endpoint; last: boolean }) {
  let icon = <VehicleIcon vehicule="marche" />;
  let color = COLORS.marche;
  let body: React.ReactNode;

  if (s.type === "marche") {
    body = (
      <>
        <p className="font-semibold">
          Marche {meters(s.distance_m)} jusqu&apos;à {s.vers ? <StopLink stop={s.vers} /> : to.nom}
        </p>
        <p className="text-sm text-stone-600">
          environ {minutes(s.duree_s)}
          {!s.de && from.nom !== "Ma position" ? ` depuis ${from.nom}` : ""}
        </p>
      </>
    );
  } else if (s.type === "attente") {
    icon = <Hourglass aria-hidden className="size-4" />;
    body = (
      <>
        <p className="font-semibold">
          Attends à <StopLink stop={s.arret} />
        </p>
        <p className="text-sm text-stone-600">
          {s.fourchette_min
            ? `attente estimée : ${range(s.fourchette_min)}${s.source === "signalements" ? " · d'après les signalements" : ""}`
            : "attente inconnue à cette heure"}
        </p>
      </>
    );
  } else if (s.type === "vehicule") {
    icon = <VehicleIcon vehicule={s.vehicule} />;
    color = rideColor(s.vehicule);
    body = (
      <>
        <span className={`inline-flex min-h-6.5 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[0.8rem] font-bold ${vehicleTone(s.vehicule)}`}>
          <VehicleIcon vehicule={s.vehicule} className="size-3.5" />
          {vehicle(s.vehicule)}{" "}
          {s.ligne_slug ? (
            <Link href={`/ligne/${s.ligne_slug}`} className="underline underline-offset-2">
              {lineName(s.ligne)}
            </Link>
          ) : (
            lineName(s.ligne)
          )}
        </span>
        {/* Encadré du trajet (refonte V2) : direction, montée, descente, durée, prix. */}
        <div className="mt-2 rounded-xl border border-line bg-white p-3">
          <p className="text-sm text-stone-700">Direction {s.direction}</p>
          <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
            <dt className="text-stone-600">Monte à</dt>
            <dd className="font-semibold">
              <StopLink stop={s.montee} />
            </dd>
            <dt className="text-stone-600">Descends à</dt>
            <dd className="font-semibold">
              <StopLink stop={s.descente} />{" "}
              <span className="font-normal text-stone-600">
                ({s.arrets.length - 1} arrêt{s.arrets.length > 2 ? "s" : ""})
              </span>
            </dd>
            <dt className="text-stone-600">Trajet</dt>
            <dd className="font-semibold">
              {s.fourchette_duree_min ? (
                <>
                  {range(s.fourchette_duree_min)}
                  {s.duree_source === "signalements" && (
                    <span className="font-normal text-stone-600"> · d&apos;après les signalements</span>
                  )}
                </>
              ) : (
                <>
                  ~{minutes(s.duree_s)} <span className="font-normal text-stone-600">(GTFS 2023, sans information pour cette heure)</span>
                </>
              )}
            </dd>
            <dt className="text-stone-600">Prix</dt>
            <dd>
              <FarePrice prix={s.prix} vehicule={s.vehicule} />
            </dd>
          </dl>
        </div>
        <div className="mt-2 flex flex-wrap gap-2">
          <FareReport
            target={{
              ligne: s.ligne_id,
              depuis: s.montee.id,
              vers: s.descente.id,
              libelle: `${lineName(s.ligne)} · ${s.montee.nom} → ${s.descente.nom}`,
            }}
          />
          <TimeReport
            target={{
              kind: "attente",
              ligne: s.ligne_id,
              arret: s.montee.id,
              direction: s.direction,
              libelle: `${lineName(s.ligne)} · ${s.montee.nom} → ${s.direction}`,
            }}
          />
          <TimeReport
            target={{
              kind: "duree",
              ligne: s.ligne_id,
              depuis: s.montee.id,
              vers: s.descente.id,
              direction: s.direction,
              libelle: `${lineName(s.ligne)} · ${s.montee.nom} → ${s.descente.nom}`,
            }}
          />
        </div>
      </>
    );
  } else {
    icon = <VehicleIcon vehicule={s.vehicule} />;
    color = COLORS.course;
    body = (
      <>
        <p className="font-semibold">
          {vehicle(s.vehicule)} jusqu&apos;à {to.nom}
        </p>
        <p className="text-sm text-stone-700">
          {meters(s.distance_m)}, environ {minutes(s.duree_s)}
        </p>
        <p className="text-sm text-stone-600">
          {priceRange(s.prix_fcfa)} FCFA{s.prix_a_negocier ? " · à négocier · prix indicatif selon la distance" : " · prix habituel"}
        </p>
        {/* Un lieu « Ma position » ne se retrouve pas d'un utilisateur à l'autre : pas de signalement. */}
        {(s.de ?? from).nom !== "Ma position" && to.nom !== "Ma position" && (
        <div className="mt-2">
          <FareReport
            target={{
              vehicule: s.vehicule === "woro_bassam" ? "woro_communal" : s.vehicule,
              course: { vehicule: s.vehicule, depuis_lieu: (s.de ?? from).nom, vers_lieu: to.nom },
              libelle: `${vehicle(s.vehicule)} · ${(s.de ?? from).nom} → ${to.nom}`,
            }}
          />
        </div>
        )}
      </>
    );
  }

  // Rail de la frise (refonte V2) : trait plein et coloré en véhicule, pointillé gris à pied ou en attente.
  const solid = s.type === "vehicule" || s.type === "course";
  return (
    <li className="flex gap-3">
      <div className="flex flex-col items-center">
        <span className="flex size-9 items-center justify-center rounded-full border-[3px] bg-white" style={{ borderColor: color, color }}>
          {icon}
        </span>
        {!last &&
          (solid ? (
            <span className="my-1 w-[5px] flex-1 rounded-full" style={{ background: color }} />
          ) : (
            <span
              className="my-1 w-1 flex-1"
              style={{ background: "repeating-linear-gradient(to bottom, #a8a29e 0 4px, transparent 4px 9px)" }}
            />
          ))}
      </div>
      <div className="min-w-0 flex-1 pb-5">{body}</div>
    </li>
  );
}

function StopLink({ stop }: { stop: { slug: string; nom: string } }) {
  if (!stop.slug) return <>{stop.nom}</>;
  return (
    <Link href={`/arret/${stop.slug}`} className="underline decoration-stone-400 underline-offset-4 hover:text-brand-700">
      {stop.nom}
    </Link>
  );
}
