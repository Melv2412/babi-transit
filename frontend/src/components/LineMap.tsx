"use client";

import dynamic from "next/dynamic";

const MapView = dynamic(() => import("./MapView"), {
  ssr: false,
  loading: () => <div className="h-72 w-full animate-pulse rounded-2xl bg-stone-200" />,
});

/** Carte d'une ligne ou d'un lieu, pour les pages rendues côté serveur. */
export default function LineMap({
  color,
  traces = [],
  stops,
  highlight,
}: {
  color: string;
  traces?: [number, number][][];
  stops: { lat: number; lon: number }[];
  highlight?: { lat: number; lon: number };
}) {
  return (
    <MapView
      animate={traces.length > 0}
      lines={traces.map((coords) => ({ coords, color }))}
      points={[
        ...stops.map((s) => ({ lat: s.lat, lon: s.lon, color })),
        ...(highlight ? [{ ...highlight, color: "#dc2626", big: true }] : []),
      ]}
    />
  );
}
