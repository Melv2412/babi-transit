# Babi Transit — Risques et hypothèses

| Risque | Impact | Probabilité | Parade |
|---|---|---|---|
| Données 2023 obsolètes | Itinéraires faux, perte de confiance | Élevée | Corridor pilote vérifié sur le terrain ; signalements ; mention « données à vérifier » sur les lignes non confirmées |
| Peu de contributeurs au départ (démarrage à froid) | Pas de prix, pas de corrections | Élevée | Remplir soi-même le corridor pilote ; mobiliser des camarades de l'ESATIC ; signalement en moins de 15 s |
| Faux prix, spam, collusion entre comptes | Prix affichés faux | Moyenne | Compte obligatoire ; médiane robuste ; détection d'anomalies ; limite par utilisateur ; confirmation d'un prix aberrant seulement par des auteurs ayant un signalement valide (RG12), puis validation admin au-delà de 5 cas par tronçon en 60 jours (Hypothèse) |
| Noms de lieux ambigus | Mauvais départ ou arrivée | Élevée | Résolution par commune + position + contexte ; choix explicite si doute |
| Licence CC BY-NC | Interdit de monétiser les données | Certaine | Projet non commercial ; contacter DT4A avant toute évolution commerciale |
| Itinéraires peu réalistes (attentes et durées du GTFS non fiables : flux continu, arrêts à 0 s) | Temps de trajet faux | Élevée | Ne pas utiliser l'intervalle du GTFS ; attente par tranche horaire et par sens ; afficher « estimé » ; collecter les attentes et les durées signalées |
| Coût de l'IA (LLM) | Dépassement du budget gratuit | Faible | Règles + recherche floue d'abord, LLM seulement en dernier recours ; cache des requêtes |
| Abandon comme les apps précédentes | Projet mort | Moyenne | Maintenance par la communauté au cœur du produit ; coût d'hébergement minimal |
| GPS imprécis en ville | Mauvais arrêt proposé | Moyenne | Proposer plusieurs arrêts proches ; laisser choisir |

---

[← Index du PRD](./README.md)
