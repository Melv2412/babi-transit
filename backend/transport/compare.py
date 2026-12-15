"""Comparaison de deux versions du jeu de données (F11 : à lire avant de publier).

Les objets sont appariés par leurs identifiants GTFS, stables d'un import à l'autre :
arrêt par `gtfs_stop_id`, ligne par `gtfs_id`, trajet par (ligne, trajet).
"""
import math

from .models import Route, Stop, StopTime, Trip

MOVE_THRESHOLD_M = 20  # en dessous, un déplacement d'arrêt est du bruit de saisie
TIME_THRESHOLD_MIN = 1  # écart de temps depuis le départ signalé à partir de cette valeur


def distance_m(a, b):
    """Distance à vol d'oiseau entre deux points (lon, lat), en mètres."""
    lon1, lat1, lon2, lat2 = map(math.radians, (a.x, a.y, b.x, b.y))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def _stops(v):
    return {s.gtfs_stop_id: s for s in Stop.objects.filter(version=v)}


def _routes(v):
    return {r.gtfs_id: r for r in Route.objects.filter(version=v).select_related("agence")}


def _trips(v):
    """{(ligne gtfs_id, trajet gtfs_id): (nom de ligne, direction, [(gtfs_stop_id, nom, minutes)])}"""
    trips = {t.pk: t for t in Trip.objects.filter(ligne__version=v).select_related("ligne")}
    seqs = {pk: [] for pk in trips}
    for trajet_id, sid, nom, secs in (StopTime.objects.filter(trajet__ligne__version=v)
                                      .order_by("trajet_id", "sequence")
                                      .values_list("trajet_id", "arret__gtfs_stop_id", "arret__nom",
                                                   "temps_depuis_depart_s")):
        seqs[trajet_id].append((sid, nom, round(secs / 60, 1)))
    return {(t.ligne.gtfs_id, t.gtfs_id): (t.ligne.nom, t.direction, seqs[pk]) for pk, t in trips.items()}


def compare(old, new):
    """Différences de `old` vers `new`. Chaque liste est triée pour une lecture humaine."""
    so, sn = _stops(old), _stops(new)
    ro, rn = _routes(old), _routes(new)
    to, tn = _trips(old), _trips(new)

    arrets = {
        "ajoutes": sorted(sn[k].nom for k in sn.keys() - so.keys()),
        "supprimes": sorted(so[k].nom for k in so.keys() - sn.keys()),
        "renommes": sorted(({"avant": so[k].nom, "apres": sn[k].nom}
                            for k in so.keys() & sn.keys() if so[k].nom != sn[k].nom),
                           key=lambda x: x["avant"]),
        "deplaces": sorted(({"nom": sn[k].nom, "metres": round(d)}
                            for k in so.keys() & sn.keys()
                            if (d := distance_m(so[k].position, sn[k].position)) >= MOVE_THRESHOLD_M),
                           key=lambda x: -x["metres"]),
    }
    alias = {}
    for k in so.keys() & sn.keys():
        for a in sn[k].alias:
            if a not in so[k].alias:
                alias.setdefault(sn[k].nom, set()).add(a)
    arrets["alias"] = [{"nom": nom, "alias": sorted(a)} for nom, a in sorted(alias.items())]

    lignes = {
        "ajoutees": sorted(rn[k].nom for k in rn.keys() - ro.keys()),
        "supprimees": sorted(ro[k].nom for k in ro.keys() - rn.keys()),
        "modifiees": [],
    }
    for k in sorted(ro.keys() & rn.keys(), key=lambda k: rn[k].nom):
        a, b = ro[k], rn[k]
        champs = {f: {"avant": x, "apres": y} for f, x, y in (
            ("nom", a.nom, b.nom), ("statut", a.statut, b.statut), ("type", a.agence.type, b.agence.type)) if x != y}
        if champs:
            lignes["modifiees"].append({"ligne": b.nom, "changements": champs})

    trajets = []
    for k in sorted(to.keys() & tn.keys(), key=lambda k: (tn[k][0], tn[k][1])):
        (_, _, a), (nom, direction, b) = to[k], tn[k]
        ids_a, ids_b = [s for s, _, _ in a], [s for s, _, _ in b]
        if ids_a == ids_b and all(abs(x[2] - y[2]) < TIME_THRESHOLD_MIN for x, y in zip(a, b)):
            continue
        name_b = {s: n for s, n, _ in b}
        name_a = {s: n for s, n, _ in a}
        min_a = {s: m for s, _, m in a}
        ajoutes = [f"{n} ({m} min)" for s, n, m in b if s not in min_a]
        retires = [name_a[s] for s in ids_a if s not in name_b]
        commun = [s for s in ids_b if s in min_a]
        ordre = [s for s in ids_a if s in name_b] != commun
        temps = [{"arret": name_b[s], "avant": min_a[s], "apres": m}
                 for s, _, m in b if s in min_a and abs(min_a[s] - m) >= TIME_THRESHOLD_MIN]
        trajets.append({"ligne": nom, "direction": direction, "arrets_ajoutes": ajoutes,
                        "arrets_retires": retires, "ordre_change": ordre, "temps_changes": temps})
    trajets_ajoutes = sorted(f"{tn[k][0]} → {tn[k][1]}" for k in tn.keys() - to.keys())
    trajets_supprimes = sorted(f"{to[k][0]} → {to[k][1]}" for k in to.keys() - tn.keys())

    resume = {
        "arrets_ajoutes": len(arrets["ajoutes"]), "arrets_supprimes": len(arrets["supprimes"]),
        "arrets_renommes": len(arrets["renommes"]), "arrets_deplaces": len(arrets["deplaces"]),
        "arrets_avec_alias": len(arrets["alias"]),
        "lignes_ajoutees": len(lignes["ajoutees"]), "lignes_supprimees": len(lignes["supprimees"]),
        "lignes_modifiees": len(lignes["modifiees"]),
        "trajets_modifies": len(trajets), "trajets_ajoutes": len(trajets_ajoutes),
        "trajets_supprimes": len(trajets_supprimes),
    }
    return {
        "de": old.numero, "vers": new.numero, "resume": resume, "identique": not any(resume.values()),
        "arrets": arrets, "lignes": lignes, "trajets": trajets,
        "trajets_ajoutes": trajets_ajoutes, "trajets_supprimes": trajets_supprimes,
    }
