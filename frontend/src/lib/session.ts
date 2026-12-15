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

// Hors ligne (F9), on reprend le dernier pseudo connu sur ce téléphone pour pouvoir signaler :
// l'envoi attend le réseau, et le cookie dira alors si la session est toujours valable.
const KNOWN = "bt-pseudo";

function remember(next: User | null) {
  try {
    if (next) localStorage.setItem(KNOWN, next.pseudo);
    else localStorage.removeItem(KNOWN);
  } catch {}
}

function offlineUser(): User | null {
  try {
    const pseudo = localStorage.getItem(KNOWN);
    return pseudo ? { pseudo, email: "", inscrit_le: "" } : null;
  } catch {
    return null;
  }
}

function load() {
  pending ??= fetch("/auth/me", { cache: "no-store" })
    .then((r) => (r.ok ? r.json() : { user: null }))
    .then((d: { user: User | null }) => {
      remember(d.user);
      emit(d.user);
    })
    .catch(() => emit(offlineUser()))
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
  remember(next);
  emit(next);
}

export async function logout() {
  await fetch("/auth/logout", { method: "POST" }).catch(() => null);
  remember(null);
  emit(null);
}
