# Babi Transit — Vue d'ensemble

## Résumé

Babi Transit est une **PWA** (application web installable) qui aide les usagers d'Abidjan à se déplacer en **gbaka** et en **woro-woro** :

1. on tape où l'on est et où l'on va, **en langage courant** (« gare de Bassam à l'ESATIC ») ;
2. l'app propose un **itinéraire** avec les lignes, les arrêts et les correspondances ;
3. elle affiche le **prix réel** de chaque tronçon, tel que signalé par les usagers ;
4. les usagers **corrigent et complètent** la carte (nouvelle ligne, arrêt déplacé, prix) en quelques secondes.

Le point de départ est le jeu de données public GTFS 2023 (490 lignes, 4 834 arrêts). Le produit est conçu pour que **les usagers le maintiennent à jour**.

## Vision

Que n'importe qui, même sans connaître Abidjan, puisse savoir **quel transport prendre, où le prendre et combien payer**, sur une carte qui reste juste parce que ses usagers la font vivre.

## Proposition de valeur

| Pour qui | Valeur apportée |
|---|---|
| Navetteur quotidien | Connaître le prix normal et repérer un prix gonflé. |
| Nouvel arrivant, étudiant | Trouver un itinéraire sans dépendre des renseignements de bouche-à-oreille. |
| Visiteur | Se déplacer seul avec un lien partagé sur WhatsApp, sans installer d'app. |
| Autorités, chercheurs | Des données de terrain à jour (lignes, prix observés). |
| Melvin (portfolio) | Un projet complet : algorithme d'itinéraire, données géographiques, IA de compréhension du langage, PWA, crowdsourcing. |

## Ce qui différencie Babi Transit

Plusieurs applications ont tenté de couvrir le transport artisanal d'Abidjan. Aucune n'est disponible aujourd'hui sur les stores (voir [problem.md](./problem.md)). **(Hypothèse)** Leur données vieillissaient sans être mises à jour.

Babi Transit s'en distingue sur quatre points :

1. **Données vivantes** : la correction par les usagers est au cœur du produit, pas une option.
2. **Prix réels** : absents de toutes les données publiques existantes.
3. **Recherche en langage naturel** : gère les noms de lieux ambigus (« Carrefour Marché » désigne 40 arrêts différents).
4. **Web d'abord** : un lien partageable sur WhatsApp, trouvable sur Google, sans installation.

---

[← Index du PRD](./README.md)
