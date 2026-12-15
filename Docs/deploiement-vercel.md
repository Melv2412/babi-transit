# Mise en ligne sur Vercel

Babi Transit tient dans un seul dépôt et devient deux projets Vercel, comme TheBallerzLab :

| Projet Vercel | Root Directory | Ce que c'est | Adresse visée |
|---|---|---|---|
| `babi-transit-api` | `backend` | Django + DRF + GeoDjango, une fonction Python | `babi-transit-api.vercel.app` |
| `babi-transit` | `frontend` | La PWA Next.js | `babi-transit.vercel.app` |

Le navigateur ne parle qu'au frontend. Next.js relaie `/api/…` vers l'API (`rewrites` dans `frontend/next.config.ts`) et ses pages serveur l'appellent directement. Il n'y a donc pas de CORS à régler, et l'adresse de l'API n'apparaît pas dans le navigateur.

La base est une Postgres avec PostGIS chez Neon, créée depuis Vercel (onglet Storage, Marketplace). Vercel n'héberge pas de base lui-même.

## Pourquoi pas un seul projet avec « Services »

Vercel sait aussi mettre Next.js et Django dans un seul projet ([Services](https://vercel.com/docs/services)) : un seul domaine, `/api` routé vers Django. C'est encore une bêta. Deux projets est la façon éprouvée, et c'est celle que tu connais déjà. Le code ne change pas si on passe aux Services plus tard.

## Le point délicat : GeoDjango sans GDAL

GeoDjango a besoin des bibliothèques GDAL et GEOS. Le runtime Python de Vercel ne les a pas, et on ne peut pas les installer avec `apt`.

**Solution retenue.** Les paquets pip `pyogrio` et `shapely` contiennent ces bibliothèques déjà compilées : GDAL 3.12 et GEOS 3.14.

- `requirements.txt` les installe.
- `settings.py` pointe `GDAL_LIBRARY_PATH` et `GEOS_LIBRARY_PATH` sur elles quand le système n'en a pas.
- En local, Docker garde son GDAL installé par `apt`, et rien ne change.

**Vérifié dans un conteneur Python nu** (sans GDAL système, avec `VERCEL=1` et `DATABASE_URL`) :

- les 33 tests passent ;
- `collectstatic` fonctionne ;
- une transformation de coordonnées fonctionne ;
- un itinéraire Rosiers → Grand Carrefour est calculé en 0,25 s, construction du réseau comprise ;
- un hôte inconnu est refusé (400).

**Taille installée :** environ 250 Mo. La limite des fonctions Python est de 500 Mo ([limites](https://vercel.com/docs/functions/limitations)).

**Pas vérifié :** un vrai build Vercel. C'est le premier déploiement qui le dira.

## Fichiers prêts

- `backend/babitransit/settings.py` passe en mode production quand `VERCEL` est défini (Vercel le pose) :
  - `DEBUG` désactivé ;
  - `SECRET_KEY` obligatoire ;
  - `ALLOWED_HOSTS` vaut `.vercel.app` par défaut ;
  - base lue dans `DATABASE_URL` ;
  - `STATIC_ROOT` défini : Vercel lance `collectstatic` et sert l'admin depuis son CDN ([doc Django](https://vercel.com/docs/frameworks/full-stack/django)).
- `backend/vercel.json` : région `fra1` (Francfort) et 30 s maximum par requête.
- `backend/.python-version` : Python 3.12, la version du Dockerfile.
- `frontend/vercel.json` : région `fra1`, pour que les pages serveur soient près de l'API.
- `backend/deploy/copier-base.sh` : copie la base locale vers la production. Testé sur une base PostGIS 17 neuve, à trois reprises : une copie, un refus de réécrire, une copie forcée.
- `.gitignore` à la racine : `.env`, caches, `node_modules`, `staticfiles`.

## Étapes

### 1. Dépôt GitHub

Pousse le dossier `Babi Transit` sur un dépôt **privé** `babi-transit`, depuis GitHub Desktop par exemple. Relis `Docs/` avant de le rendre public : le cahier prévoit un dépôt public (livrable 7), et certains documents de terrain peuvent être plus personnels que le code.

### 2. Projet API

1. Vercel → Add New → Project → importer `babi-transit`.
2. Nom : `babi-transit-api`. Root Directory : `backend`. Vercel doit reconnaître Django (il cherche `manage.py`).
3. Avant de déployer, ajoute une variable d'environnement :
   - `SECRET_KEY` : une longue chaîne aléatoire. Pour en produire une :
     `python -c "import secrets; print(secrets.token_urlsafe(50))"`
4. Storage → Create Database → Neon :
   - région Frankfurt (`aws-eu-central-1`), à côté de `fra1` ;
   - reliée au projet `babi-transit-api` ;
   - Neon ajoute `DATABASE_URL` (avec pooler) et `DATABASE_URL_UNPOOLED`.
5. Déployer. Le premier déploiement peut échouer tant que la base est vide : ce n'est pas grave, l'étape suivante la remplit.

### 3. Copier les données

La base locale doit tourner (`docker compose up -d` dans `backend/`). Copie la valeur de `DATABASE_URL_UNPOOLED` (Vercel → Storage → la base → `.env.local`), puis lance depuis la racine du dépôt :

```bash
TARGET_URL='postgresql://…?sslmode=require' bash backend/deploy/copier-base.sh
```

Le script copie les tables, les versions et les corrections. Il refuse d'écraser une base déjà remplie. `FORCE=1` force l'écrasement, mais remplace alors aussi les corrections faites en production.

Ensuite, publie une version depuis l'admin (aujourd'hui, la v6 n'est pas publiée : l'API prend alors la plus récente).

Crée ton compte admin toi-même :

```bash
docker compose exec -e DATABASE_URL='…UNPOOLED…' web python manage.py createsuperuser
```

### 4. Projet frontend

1. Add New → Project → le même dépôt. Nom : `babi-transit`. Root Directory : `frontend`.
2. Variable : `BACKEND_URL` = `https://babi-transit-api.vercel.app` (l'adresse réelle du projet API, sans `/` final).
3. Déployer.

### 5. Vérifier

- `https://babi-transit-api.vercel.app/api/routes/` répond du JSON.
- Sur `https://babi-transit.vercel.app`, une recherche Rosiers → Grand Carrefour donne un trajet.
- Sur téléphone : GPS, choix sur la carte, puis mode avion pour vérifier la page hors ligne.

## Variables d'environnement

| Projet | Variable | Valeur |
|---|---|---|
| API | `SECRET_KEY` | aléatoire, obligatoire |
| API | `DATABASE_URL` | posée par Neon |
| API | `ALLOWED_HOSTS` | facultatif, ex. `.vercel.app,babitransit.ci` pour un domaine à toi |
| API | `CSRF_TRUSTED_ORIGINS` | facultatif, ex. `https://babitransit.ci` (connexion à l'admin depuis ce domaine) |
| API | `DJANGO_DEBUG` | `1` seulement pour déboguer, jamais laissé |
| API | `BFF_SECRET` | aléatoire, la même valeur que côté frontend |
| Frontend | `BACKEND_URL` | adresse du projet API |
| Frontend | `BFF_SECRET` | la même valeur que côté API |

`BFF_SECRET` sert à la limitation de débit des comptes (20 essais par minute). Les routes `/auth/*` du frontend appellent Django depuis les serveurs de Vercel : sans ce secret, Django ne voit que leur adresse, et tous les visiteurs partagent la même limite. Avec lui, le frontend transmet l'adresse de chaque visiteur et Django la croit.

## Reste à décider

- **Tuiles de carte.** Les tuiles OSM standard ne sont pas faites pour une app en production : leur [politique](https://operations.osmfoundation.org/policies/tiles/) le décourage. Il faut un fournisseur, par exemple OpenFreeMap (gratuit, sans clé) ou MapTiler (clé gratuite). La carte marche en attendant.
- **Les données vivent ensuite en production.** Après la copie, les corrections des usagers arrivent dans Neon. Une nouvelle version GTFS s'importe alors directement en production (`import_gtfs` avec `DATABASE_URL`), pas par une nouvelle copie.
- **Démarrage à froid.** Une instance neuve charge le réseau en mémoire : 0,3 s en local, un peu plus depuis Neon. La base Neon gratuite se met en veille et met environ une demi-seconde à se réveiller.
