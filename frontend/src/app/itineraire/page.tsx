import type { Metadata } from "next";
import Link from "next/link";
import Results from "@/components/Results";
import { decodePoint } from "@/lib/format";

type Search = { de?: string; dn?: string; vers?: string; vn?: string; a?: string };

export async function generateMetadata({ searchParams }: PageProps<"/itineraire">): Promise<Metadata> {
  const q = (await searchParams) as Search;
  return {
    title: q.dn && q.vn ? `${q.dn} → ${q.vn}` : "Itinéraire",
    robots: { index: false },
  };
}

export default async function Page({ searchParams }: PageProps<"/itineraire">) {
  const q = (await searchParams) as Search;
  const from = decodePoint(q.de, q.dn);
  const to = decodePoint(q.vers, q.vn);
  const at = q.a && /^\d{2}:\d{2}$/.test(q.a) ? q.a : undefined;
  if (!from || !to) {
    return (
      <main className="mx-auto flex max-w-xl flex-1 flex-col gap-4 px-4 py-10">
        <h1 className="text-2xl font-bold">Lien incomplet</h1>
        <p>Il manque le départ ou la destination.</p>
        <Link href="/" className="self-start rounded-2xl bg-orange-600 px-5 py-3 font-semibold text-white">
          Nouvelle recherche
        </Link>
      </main>
    );
  }
  return <Results from={from} to={to} at={at} />;
}
