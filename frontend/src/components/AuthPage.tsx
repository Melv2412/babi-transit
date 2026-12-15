import Link from "next/link";

/** Cadre commun des pages de compte. */
export default function AuthPage({ title, intro, children }: { title: string; intro: string; children: React.ReactNode }) {
  return (
    <main className="mx-auto flex w-full max-w-md flex-1 flex-col gap-5 px-4 py-4">
      <nav className="text-sm">
        <Link href="/" className="text-orange-700">
          ← Accueil
        </Link>
      </nav>
      <div>
        <h1 className="text-2xl font-bold">{title}</h1>
        <p className="mt-1 text-sm text-stone-600">{intro}</p>
      </div>
      {children}
    </main>
  );
}
