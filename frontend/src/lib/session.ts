"use client";

import { useSyncExternalStore } from "react";
import type { User } from "./types";

// Session partagée par tous les composants : un seul appel à /auth/me par chargement de page.
// undefined = pas encore su ; null = pas connecté.
let user: User | null | undefined;
let pending: Promise<void> | null = null;
const listeners = new Set<() => void>();

function emit(next: User | null | undefined) {
  user = next;
  listeners.forEach((l) => l());
}

function load() {
  pending ??= fetch("/auth/me", { cache: "no-store" })
    .then((r) => (r.ok ? r.json() : { user: null }))
    .then((d: { user: User | null }) => emit(d.user))
    .catch(() => emit(null)) // hors ligne : on consulte sans compte
    .finally(() => (pending = null));
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (user === undefined) load();
  return () => listeners.delete(listener);
}

export function useSession(): User | null | undefined {
  return useSyncExternalStore(
    subscribe,
    () => user,
    () => undefined,
  );
}

export function setSessionUser(next: User | null) {
  emit(next);
}

export async function logout() {
  await fetch("/auth/logout", { method: "POST" }).catch(() => null);
  emit(null);
}
