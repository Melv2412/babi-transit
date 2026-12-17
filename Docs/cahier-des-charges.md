# Babi Transit — Cahier des charges

> PWA de recherche d'itinéraire en gbaka et woro-woro à Abidjan, avec prix réels signalés par les usagers et données maintenues par la communauté.

| Élément | Valeur |
|---|---|
| Projet | Babi Transit |
| Maître d'ouvrage / Développeur | M'BO MELVIN |
| Version | 1.0 (validée par l'auteur) |
| Date | 12 décembre 2026 |
| Document lié | [PRD — index](./README.md) |

> **Convention de lecture** — Les éléments marqués **(Hypothèse)** sont des choix ou des valeurs fixés par l'auteur sans source officielle. Ils sont à valider ou calibrer pendant le projet.

---

## Sommaire

1. [Présentation du projet](#1-présentation-du-projet)
2. [Objectifs](#2-objectifs)
3. [Périmètre](#3-périmètre)
4. [Acteurs et rôles](#4-acteurs-et-rôles)
5. [Spécifications fonctionnelles](#5-spécifications-fonctionnelles)
6. [Règles de gestion](#6-règles-de-gestion)
7. [Spécifications techniques](#7-spécifications-techniques)
8. [Algorithmes et IA](#8-algorithmes-et-ia)
9. [Exigences non fonctionnelles](#9-exigences-non-fonctionnelles)
10. [Contraintes](#10-contraintes)
11. [Livrables](#11-livrables)
12. [Planning](#12-planning)
13. [Critères d'acceptation (recette)](#13-critères-dacceptation-recette)
14. [Glossaire](#14-glossaire)
15. [Annexe — Hypothèses à valider](#15-annexe--hypothèses-à-valider)

---

## 1. Présentation du projet

### 1.1 Contexte

À Abidjan, l'essentiel du transport public est assuré par les gbakas et les woro-woro. Le réseau compte 1 570 lignes selon l'AMUGA (novembre 2026). L'information voyageur est presque inexistante, les prix ne sont publiés nulle part, et les applications qui ont tenté de couvrir ce réseau ne sont plus disponibles. Un jeu de données ouvert de 2023 existe, mais il est incomplet, sans prix et expiré. Le détail est dans [problem.md](./problem.md) et [data.md](./data.md).

### 1.2 Objet du document

Ce cahier des charges décrit **ce que l'application doit faire**, **comment elle sera construite** et **comment on vérifiera qu'elle est conforme**. Il sert de référence pour le MVP.

### 1.3 Nature du projet

Projet personnel non commercial, à vocation portfolio et démonstration publique. Il doit pouvoir évoluer vers un service réel, éventuellement en partenariat avec l'AMUGA ou Digital Transport for Africa.

---

## 2. Objectifs

| Type | Objectif |
|---|---|
| Fonctionnel | Calculer un itinéraire gbaka / woro-woro avec correspondances en moins de 2 s. |
| Fonctionnel | Comprendre un départ et une destination tapés en langage courant. |
| Fonctionnel | Afficher un prix habituel par tronçon, à partir des signalements. |
| Fonctionnel | Permettre à tout usager de corriger les données en quelques secondes. |
| Technique | Importer, versionner et enrichir le GTFS sans perdre la trace des modifications. |
| Technique | PWA installable, rapide en 4G, partiellement utilisable hors ligne. |
| Qualité | Le bon arrêt dans les 3 premières propositions pour ≥ 85 % des requêtes de test (Hypothèse). |

---

## 3. Périmètre

### 3.1 Inclus (MVP)

- PWA (web installable), pensée d'abord pour le mobile.
- API backend, base de données géographique, moteur d'itinéraire.
- Module de résolution des lieux.
- Signalements (prix, corrections) et modération.
- Données de départ : GTFS Abidjan 2023 (Ewarren / DT4A).
- Zone vérifiée sur le terrain : corridor Grand-Bassam ↔ Treichville.
- **Quatre types de véhicules**, sans réservation ni contact avec un chauffeur (l'app informe seulement) :

| Type | Dans l'app | Prix |
|---|---|---|
| Gbaka | ligne avec arrêts | un prix par montée et descente |
| Voiture 6 places (Abidjan) | ligne avec arrêts | fixe par ligne |
| Woro-woro communal (jaune à Abidjan, rouge à Grand-Bassam) | course dans la commune, sans ligne | 100 à 300 FCFA |
| Woro-woro intercommunal (rouge, Abidjan) | lignes entre communes, avec de très nombreux arrêts ; fait aussi des courses dans une commune. En attendant ses lignes : course en fin de trajet | selon la distance, environ 500 à 10 000 FCFA, à négocier : seuil et fourchette |

  Dans le GTFS 2023, les voitures 6 places sont les lignes « woro-woro banalisé » (85 lignes). Les 256 autres lignes de woro-woro (« Woro-woro de … » ou « d'… ») sont les woro-woro communaux : ils suivent des lignes et servent au calcul d'itinéraire, avec un prix indicatif de 100 à 300 FCFA (H16). Le woro-woro intercommunal est le taxi compteur : pas de ligne, absent du GTFS.

### 3.2 Exclus (MVP)

- Bot WhatsApp (V1.1).
- Application native et GPS en arrière-plan (V2).
- Bus SOTRA, bateaux-bus, métro, BRT (V2).
- Recherche vocale, langues locales (V2).
- Temps réel, paiement, réservation.
- Tout usage commercial des données.

---

## 4. Acteurs et rôles

| Rôle | Accès | Droits principaux |
|---|---|---|
| **Visiteur** | Sans compte | Rechercher un itinéraire, consulter lignes, arrêts, prix et carte, partager un lien |
| **Contributeur** | Compte | Tout ce qui précède + signaler un prix, un temps d'attente, une correction ; confirmer un signalement d'un autre |
| **Administrateur** | Compte | Tout ce qui précède + modérer, valider, fusionner, publier une nouvelle version des données, gérer les comptes, exporter |

---

## 5. Spécifications fonctionnelles

### F1 — Comptes

- Consultation **sans compte**.
- Signalement **avec compte** : email + mot de passe, ou connexion Google (Hypothèse : réduit la friction).
- Pseudonyme public ; l'email n'est jamais affiché.
- Jetons JWT (accès + rafraîchissement).

### F2 — Résolution des lieux

L'usager tape un texte libre : « gare de bassam », « carrefour marché koumassi », « de Moossou à l'ESATIC ».

- Le système renvoie **au plus 3 propositions** classées, chacune avec son nom, sa commune et une mini-carte.
- Si la meilleure proposition est nettement au-dessus des autres (voir §8.2), elle est choisie automatiquement.
- Sinon, l'usager choisit.
- Sources de lieux : arrêts GTFS, **alias** signalés par les usagers, points d'intérêt OpenStreetMap (écoles, marchés, églises, mosquées, hôpitaux, gares).
- « Ma position » est disponible comme départ si l'usager l'autorise.
- Une phrase complète (« je vais de Moossou à l'ESATIC ») est découpée en départ et destination (§8.2).

### F3 — Calcul d'itinéraire

- Entrées : départ, destination, heure de départ (par défaut : maintenant).
- Sortie : **1 à 3 itinéraires** non dominés (durée, nombre de correspondances, prix).
- Chaque itinéraire liste ses étapes : marcher jusqu'à un arrêt, monter dans une ligne, descendre, correspondance, marcher jusqu'à la destination.
- Une **course** en woro-woro peut remplacer la marche au début ou à la fin, notamment au-delà de la marche maximale (Hypothèse) ; la course intercommunale peut aussi relier deux communes. La course n'a ni ligne ni arrêts.
- Contraintes : marche ≤ 800 m au départ et à l'arrivée, ≤ 400 m entre deux lignes, 3 correspondances maximum (Hypothèses, paramétrables).
- L'**attente** et la **durée** sont estimées selon la tranche horaire d'attente et de durée de l'heure de départ (RG06) et selon le **sens** : A → B n'est jamais déduit de B → A.
- L'attente n'est jamais calculée à partir des fréquences du GTFS : les gbakas circulent en flux continu, et l'attente est le temps pour obtenir une place, qui dépend de l'heure et du sens (H18). L'attente et la durée affichées portent la mention « estimée » tant qu'une tranche n'a pas de signalements suffisants ; une tranche sans information est présentée comme telle.

### F4 — Prix

- Pour chaque tronçon d'itinéraire : prix médian et fourchette habituelle, issus des signalements (§8.3).
- **Gbaka** : un seul prix par tronçon, toutes heures confondues (le prix dépend de la montée et de la descente, d'après un témoignage sur le corridor, Hypothèse).
- **Woro-woro communal** : l'app affiche « 100 à 300 FCFA » tant qu'aucun signalement valide n'existe pour le trajet, puis la fourchette des prix signalés.
- **Woro-woro intercommunal** : le prix se négocie avec le chauffeur. L'app affiche un **prix seuil** et la fourchette habituelle : « à partir de 200 FCFA · souvent payé 200 à 300 · à négocier » (montants d'exemple). Seuil = 25e centile des prix signalés, pas le plus petit ; toutes heures confondues (Hypothèse).
- Pour une course, le **tronçon** est le couple lieu de départ → lieu d'arrivée.
- **Voiture 6 places** : un prix fixe par ligne, le même quel que soit l'arrêt de montée ou de descente, toutes heures confondues (Hypothèse pour les heures). Pour ce type, les règles qui portent sur un tronçon (RG03, RG04, RG05, §8.3) s'appliquent à la ligne.
- Aucun signalement valide (RG12) : « Prix inconnu — tu l'as payé combien ? » avec un bouton de signalement.
- Voiture 6 places sans signalement retenu : prix indicatif « 800 à 1 200 FCFA selon le trajet » (terrain-corridor.md), remplacé par les signalements dès qu'il y en a ; l'itinéraire affiche alors une fourchette « environ … au total ».
- Un seul signalement valide (RG12), normal : prix affiché avec la mention « non confirmé » (RG03).
- Signalement aberrant (RG04) : pas de prix affiché, seulement « prix en cours de vérification ».
- Prix total de l'itinéraire = somme des tronçons, affiché seulement si tous les tronçons ont un prix ; « à partir de » si le trajet comprend une course en woro-woro.

### F5 — Pages de ligne et d'arrêt

- **Page de ligne** : nom, type (gbaka / voiture 6 places), opérateur, tracé animé sur la carte, liste des arrêts, attente et durée par tranche horaire (estimées ou signalées), prix (par tronçon pour un gbaka, par ligne pour une voiture 6 places), date de dernière confirmation.
- **Page d'arrêt** : nom, alias, commune, lignes qui y passent, carte.
- Chaque page a une **URL stable et lisible** (ex. `/ligne/gbaka-treichville-grand-bassam`) et est indexable par les moteurs de recherche.

### F6 — Carte

- Fond de carte basé sur OpenStreetMap.
- Affichage des lignes (couleur selon le type), des arrêts et de l'itinéraire choisi.
- Animations : tracé qui se dessine, déplacement de la caméra entre les étapes.

### F7 — Signalement de prix

- Accessible depuis une étape d'itinéraire ou une page de ligne.
- Champs : montant (boutons rapides 100, 150, 200, 250, 300, 500, 1 000 FCFA, Hypothèse + saisie libre), tronçon (pré-rempli), heure (automatique, modifiable dans les 2 dernières heures).
- Envoi en **moins de 15 s**.

### F8 — Signalement de correction

Types :
- **Arrêt manquant** : point sur la carte + nom usuel.
- **Arrêt déplacé** : déplacer le point.
- **Nom d'arrêt** : ajouter un alias (« Carrefour Chien » = « Carrefour Motar »).
- **Ligne inexistante** ou modifiée.
- **Nouvelle ligne** : départ, arrivée, type, arrêts connus (optionnel).
- **Temps d'attente** (Could) : minutes attendues à un arrêt avant d'avoir **une place** dans un véhicule de la ligne, dans un sens donné.
- **Durée de trajet** (Could) : arrêt de montée, arrêt de descente, heure de montée et heure d'arrivée.

D'autres contributeurs peuvent **confirmer** un signalement en un clic.

V1 : les signalements sont proposés depuis la page d'une ligne (arrêt manquant, trajet changé, ligne disparue), d'un arrêt (autre nom, mauvaise position) et de la liste des lignes (nouvelle ligne). L'administrateur les valide ou les rejette dans l'admin Django, les plus confirmés en tête (RG07) ; une correction validée est appliquée dans un brouillon de version, puis publiée (F11, RG08).

### F9 — PWA et hors ligne

- Installable (manifeste, icônes, service worker).
- Mise en cache des pages de ligne et des itinéraires consultés.
- Hors ligne : consultation de ce qui est en cache ; les signalements sont mis en file d'attente et envoyés au retour du réseau.

V1 : le service worker garde les pages, l'API et les tuiles de carte déjà vues (réseau d'abord, copie en cache ; tuiles : 300 au plus) ; l'accueil et la liste des lignes sont mis en cache dès l'installation. Hors ligne, une page jamais ouverte mène à la page « Pas de connexion ». Les signalements de prix, de correction et les confirmations faits sans réseau sont gardés sur le téléphone (localStorage), puis envoyés dans l'ordre au retour du réseau, à l'ouverture de l'app ou au retour sur l'onglet. Un bandeau en bas de l'écran dit qu'on est hors ligne et combien de signalements attendent. Si la session a expiré, la file attend la reconnexion. Un signalement refusé à l'envoi (par exemple un prix payé il y a plus de 2 heures, voir F7) est retiré de la file et le bandeau le dit. Le dernier pseudo connecté est gardé sur le téléphone pour pouvoir signaler hors ligne.

### F10 — Partage

- Bouton « Partager » : lien vers l'itinéraire (départ, destination, choix), avec aperçu lisible sur WhatsApp (titre, image de la carte).

V1 : le bouton ouvre le partage du téléphone (WhatsApp, SMS…) ou copie le lien. La page d'itinéraire porte les balises Open Graph : titre « départ → destination » et une image 1200 × 630 générée par le serveur (`/itineraire/apercu`) avec le tracé du meilleur itinéraire (sans fond de carte), les véhicules, la durée et le prix.

### F11 — Administration et versionnage des données

- File de modération triée par nombre de confirmations.
- Valider, fusionner (doublons), rejeter.
- Chaque lot de validations publie une **nouvelle version des données**, avec journal des changements (qui, quoi, quand).
- Import d'un nouveau GTFS dans une version séparée, comparaison avec la version courante avant publication.
- Le statut « publiée » d'une version désigne la version utilisée par l'application ; la publication ouverte du jeu de données est décrite en F13.

V1, dans l'admin Django :

1. **File de modération** : en attente d'abord, les plus confirmés en tête (RG07). Actions : valider et appliquer dans le brouillon, noter comme reporté à la main, fusionner les doublons, valider sans appliquer, rejeter.
2. **Brouillon** : à la première validation, la version publiée est copiée dans une nouvelle version non publiée (identifiants GTFS conservés, donc les prix signalés restent attachés). Les validations suivantes vont dans le même brouillon tant qu'il n'est pas publié.
3. **Appliqué automatiquement** : arrêt mal placé (les arrêts du lieu, un par sens, sont déplacés ensemble) ; autre nom (alias de l'arrêt, trouvé par la recherche) ; arrêt manquant (inséré dans chaque trajet de la ligne là où il allonge le moins le trajet, refusé au-delà de 1 km de détour, temps interpolé selon la distance, H25) ; ligne disparue (retirée du brouillon).
4. **À la main** : ligne modifiée et nouvelle ligne demandent une saisie ; l'administrateur retouche le brouillon dans l'admin, puis note le signalement comme reporté (sa note sert de texte au journal).
5. **Publication** : comparaison avec la version publiée (arrêts, alias, lignes, trajets) et liste des nouvelles entrées du journal, puis publication. Une version publiée n'est plus modifiable dans l'admin. Le contributeur voit sa correction « corrigée sur la carte » une fois publiée.
6. **Fusion** : le signalement le plus confirmé est gardé ; les auteurs et confirmations des doublons comptent pour lui, une fois par contributeur.

### F12 — Attribution et licence

- Pied de page et page « À propos » : données issues du GTFS Abidjan 2023 d'Ewarren et Digital Transport for Africa, licence CC BY-NC 4.0, données modifiées et enrichies par les usagers de Babi Transit.

V1 : page `/a-propos` (sources des lignes, des temps et des prix, fond de carte OpenStreetMap, caractère indicatif, contribution, licence), liée depuis le pied de l'accueil et de la liste des lignes.

### F13 — Publication ouverte du jeu de données

En fin de projet, la version courante est publiée comme **jeu de données Babi Transit**, réutilisable par d'autres :

- **GTFS corrigé** : arrêts, lignes, trajets et tracés de la version, corrections comprises, lisible par les applications de transport.
- **Fichier des prix et des attentes** (CSV), absent du format GTFS : par tronçon, prix médian, fourchette et statut (RG03, RG04) ; par arrêt, sens et tranche horaire (RG06), attente et durée estimées ou signalées.
- **Journal des corrections** : chaque écart avec le GTFS d'origine, avec sa source (déjà tenu à l'import, puis par la modération F11).
- **Licence et attribution** (fichier README) : CC BY-NC 4.0, crédit à Ewarren et Digital Transport for Africa, lien vers le GTFS 2023 d'origine, mention « données modifiées et enrichies par les usagers de Babi Transit ».

Règles : RG11, RG14 et RG15. La mise en ligne se fait sur le dépôt public du projet (livrable 7), avec l'accord de l'auteur. Les corrections peuvent aussi être proposées à Digital Transport for Africa (Could).

V1 : module `transport/publication.py`, commande `manage.py publier_jeu --sortie <dossier>` (dossier `gtfs/`, `babi-transit-gtfs.zip`, `prix.csv`, `attentes.csv`, `durees.csv`, `corrections.csv`, `README.md`) et téléchargement du tout en zip sur `/api/export/gtfs/` pour un compte de l'administration. Choix :

- seules les lignes « utilisables » sont dans le GTFS ; le README compte les lignes écartées ;
- pas d'horaires : chaque trajet est un modèle qui part à 5 h, avec l'intervalle estimé du GTFS d'origine de 5 h à 22 h (`frequencies.txt`) ; les autres noms d'arrêts sont dans `stop_desc` ;
- attentes et durées par ligne, sens et tranche horaire (pas par arrêt) : seules les lignes du corridor du témoignage sont renseignées ;
- le journal ne garde que la date de validation, pas le nom de l'administrateur (RG14) ; des tests vérifient qu'aucun identifiant ni signalement brut ne sort.

---

## 6. Règles de gestion

| ID | Règle |
|---|---|
| RG01 | La consultation ne demande pas de compte ; tout signalement en demande un. |
| RG02 | Un prix signalé doit être compris entre 50 et 5 000 FCFA ; hors de cet intervalle, il est refusé (Hypothèse). |
| RG03 | Un prix est affiché dès un signalement valide (RG12), avec la mention « non confirmé ». Il devient « confirmé » après au moins 3 signalements de 3 contributeurs différents sur les 60 derniers jours (Hypothèse), ou lorsqu'un prix aberrant est confirmé selon RG04 (exception). |
| RG04 | Un signalement supérieur au double de la médiane du tronçon, ou inférieur à sa moitié, est accepté mais marqué « à vérifier », exclu du calcul et **non affiché comme prix** : l'usager voit « prix en cours de vérification », le contributeur reçoit « reçu, en vérification ». Il devient un prix affiché quand deux autres signalements (même tronçon, contributeurs différents, montant à ±25 % de la valeur signalée, auteurs ayant déjà au moins un signalement valide (RG12, non supprimé selon RG13)) le confirment (Hypothèse) ; il passe alors au statut « confirmé ». Cette confirmation est une exception à RG03 : le signalement initial, aberrant, n'est pas valide au sens de RG12 et ne compte donc pas dans les 3 contributeurs de RG03. Au-delà de 5 signalements aberrants sur un même tronçon en 60 jours, la confirmation passe par l'administrateur (Hypothèse). Après une hausse réelle de plus du double, l'ancien prix reste affiché jusqu'à cette confirmation : un prix affiché peut donc être antérieur au prix actuel. Sans médiane sur le tronçon, la référence est la médiane de la ligne sur ses autres tronçons, à défaut les bornes de RG02 (Hypothèse). |
| RG05 | Un contributeur ne peut signaler qu'un prix par tronçon et par heure, et 30 signalements par jour au maximum (Hypothèse, anti-spam). |
| RG06 | Tranches horaires de l'attente et de la durée : 04:00-06:00, 06:00-12:00, 12:00-16:00, 16:00-20:00, 20:00-22:00, 22:00-00:00, 00:00-04:00 (Hypothèse, d'après un témoignage sur le corridor) ; une tranche sans information est affichée comme telle. Les prix n'en dépendent pas. |
| RG07 | Une correction confirmée par 3 contributeurs différents remonte en tête de la file de modération (Hypothèse). |
| RG08 | Aucune donnée de transport (lignes, arrêts, tracés) n'est modifiée sans validation par l'administrateur ; les prix signalés suivent RG03, RG04 et RG12 ; chaque modification crée une entrée dans le journal et une nouvelle version. |
| RG09 | Une ligne non confirmée depuis plus de 12 mois porte la mention « à vérifier » (Hypothèse). |
| RG10 | La position GPS de l'utilisateur n'est jamais enregistrée, sauf quand elle est jointe volontairement à un signalement. |
| RG11 | Les données ne sont utilisées à aucune fin commerciale (licence CC BY-NC). |
| RG12 | Un signalement de prix est **valide** s'il respecte les bornes de RG02, les limites de RG05 et n'est pas aberrant au sens de RG04. Il n'y a pas d'étape de modération admin pour un signalement ordinaire (Hypothèse de conception). |
| RG13 | L'usager peut supprimer son signalement de prix pendant 1 heure ; ensuite il est gelé et ne peut plus être modifié (Hypothèse). Un signalement supprimé ne compte pour aucune règle : ni RG05, ni RG03, ni le seuil de 5 cas aberrants de RG04. |
| RG14 | Le jeu de données publié (F13) ne contient aucune donnée personnelle : ni compte, ni identifiant de contributeur, ni signalement brut, ni position jointe (RG10). Les signalements n'y figurent que sous forme agrégée (médiane, fourchette, nombre de signalements), par tronçon ou par tranche horaire. |
| RG15 | En s'inscrivant, le contributeur accepte que ses signalements soient publiés de façon agrégée sous la licence du jeu de données (CC BY-NC 4.0), sans mention de son nom. |

---

## 7. Spécifications techniques

### 7.1 Architecture

```
┌───────────────────────────────────────────────┐
│ PWA (Next.js + MapLibre)                      │
│ recherche, itinéraires, lignes, signalements  │
│ service worker : cache + file hors ligne      │
└──────────────────────┬────────────────────────┘
                       │ HTTPS / JSON
                       ▼
┌───────────────────────────────────────────────┐
│ API Django + DRF + GeoDjango                  │
│ comptes, lieux, lignes, prix, signalements,   │
│ modération, versions                          │
└───────┬──────────────────┬───────────────┬────┘
        │                  │               │
        ▼                  ▼               ▼
┌───────────────┐  ┌───────────────┐  ┌────────────────┐
│ Moteur        │  │ PostgreSQL +  │  │ LLM (API)      │
│ d'itinéraire  │  │ PostGIS +     │  │ découpage des  │
│ (Python, en   │  │ pg_trgm       │  │ phrases, en    │
│ mémoire)      │  └───────────────┘  │ dernier recours│
└───────────────┘                     └────────────────┘
        ▲
 Rechargé à chaque nouvelle version des données
```

### 7.2 Stack technique

| Couche | Technologie | Justification |
|---|---|---|
| Front | Next.js (React) + Tailwind + Framer Motion | React maîtrisé ; rendu serveur pour que les pages de ligne soient indexées par Google ; animations |
| PWA | Service worker (Serwist ou Workbox) | Installabilité, cache, file hors ligne. Étape 3 : service worker écrit à la main (`frontend/public/sw.js`, une centaine de lignes, sans dépendance) ; Serwist reste possible si la file hors ligne (F8) le demande |
| Carte | MapLibre GL + tuiles OpenStreetMap | Open source, animable (Hypothèse sur le fournisseur de tuiles gratuit, à choisir) |
| API | Django 5, DRF, GeoDjango, SimpleJWT | Compétence existante ; requêtes géographiques |
| Base | PostgreSQL + PostGIS | Distances, index spatiaux (recherche floue sur les noms : index de trigrammes en mémoire en V1, voir §8.2) |
| Import GTFS | Python (gtfs-kit ou partridge) + validateur GTFS de MobilityData | Lecture et contrôle qualité du GTFS |
| Itinéraire | Module Python dédié, graphe en mémoire (§8.1) | Algorithme maîtrisé et explicable, lien avec le cours d'optimisation |
| IA langage | API LLM (ex. Groq, déjà utilisée par l'auteur) | Découpage de phrases en départ / destination (Hypothèse sur coût et quota gratuits) |
| Hébergement | Vercel : deux projets du même dépôt, `frontend/` (Next.js) et `backend/` (Django ; GDAL et GEOS pris dans les roues pip de pyogrio et shapely). Base Postgres/PostGIS chez Neon via la Marketplace Vercel | Paliers gratuits (limites à vérifier). Voir `deploiement-vercel.md` |

### 7.3 Modèle de données

**Données de transport (versionnées)**

- **DataVersion** — `id`, `source` (gtfs_2023 / communauté), `publiee_le`, `notes`. V1 : `copie_de` marque un brouillon de modération, copie d'une version publiée (F11)
- **Agency** — `id`, `nom`, `type` (gbaka / woro-woro communal / voiture 6 places), `commune`
- **Route** (ligne) — `id`, `gtfs_route_id`, `agency_id`, `nom_long`, `slug`, `type`, `couleur`, `statut` (active / à vérifier / supprimée), `derniere_confirmation`, `version_id`
- **Stop** (arrêt) — `id`, `gtfs_stop_id`, `nom`, `position` (Point), `commune`, `slug`, `version_id`
- **StopAlias** — `id`, `stop_id`, `alias`, `source` (usager / admin), `valide`. V1 : un champ `alias` (liste) sur l'arrêt, rempli par les signalements validés (F8, F11) et pris en compte par la recherche de lieux
- **Trip** — `id`, `route_id`, `direction`, `shape` (LineString), `intervalle_estime_s` (indicatif, non utilisé pour l'attente)
- **StopTime** — `trip_id`, `stop_id`, `sequence`, `temps_depuis_depart_s`
- **Place** (point d'intérêt) — `id`, `nom`, `categorie`, `position`, `source` (OSM)

**Contributions**

- **User** — `id`, `email`, `pseudo`, `role`, `cree_le`
- **FareReport** — `id`, `user_id`, `route_id`, `depuis_stop_id`, `vers_stop_id`, `type_vehicule`, `depuis_lieu`, `vers_lieu` (course : noms de lieux, en minuscules, à la place de la ligne et des arrêts), `montant_fcfa`, `paye_le`, `statut` (non confirmé / confirmé / à vérifier / rejeté / supprimé)
- **WaitReport** — `id`, `user_id`, `stop_id`, `route_id`, `direction`, `attente_min`, `signale_le`
- **DurationReport** — `id`, `user_id`, `route_id`, `depuis_stop_id`, `vers_stop_id`, `monte_le`, `arrive_le`, `tranche`
- **CorrectionReport** — `id`, `user_id`, `type`, `cible_id`, `geometrie`, `payload` (JSON), `statut`, `nb_confirmations`, `appliquee_dans` (version qui l'intègre), `fusionne_avec` (doublon)
- **Confirmation** — `id`, `report_id`, `user_id`, `cree_le`
- **ChangeLog** — `id`, `version_id`, `objet`, `objet_id`, `avant` (JSON), `apres` (JSON), `par`, `le`. V1 : le journal des corrections de la version (`type`, `description`, `source` : n° du signalement, nombre de contributeurs, administrateur qui l'a validé, date), copié d'une version à la suivante ; le détail avant/après se lit dans la comparaison des versions

**Évaluation**

- **SearchLog** (anonyme) — `requete`, `propositions`, `choix`, `le` : sert à mesurer et améliorer la résolution des lieux.

### 7.4 API (principaux endpoints)

| Méthode | Endpoint | Rôle | Description |
|---|---|---|---|
| GET | `/api/places/resolve/?q=&lat=&lng=&limit=` | Public | Au plus `limit` lieux candidats (3 par défaut, 8 au plus) avec score ; sans `q`, les lieux desservis à moins de 2 km de `lat,lng` (« Près de moi ») |
| POST | `/api/query/parse/` | Public | Phrase → `{depart, destination}` |
| GET | `/api/itineraries/?from=lat,lon&to=lat,lon&at=HH:MM` | Public | 1 à 3 itinéraires : étapes (marche, attente avec fourchette, véhicule, course finale à prix négocié), correspondances, origine de chaque durée (`gtfs` tant qu'aucune n'est signalée). `at` vaut l'heure d'Abidjan s'il est absent ; les noms de lieux viennent avec F2. Chaque étape en véhicule porte son `prix` (§8.3) ; `prix_total_fcfa` n'est donné que si toutes les étapes ont un prix, `prix_a_partir_de` s'il y a une course ; à défaut de total, `prix_indicatif_fcfa` (fourchette) si chaque prix manquant a un prix indicatif. À côté : `taxi`, le trajet entier en course (H22, H23), et `a_pied`, le trajet entier à pied jusqu'à 1,5 km (H24) |
| GET | `/api/routes/` | Public | Lignes (filtres : commune, type, bbox) ; tracés simplifiés à ~5 m, `?trace=0` pour la liste sans tracé |
| GET | `/api/routes/{slug}/` | Public | Détail d'une ligne : par sens, tracé, arrêts, attente et durée par tranche horaire ; `prix` : celui de la ligne (voiture 6 places) ou ceux des tronçons signalés sur 60 jours (gbaka) |
| GET | `/api/stops/{slug}/` | Public | Détail d'un lieu (ses arrêts, un par sens) et lignes qui y passent |
| GET | `/api/stops/` | Public | Arrêts (GeoJSON), avec le nombre de lignes qui les desservent |
| GET | `/api/versions/` | Public | Versions des données, avec rapport de qualité |
| GET | `/api/versions/compare/?de=&vers=` | Public | Différences entre deux versions : arrêts, lignes, trajets (F11) |
| GET | `/api/corrections/?version=` | Public | Corrections d'une version par rapport au GTFS d'origine (licence) |
| POST | `/api/auth/register/` | Public | Inscription : pseudo (public, unique sans casse), email (privé, identifiant), mot de passe, acceptation de la licence (RG15). Renvoie le profil et les jetons |
| POST | `/api/auth/login/` | Public | Connexion par email et mot de passe : profil et jetons (accès 15 min, rafraîchissement 30 j) |
| POST | `/api/auth/refresh/` | Public | Nouvelle paire de jetons ; l'ancien jeton de rafraîchissement est révoqué |
| POST | `/api/auth/logout/` | Public | Révoque le jeton de rafraîchissement |
| GET | `/api/auth/me/` | Contributeur | Profil : pseudo, email, date d'inscription |
| GET | `/api/fares/?ligne=&depuis=&vers=` | Public | Prix médian (seuil pour une course intercommunale), fourchette P25–P75 et statut (RG03). Identifiants de ligne et d'arrêts de l'API ; `depuis`/`vers` absents pour une voiture 6 places. Une course (woro-woro) se désigne par `vehicule` (`woro_bassam` ou `woro_woro_intercommunal`), `depuis_lieu` et `vers_lieu` (noms de lieux) à la place de la ligne. Les prix signalés sont des montants ronds (centaines ; 250 pour un woro-woro communal) et la médiane affichée est arrondie de même |
| POST | `/api/fares/` | Contributeur | Signaler un prix : `ligne`, `depuis`, `vers`, `montant_fcfa`, `paye_le` (ISO 8601, 2 dernières heures) |
| GET | `/api/fares/mine/` | Contributeur | Ses signalements des 30 derniers jours |
| DELETE | `/api/fares/{id}/` | Contributeur | Supprimer son signalement, pendant 1 h (RG13) |
| GET | `/api/waits/?ligne=&direction=` | Public | Attente par tranche horaire (RG06) sur 60 jours : médiane, quartiles, nombre de signalements et de contributeurs, statut (inconnu / non confirmé / confirmé à 3 contributeurs) |
| POST | `/api/waits/` | Contributeur | Signaler un temps d'attente : `ligne`, `arret`, `direction` (destination du trajet), `attente_min` (0 à 240) ; un par arrêt et par heure, 30 par jour attentes et durées confondues (Hypothèse) |
| DELETE | `/api/waits/{id}/` | Contributeur | Supprimer son signalement, pendant 1 h |
| GET | `/api/durations/?ligne=&direction=[&depuis=&vers=]` | Public | Durée par tranche horaire : en minutes pour un tronçon, sinon facteur appliqué au temps du GTFS (celui que lit le moteur d'itinéraire) |
| POST | `/api/durations/` | Contributeur | Signaler une durée de trajet : `ligne`, `depuis`, `vers`, `direction`, `monte_le`, `arrive_le` (ISO 8601 ; montée dans les 12 dernières heures, durée de 1 min à 6 h) ; mêmes limites |
| DELETE | `/api/durations/{id}/` | Contributeur | Supprimer son signalement, pendant 1 h |
| POST | `/api/corrections/` | Contributeur | Signaler une correction : `type` (arret_manquant, arret_deplace, nom_arret, ligne_inexistante, ligne_modifiee, nouvelle_ligne), cible `ligne` (id) ou `lieu` (slug d'arrêt), `position`, `nom`, `alias`, `description`, `vehicule`, `depart`, `arrivee`, `arrets` selon le type ; 20 par jour au plus, un doublon en attente est refusé (Hypothèse) |
| GET | `/api/corrections/open/?ligne=&lieu=` | Public | Signalements en attente d'une ligne ou d'un lieu (sans cible : les nouvelles lignes proposées), sans leurs auteurs |
| GET | `/api/corrections/mine/` | Contributeur | Ses signalements de correction des 90 derniers jours, avec leur statut et `corrigee` (intégrés à la version publiée, F11) |
| POST | `/api/corrections/{id}/confirm/` | Contributeur | Confirmer le signalement d'un autre contributeur, une fois |
| GET | `/api/admin/queue/` | Admin | File de modération |
| POST | `/api/admin/corrections/{id}/decision/` | Admin | Valider / fusionner / rejeter |
| POST | `/api/admin/versions/publish/` | Admin | Publier une nouvelle version des données |
| POST | `/api/admin/gtfs/import/` | Admin | Importer un GTFS dans une version brouillon |
| GET | `/api/export/gtfs/` | Admin | Génération du jeu de données publié (F13) : GTFS corrigé, prix et attentes, journal, README |

---

## 8. Algorithmes et IA

### 8.1 Moteur d'itinéraire

**Modèle** (Hypothèse de conception, à valider par des tests) :

- Graphe construit à partir des trajets GTFS des gbakas et des voitures 6 places (les courses en woro-woro s'ajoutent au début, à la fin ou entre communes) : un nœud par arrêt et par ligne, des arcs « rester dans le véhicule » (temps entre deux arrêts), « monter » (attente) et « descendre ».
- Arcs de **marche** entre arrêts de lignes différentes à moins de 400 m, à 4,5 km/h.
- **Attente** à la montée : le GTFS (headway) est ignoré car il ne reflète pas la réalité (flux continu, non périodique). L'app affiche une fourchette par tranche horaire (ex. 5–10 min le matin, 1h30+ à 17h à la gare de Bassam), issue des signalements réels (H18). Jusqu'à suffisamment de signalements, on affiche « estimé ».
- **Temps entre deux arrêts** : propre au sens et à la tranche horaire de montée, issu des durées signalées (médiane, Hypothèse). En attendant les signalements, le temps du GTFS est multiplié par un facteur par tranche et par sens tiré du témoignage de terrain, comme l'attente (décision de l'auteur du PRD, 15/12/2026). Repère : Rosiers → Grand Feu = 33 min dans le GTFS. Route libre : × 1 à 1,4 (« environ 45 min sans embouteillage ») ; « au moins 1 h 30 » : × 2,7 ou plus ; « au moins 2 h » : × 3,6 ou plus. Une tranche sans chiffre (ex. « lente », vers Abidjan de 17 h à 19 h) garde le temps du GTFS et l'itinéraire le signale. Le facteur s'applique à la partie du trajet roulée dans chaque tranche, pas au trajet entier selon l'heure de montée : un gbaka pris à 13 h 30 vers Grand-Bassam roule à × 2,7 jusqu'à 14 h, puis en route libre. Ainsi partir plus tard n'arrive jamais plus tôt, et le calcul ne propose plus de descendre puis remonter, ni de détour pour attendre la fin des embouteillages (recette du 15/12/2026, trajets Treichville → Grand-Bassam à 13 h et 18 h). La durée affichée porte la mention « estimée » (Hypothèse, H14).
- **Arrêts en cours de route** : le GTFS suppose qu'un gbaka s'arrête 0 seconde à chaque arrêt (arrivée = départ). Le temps de chargement n'est donc pas compté ; il est absorbé par la durée signalée (H14). Le prototype confirme que cette durée est sous-estimée (Hypothèse).
- **Incohérences du GTFS** : un sens peut omettre des arrêts que l'autre dessert (ex. Les Rosiers, absent du sens Grand-Bassam → Treichville, ce qui imposait une correspondance qui n'existe pas). L'import les détecte (rapport de qualité) et une liste de corrections explicites les recopie dans l'autre sens, avec des durées symétriques (Hypothèse, H19).
- **Course en taxi compteur** (woro-woro intercommunal) : proposée si la destination est à plus de 800 m de l'arrêt où l'on descend, jusqu'à 1,5 km (Hypothèse). Durée = 3 min de recherche et de négociation + la distance à 20 km/h (Hypothèses, H17). Un trajet en véhicule de moins de 3 min suivi d'une correspondance est écarté.
- **Dans Grand-Bassam**, la course se fait en woro-woro 4 places, 100 à 300 FCFA, et aucune course ne part de Bassam vers Abidjan (pas de taxi compteur, H23).
- **Tout le trajet à pied** : proposé jusqu'à 1,5 km à vol d'oiseau, en premier s'il va au moins aussi vite que le meilleur itinéraire ; les itinéraires plus lents que la marche sont retirés (H24).
- **Tout le trajet en taxi compteur** : proposé à part, à côté des itinéraires (utile la nuit, quand il n'y a plus de gbaka). Prix indicatif, à négocier : interpolé sur la distance à vol d'oiseau depuis les estimations de l'usager, ±20 %, borné à 500–10 000 FCFA, ×2 si une seule extrémité est à Yopougon ; distance par la route = vol d'oiseau × 1,3 (Hypothèses, H22).
- **Pénalité de correspondance** de 5 minutes pour refléter l'inconfort.
- Algorithme : recherche du plus court chemin multi-critères (durée, correspondances, prix) avec élagage des solutions dominées — par exemple **RAPTOR** (un tour par montée, avec une attente par tranche horaire et par sens à la place d'une fréquence), ou **Dijkstra** sur le graphe ci-dessus.
- Résultat : jusqu'à 3 solutions non dominées.

**Limite connue** : en réalité, beaucoup de gbakas prennent et déposent des passagers le long du trajet, pas seulement aux arrêts. Le MVP utilise les arrêts du GTFS ; la V2 pourra autoriser une montée en tout point du tracé.

### 8.2 Résolution des lieux

Étapes :

1. **Normalisation** : minuscules, accents retirés, abréviations courantes développées (« carref » → « carrefour », « gare bassam » → « gare de bassam »).
2. **Découpage de phrase** : expressions régulières (« de X à Y », « X → Y ») ; si elles échouent, appel au LLM, qui renvoie un JSON `{depart, destination, commune}`.
3. **Candidats** : recherche floue (similarité trigramme pg_trgm) sur les noms d'arrêts, les alias et les points d'intérêt.
4. **Score** de chaque candidat (pondérations à calibrer — Hypothèse) :

```
score = 0,55 × similarité_texte
      + 0,20 × bonus_commune (commune citée dans la requête = 1, sinon 0)
      + 0,15 × proximité (1 si < 500 m de l'usager, décroît jusqu'à 0 à 10 km)
      + 0,10 × popularité (nombre de lignes desservies, normalisé)
```

5. **Décision** : si `score_1 ≥ 0,75` et `score_1 − score_2 ≥ 0,15`, choix automatique ; sinon, 3 propositions (seuils Hypothèse).

**Évaluation** : jeu de test de 100 requêtes réelles (collectées auprès d'usagers), mesure du taux « bon lieu dans le top 1 » et « dans le top 3 ».

**Mise en œuvre V1** (écarts par rapport aux étapes ci-dessus) :

- **Pas de pg_trgm** : l'index de trigrammes est construit en mémoire par le serveur, ce qui évite une extension de plus sur la base. Les 300 candidats qui partagent le plus de trigrammes avec la requête sont notés ; la similarité floue n'est calculée que pour les 60 premiers.
- **Points d'intérêt** : environ 5 800 lieux OpenStreetMap (écoles, marchés, églises, hôpitaux, quartiers…) et les contours des 14 communes et de 51 quartiers sont des fichiers du dépôt (`transport/data/`), produits par la commande `lieux_osm`. La commune et le quartier d'un arrêt sont déduits de ces contours.
- **LLM** : Groq (modèle `openai/gpt-oss-120b` par défaut), seulement si les expressions régulières ne découpent pas la phrase ou si une moitié ne donne aucun lieu ; délai de 4 s, puis retour aux expressions régulières. Sans clé `GROQ_API_KEY`, le découpage se fait sans LLM.
- **Journal des recherches** (`SearchLog`) : requête, méthode, propositions et lieu choisi, sans compte, position ni adresse IP. Il sert à constituer le jeu de 100 requêtes réelles (commande `evaluer_lieux --journal`).
- **Jeu de test provisoire** : 62 requêtes et 12 phrases écrites à la main (`transport/data/requetes_test.json`). Résultat : bon lieu en top 1 pour 95 %, en top 3 pour 97 %, phrases découpées 12/12 sans LLM (rapport : `Docs/recette/evaluation-lieux.md`).

### 8.3 Estimation des prix

- Pour un tronçon, toutes heures confondues : signalements valides (RG12, non supprimés selon RG13) des 60 derniers jours.
- Prix affiché = **médiane** ; fourchette = 25e et 75e centiles (Hypothèse de conception). Pour une course intercommunale, le prix mis en avant est le seuil (25e centile) au lieu de la médiane.
- Statut : « non confirmé » tant qu'il n'y a pas 3 signalements de 3 contributeurs différents sur 60 jours ; « confirmé » ensuite (RG03) ; un prix aberrant confirmé selon RG04 passe aussi à « confirmé » (exception).
- Détection d'anomalie (RG04) : signalement > 2 × médiane ou < ½ médiane, → « à vérifier ». Le filtre par écart interquartile n'est pas appliqué : avec des prix par paliers de 50 FCFA, l'écart interquartile vaut souvent 0 et écarterait des prix justes ; la règle RG04 (× 2 / ½) suffit.
- Les signalements récents pèsent davantage (Hypothèse : demi-vie de 30 jours). Pas encore appliqué : la médiane porte sur les 60 derniers jours, sans pondération.
- V2 : modèle de prédiction (attente et durée) selon la ligne, l'heure, le jour et la météo.

---

## 9. Exigences non fonctionnelles

### 9.1 Performance
- Calcul d'itinéraire < 2 s côté serveur (Hypothèse).
- Première page utilisable < 3 s en 4G ; poids initial < 300 Ko hors carte (Hypothèse).
- Résolution d'un lieu < 500 ms sans appel au LLM, < 2 s avec (Hypothèse).

### 9.2 PWA et hors ligne
- Critères d'installabilité respectés (manifeste, service worker, HTTPS).
- Dernières pages consultées disponibles hors ligne.
- Signalements hors ligne envoyés automatiquement au retour du réseau.

### 9.3 Référencement
- Pages de ligne et d'arrêt rendues côté serveur, avec titre et description uniques.
- Plan du site (sitemap) généré automatiquement.

### 9.4 Sécurité
- HTTPS partout, mots de passe hachés, jetons à durée de vie courte.
- Limitation du nombre de requêtes (recherche et signalement).
- Clé de l'API LLM uniquement côté serveur.

### 9.5 Confidentialité
- Pas de stockage de la position sans action volontaire (RG10).
- Journal de recherche anonyme, sans identifiant ni position précise.
- Suppression du compte et des données sur demande.
- Jeu de données publié sans donnée personnelle (RG14) ; les conditions d'utilisation informent le contributeur de cette publication (RG15).

### 9.6 Accessibilité
- Parcours principal utilisable avec peu de lecture : icônes, couleurs **et** formes, carte.
- Contrastes suffisants, zones tactiles d'au moins 44 px.

### 9.7 Design
- Identité visuelle propre au projet ; rien qui fasse « généré par IA ».
- Transitions soignées : tracé qui se dessine, cartes d'itinéraire qui glissent, retour visuel après un signalement.

### 9.8 Maintenabilité
- Monorepo GitHub `Melv2412/babi-transit` : `web/`, `api/`, `router/`, `data/`, `docs/`.
- Tests unitaires du moteur d'itinéraire, de la résolution des lieux et du calcul des prix.
- Jeux de test versionnés (trajets connus, requêtes de lieux).

---

## 10. Contraintes

| Type | Contrainte |
|---|---|
| Budget | 0 FCFA pour le MVP : services gratuits ou à palier gratuit. |
| Licence | Données CC BY-NC 4.0 : attribution, mention des modifications, aucun usage commercial. |
| Données | GTFS de 2023, incomplet (≈ 31 % des lignes actuelles), sans prix, horaires estimés. |
| Ressources | Un seul développeur, en parallèle d'un Master 1. |
| Terrain | Vérification physique limitée au corridor Grand-Bassam ↔ Treichville pour le MVP. |
| Délai | MVP visé en 6 à 8 semaines (Hypothèse). |

---

## 11. Livrables

1. Script d'import GTFS + rapport de qualité des données (dont les arrêts omis dans un sens, les lignes de woro-woro communal à vérifier, les arrêts sans temps d'arrêt).
2. Moteur d'itinéraire avec tests et jeu de 30 trajets de référence.
3. Module de résolution des lieux + jeu de 100 requêtes de test + rapport d'évaluation.
4. API Django documentée (OpenAPI / Swagger).
5. PWA déployée sur `babi-transit.vercel.app`.
6. Données du corridor Grand-Bassam ↔ Treichville vérifiées sur le terrain.
7. Dépôt GitHub public avec README.
8. Vidéo de démonstration et post LinkedIn.
9. Jeu de données Babi Transit publié (F13) : GTFS corrigé, prix et attentes, journal des corrections, licence et attribution.

---

## 12. Planning

Estimations **(Hypothèse)**.

| Étape | Contenu | Durée | Livrable |
|---|---|---|---|
| 0 | Dépôt GitHub, page d'accueil Vercel | 1 jour | Nom réservé |
| 1 | Import GTFS, corrections des incohérences (sens manquants), PostGIS, versionnage, carte d'exploration | 1 semaine | Base de données propre |
| 2 | Moteur d'itinéraire + tests | 1 à 2 semaines | Endpoint `/itineraries` |
| 3 | PWA : recherche, résultats, détail, pages de ligne | 1 à 2 semaines | Site déployé |
| 4 | Comptes, signalements, modération, versions | 1 semaine | Contributions actives |
| 5 | Résolution des lieux (recherche floue + LLM) + évaluation | 1 semaine | Rapport top-1 / top-3 |
| 6 | Terrain corridor Bassam, recette, publication du jeu de données, vidéo, post | 1 semaine | Démo publique, jeu de données publié |

---

## 13. Critères d'acceptation (recette)

| ID | Scénario | Résultat attendu |
|---|---|---|
| CA01 | Rechercher « gare de bassam » → « grand-bassam » | Itinéraire avec la ligne de gbaka Treichville ↔ Grand-Bassam, en < 2 s |
| CA02 | Rechercher « carrefour marché » sans commune | 3 propositions avec commune et mini-carte |
| CA03 | Rechercher « carrefour marché koumassi » | Arrêt de Koumassi proposé en premier |
| CA04 | Taper « je vais de Moossou à Treichville » | Départ et destination correctement séparés |
| CA05 | Signaler un prix de 300 FCFA sur un tronçon | Signalement enregistré en < 15 s, heure du paiement enregistrée |
| CA06 | 3 contributeurs signalent un prix sur le même tronçon | Le prix médian et la fourchette apparaissent, avec le statut « confirmé » |
| CA06b | 1 seul signalement valide (RG12) sur un tronçon | Le prix apparaît avec la mention « non confirmé » |
| CA07 | Signaler 5 000 FCFA sur un tronçon dont la médiane est 300 | Signalement marqué « à vérifier », exclu du calcul, non affiché comme prix ; le contributeur reçoit « reçu, en vérification » |
| CA07b | Signaler 50 FCFA sur un tronçon dont la médiane est 300 | Même traitement que CA07 : « en cours de vérification », non affiché comme prix |
| CA07c | CA07 puis deux autres signalements de 5 000 FCFA (±25 %) par deux contributeurs valides | Le prix de 5 000 FCFA apparaît avec le statut « confirmé » (exception RG04) |
| CA08 | Signaler un arrêt manquant puis le faire valider par l'admin | Nouvelle version publiée, arrêt visible, entrée dans le journal |
| CA09 | Couper le réseau après avoir consulté une ligne | La page de la ligne reste consultable ; un signalement fait hors ligne part au retour du réseau |
| CA10 | Ouvrir un lien d'itinéraire partagé sur WhatsApp | Aperçu lisible, l'itinéraire s'ouvre directement |
| CA11 | Audit Lighthouse mobile | Performance ≥ 85, application installable |
| CA12 | Page « À propos » | Attribution Ewarren / DT4A et licence CC BY-NC visibles |
| CA13 | Rechercher Les Rosiers → Grand Carrefour de Treichville | Un seul gbaka, sans correspondance (les Rosiers sont desservis dans les deux sens) |
| CA14 | Même trajet à 05:10 puis à 17:00 | L'attente affichée change selon la tranche horaire (ex. 5–10 min puis 10–30 min), avec la mention « estimé » |
| CA15 | Départ à 17:00 de Treichville vers Grand-Bassam, puis l'inverse | Les attentes affichées diffèrent selon le sens (A → B n'est pas déduit de B → A) |
| CA16 | Destination à plus de 800 m de tout arrêt (ex. l'ESATIC) | Gbaka puis course en woro-woro intercommunal, prix « à négocier », sans montée absurde dans un véhicule de moins de 3 min |
| CA17 | Lignes de woro-woro communal du GTFS | Elles servent au calcul d'itinéraire comme lignes communales, prix indicatif 100 à 300 FCFA (correction de l'usager, déc. 2026 : ils suivent des lignes) |
| CA18 | Générer le jeu de données publié (F13) | GTFS corrigé valide (validateur GTFS sans erreur bloquante), fichier des prix et des attentes, journal des corrections et README avec licence et attribution ; aucun identifiant de contributeur ni signalement brut dans les fichiers (RG14) |

---

## 14. Glossaire

| Terme | Définition |
|---|---|
| **Gbaka** | Minibus de transport collectif circulant sur des lignes. |
| **Woro-woro** | Taxi qui va à la destination demandée : communal (reste dans sa commune) ou intercommunal. |
| **Course** | Étape en woro-woro, d'un lieu à un autre, sans ligne ni arrêts. |
| **Voiture 6 places** | Véhicule à gare et trajet fixes, à prix fixe (« banalisé » dans le GTFS). |
| **GTFS** | Format standard pour décrire un réseau de transport : lignes, arrêts, trajets, horaires, tarifs. |
| **PWA** | Application web installable, avec cache hors ligne. |
| **Tronçon** | Partie d'un itinéraire parcourue dans un même véhicule, entre une montée et une descente. |
| **Alias** | Autre nom usuel d'un arrêt (« Carrefour Chien »). |
| **RAPTOR** | Algorithme de calcul d'itinéraire en transports en commun, qui procède correspondance par correspondance. |
| **Solution non dominée** | Itinéraire qu'aucun autre ne bat sur tous les critères à la fois (durée, correspondances, prix). |
| **pg_trgm** | Extension PostgreSQL de recherche floue par trigrammes, tolérante aux fautes de frappe. |
| **Médiane** | Valeur centrale d'une série : moins sensible que la moyenne aux valeurs aberrantes. |
| **CC BY-NC 4.0** | Licence qui autorise la réutilisation avec attribution, mais interdit l'usage commercial. |

---

## 15. Annexe — Hypothèses à valider

| # | Hypothèse | Comment la valider |
|---|---|---|
| H1 | Les horaires et intervalles du GTFS sont des estimations, pas des mesures (ex. un gbaka toutes les 60 min aux Rosiers, alors que les gbakas passent en continu) | Comparer avec des temps d'attente relevés sur le corridor |
| H2 | Marche max 800 m aux extrémités, 400 m en correspondance | Tester avec des usagers ; ajuster |
| H3 | Pénalité de 5 min par correspondance | Comparer les itinéraires proposés avec ceux que choisissent réellement les usagers |
| H4 | Pondérations du score de lieu (0,55 / 0,20 / 0,15 / 0,10) | Optimiser sur le jeu de 100 requêtes |
| H5 | 3 signalements valides de 3 contributeurs suffisent pour confirmer un prix (RG03) | Observer la dispersion des prix réels |
| H6 | Découpage des tranches d'attente et de durée (RG06) | Analyser les signalements par heure |
| H7 | Bornes de prix 50 à 5 000 FCFA | Vérifier avec les prix observés |
| H8 | Le palier gratuit du LLM suffit | Mesurer la part de requêtes qui nécessitent le LLM |
| H9 | Les apps précédentes ont échoué faute de mise à jour des données | Contacter les équipes ou l'AMUGA |
| H10 | Paliers gratuits Vercel / Neon suffisants | Vérifier les limites actuelles |
| H11 | Licence ODbL du GTFS 2019-2021 | Lire la licence du dépôt Jungle Bus / OSM-CI |
| H12 | Paramètres de RG04 : double ou moitié de la médiane, tolérance ±25 %, 2 confirmations, 5 cas aberrants avant intervention de l'admin | Observer les signalements aberrants réels et leurs confirmations |
| H13 | Le prix d'un gbaka ne dépend pas de l'heure (F4) | Comparer les prix signalés par heure sur plusieurs lignes, pluie comprise |
| H14 | La durée par tranche horaire peut être obtenue : elle repose sur des signalements facultatifs (F8), et le GTFS ne la fait pas varier | Compter les durées signalées par tronçon et par tranche ; vérifier que les tranches d'attente et de durée de RG06 correspondent aux embouteillages observés |
| H15 | Un prix seuil (25e centile) et une fourchette suffisent pour négocier un woro-woro intercommunal, sans distinguer l'heure ni la pluie | Comparer les prix signalés par heure et demander aux usagers si le repère les aide |
| H16 | Le woro-woro communal suit des lignes dans sa commune (les 256 lignes du GTFS) et coûte 100 à 300 FCFA ; le woro-woro intercommunal est le taxi compteur : une course sans ligne, environ 500 à 10 000 FCFA selon la distance ; certaines communes n'ont pas de woro communal (Treichville n'en a pas) | Vérifier commune par commune les lignes communales du GTFS (Treichville en compte 6) |
| H17 | La durée et l'attente d'une course peuvent être estimées : aucune donnée n'existe aujourd'hui | Définir la méthode et recueillir des durées sur le corridor |
| H18 | Les gbakas circulent en flux continu : l'attente est le temps pour obtenir une place, elle varie avec l'heure et le sens (ex. 5–10 min vers 5h, 1h30 vers 17h à la gare de Bassam, Treichville) ; un seul témoignage à ce jour. Ces tables (attente, durée, heures de service) ne valent que pour les 20 lignes du corridor : ailleurs, attente arbitraire de 15 min signalée et temps du GTFS | Recueillir des attentes signalées par tranche (RG06) et par sens sur le corridor |
| H19 | Un trajet de gbaka est symétrique : les arrêts omis dans un sens du GTFS se desservent avec la durée de l'autre sens | Relever sur le terrain la durée entre deux arrêts dans les deux sens |
| H20 | Un jeu de données sous CC BY-NC reste utile à d'autres (chercheurs, associations, applications non commerciales), et Digital Transport for Africa accepte d'intégrer des corrections | Contacter Digital Transport for Africa ; recenser les réutilisations après publication |
| H21 | Heures de service des gbakas du corridor : vers Abidjan de 4 h 30 à 22 h, vers Grand-Bassam de 5 h à minuit ; hors de ces heures, aucun gbaka n'est proposé | Relever les derniers et premiers départs dans chaque sens, et les heures des autres types de véhicules |
| H22 | Le prix d'un taxi compteur suit la distance : Treichville → Plateau ≈ 2 000, → Cocody ≈ 3 000, → Grand-Bassam 6 000 à 8 500 FCFA ; Yopougon coûte environ le double à distance égale ; la route fait 1,3 fois la distance à vol d'oiseau | Comparer aux prix des taxis signalés par les usagers, commune par commune |
| H23 | Pas de taxi compteur à Grand-Bassam : une course qui y part et y arrive se fait en woro-woro 4 places, 100 à 300 FCFA, sans négociation ; aucune course ne part de Bassam vers l'extérieur. Bassam = le rectangle lat 5,15–5,27, lon −3,83 à −3,65 (approximatif) | Tracer le contour réel de la commune ; vérifier les arrêts en bordure |
| H24 | Tout le trajet à pied est proposé jusqu'à 1,5 km à vol d'oiseau (≈ 2 km par la route, × 1,3) ; un itinéraire en véhicule plus lent que la marche est retiré | Demander aux usagers à partir de quelle distance ils prennent un véhicule |
| H25 | Un arrêt manquant signalé sur une ligne se place entre les deux arrêts consécutifs où il allonge le moins le trajet, dans chaque sens ; son temps depuis le départ est interpolé selon la distance | Vérifier chaque ajout dans la comparaison avant publication |
