"""Prix signalés ajoutés aux réponses de l'API : étapes d'itinéraire et pages de ligne (F4, F5)."""
from transport.models import Agency, Route, Stop

from . import calcul
from .calcul import Troncon

VOITURE_6 = Agency.Type.VOITURE_6


def prix_itineraires(itineraires):
    """Ajoute `prix` à chaque étape en véhicule et le total à chaque itinéraire (F4) : somme des tronçons,
    seulement si tous ont un prix ; « à partir de » si l'itinéraire comprend une course."""
    etapes = [s for it in itineraires for s in it["etapes"] if s["type"] == "vehicule"]
    if not etapes:
        for it in itineraires:
            it["prix_total_fcfa"], it["prix_a_partir_de"] = None, False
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
        s["prix"] = prix[cles[id(s)][0]]
    for it in itineraires:
        montants = [s["prix"]["prix_mis_en_avant"] for s in it["etapes"] if s["type"] == "vehicule"]
        courses = [s["prix_fcfa"][0] for s in it["etapes"] if s["type"] == "course"]
        connu = bool(montants or courses) and None not in montants
        it["prix_total_fcfa"] = sum(montants) + sum(courses) if connu else None
        it["prix_a_partir_de"] = bool(courses)


def prix_ligne(route):
    """Prix d'une ligne : un seul pour une voiture 6 places, sinon ceux des tronçons signalés (F5)."""
    if route.agence.type == VOITURE_6:
        return {"ligne": calcul.estimation(Troncon(route.gtfs_id), vehicule=VOITURE_6), "troncons": []}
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
