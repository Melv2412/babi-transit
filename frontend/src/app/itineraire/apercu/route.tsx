import { ImageResponse } from "next/og";
import type { NextRequest } from "next/server";
import { decodePoint, fcfa, lineName, minutes, vehicle } from "@/lib/format";
import type { Endpoint, ItinerariesResponse, Itinerary } from "@/lib/types";

// F10 : image d'aperçu d'un itinéraire partagé (WhatsApp, Facebook…), 1200 × 630.
// Le tracé est dessiné sans fond de carte : pas de tuiles OSM téléchargées par le serveur.

const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8100";
const W = 1200;
const H = 630;
const MAP = { x: 640, y: 40, w: 520, h: 550 };

type Pt = { lat: number; lon: number };
type Seg = { pts: Pt[]; color: string; dash?: string; width: number };

function segments(it: Itinerary, from: Endpoint, to: Endpoint): Seg[] {
  const out: Seg[] = [];
  for (const s of it.etapes) {
    if (s.type === "vehicule") {
      out.push({ pts: s.arrets, color: s.vehicule === "gbaka" ? "#b8321c" : "#1f7a4d", width: 12 });
    } else if (s.type === "marche") {
      out.push({ pts: [s.de ?? from, s.vers ?? to], color: "#0284c7", dash: "4 14", width: 8 });
    } else if (s.type === "course") {
      out.push({ pts: [s.de ?? from, to], color: "#57534e", dash: "18 12", width: 8 });
    }
  }
  return out;
}

function project(all: Pt[]) {
  const lats = all.map((p) => p.lat);
  const lons = all.map((p) => p.lon);
  const k = Math.cos((((Math.min(...lats) + Math.max(...lats)) / 2) * Math.PI) / 180);
  const minX = Math.min(...lons) * k;
  const maxX = Math.max(...lons) * k;
  const minY = Math.min(...lats);
  const maxY = Math.max(...lats);
  const pad = 40;
  const scale = Math.min((MAP.w - 2 * pad) / Math.max(maxX - minX, 1e-4), (MAP.h - 2 * pad) / Math.max(maxY - minY, 1e-4));
  const ox = (MAP.w - (maxX - minX) * scale) / 2;
  const oy = (MAP.h - (maxY - minY) * scale) / 2;
  return (p: Pt) => [ox + (p.lon * k - minX) * scale, oy + (maxY - p.lat) * scale] as const;
}

function summary(it: Itinerary): { modes: string; detail: string } {
  const rides = it.etapes.flatMap((s) =>
    s.type === "vehicule" ? [`${vehicle(s.vehicule)} ${lineName(s.ligne)}`] : s.type === "course" ? [vehicle(s.vehicule)] : [],
  );
  let prix = "prix inconnu";
  if (it.prix_total_fcfa) prix = `${it.prix_a_partir_de ? "à partir de " : ""}${fcfa(it.prix_total_fcfa)} FCFA`;
  else if (it.prix_indicatif_fcfa) prix = `${fcfa(it.prix_indicatif_fcfa[0])} à ${fcfa(it.prix_indicatif_fcfa[1])} FCFA (indicatif)`;
  return { modes: rides.join(" puis ") || "À pied", detail: `Environ ${minutes(it.duree_s)} · ${prix}` };
}

async function load(from: Endpoint, to: Endpoint, at: string): Promise<ItinerariesResponse | null> {
  const q = new URLSearchParams({ from: `${from.lat},${from.lon}`, to: `${to.lat},${to.lon}`, at });
  try {
    const res = await fetch(`${BACKEND_URL}/api/itineraries/?${q}`, { signal: AbortSignal.timeout(20_000) });
    return res.ok ? ((await res.json()) as ItinerariesResponse) : null;
  } catch {
    return null;
  }
}

function clip(s: string, n: number) {
  return s.length > n ? `${s.slice(0, n - 1)}…` : s;
}

export async function GET(request: NextRequest) {
  const q = request.nextUrl.searchParams;
  const from = decodePoint(q.get("de") ?? undefined, q.get("dn") ?? undefined);
  const to = decodePoint(q.get("vers") ?? undefined, q.get("vn") ?? undefined);
  const a = q.get("a");
  // Abidjan est à UTC+0 toute l'année.
  const at = a && /^\d{2}:\d{2}$/.test(a) ? a : new Date().toISOString().slice(11, 16);

  const data = from && to ? await load(from, to, at) : null;
  const best = data?.itineraires[0];
  const segs = best && from && to ? segments(best, from, to) : [];
  const all = segs.flatMap((s) => s.pts);
  const xy = all.length >= 2 ? project(all) : null;
  const text = best ? summary(best) : null;

  const image = (
    <div style={{ width: W, height: H, display: "flex", background: "#fafaf9", fontFamily: "Geist", color: "#1c1917" }}>
      <div style={{ width: 560, padding: "48px 0 44px 64px", display: "flex", flexDirection: "column" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          <div style={{ width: 52, height: 52, borderRadius: 14, background: "#b8321c", display: "flex" }} />
          <div style={{ fontSize: 32, color: "#c2410c" }}>Babi Transit</div>
        </div>
        <div style={{ marginTop: 36, fontSize: 24, color: "#78716c", display: "flex" }}>Itinéraire</div>
        <div style={{ marginTop: 6, fontSize: 42, lineHeight: 1.2, display: "flex", flexDirection: "column" }}>
          <span>{clip(from?.nom ?? "Départ", 40)}</span>
          <span style={{ color: "#a8a29e" }}>↓</span>
          <span>{clip(to?.nom ?? "Destination", 40)}</span>
        </div>
        {text && (
          <div style={{ marginTop: 24, display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{ fontSize: 26 }}>{clip(text.modes, 70)}</div>
            <div style={{ fontSize: 24, color: "#57534e" }}>{text.detail}</div>
          </div>
        )}
        <div style={{ marginTop: "auto", fontSize: 20, color: "#78716c" }}>Gbaka et woro-woro à Abidjan · à titre indicatif</div>
      </div>
      <div
        style={{
          position: "absolute",
          left: MAP.x,
          top: MAP.y,
          width: MAP.w,
          height: MAP.h,
          borderRadius: 32,
          background: "#f5f5f4",
          border: "2px solid #e7e5e4",
          display: "flex",
        }}
      >
        {xy && (
          <svg width={MAP.w} height={MAP.h} viewBox={`0 0 ${MAP.w} ${MAP.h}`}>
            {segs.map((s, i) => (
              <polyline
                key={i}
                points={s.pts.map((p) => xy(p).join(",")).join(" ")}
                fill="none"
                stroke={s.color}
                strokeWidth={s.width}
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeDasharray={s.dash}
              />
            ))}
            <circle cx={xy(all[0])[0]} cy={xy(all[0])[1]} r={16} fill="#ffffff" stroke="#1c1917" strokeWidth={6} />
            <circle cx={xy(all[all.length - 1])[0]} cy={xy(all[all.length - 1])[1]} r={16} fill="#1c1917" />
          </svg>
        )}
      </div>
    </div>
  );

  return new ImageResponse(image, {
    width: W,
    height: H,
    headers: { "Cache-Control": "public, max-age=3600, s-maxage=86400" },
  });
}
