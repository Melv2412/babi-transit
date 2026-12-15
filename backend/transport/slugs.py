"""Slugs lisibles et stables pour les URL publiques (cahier F5) : /ligne/<slug>, /arret/<slug>.

- Ligne : le nom sans accents (« gbaka-treichville-gare-de-bassam-grand-bassam »).
- Arrêt : un slug par **lieu**. Les arrêts de même nom à moins de PLACE_RADIUS_M sont un seul lieu (les deux côtés
  de la route : le GTFS a un arrêt par sens) ; deux lieux homonymes éloignés reçoivent -2, -3…
  (ex. « Carrefour Mosquée » à Grand-Bassam et à Port-Bouët), dans l'ordre des identifiants GTFS.

Le slug suit le nom : si un nom change d'une version à l'autre, l'URL change (redirections à prévoir, F5).
"""
import math

from django.utils.text import slugify

PLACE_RADIUS_M = 500


def ascii_slug(name):
    return slugify(name) or "sans-nom"


def _distance_m(a, b):
    x = math.radians(b[0] - a[0]) * math.cos(math.radians((a[1] + b[1]) / 2))
    return 6371000 * math.hypot(x, math.radians(b[1] - a[1]))


def place_slugs(stops):
    """{gtfs_stop_id: slug} pour des arrêts donnés en (gtfs_stop_id, nom, lon, lat)."""
    groups = {}
    for gtfs_id, nom, lon, lat in sorted(stops, key=lambda s: s[0]):
        groups.setdefault(ascii_slug(nom), []).append((gtfs_id, (lon, lat)))
    result = {}
    for base, members in groups.items():
        clusters = []  # [[position du premier arrêt, [ids]]]
        for gtfs_id, pos in members:
            for cluster in clusters:
                if _distance_m(cluster[0], pos) <= PLACE_RADIUS_M:
                    cluster[1].append(gtfs_id)
                    break
            else:
                clusters.append([pos, [gtfs_id]])
        for n, (_, ids) in enumerate(clusters):
            for gtfs_id in ids:
                result[gtfs_id] = base if n == 0 else f"{base}-{n + 1}"
    return result


def route_slugs(routes):
    """{gtfs_id: slug} pour des lignes données en (gtfs_id, nom) ; homonymes : -2, -3…"""
    result, used = {}, set()
    for gtfs_id, nom in sorted(routes):
        base = slug = ascii_slug(nom)
        n = 1
        while slug in used:
            n += 1
            slug = f"{base}-{n}"
        used.add(slug)
        result[gtfs_id] = slug
    return result


def assign(version, Stop, Route):
    """Calcule et enregistre les slugs d'une version (modèles passés en paramètre pour servir aussi en migration)."""
    stops = list(Stop.objects.filter(version=version))
    slugs = place_slugs([(s.gtfs_stop_id, s.nom, s.position.x, s.position.y) for s in stops])
    for s in stops:
        s.slug = slugs[s.gtfs_stop_id]
    Stop.objects.bulk_update(stops, ["slug"], batch_size=500)
    routes = list(Route.objects.filter(version=version))
    slugs = route_slugs([(r.gtfs_id, r.nom) for r in routes])
    for r in routes:
        r.slug = slugs[r.gtfs_id]
    Route.objects.bulk_update(routes, ["slug"], batch_size=500)
