# Babi Transit — Problème

## Le transport artisanal domine, mais reste opaque

- L'offre de transport public à Abidjan est majoritairement assurée par les **gbakas** (minibus) et les **woro-woro** (taxis collectifs). [[S9]](./sources.md)
- Le réseau artisanal des 19 communes compte désormais **1 570 lignes** de woro-woro et de gbaka, selon l'AMUGA (novembre 2026). [[S1]](./sources.md)
- L'**information voyageur** est très peu développée à Abidjan, même à la SOTRA : les usagers se renseignent entre eux ou auprès des chauffeurs. [[S2]](./sources.md)

## Les données publiques existent, mais vieillissent

Un jeu de données GTFS ouvert existe (Ewarren + Digital Transport for Africa, 2023). [[S4]](./sources.md) Son analyse détaillée est dans [data.md](./data.md). En résumé :

- ✅ 490 lignes, 4 834 arrêts, tracés complets.
- ❌ **Aucun tarif** (fichiers de prix vides).
- ⚠️ Horaires et fréquences **estimés** (toutes les lignes de 5 h à 22 h, fréquences arrondies), et sans rapport avec le flux continu des gbakas — (Hypothèse sur leur origine).
- ❌ Période de validité **expirée** (année 2023).
- ⚠️ Environ **31 %** du réseau actuel couvert (490 sur 1 570 lignes).

## Les apps qui ont essayé ont disparu

| App | Description | Disponible aujourd'hui ? |
|---|---|---|
| AMUGA Mon trajet | App de l'AMUGA lancée en mars 2022 pour guider les usagers des transports en commun [[S6]](./sources.md) | ❌ Introuvable (App Store et Play Store CI, vérifié le 12/12/2026) |
| Moja Ride | Agrégateur de mobilité fondé en 2018, numérisation des gbakas et woro-woros [[S7]](./sources.md) | ❌ Introuvable |
| HAIKKAT Mobile | App de navigation transports formels et informels [[S8]](./sources.md) | ❌ Introuvable |
| SOTRA Mobile | Lignes de bus SOTRA uniquement | ✅ Disponible, mais ne couvre pas l'artisanal |

> **(Hypothèse)** Je n'ai pas trouvé la raison de leur disparition. Une cause probable : le coût de maintenance manuelle de données qui changent vite. À confirmer si possible auprès des équipes concernées.

## Conséquence

Il n'existe aujourd'hui **aucun outil grand public** pour savoir quel gbaka ou woro-woro prendre, où le prendre et combien le payer.

---

[← Index du PRD](./README.md)
