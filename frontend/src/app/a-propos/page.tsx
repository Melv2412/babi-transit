import Logo from "@/components/Logo";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "À propos",
  description: "D'où viennent les lignes, les temps et les prix de Babi Transit, et sous quelle licence.",
  alternates: { canonical: "/a-propos" },
};

const GTFS_URL = "https://gitlab.com/digitaltransport/data/africa/abidjan_2";
const LICENCE_URL = "https://creativecommons.org/licenses/by-nc/4.0/deed.fr";
const OSM_URL = "https://www.openstreetmap.org/copyright";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-lg font-semibold">{title}</h2>
      <div className="flex flex-col gap-2 leading-relaxed text-stone-700">{children}</div>
    </section>
  );
}

const a = "font-medium text-orange-700 underline underline-offset-2";

export default function About() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-6 px-4 py-4">
      <Logo size="sm" />
      <header>
        <h1 className="text-2xl font-bold">À propos de Babi Transit</h1>
        <p className="mt-2 leading-relaxed text-stone-700">
          Babi Transit aide à trouver son chemin en gbaka et en woro-woro à Abidjan et jusqu&apos;à Grand-Bassam : quelle
          ligne prendre, où monter, où descendre, combien de temps attendre et combien payer. Gbaka, woro-woro, taxi
          compteur : voir{" "}
          <Link href="/vehicules" className={a}>
            les véhicules
          </Link>
          .
        </p>
      </header>

      <Section title="Des informations indicatives">
        <p>
          Babi Transit n&apos;est lié à aucun transporteur ni à aucune autorité. Les lignes, les temps et les prix sont
          donnés à titre indicatif : vérifie toujours sur place auprès du chauffeur ou de l&apos;apprenti.
        </p>
      </Section>

      <Section title="D'où viennent les données">
        <p>
          <strong>Lignes et arrêts</strong> : GTFS Abidjan 2023, publié par Ewarren et{" "}
          <a href={GTFS_URL} className={a} target="_blank" rel="noopener noreferrer">
            Digital Transport for Africa
          </a>
          , sous licence{" "}
          <a href={LICENCE_URL} className={a} target="_blank" rel="noopener noreferrer">
            CC BY-NC 4.0
          </a>
          . Ces données ont été <strong>modifiées et enrichies par les usagers de Babi Transit</strong> : sens manquants
          ajoutés, arrêts corrigés, autres noms d&apos;arrêts, lignes ajoutées ou retirées.
        </p>
        <p>
          <strong>Attentes et durées</strong> : estimées par tranche horaire et par sens à partir de témoignages ; sans
          information, le temps indiqué est celui du GTFS. Elles portent la mention « estimé ».
        </p>
        <p>
          <strong>Prix</strong> : médiane des prix signalés par les usagers sur les 60 derniers jours. Un prix est « non
          confirmé » tant qu&apos;il n&apos;a pas été signalé par au moins 3 personnes différentes. Un prix très éloigné
          des autres est mis en vérification avant d&apos;être affiché.
        </p>
        <p>
          <strong>Recherche de lieux</strong> : arrêts du réseau, plus les écoles, marchés, hôpitaux, quartiers… et
          contours des communes tirés d&apos;OpenStreetMap (licence ODbL). Une phrase comme « de Yop Sicogi à
          l&apos;ESATIC » est découpée par le serveur ; si elle est trop libre, elle est confiée à un
          modèle de langage (Groq). Les recherches et le lieu choisi sont enregistrés pour améliorer les résultats,
          sans compte, sans position et sans adresse IP.
        </p>
        <p>
          <strong>Fond de carte</strong> : ©{" "}
          <a href={OSM_URL} className={a} target="_blank" rel="noopener noreferrer">
            contributeurs OpenStreetMap
          </a>
          .
        </p>
      </Section>

      <Section title="Contribuer">
        <p>
          Avec un compte, tu peux signaler le prix que tu as payé et proposer une correction (arrêt manquant ou mal
          placé, autre nom, ligne qui a changé ou disparu). Chaque correction est vérifiée avant d&apos;être appliquée,
          et chaque modification des données crée une nouvelle version, avec un journal des changements.
        </p>
        <p>
          <Link href="/inscription" className={a}>
            Créer un compte
          </Link>{" "}
          ·{" "}
          <Link href="/lignes" className={a}>
            Toutes les lignes
          </Link>
        </p>
      </Section>

      <Section title="Licence">
        <p>
          Les données de transport de Babi Transit restent sous licence CC BY-NC 4.0 : réutilisation libre à des fins
          non commerciales, en citant Ewarren, Digital Transport for Africa et Babi Transit. Elles ne sont utilisées à
          aucune fin commerciale.
        </p>
      </Section>
    </main>
  );
}
