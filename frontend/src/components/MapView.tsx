"use client";

import { useEffect, useRef } from "react";
import type { Map as MlMap, GeoJSONSource } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

export type LngLat = [number, number];

export interface MapLine {
  coords: LngLat[];
  color: string;
  dashed?: boolean;
}

export interface MapPoint {
  lon: number;
  lat: number;
  color: string;
  big?: boolean;
  label?: string;
}

interface Props {
  lines?: MapLine[];
  points?: MapPoint[];
  /** Trace les lignes progressivement à l'ouverture. */
  animate?: boolean;
  onPick?: (lon: number, lat: number) => void;
  className?: string;
}

// Fond de carte : tuiles OpenStreetMap standard pour le développement. Le fournisseur de production
// (cahier §7.1) reste à choisir : la politique d'usage d'OSM interdit un trafic d'application.
const STYLE = {
  version: 8 as const,
  sources: {
    osm: {
      type: "raster" as const,
      tileSize: 256,
      tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      attribution: "© contributeurs OpenStreetMap",
      maxzoom: 19,
    },
  },
  layers: [{ id: "osm", type: "raster" as const, source: "osm" }],
};

const ABIDJAN: LngLat = [-3.98, 5.33];

function linesGeoJSON(lines: MapLine[], progress = 1): GeoJSON.FeatureCollection {
  return {
    type: "FeatureCollection",
    features: lines.map((l, i) => {
      const n = Math.max(2, Math.ceil(l.coords.length * progress));
      return {
        type: "Feature",
        properties: { color: l.color, dashed: l.dashed ? 1 : 0, i },
        geometry: { type: "LineString", coordinates: l.coords.slice(0, n) },
      };
    }),
  };
}

function pointsGeoJSON(points: MapPoint[]): GeoJSON.FeatureCollection {
  return {
    type: "FeatureCollection",
    features: points.map((p) => ({
      type: "Feature",
      properties: { color: p.color, big: p.big ? 1 : 0, label: p.label ?? "" },
      geometry: { type: "Point", coordinates: [p.lon, p.lat] },
    })),
  };
}

export default function MapView({ lines = [], points = [], animate = false, onPick, className }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<MlMap | null>(null);
  const pick = useRef(onPick);
  useEffect(() => {
    pick.current = onPick;
  });

  useEffect(() => {
    let cancelled = false;
    let frame = 0;
    (async () => {
      const maplibregl = await import("maplibre-gl");
      if (cancelled || !box.current) return;
      maplibregl.setWorkerUrl("/maplibre-gl-worker.mjs"); // copié par scripts/copy-maplibre-worker.mjs
      const m = new maplibregl.Map({ container: box.current, style: STYLE, center: ABIDJAN, zoom: 11 });
      map.current = m;
      m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
      m.on("click", (e) => pick.current?.(e.lngLat.lng, e.lngLat.lat));
      m.on("load", () => {
        const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        const animated = animate && !reduce;
        m.addSource("lines", { type: "geojson", data: linesGeoJSON(lines, animated ? 0 : 1) });
        m.addSource("points", { type: "geojson", data: pointsGeoJSON(points) });
        m.addLayer({
          id: "lines-casing", type: "line", source: "lines", filter: ["==", ["get", "dashed"], 0],
          layout: { "line-cap": "round", "line-join": "round" },
          paint: { "line-color": "#ffffff", "line-width": 8 },
        });
        m.addLayer({
          id: "lines", type: "line", source: "lines", filter: ["==", ["get", "dashed"], 0],
          layout: { "line-cap": "round", "line-join": "round" },
          paint: { "line-color": ["get", "color"], "line-width": 5 },
        });
        m.addLayer({
          id: "lines-dashed", type: "line", source: "lines", filter: ["==", ["get", "dashed"], 1],
          layout: { "line-cap": "round" },
          paint: { "line-color": ["get", "color"], "line-width": 3, "line-dasharray": [1, 2] },
        });
        m.addLayer({
          id: "points", type: "circle", source: "points",
          paint: {
            "circle-radius": ["case", ["==", ["get", "big"], 1], 8, 4],
            "circle-color": ["get", "color"],
            "circle-stroke-color": "#ffffff",
            "circle-stroke-width": 2,
          },
        });

        const all: LngLat[] = [...lines.flatMap((l) => l.coords), ...points.map((p) => [p.lon, p.lat] as LngLat)];
        if (all.length > 1) {
          const b = new maplibregl.LngLatBounds(all[0], all[0]);
          all.forEach((c) => b.extend(c));
          m.fitBounds(b, { padding: 48, duration: 0, maxZoom: 16 });
        } else if (all.length === 1) {
          m.jumpTo({ center: all[0], zoom: 15 });
        }

        if (animated) {
          const start = performance.now();
          const step = (t: number) => {
            const progress = Math.min(1, (t - start) / 1400);
            (m.getSource("lines") as GeoJSONSource | undefined)?.setData(linesGeoJSON(lines, progress));
            if (progress < 1) frame = requestAnimationFrame(step);
          };
          frame = requestAnimationFrame(step);
        }
      });
    })();
    return () => {
      cancelled = true;
      cancelAnimationFrame(frame);
      map.current?.remove();
      map.current = null;
    };
    // La carte est recréée quand les données changent (elles changent rarement : une page = un trajet).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(lines), JSON.stringify(points), animate]);

  return <div ref={box} className={className ?? "h-72 w-full rounded-2xl overflow-hidden"} />;
}
