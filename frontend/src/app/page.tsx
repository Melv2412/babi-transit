import Home from "@/components/Home";
import { decodePoint } from "@/lib/format";

// `/?vers=lat,lon&vn=Nom` : destination déjà choisie (bouton « Y aller » d'une page d'arrêt).
export default async function Page({ searchParams }: PageProps<"/">) {
  const q = (await searchParams) as { vers?: string; vn?: string };
  return <Home initialDestination={decodePoint(q.vers, q.vn)} />;
}
