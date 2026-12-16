import Logo from "@/components/Logo";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Les véhicules",
  description: "Gbaka, woro-woro, taxi compteur : comment ils roulent à Abidjan et à Grand-Bassam, et combien ils coûtent.",
  alternates: { canonical: "/vehicules" },
};

interface Vehicle {
  nom: string;
  autre?: string;
  ou: string;
  comment: string;
  prix: string;
  conseil?: string;
}

const ABIDJAN: Vehicle[] = [
  {
    nom: "Gbaka",
    autre: "minibus",
    ou: "Entre les communes et jusqu'à Grand-Bassam, sur des lignes.",
    comment:
      "Il part de sa gare quand il est plein, puis prend et dépose des passagers en route s'il reste de la place. Le long de la route, certains passent déjà complets.",
    prix: "Prix fixe selon l'endroit où l'on monte et celui où l'on descend, le même à toute heure. Exemple : Rosiers ↔ Grand Feu, 500 F.",
    conseil: "Aux heures de pointe, mieux vaut monter à la gare qu'au bord de la route.",
  },
  {
    nom: "Woro-woro",
    autre: "voiture 6 places, « woro-woro banalisé »",
    ou: "Entre les communes, sur des lignes, depuis une gare.",
    comment: "Une voiture partagée qui suit son trajet habituel et part quand elle est pleine.",
    prix: "800, 1 000 ou 1 200 F selon le trajet.",
  },
  {
    nom: "Woro-woro communal",
    autre: "taxi jaune",
    ou: "Dans une seule commune, sur des lignes.",
    comment: "Partagé : des personnes qui vont à des endroits différents montent ensemble.",
    prix: "100 à 300 F selon le trajet.",
    conseil: "Toutes les communes n'en ont pas : à Treichville, par exemple, on ne trouve que des taxis compteur.",
  },
  {
    nom: "Taxi compteur",
    autre: "taxi orange, « woro-woro intercommunal »",
    ou: "Partout dans Abidjan, sans ligne : il va où tu lui demandes, même dans ta commune.",
    comment: "Une course rien que pour toi. Le prix se négocie avec le chauffeur avant de monter.",
    prix: "Selon la distance, environ 500 à 10 000 F. Exemples : Treichville → Plateau vers 2 000 F, Treichville → Cocody vers 3 000 F.",
    conseil: "C'est le plus cher, mais le seul qui t'amène à la porte. Babi Transit le propose pour finir un trajet ou en entier.",
  },
];

const BASSAM: Vehicle = {
  nom: "Woro-woro de Bassam",
  autre: "taxi rouge, 4 places",
  ou: "Dans Grand-Bassam seulement, sans ligne ni gare.",
  comment:
    "Partagé et mobile : il va où le client le demande et prend d'autres passagers en route. Il n'y a pas de taxi compteur à Bassam ; pour aller à Abidjan, on prend le gbaka.",
  prix: "100 à 300 F selon le départ et la destination.",
};

function Card({ v }: { v: Vehicle }) {
  return (
    <article className="flex flex-col gap-1.5 rounded-2xl border border-stone-200 bg-white p-4">
      <h3 className="text-lg font-semibold">
        {v.nom} {v.autre && <span className="text-sm font-normal text-stone-500">({v.autre})</span>}
      </h3>
      <p>
        <strong>Où</strong> : {v.ou}
      </p>
      <p>{v.comment}</p>
      <p>
        <strong>Prix</strong> : {v.prix}
      </p>
      {v.conseil && <p className="text-sm text-stone-600">{v.conseil}</p>}
    </article>
  );
}

export default function Page() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-6 px-4 py-4">
      <Logo size="sm" />
      <header>
        <h1 className="text-2xl font-bold">Les véhicules</h1>
        <p className="mt-2 leading-relaxed text-stone-700">
          Les itinéraires de Babi Transit mélangent plusieurs façons de se déplacer. Voici ce qui les distingue,
          d&apos;après les usagers.
        </p>
      </header>

      <section className="flex flex-col gap-3 leading-relaxed text-stone-700">
        <h2 className="text-lg font-semibold text-stone-900">À Abidjan</h2>
        {ABIDJAN.map((v) => (
          <Card key={v.nom} v={v} />
        ))}
      </section>

      <section className="flex flex-col gap-3 leading-relaxed text-stone-700">
        <h2 className="text-lg font-semibold text-stone-900">À Grand-Bassam</h2>
        <Card v={BASSAM} />
      </section>

      <section className="flex flex-col gap-2 leading-relaxed text-stone-700">
        <h2 className="text-lg font-semibold text-stone-900">Et à pied</h2>
        <p>
          Pour un petit trajet, Babi Transit propose aussi d&apos;y aller à pied (jusqu&apos;à 1,5 km environ à vol
          d&apos;oiseau), et compte la marche jusqu&apos;à l&apos;arrêt et entre deux véhicules.
        </p>
      </section>

      <p className="text-xs leading-relaxed text-stone-500">
        Prix et habitudes indicatifs, tirés des témoignages d&apos;usagers : vérifie toujours sur place. Tu as payé un
        autre prix ? Signale-le depuis la page de la ligne.{" "}
        <Link href="/lignes" className="underline underline-offset-2">
          Toutes les lignes
        </Link>{" "}
        ·{" "}
        <Link href="/a-propos" className="underline underline-offset-2">
          À propos
        </Link>
      </p>
    </main>
  );
}
