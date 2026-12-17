# Babi Transit — Analyse des données GTFS 2023

Analyse réalisée le 12 décembre 2026 sur le fichier `Abidjan_Paratransit_GTFS_20230726.zip`. [[S4]](./sources.md)

## Provenance et licence

| Élément | Valeur |
|---|---|
| Producteurs | Ewarren Financial Services (collecte) et Digital Transport for Africa |
| Collecte | Novembre à mai 2023, 13 communes d'Abidjan + Grand-Bassam |
| Publication | Juillet 2023 |
| Licence | **CC BY-NC 4.0** : attribution obligatoire, mention des modifications, **pas d'usage commercial** sans accord (contact : info@digitaltransport4africa.org) |
| Validité déclarée | 01/01/2023 → 31/12/2023 |

Un second jeu plus ancien (2019-2021, Jungle Bus, Systra, OSM Côte d'Ivoire, pour le ministère des Transports, financé par l'AFD) existe aussi. Ses lignes sont dans OpenStreetMap. **(Hypothèse)** Elles relèvent donc de la licence ODbL d'OpenStreetMap ; à vérifier avant usage.

## Contenu

| Fichier GTFS | Contenu | Verdict |
|---|---|---|
| `routes.txt` | 490 lignes, toutes de type bus | ✅ |
| `stops.txt` | 4 834 arrêts géolocalisés | ✅ |
| `shapes.txt` | Tracés complets des lignes | ✅ |
| `trips.txt` | 980 trajets (aller et retour) | ✅ |
| `stop_times.txt` | 15 683 passages aux arrêts ; arrivée = départ à chaque arrêt (temps d'arrêt de 0 s) ; un sens peut omettre des arrêts de l'autre (ex. Les Rosiers) | ⚠️ |
| `frequencies.txt` | Surtout de 05:00 à 22:00 (940 plages sur 1 076), sinon limitées aux pointes ou à la journée ; intervalles de 2 min à 3 h | ⚠️ Estimations, **non utilisées** pour l'attente : les gbakas circulent en flux continu (Hypothèse) |
| `fare_attributes.txt`, `fare_rules.txt` | En-têtes seuls, **aucun prix** | ❌ |
| `calendar.txt` | Tous les jours, année 2023 | ❌ Expiré |

## Répartition par opérateur

Couverture très inégale :

| Opérateur | Lignes |
|---|---|
| Woro-woro de Cocody | 87 |
| Woro-woro banalisé | 85 |
| Gbaka d'Adjamé | 65 |
| Woro-woro de Yopougon | 58 |
| Gbaka d'Abobo | 37 |
| Woro-woro d'Abobo | 36 |
| Gbaka de Yopougon | 26 |
| Woro-woro de Bingerville | 22 |
| Woro-woro de Koumassi | 18 |
| Autres (Treichville, Marcory, Port-Bouët, Attécoubé, Bingerville, Anyama, Grand-Bassam…) | 56 au total |

Seulement 2 lignes de gbaka à Treichville et 1 à Koumassi.

## Corridor Grand-Bassam ↔ Abidjan

- **1 ligne de gbaka** « Treichville Gare de Bassam ↔ Grand-Bassam » : environ 34 km ; 37 arrêts vers Treichville, 58 vers Grand-Bassam ; passe par Anani, Gonzagueville, Adjoufou, Port-Bouët Phare, Akwaba, Koumassi, Marcory. Intervalle indiqué : 60 min ; durée indiquée : 45 à 50 min. **(Hypothèse)** Valeurs à vérifier sur le terrain.
- **2 lignes de woro-woro** dans Grand-Bassam : Petit Paris ↔ Moossou ; Gare Rond Point ↔ Rond Point Moossou (dépassées, d'après l'utilisateur ; les woro-woro communaux n'ont pas de ligne fixe).
- 15 autres lignes contiennent « Bassam » dans leur nom mais desservent la **gare de Bassam à Treichville**.

## Le problème des noms d'arrêts

Presque tous les arrêts ont un nom, mais beaucoup sont génériques :

| Nom | Nombre d'arrêts |
|---|---|
| Carrefour Marché | 40 |
| Carrefour Mosquée | 29 |
| Boulangerie | 25 |
| Garage | 22 |
| Lavage | 20 |
| Arrêt | 18 |

Une recherche texte simple ne suffit pas : il faut tenir compte de la commune, de la position de l'utilisateur et du contexte de sa phrase. C'est le rôle du module de résolution de lieux (cahier des charges, F2).

## Conséquences pour le produit

1. Les tracés et arrêts permettent un **calcul d'itinéraire dès la V1**.
2. Les **prix** sont entièrement à collecter : c'est la fonctionnalité phare.
3. Les **attentes et durées** ne viennent pas du GTFS : elles sont données par tranche horaire et par sens, affichées « estimées », et remplacées progressivement par les signalements.
4. Le jeu de données doit être **importé, versionné et enrichi**, jamais modifié sans trace (obligation de la licence : indiquer les modifications).

---

[← Index du PRD](./README.md)

## Contrôle du GTFS publié (validateur MobilityData)

Le jeu publié (F13) se contrôle avec le validateur officiel de MobilityData (Java 17, `gtfs-validator-9.0.1-cli.jar`, téléchargé depuis les versions GitHub de MobilityData) :

1. `manage.py publier_jeu --sortie <dossier>` écrit `babi-transit-gtfs.zip`.
2. `java -jar gtfs-validator-9.0.1-cli.jar -i babi-transit-gtfs.zip -o <rapport>` produit `report.json` et `report.html`.

Résultat du 17/12/2026 sur la version 7 : aucune erreur bloquante (critère CA18). Avertissements restants : 5 vitesses entre arrêts voisins et 1 entre arrêts éloignés, tous sur la ligne gbaka Treichville Gare de Bassam ↔ Grand-Bassam (temps du GTFS d'origine très serrés vers Anani, à vérifier sur le terrain) ; 3 trajets en double ; 2 arrêts hors ordre sur le tracé ; casse et caractères accentués des noms.
