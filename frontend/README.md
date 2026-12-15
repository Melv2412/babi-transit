# Babi Transit : PWA (phase 3)

Next.js (App Router) + Tailwind + MapLibre GL. Les données viennent de l'API Django du dossier `backend`.

## Lancer en local

1. Démarrer le backend : `cd ../backend && docker compose up -d` (API sur http://127.0.0.1:8100).
2. `npm install` puis `npm run dev`, et ouvrir http://localhost:3000.

Le navigateur appelle `/api/...` sur le même domaine ; Next relaie vers `BACKEND_URL`
(par défaut `http://127.0.0.1:8100`, voir `next.config.ts`). Les pages rendues côté serveur
(`/ligne/<slug>`, `/arret/<slug>`, `/lignes`) utilisent la même variable.

## Pages

| Chemin | Rôle |
|---|---|
| `/` | « Où vas-tu ? », raccourcis (Près de moi, fréquentes, récentes), choix sur la carte ; départ = position GPS |
| `/itineraire?de=lat,lon&dn=…&vers=lat,lon&vn=…&a=HH:MM` | 1 à 3 itinéraires, détail pas à pas sur carte animée, lien à partager |
| `/ligne/<slug>` | arrêts, tracé, attente et durée par tranche horaire (SSR) |
| `/arret/<slug>` | lignes qui passent par un lieu (SSR) |
| `/lignes` | toutes les lignes utilisables |

## Hors ligne (F9)

`public/sw.js`, enregistré en production seulement : réseau d'abord pour les pages et l'API
(dernière copie vue hors ligne), cache d'abord pour les fichiers statiques et les tuiles.
Pour l'essayer : `npm run build && npm start`.

## À décider avant la mise en ligne

- Fournisseur de tuiles : les tuiles OSM standard ne servent qu'au développement.
- Hébergement : deux projets Vercel (ce dossier, et `backend/` pour l'API) et une base Neon. Étapes dans `Docs/deploiement-vercel.md`.
  En production, `BACKEND_URL` doit pointer vers l'API.
