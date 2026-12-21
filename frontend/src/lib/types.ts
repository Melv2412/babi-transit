// Formes des réponses de l'API Django (cahier §7.4).

export type Range = [number, number | null]; // [min, max] en minutes ; max null = « au moins min »

export interface StopRef {
  id: number;
  slug: string;
  nom: string;
  lat: number;
  lon: number;
}

export interface WalkStep {
  type: "marche";
  de: StopRef | null; // null : ton point de départ
  vers: StopRef | null; // null : ta destination
  distance_m: number;
  duree_s: number;
}

export interface WaitStep {
  type: "attente";
  arret: StopRef;
  duree_s: number;
  fourchette_min: Range | null;
  /** D'où vient la fourchette : signalements confirmés, témoignage, ou rien. */
  source?: "signalements" | "temoignage" | "inconnu";
  estimee: true;
}

export interface RideStep {
  type: "vehicule";
  vehicule: string;
  ligne_id: number;
  ligne: string;
  ligne_slug: string;
  direction: string;
  montee: StopRef;
  descente: StopRef;
  arrets: StopRef[];
  duree_s: number;
  duree_source: "signalements" | "temoignage" | "gtfs";
  fourchette_duree_min: Range | null;
  estimee: true;
  prix?: FareEstimate;
}

export interface CourseStep {
  type: "course";
  vehicule: string;
  /** null : course de bout en bout, depuis le départ (woro-woro dans Bassam). */
  de: StopRef | null;
  vers: null;
  distance_m: number;
  duree_s: number;
  prix_fcfa: [number, number];
  prix_a_negocier: boolean;
  estimee: true;
}

export type Step = WalkStep | WaitStep | RideStep | CourseStep;

export interface Itinerary {
  duree_s: number;
  depart: string;
  arrivee: string;
  correspondances: number;
  avec_course: boolean;
  attente_sans_information: boolean;
  duree_trajet_sans_information: boolean;
  /** Somme des tronçons, seulement si tous ont un prix (F4) ; « à partir de » avec une course. */
  prix_total_fcfa?: number | null;
  prix_a_partir_de?: boolean;
  /** Sans total : fourchette si chaque prix manquant a un prix indicatif. */
  prix_indicatif_fcfa?: [number, number] | null;
  etapes: Step[];
}

export interface ItinerariesResponse {
  version: number;
  /** Type de jour des estimations : semaine, ou week-end (le témoignage ne vaut pas pour le week-end). */
  jour_type?: "semaine" | "weekend";
  avertissement: string;
  itineraires: Itinerary[];
  /** Le trajet entier en course : taxi compteur, ou woro-woro dans Grand-Bassam (H22, H23). */
  taxi?: TaxiOption | null;
  /** Le trajet entier à pied, s'il fait moins de 1,5 km à vol d'oiseau (H24). */
  a_pied?: { distance_m: number; duree_s: number } | null;
}

export interface TaxiOption {
  vehicule: string;
  distance_m: number;
  duree_s: number;
  estimee: true;
  prix_fcfa: [number, number];
  prix_a_negocier: boolean;
}

/** Un lieu trouvé par la recherche (F2) : un arrêt du réseau, ou un point d'intérêt OpenStreetMap. */
export interface Place {
  type: "arret" | "lieu";
  slug: string | null; // arrêt : sa page /arret/<slug>
  id: string | null; // point d'intérêt : identifiant OSM
  nom: string;
  commune: string | null;
  quartier: string | null;
  categorie: string; // « Arrêt », « Marché », « École supérieure »…
  lat: number;
  lon: number;
  nb_lignes: number | null; // null pour un point d'intérêt
  score?: number;
  distance_m?: number; // « Près de moi »
}

/** Une moitié de phrase (« de X », « à Y ») et les lieux qu'elle peut désigner. */
export interface ParsedSide {
  texte: string;
  auto: boolean; // le premier lieu est choisi d'office
  lieux: Place[];
}

/** Réponse de POST /api/query/parse/ : une phrase découpée en départ et destination. */
export interface ParsedQuery {
  requete: string;
  methode: "regex" | "ia" | "aucune";
  depart: ParsedSide | null; // null : ma position
  destination: ParsedSide | null;
}

export interface Slot {
  de: string;
  a: string;
  fourchette_min: Range | null;
}

export interface Direction {
  direction: string;
  intervalle_estime_s: number | null;
  trace: [number, number][] | null; // [lon, lat]
  arrets: { id: number; slug: string; nom: string; lon: number; lat: number; minutes: number }[];
  tranches?: { attentes: Slot[]; durees: Slot[]; duree_gtfs_min: number };
}

export interface RouteDetail {
  id: number;
  slug: string;
  nom: string;
  type: string;
  agence: string;
  statut: string;
  version: number;
  tranches_source: string;
  sens: Direction[];
  /** Voiture 6 places : `ligne` ; gbaka : les tronçons déjà signalés. */
  prix?: { ligne: FareEstimate | null; troncons: SegmentFare[] };
}

export interface PlaceDetail {
  slug: string;
  nom: string;
  commune: string | null;
  /** Autres noms usuels, signalés par les usagers (F8). */
  alias?: string[];
  lat: number;
  lon: number;
  arrets: { id: number; lat: number; lon: number }[];
  lignes: { slug: string; nom: string; type: string; statut: string; directions: string[] }[];
}

/** Un point de départ ou d'arrivée, tel qu'il passe dans l'URL. */
export interface Endpoint {
  lat: number;
  lon: number;
  nom: string;
}

/** Le contributeur connecté (le pseudo est public, l'email jamais affiché aux autres). */
export interface User {
  pseudo: string;
  email: string;
  inscrit_le: string;
}

/** Prix d'un tronçon, calculé à partir des signalements (cahier §8.3, RG03, RG04). */
export interface FareEstimate {
  statut: "inconnu" | "en_verification" | "non_confirme" | "confirme";
  mediane: number | null;
  p25: number | null;
  p75: number | null;
  prix_mis_en_avant: number | null;
  nb_signalements: number;
  nb_contributeurs: number;
  dernier_le: string | null;
  /** Fourchette connue du terrain, seulement tant que le prix est inconnu (voiture 6 places). */
  indicatif_fcfa?: [number, number] | null;
}

/** Le tronçon visé par un signalement : identifiants de l'API ; sans arrêts pour une voiture 6 places. */
export interface FareTarget {
  ligne?: number;
  depuis?: number;
  vers?: number;
  /** Course en woro-woro : pas de ligne ni d'arrêts, le tronçon est le couple de lieux. */
  course?: { vehicule: string; depuis_lieu: string; vers_lieu: string };
  libelle: string;
  /** Type de transport (gbaka, woro_communal…), quand on le connaît : règle les montants proposés. */
  vehicule?: string;
}

/** Un signalement de prix du contributeur connecté. */
export interface MyFare {
  id: number;
  libelle: string;
  montant_fcfa: number;
  paye_le: string;
  cree_le: string;
  statut: "valide" | "a_verifier" | "rejete" | "supprime";
  supprimable_jusqu_a: string;
}

export interface SegmentFare extends FareEstimate {
  depuis: { id: number; nom: string };
  vers: { id: number; nom: string };
}

/** Un signalement de correction (F8), tel que l'API le montre : sans son auteur. */
export interface Correction {
  id: number;
  type: CorrectionType;
  libelle: string;
  resume: string;
  description: string;
  nb_confirmations: number;
  cree_le: string;
  statut: "en_attente" | "valide" | "fusionne" | "rejete";
  /** Intégrée à la version publiée du réseau (F11). */
  corrigee?: boolean;
  position?: { lat: number; lon: number };
}

export type CorrectionType =
  | "arret_manquant"
  | "arret_deplace"
  | "nom_arret"
  | "ligne_inexistante"
  | "ligne_modifiee"
  | "nouvelle_ligne";

/** Ce que l'on corrige : une ligne, un arrêt (lieu), ou le réseau (nouvelle ligne). */
export type CorrectionTarget =
  | { kind: "ligne"; ligne: number; nom: string; stops: { lat: number; lon: number }[] }
  | { kind: "lieu"; lieu: string; nom: string; lat: number; lon: number }
  | { kind: "reseau" };
