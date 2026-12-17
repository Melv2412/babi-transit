import Home from "@/components/Home";
import { decodePoint } from "@/lib/format";

// `/?vers=lat,lon&vn=Nom` : destination déjà choisie (bouton « Y aller » d'une page d'arrêt) ;
// `/?de=lat,lon&dn=Nom` : départ déjà choisi (bouton « Partir d'ici »).
export default async function Page({ searchParams }: PageProps<"/">) {
  const q = (await searchParams) as { de?: string; dn?: string; vers?: string; vn?: string };
  return <Home initialDestination={decodePoint(q.vers, q.vn)} initialDepart={decodePoint(q.de, q.dn)} />;
}
