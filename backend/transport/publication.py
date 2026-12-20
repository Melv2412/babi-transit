"""Publication ouverte du jeu de données (F13) : GTFS corrigé, prix et attentes, journal des corrections, README.

`fichiers(version)` rend {chemin: texte}. Rien de personnel (RG14) : ni compte, ni identifiant de contributeur, ni
signalement brut ; les prix ne sortent qu'agrégés par tronçon (médiane, fourchette, nombre de signalements).
"""
import csv
import io
import re
import zipfile
from datetime import timedelta

from django.utils import timezone

from prix import calcul
from prix.affichage import PRIX_INDICATIF
from prix.models import FareReport
from routing import engine

from .corridor import LIGNES_TEMOIGNAGE
from .models import Agency, Correction, Route, Stop, StopTime, Trip

SITE = "https://babi-transit.vercel.app"
SERVICE = "tous-les-jours"
DEBUT_S = 5 * 3600  # les trajets modèles partent à 5 h ; l'heure réelle vient de frequencies.txt
FIN_S = 22 * 3600
GTFS_ORIGINE = "https://gitlab.com/digitaltransport/data/africa/abidjan_2"


def _csv(header, rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return out.getvalue()


def _hms(s):
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _sans_nom(source):
    """Le journal nomme l'administrateur qui a validé ; on ne publie que la date (RG14)."""
    return re.sub(r",? validé par .+? le ", ", validé le ", source)


def gtfs(version, aujourdhui):
    routes = list(Route.objects.filter(version=version, statut=Route.Statut.OK).select_related("agence")
                  .order_by("gtfs_id"))
    trips = list(Trip.objects.filter(ligne__in=routes).select_related("ligne").order_by("ligne__gtfs_id", "gtfs_id"))
    times = (StopTime.objects.filter(trajet__in=trips).select_related("arret", "trajet")
             .order_by("trajet__ligne__gtfs_id", "trajet__gtfs_id", "sequence"))
    stop_times, used = [], set()
    for st in times:
        used.add(st.arret_id)
        h = _hms(DEBUT_S + st.temps_depuis_depart_s)
        stop_times.append([st.trajet.gtfs_id, h, h, st.arret.gtfs_stop_id, st.sequence, 0])
    stops = Stop.objects.filter(pk__in=used).order_by("gtfs_stop_id")
    agences = {r.agence for r in routes}
    shapes = []
    for t in trips:
        if t.shape:
            shapes += [[t.gtfs_id, f"{lat:.6f}", f"{lon:.6f}", i] for i, (lon, lat) in enumerate(t.shape.coords)]
    fin = aujourdhui + timedelta(days=365)
    return {
        "agency.txt": _csv(["agency_id", "agency_name", "agency_url", "agency_timezone", "agency_lang"],
                           [[a.gtfs_id, a.nom, SITE, "Africa/Abidjan", "fr"]
                            for a in sorted(agences, key=lambda a: a.gtfs_id)]),
        "routes.txt": _csv(["route_id", "agency_id", "route_short_name", "route_long_name", "route_type",
                            "route_color", "route_text_color"],
                           [[r.gtfs_id, r.agence.gtfs_id, "", r.nom, 3, "E8590C", "FFFFFF"] for r in routes]),
        "trips.txt": _csv(["route_id", "service_id", "trip_id", "trip_headsign", "shape_id"],
                          [[t.ligne.gtfs_id, SERVICE, t.gtfs_id, t.direction, t.gtfs_id if t.shape else ""]
                           for t in trips]),
        "stop_times.txt": _csv(["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence",
                                "timepoint"], stop_times),
        "stops.txt": _csv(["stop_id", "stop_name", "stop_lat", "stop_lon", "stop_desc"],
                          [[s.gtfs_stop_id, s.nom, f"{s.position.y:.6f}", f"{s.position.x:.6f}",
                            f"Aussi appelé : {', '.join(s.alias)}" if s.alias else ""] for s in stops]),
        "calendar.txt": _csv(["service_id", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday",
                              "sunday", "start_date", "end_date"],
                             [[SERVICE, 1, 1, 1, 1, 1, 1, 1, f"{aujourdhui:%Y%m%d}", f"{fin:%Y%m%d}"]]),
        "frequencies.txt": _csv(["trip_id", "start_time", "end_time", "headway_secs", "exact_times"],
                                [[t.gtfs_id, _hms(DEBUT_S), _hms(FIN_S), t.intervalle_estime_s, 0]
                                 for t in trips if t.intervalle_estime_s]),
        "shapes.txt": _csv(["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence"], shapes),
        "feed_info.txt": _csv(["feed_publisher_name", "feed_publisher_url", "feed_lang", "feed_start_date",
                               "feed_end_date", "feed_version", "feed_contact_url"],
                              [["Babi Transit", SITE, "fr", f"{aujourdhui:%Y%m%d}", f"{fin:%Y%m%d}",
                                f"v{version.numero}", f"{SITE}/a-propos"]]),
    }, {"lignes": len(routes), "trajets": len(trips), "arrets": len(stops), "passages": len(stop_times),
        "lignes_ecartees": Route.objects.filter(version=version).exclude(statut=Route.Statut.OK).count()}


def prix(version, maintenant):
    """Un tronçon par ligne : prix agrégés sur 60 jours (§8.3), sans aucun signalement brut."""
    cles = (FareReport.objects.filter(statut__in=calcul.COMPTES, paye_le__gte=maintenant - calcul.FENETRE)
            .values_list("ligne_gtfs_id", "depuis_gtfs_stop_id", "vers_gtfs_stop_id", "type_vehicule").distinct())
    troncons = {calcul.Troncon(l, d, v): veh for l, d, v, veh in cles}
    est = calcul.estimations(troncons, maintenant)
    lignes = dict(Route.objects.filter(version=version).values_list("gtfs_id", "nom"))
    arrets = dict(Stop.objects.filter(version=version).values_list("gtfs_stop_id", "nom"))
    rows = []
    for t, veh in sorted(troncons.items(), key=lambda x: (x[0].ligne, x[0].depuis, x[0].vers)):
        e = est[t]
        if not e["nb_signalements"]:
            continue
        rows.append([t.ligne, lignes.get(t.ligne, ""), t.depuis, arrets.get(t.depuis, ""), t.vers,
                     arrets.get(t.vers, ""), veh, e["mediane"], e["p25"], e["p75"], e["statut"],
                     e["nb_signalements"], e["nb_contributeurs"]])
    return _csv(["route_id", "ligne", "depuis_stop_id", "depuis", "vers_stop_id", "vers", "vehicule", "mediane_fcfa",
                 "p25_fcfa", "p75_fcfa", "statut", "nb_signalements", "nb_contributeurs"], rows), len(rows)


def attentes(version):
    """Attente et durée par tranche horaire et par sens, pour les lignes du témoignage (seules renseignées)."""
    att, dur = [], []
    trips = (Trip.objects.filter(ligne__version=version, ligne__gtfs_id__in=LIGNES_TEMOIGNAGE,
                                 ligne__statut=Route.Statut.OK).select_related("ligne").order_by("ligne__gtfs_id",
                                                                                                 "gtfs_id"))
    for t in trips:
        p = list(t.passages.select_related("arret").order_by("sequence"))
        if len(p) < 2:
            continue
        first, last = p[0].arret.position, p[-1].arret.position
        sens = "ouest" if last.x < first.x else "est"
        tables = engine.slot_tables(sens, p[-1].temps_depuis_depart_s)
        base = [t.ligne.gtfs_id, t.gtfs_id, t.direction, sens]
        for x in tables["attentes"]:
            r = x["fourchette_min"]
            att.append(base + [x["de"], x["a"], r[0] if r else "", r[1] if r else ""])
        for x in tables["durees"]:
            lo, hi = x["fourchette_min"]
            dur.append(base + [x["de"], x["a"], lo, "" if hi is None else hi, tables["duree_gtfs_min"]])
    h = ["route_id", "trip_id", "direction", "sens", "de", "a"]
    return (_csv(h + ["attente_min", "attente_max"], att),
            _csv(h + ["duree_min", "duree_max", "duree_gtfs_min"], dur))


def journal(version):
    rows = [[c.cree_le.date().isoformat(), c.type, c.description, _sans_nom(c.source)]
            for c in Correction.objects.filter(version=version).order_by("cree_le", "pk")]
    return _csv(["date", "type", "description", "source"], rows), len(rows)


README = """# Jeu de données Babi Transit — version {numero}

Lignes de gbaka et de woro-woro d'Abidjan et de Grand-Bassam, corrigées et enrichies par les usagers de Babi Transit
({site}). Généré le {date}.

## Licence et attribution

Licence **CC BY-NC 4.0** (https://creativecommons.org/licenses/by-nc/4.0/deed.fr) : réutilisation libre à des fins
non commerciales, en citant la source.

Ces données sont dérivées du **GTFS Abidjan 2023** publié par Ewarren et Digital Transport for Africa
({origine}), sous licence CC BY-NC 4.0. **Données modifiées et enrichies par les usagers de Babi Transit** :
chaque écart avec le GTFS d'origine est listé dans `corrections.csv`.

À citer : « Babi Transit, d'après le GTFS Abidjan 2023 d'Ewarren et Digital Transport for Africa, CC BY-NC 4.0 ».

## Contenu

| Fichier | Contenu |
|---|---|
| `gtfs/` (et `babi-transit-gtfs.zip`) | GTFS corrigé : {lignes} lignes, {trajets} trajets, {arrets} arrêts, tracés |
| `prix.csv` | Prix signalés, agrégés par tronçon sur les 60 derniers jours : {nb_prix} tronçon(s) |
| `attentes.csv` | Attente avant d'avoir une place, par ligne, sens et tranche horaire (lignes du corridor Grand-Bassam ↔ Treichville) |
| `durees.csv` | Durée du trajet complet, par ligne, sens et tranche horaire (mêmes lignes) |
| `corrections.csv` | Journal des corrections depuis le GTFS d'origine : {nb_corrections} entrée(s) |

## À savoir

- **Informations indicatives**, à vérifier sur place.
- **Horaires** : les gbakas et woro-woro n'ont pas d'horaire. Chaque trajet de `stop_times.txt` est un modèle qui part
  à 05:00 ; `frequencies.txt` donne l'intervalle estimé du GTFS d'origine, de 5 h à 22 h. Les vraies attentes, quand
  elles sont connues, sont dans `attentes.csv`.
- **Lignes écartées** : {lignes_ecartees} ligne(s) marquées « à vérifier » ne sont pas dans ce GTFS.
- **Autres noms d'arrêts** signalés par les usagers : dans `stop_desc` (« Aussi appelé : … »).
- **Prix** (`prix.csv`) : médiane, 25e et 75e centiles des signalements valides ; `statut` = `confirme` (au moins 3
  contributeurs différents, ou prix inhabituel confirmé), `non_confirme`, `en_verification`. Un tronçon sans arrêts
  (`depuis_stop_id` vide) vaut pour toute la ligne. Sans signalement, prix indicatifs : gbaka selon le trajet ;
  woro-woro (voiture 6 places) 500, 800, 1 000 ou 1 200 FCFA ; woro-woro communal {wc} FCFA ; taxi compteur selon la distance,
  500 à 10 000 FCFA, à négocier.
- **Attentes et durées** : tirées du témoignage d'un usager du corridor Grand-Bassam ↔ Treichville, appliquées par sens
  (`ouest` = vers Abidjan, `est` = vers Grand-Bassam). Une durée max vide signifie « au moins » ; une attente vide,
  pas d'information.
- **Données personnelles** : aucune. Ni compte, ni identifiant de contributeur, ni signalement individuel, ni
  position ; les prix ne sont publiés qu'agrégés.
"""


def fichiers(version, maintenant=None):
    """{chemin: texte} du jeu publié pour cette version."""
    maintenant = maintenant or timezone.now()
    aujourdhui = timezone.localdate(maintenant)
    g, stats = gtfs(version, aujourdhui)
    prix_csv, nb_prix = prix(version, maintenant)
    att, dur = attentes(version)
    corr, nb_corr = journal(version)
    out = {f"gtfs/{k}": v for k, v in g.items()}
    out.update({"prix.csv": prix_csv, "attentes.csv": att, "durees.csv": dur, "corrections.csv": corr})
    wc = PRIX_INDICATIF[Agency.Type.WORO_COMMUNAL]
    out["README.md"] = README.format(numero=version.numero, site=SITE, date=aujourdhui.isoformat(),
                                     origine=GTFS_ORIGINE, nb_prix=nb_prix, nb_corrections=nb_corr,
                                     wc=f"{wc[0]} à {wc[1]}", **stats)
    return out


def gtfs_zip(files):
    """Le GTFS seul, en zip, fichiers à la racine (format attendu par les applications)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path, text in sorted(files.items()):
            if path.startswith("gtfs/"):
                z.writestr(path[5:], text)
    return buf.getvalue()


def archive(files):
    """Tout le jeu (README, CSV, GTFS dans gtfs/) en un zip."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path, text in sorted(files.items()):
            z.writestr(path, text)
    return buf.getvalue()
