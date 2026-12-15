"""Construit le réseau du moteur depuis une version du jeu de données, et le garde en mémoire.

Le réseau est rechargé quand la version publiée change (cahier §7.1). Tant qu'aucune version n'est publiée
(développement), la plus récente est utilisée.
"""
import threading
from collections import defaultdict

from transport.models import DatasetVersion, Route, Stop as StopRow, StopTime, Trip

from transport.corridor import LIGNES_TEMOIGNAGE

from .engine import Network, Pattern, Stop

_lock = threading.Lock()
_cache = {}  # pk de version -> Network


def current_version():
    return (DatasetVersion.objects.filter(publiee=True).order_by("-numero").first()
            or DatasetVersion.objects.order_by("-numero").first())


def build(version):
    stops = [Stop(s.pk, s.nom, s.position.y, s.position.x, s.slug) for s in StopRow.objects.filter(version=version)]
    # Pas les lignes à vérifier (dont les woro-woro communaux des versions 1 à 6).
    trips = (Trip.objects.filter(ligne__version=version, ligne__statut=Route.Statut.OK)
             .select_related("ligne__agence").order_by("pk"))
    seqs = defaultdict(list)
    for trajet_id, arret_id, secs in (StopTime.objects.filter(trajet__in=trips).order_by("trajet_id", "sequence")
                                      .values_list("trajet_id", "arret_id", "temps_depuis_depart_s")):
        seqs[trajet_id].append((arret_id, secs))
    patterns = [Pattern(t.ligne_id, t.ligne.nom, t.ligne.agence.type, t.direction,
                        [s for s, _ in seqs[t.pk]], [x for _, x in seqs[t.pk]], slug=t.ligne.slug,
                        temoignage=t.ligne.gtfs_id in LIGNES_TEMOIGNAGE)
                for t in trips if len(seqs[t.pk]) > 1]
    return Network(stops, patterns)


def network(version=None):
    """(version, réseau) ; le réseau d'une version est construit une seule fois."""
    version = version or current_version()
    if version is None:
        return None, None
    with _lock:
        if version.pk not in _cache:
            _cache.clear()  # une seule version en mémoire : la mémoire du serveur gratuit est limitée
            _cache[version.pk] = build(version)
        return version, _cache[version.pk]
