import { Bus, CarTaxiFront, Car, Footprints } from "lucide-react";

/** Icône du véhicule : gbaka (minibus), voiture 6 places, taxis (communal, compteur, Bassam), marche. */
export default function VehicleIcon({ vehicule, className = "size-4" }: { vehicule: string; className?: string }) {
  if (vehicule === "gbaka") return <Bus aria-hidden className={className} />;
  if (vehicule === "marche") return <Footprints aria-hidden className={className} />;
  if (vehicule.startsWith("woro_")) return <CarTaxiFront aria-hidden className={className} />;
  return <Car aria-hidden className={className} />;
}
