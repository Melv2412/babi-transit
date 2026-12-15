# Jeu de test : corridor Grand-Bassam ↔ Treichville

Extrait du GTFS Abidjan 2023 (Ewarren Financial Services et Digital Transport for Africa), licence **CC BY-NC 4.0**, sans usage commercial. Source et empreinte : [SOURCE-gtfs-2023.md](../raw/SOURCE-gtfs-2023.md).

**Modifications :** seules les lignes retenues sont conservées, avec leurs trajets, arrêts, tracés et fréquences. Les valeurs ne sont pas modifiées. Les fichiers vides de tarifs sont gardés. Les fichiers `levels`, `transfers`, `pathways` et `calendar_dates`, vides, sont omis.

**Sélection (Hypothèse) :**

- la ligne gbaka Treichville ↔ Grand-Bassam ;
- les lignes qui couvrent au moins 2 km de son tracé, avec des arrêts à moins de 150 m ;
- les 2 woro-woro de Grand-Bassam.

**Contenu :** 20 lignes, 40 trajets, 344 arrêts.

**Limites :**

- Le calendrier couvre 2023 seulement : il faut choisir une date de 2023 pour tester le moteur.
- Les fréquences sont des estimations.
- Une ligne qui croise l'axe sans le longer d'au moins 2 km n'est pas incluse.

Pour reconstruire, depuis le dossier `data/` :

```
python build_corridor.py raw/gtfs-2023/extracted corridor-bassam
```
