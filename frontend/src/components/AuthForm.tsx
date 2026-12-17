"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { setSessionUser } from "@/lib/session";
import type { User } from "@/lib/types";

type Errors = Record<string, string>;

/** Les erreurs de Django REST Framework : { champ: [messages] } ou { detail: message }. */
function readErrors(status: number, data: unknown): Errors {
  if (status === 429) return { detail: "Trop d'essais. Attends une minute puis réessaie." };
  const out: Errors = {};
  if (data && typeof data === "object") {
    for (const [k, v] of Object.entries(data)) {
      const msg = Array.isArray(v) ? v.join(" ") : typeof v === "string" ? v : "";
      if (msg) out[k === "non_field_errors" ? "detail" : k] = msg;
    }
  }
  return Object.keys(out).length ? out : { detail: "Erreur inattendue, réessaie." };
}

/** Où revenir après connexion : seulement un chemin de ce site. */
function nextPath(raw: string | null): string {
  return raw && raw.startsWith("/") && !raw.startsWith("//") ? raw : "/";
}

export default function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const suite = nextPath(useSearchParams().get("suite"));
  const [errors, setErrors] = useState<Errors>({});
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const register = mode === "register";

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const body = {
      email: form.get("email"),
      password: form.get("password"),
      ...(register && { pseudo: form.get("pseudo"), accepte_licence: form.get("accepte_licence") === "on" }),
    };
    setBusy(true);
    setErrors({});
    try {
      const res = await fetch(register ? "/auth/register" : "/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok) {
        setErrors(readErrors(res.status, data));
        return;
      }
      setSessionUser((data as { user: User }).user);
      router.replace(suite);
    } catch {
      setErrors({ detail: "Pas de connexion internet. Réessaie quand tu as du réseau." });
    } finally {
      setBusy(false);
    }
  }

  const input =
    "w-full min-h-12 rounded-xl border-[1.5px] border-line bg-white px-3 py-2.5 text-base focus:border-ink";
  const other = `?suite=${encodeURIComponent(suite)}`;

  return (
    <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
      <nav aria-label="Compte" className="grid grid-cols-2 gap-1 rounded-2xl bg-cream-200 p-1">
        {[
          { href: `/connexion${other}`, label: "Se connecter", on: !register },
          { href: `/inscription${other}`, label: "Créer un compte", on: register },
        ].map((t) => (
          <Link
            key={t.label}
            href={t.href}
            replace
            aria-current={t.on ? "page" : undefined}
            className={`flex min-h-11 items-center justify-center rounded-xl text-sm font-bold transition-colors duration-150 ${t.on ? "bg-white text-ink shadow-sm" : "text-stone-600 hover:text-ink"}`}
          >
            {t.label}
          </Link>
        ))}
      </nav>
      {register && (
        <Field label="Pseudo" error={errors.pseudo} hint="Visible des autres. 3 à 30 caractères.">
          <input name="pseudo" required minLength={3} maxLength={30} autoComplete="username" className={input} />
        </Field>
      )}
      <Field label="Email" error={errors.email} hint={register ? "Jamais affiché. Sert à te connecter." : undefined}>
        <input name="email" type="email" required autoComplete="email" inputMode="email" className={input} />
      </Field>
      <Field label="Mot de passe" error={errors.password} hint={register ? "Au moins 8 caractères, pas que des chiffres." : undefined}>
        <div className="relative">
          <input
            name="password"
            type={showPassword ? "text" : "password"}
            required
            minLength={register ? 8 : undefined}
            autoComplete={register ? "new-password" : "current-password"}
            className={`${input} pr-20`}
          />
          <button
            type="button"
            onClick={() => setShowPassword((v) => !v)}
            className="absolute inset-y-0 right-1.5 my-auto h-10 cursor-pointer rounded-lg px-2.5 text-sm font-semibold text-stone-700 hover:bg-cream-200"
          >
            {showPassword ? "Masquer" : "Afficher"}
          </button>
        </div>
      </Field>

      {register && (
        <div>
          <label className="flex items-start gap-3 text-sm text-stone-700">
            <input name="accepte_licence" type="checkbox" required className="mt-0.5 size-5 accent-brand-600" />
            <span>
              J&apos;accepte que mes signalements (prix, corrections) soient publiés de façon agrégée, sans mon nom,
              sous licence CC BY-NC 4.0.
            </span>
          </label>
          {errors.accepte_licence && <p className="mt-1 text-sm text-red-700">{errors.accepte_licence}</p>}
        </div>
      )}

      {errors.detail && (
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          {errors.detail}
        </p>
      )}

      <button
        type="submit"
        disabled={busy}
        className="btn-primary"
      >
        {busy ? "Un instant…" : register ? "Créer mon compte" : "Me connecter"}
      </button>

    </form>
  );
}

function Field({ label, error, hint, children }: { label: string; error?: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="text-sm font-semibold">{label}</span>
      {children}
      {error ? (
        <span className="text-sm text-red-700">{error}</span>
      ) : (
        hint && <span className="text-xs text-stone-600">{hint}</span>
      )}
    </label>
  );
}
