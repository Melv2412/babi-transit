# Spike : calcul d'itinéraire

Code d'essai pour vérifier que le calcul (cahier des charges, F3 et §8.1) fonctionne sur le GTFS. Ce n'est pas le moteur final : pas de Django ni d'interface, aucune dépendance.

```
python routing.py ../data/corridor-bassam --de "Moossou" --a "Treichvile Gare de Bassam" --heure 08:00
```

Les noms d'arrêts sont ceux du GTFS, fautes comprises (« Treichvile »).

## Résultats (14/12/2026, sur un PC de développement)

| Jeu | Paires testées | Temps de calcul (médiane / p95 / max) | Chargement |
|---|---|---|---|
| Corridor, 344 arrêts | 500 | 11 / 16 / 25 ms | 0,09 s |
| Abidjan complet, 4 834 arrêts | 40 | 369 / 494 / 498 ms | 1,2 s |

- Objectif « moins de 2 s côté serveur » : tenu dans ces conditions, à remesurer sur l'hébergement réel.
- Contrôle : la meilleure solution (durée + 5 min par correspondance) est identique à celle d'un Dijkstra écrit séparément, sur les 540 paires. Les deux utilisent les mêmes horaires, attentes et marches : ce contrôle ne valide pas les données.

## Ce que le spike a montré

- **L'attente pèse lourd.** Le GTFS donne un gbaka par heure sur la ligne Grand-Bassam, donc 30 min d'attente estimée sur un trajet de 76 à 84 min. Cet intervalle est à vérifier sur le terrain en priorité.
- **Une seule option est souvent proposée.** F3 en demande 1 à 3. Seules les solutions non dominées en durée et correspondances sont gardées ; les prix, inconnus, ne départagent rien. Proposer des variantes demande une règle à définir.

## Limites

- Marche à vol d'oiseau : les obstacles (lagune, voie express) sont ignorés.
- Montée et descente aux arrêts du GTFS seulement.
- Les lieux sont désignés par nom d'arrêt ; la résolution des lieux (F2) n'est pas faite.
- Le calendrier du GTFS est ignoré (il a expiré en 2023).
