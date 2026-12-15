"use client";

import { useCallback, useEffect, useState } from "react";
import type { Endpoint } from "./types";

export type GeoState =
  | { status: "attente" }
  | { status: "ok"; position: Endpoint; precision_m: number }
  | { status: "refusee" | "indisponible" };

/** Position de l'appareil, demandée une fois à l'ouverture (le départ par défaut, userflow §1). */
export function useGeolocation(): [GeoState, () => void] {
  const [state, setState] = useState<GeoState>({ status: "attente" });

  const ask = useCallback(() => {
    if (!("geolocation" in navigator)) {
      setState({ status: "indisponible" });
      return;
    }
    setState({ status: "attente" });
    navigator.geolocation.getCurrentPosition(
      (p) =>
        setState({
          status: "ok",
          position: { lat: p.coords.latitude, lon: p.coords.longitude, nom: "Ma position" },
          precision_m: p.coords.accuracy,
        }),
      (e) => setState({ status: e.code === e.PERMISSION_DENIED ? "refusee" : "indisponible" }),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 },
    );
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- appel à une API du navigateur, au montage
    ask();
  }, [ask]);

  return [state, ask];
}
