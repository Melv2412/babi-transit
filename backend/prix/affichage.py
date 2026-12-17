"""Prix signalés ajoutés aux réponses de l'API : étapes d'itinéraire et pages de ligne (F4, F5)."""
from transport.models import Agency, Route, Stop

from . import calcul
from .calcul import Troncon

VOITURE_6 = Agency.Type.VOITURE_6

# Fourchette affichée tant qu'aucun signalement n'est retenu (terrain-corridor.md).
PRIX_INDICATIF = {VOITURE_6: (800, 1200), Agency.Type.WORO_COMMUNAL: (100, 300)}


def _indicatif(est, vehicule):
    """Ajoute `indicatif_fcfa` : la fourchette connue du terrain, seulement si le prix est inconnu."""
    connue = PRIX_INDICATIF.get(vehicule)
    est["indicatif_fcfa"] = list(connue) if connue and est["statut"] == "inconnu" else None
    return est


def prix_itineraires(itineraires):
    """Ajoute `prix` à chaque étape en véhicule et le total à chaque itinéraire (F4) : somme des tronçons,
    seulement si tous ont un prix ; « à partir de » si l'itinéraire comprend une course à négocier (pas le woro-woro de Bassam, à prix fixe)."""
    etapes = [s for it in itineraires for s in it["etapes"] if s["type"] == "vehicule"]
    if not etapes:
        for it in itineraires:
            it["prix_total_fcfa"], it["prix_a_partir_de"], it["prix_indicatif_fcfa"] = None, False, None
        return
    lignes = {pk: (g, t) for pk, g, t in Route.objects.filter(pk__in={s["ligne_id"] for s in etapes})
              .values_list("pk", "gtfs_id", "agence__type")}
    arrets = dict(Stop.objects.filter(pk__in={s[k]["id"] for s in etapes for k in ("montee", "descente")})
                  .values_list("pk", "gtfs_stop_id"))

    def troncon(s):
        gtfs, vehicule = lignes[s["ligne_id"]]
        if vehicule == VOITURE_6:
            return Troncon(gtfs), vehicule
        return Troncon(gtfs, arrets[s["montee"]["id"]], arrets[s["descente"]["id"]]), vehicule

    cles = {id(s): troncon(s) for s in etapes}
    prix = calcul.estimations(dict(cles.values()))
    for s in etapes:
        t, vehicule = cles[id(s)]
        s["prix"] = _indicatif(dict(prix[t]), vehicule)
    for it in itineraires:
        vehicules = [s["prix"] for s in it["etapes"] if s["type"] == "vehicule"]
        montants = [p["prix_mis_en_avant"] for p in vehicules]
        courses = sum(s["prix_fcfa"][0] for s in it["etapes"] if s["type"] == "course")
        connu = bool(montants or courses) and None not in montants
        it["prix_total_fcfa"] = sum(montants) + courses if connu else None
        # « À partir de » seulement pour un taxi compteur, dont le prix se négocie ; un woro-woro de Bassam a un prix.
        it["prix_a_partir_de"] = any(s["type"] == "course" and s["prix_a_negocier"] for s in it["etapes"])
        # Sinon, une fourchette si chaque prix manquant a un prix indicatif.
        bornes = [(p["prix_mis_en_avant"],) * 2 if p["prix_mis_en_avant"] is not None else p["indicatif_fcfa"]
                  for p in vehicules]
        it["prix_indicatif_fcfa"] = (None if connu or None in bornes else
                                     [sum(b[0] for b in bornes) + courses, sum(b[1] for b in bornes) + courses])


def prix_ligne(route):
    """Prix d'une ligne : un seul pour une voiture 6 places, sinon ceux des tronçons signalés (F5)."""
    if route.agence.type == VOITURE_6:
        return {"ligne": _indicatif(calcul.estimation(Troncon(route.gtfs_id), vehicule=VOITURE_6), VOITURE_6),
                "troncons": []}
    troncons = calcul.troncons_signales(route.gtfs_id)
    if not troncons:
        return {"ligne": None, "troncons": []}
    noms = {a.gtfs_stop_id: a for a in Stop.objects.filter(
        version=route.version_id, gtfs_stop_id__in={x for t in troncons for x in (t.depuis, t.vers)})}
    prix = calcul.estimations({t: route.agence.type for t in troncons})
    lignes = []
    for t in troncons:
        a, b = noms.get(t.depuis), noms.get(t.vers)
        if a and b:  # arrêts absents de cette version : tronçon ignoré
            lignes.append({"depuis": {"id": a.pk, "nom": a.nom}, "vers": {"id": b.pk, "nom": b.nom}, **prix[t]})
    lignes.sort(key=lambda x: (-x["nb_signalements"], x["depuis"]["nom"], x["vers"]["nom"]))
    return {"ligne": None, "troncons": lignes}
