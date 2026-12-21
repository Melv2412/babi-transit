"""Tests du moteur sur de petits réseaux inventés, puis du chargement depuis la base et de l'API.

Repères : à la latitude d'Abidjan, 0,01° de longitude ≈ 1 107 m ; 0,001° de latitude ≈ 111 m.
"""
from unittest import mock

from django.contrib.gis.geos import Point
from django.test import SimpleTestCase, TestCase

from transport.models import Agency, DatasetVersion, Route, Stop as StopRow, StopTime, Trip

from . import engine, loader
from .engine import Network, Pattern, Stop

LAT = 5.30
H = 3600


def west_line():
    """a -> b -> c vers l'ouest (vers Abidjan), 10 min entre deux arrêts."""
    stops = [Stop(1, "A", LAT, -3.80), Stop(2, "B", LAT, -3.85), Stop(3, "C", LAT, -3.90)]
    return stops, Pattern(10, "gbaka A-C", "gbaka", "C", [1, 2, 3], [0, 600, 1200])


def kinds(itinerary):
    return [s["type"] for s in itinerary["etapes"]]


class DirectTrip(SimpleTestCase):
    def setUp(self):
        stops, line = west_line()
        self.net = Network(stops, [line])

    def test_direct(self):
        [it] = self.net.route((LAT, -3.80), (LAT, -3.90), 4 * H + 40 * 60)
        self.assertEqual(it["correspondances"], 0)
        self.assertEqual(kinds(it), ["attente", "vehicule"])  # marches de 0 m retirées
        ride = it["etapes"][1]
        self.assertEqual((ride["montee"]["nom"], ride["descente"]["nom"]), ("A", "C"))
        self.assertEqual([s["nom"] for s in ride["arrets"]], ["A", "B", "C"])
        # 04:40, vers l'ouest : attente 5 à 10 min, on compte le milieu (7 min 30).
        self.assertEqual(it["etapes"][0]["fourchette_min"], [5, 10])
        # Montée à 04:47:30, route libre jusqu'à 5 h 30 : 20 min du GTFS × 1 à 1,4, on compte 1,2 (24 min).
        self.assertEqual(ride["duree_source"], "temoignage")
        self.assertEqual(ride["fourchette_duree_min"], [20, 28])
        self.assertEqual(ride["duree_s"], 1440)
        self.assertEqual(it["duree_s"], 450 + 1440)
        self.assertEqual((it["depart"], it["arrivee"]), ("04:40", "05:11"))
        self.assertFalse(it["duree_trajet_sans_information"])

    def test_wait_and_duration_depend_on_time_slot(self):
        [peak] = self.net.route((LAT, -3.80), (LAT, -3.90), 7 * H)
        self.assertEqual(peak["etapes"][0]["fourchette_min"], [10, 60])
        # Embouteillages du matin : « au moins 2 h » sur 33 min de GTFS, soit au moins × 3,6.
        self.assertEqual(peak["etapes"][1]["fourchette_duree_min"], [72, None])
        self.assertEqual(peak["duree_s"], 35 * 60 + 4320)

    def test_weekend_sans_temoignage(self):
        """Le témoignage décrit la semaine : le week-end, à 7 h, ni attente ni bouchons du témoignage."""
        [it] = self.net.route((LAT, -3.80), (LAT, -3.90), 7 * H, engine.Calibration(sans_temoignage=True))
        self.assertEqual(it["etapes"][1]["duree_source"], "gtfs")
        self.assertEqual(it["etapes"][1]["duree_s"], 1200)  # 20 min du GTFS, sans facteur
        self.assertEqual(it["duree_s"], engine.WAIT_UNKNOWN_MIN * 60 + 1200)  # attente arbitraire de 15 min
        self.assertTrue(it["duree_trajet_sans_information"])

    def test_weekend_avec_signalements_confirmes(self):
        cal = engine.Calibration(waits={(10, "C"): {1: (4, 5, 6)}}, sans_temoignage=True)
        [it] = self.net.route((LAT, -3.80), (LAT, -3.90), 7 * H, cal)
        self.assertEqual(it["duree_s"], 5 * 60 + 1200)

    def test_duration_without_information(self):
        # 17:00 vers l'ouest : route « lente », sans chiffre -> temps du GTFS, signalé.
        [it] = self.net.route((LAT, -3.80), (LAT, -3.90), 17 * H)
        ride = it["etapes"][1]
        self.assertEqual(ride["duree_source"], "gtfs")
        self.assertIsNone(ride["fourchette_duree_min"])
        self.assertEqual(ride["duree_s"], 1200)
        self.assertTrue(it["duree_trajet_sans_information"])

    def test_slot_follows_boarding_time(self):
        # Arrivée à l'arrêt à 05:40, montée à 05:47:30 : tranche des embouteillages (dès 5 h 45).
        [it] = self.net.route((LAT, -3.80), (LAT, -3.90), 5 * H + 40 * 60)
        self.assertEqual(it["etapes"][1]["fourchette_duree_min"], [72, None])

    def test_no_gbaka_at_night(self):
        # Vers Abidjan : pas de gbaka de 22 h à 4 h 30 (H19).
        self.assertEqual(self.net.route((LAT, -3.80), (LAT, -3.90), 23 * H), [])
        self.assertEqual(self.net.route((LAT, -3.80), (LAT, -3.90), 2 * H), [])
        # Arrivée à l'arrêt à 21 h 50 : on monte après 22 h, trop tard.
        self.assertEqual(self.net.route((LAT, -3.80), (LAT, -3.90), 21 * H + 50 * 60), [])
        self.assertEqual(len(self.net.route((LAT, -3.80), (LAT, -3.90), 21 * H)), 1)

    def test_gbaka_to_bassam_until_midnight(self):
        stops, _ = west_line()
        east = Network(stops, [Pattern(10, "gbaka C-A", "gbaka", "A", [3, 2, 1], [0, 600, 1200])])
        self.assertEqual(len(east.route((LAT, -3.90), (LAT, -3.80), 23 * H)), 1)
        self.assertEqual(east.route((LAT, -3.90), (LAT, -3.80), 0 * H + 30 * 60), [])

    def test_unknown_hours_for_other_vehicles(self):
        stops, line = west_line()
        line.vehicule = "voiture_6_places"
        self.assertEqual(len(Network(stops, [line]).route((LAT, -3.80), (LAT, -3.90), 23 * H)), 1)

    def test_walk_to_stop_and_from_stop(self):
        # Départ 300 m au nord de A, arrivée 200 m au sud de C.
        [it] = self.net.route((LAT + 0.0027, -3.80), (LAT - 0.0018, -3.90), 5 * H)
        self.assertEqual(kinds(it), ["marche", "attente", "vehicule", "marche"])
        self.assertAlmostEqual(it["etapes"][0]["distance_m"], 300, delta=5)
        self.assertAlmostEqual(it["etapes"][-1]["distance_m"], 200, delta=5)

    def test_nothing_within_reach(self):
        self.assertEqual(self.net.route((LAT + 0.05, -3.80), (LAT, -3.90), 5 * H), [])

    def test_cannot_ride_backwards(self):
        # La ligne ne va que vers l'ouest : de C à A, rien.
        self.assertEqual(self.net.route((LAT, -3.90), (LAT, -3.80), 5 * H), [])


class Signalements(SimpleTestCase):
    """Les temps signalés et confirmés remplacent le témoignage, tranche par tranche."""

    def setUp(self):
        stops, line = west_line()  # ligne 10, direction « C », 1200 s de GTFS
        self.net = Network(stops, [line])
        self.slot = engine.Calibration.slot(7 * H)  # 06-12

    def trajet(self, calibration, at=7 * H):
        [it] = self.net.route((LAT, -3.80), (LAT, -3.90), at, calibration)
        return it

    def test_attente_signalee(self):
        cal = engine.Calibration(waits={(10, "C"): {self.slot: (8, 10, 14)}})
        it = self.trajet(cal)
        wait = it["etapes"][0]
        self.assertEqual((wait["duree_s"], wait["fourchette_min"], wait["source"]), (600, [8, 14], "signalements"))
        # sans signalement : le témoignage (10 à 60 min, on compte 35)
        self.assertEqual(self.trajet(None)["etapes"][0]["source"], "temoignage")

    def test_duree_signalee(self):
        cal = engine.Calibration(factors={(10, "C"): {self.slot: (1.5, 2.0, 2.5)}})
        ride = self.trajet(cal)["etapes"][-1]
        self.assertEqual(ride["duree_s"], 2400)  # 20 min de GTFS x 2
        self.assertEqual(ride["duree_source"], "signalements")
        self.assertEqual(ride["fourchette_duree_min"], [30, 50])

    def test_autre_tranche_garde_le_temoignage(self):
        cal = engine.Calibration(waits={(10, "C"): {self.slot: (8, 10, 14)}})
        it = self.trajet(cal, 13 * H)  # 12-16 : rien de signalé
        self.assertEqual(it["etapes"][0]["source"], "temoignage")

    def test_ligne_hors_corridor(self):
        # Un signalement s'applique aussi à une ligne que le témoignage ne couvre pas.
        stops, line = west_line()
        line.temoignage = False
        net = Network(stops, [line])
        cal = engine.Calibration(waits={(10, "C"): {self.slot: (4, 5, 6)}},
                                 factors={(10, "C"): {self.slot: (1.0, 1.5, 2.0)}})
        [it] = net.route((LAT, -3.80), (LAT, -3.90), 7 * H, cal)
        self.assertEqual((it["etapes"][0]["duree_s"], it["etapes"][1]["duree_s"]), (300, 1800))


class Direction(SimpleTestCase):
    def test_wait_depends_on_heading(self):
        stops, west = west_line()
        east = Pattern(10, "gbaka A-C", "gbaka", "A", [3, 2, 1], [0, 600, 1200])
        net = Network(stops, [west, east])
        # 12:00 : vers l'ouest, attente 5 à 30 min et route libre ;
        # vers l'est, attente inconnue (valeur arbitraire, signalée) et « au moins 1 h 30 » (× 2,7).
        [to_west] = net.route((LAT, -3.80), (LAT, -3.90), 12 * H)
        [to_east] = net.route((LAT, -3.90), (LAT, -3.80), 12 * H)
        self.assertEqual(to_west["etapes"][0]["fourchette_min"], [5, 30])
        self.assertFalse(to_west["attente_sans_information"])
        self.assertEqual(to_west["etapes"][1]["duree_s"], 1440)
        self.assertIsNone(to_east["etapes"][0]["fourchette_min"])
        self.assertTrue(to_east["attente_sans_information"])
        self.assertEqual(to_east["duree_s"], engine.WAIT_UNKNOWN_MIN * 60 + 3240)


class SlotCrossing(SimpleTestCase):
    """Le facteur de durée vaut pour la partie du trajet roulée dans la tranche, pas pour tout le trajet."""

    def east_line(self, times=(0, 1800, 3600)):
        stops = [Stop(1, "A", LAT, -3.90), Stop(2, "B", LAT, -3.85), Stop(3, "C", LAT, -3.80)]
        return stops, Pattern(20, "gbaka A-C", "gbaka", "C", [1, 2, 3], list(times))

    def test_ride_crosses_slot(self):
        # Montée à 13 h 30 vers l'est, 60 min de GTFS : 30 min à × 2,7 (11 min 7 s de GTFS),
        # puis les 48 min 53 s restantes en route libre à × 1,2 (58 min 40 s).
        self.assertEqual(engine.ride_s(13 * H + 1800, 3600, "est"), 1800 + 3520)
        # Au moins (× 2,7 puis × 1,0) ; pas de maximum, la tranche de 12 h à 14 h dit « au moins ».
        self.assertEqual(engine.ride_range(13 * H + 1800, 3600, "est"), (1800 + 2933, None))

    def test_leaving_later_never_arrives_earlier(self):
        for heading in ("est", "ouest"):
            arrivals = [t + engine.ride_s(t, 3600, heading) for t in range(0, 48 * H, 300)]
            self.assertEqual(arrivals, sorted(arrivals), heading)

    def test_no_gain_from_getting_off_and_on(self):
        """Trajet vers Bassam à 13 h : descendre à mi-chemin et remonter après 14 h (dans un autre véhicule)
        ne doit pas battre le trajet direct, qui finit lui aussi en route libre."""
        stops, gbaka = self.east_line()
        woro = Pattern(21, "woro B-C", "woro_communal", "C", [2, 3], [0, 1800])
        [it, *_] = Network(stops, [gbaka, woro]).route((LAT, -3.90), (LAT, -3.80), 13 * H)
        self.assertEqual(it["correspondances"], 0)
        # Attente inconnue (15 min), montée à 13 h 15 : 45 min à × 2,7 puis le reste à × 1,2.
        self.assertEqual(it["duree_s"], 900 + engine.ride_s(13 * H + 900, 3600, "est"))

    def test_no_gain_from_waiting_for_free_road(self):
        """À 18 h, le gbaka direct roule au pas jusqu'à 21 h puis vite : arriver à 21 h à un arrêt plus loin
        par un détour n'est plus un raccourci."""
        stops, gbaka = self.east_line()
        car = Pattern(22, "6 places A-B", "voiture_6_places", "B", [1, 2], [0, 5400])
        car.temoignage = False
        [it, *_] = Network(stops, [gbaka, car]).route((LAT, -3.90), (LAT, -3.80), 18 * H)
        self.assertEqual(it["correspondances"], 0)


class Transfer(SimpleTestCase):
    def test_walk_between_two_lines(self):
        stops, west = west_line()
        # Ligne nord, qui part 166 m au nord de B.
        stops += [Stop(4, "B nord", LAT + 0.0015, -3.85), Stop(5, "D", LAT + 0.10, -3.85)]
        north = Pattern(20, "woro B-D", "voiture_6_places", "D", [4, 5], [0, 900])
        net = Network(stops, [west, north])
        results = net.route((LAT, -3.80), (LAT + 0.10, -3.85), 5 * H)
        self.assertTrue(results)
        it = results[0]
        self.assertEqual(it["correspondances"], 1)
        self.assertEqual(kinds(it), ["attente", "vehicule", "marche", "attente", "vehicule"])
        walk = it["etapes"][2]
        self.assertEqual((walk["de"]["nom"], walk["vers"]["nom"]), ("B", "B nord"))
        self.assertAlmostEqual(walk["distance_m"], 166, delta=5)

    def test_transfer_walk_limited(self):
        stops, west = west_line()
        # 600 m entre B et la ligne nord : plus que les 400 m permis entre deux lignes.
        stops += [Stop(4, "B loin", LAT + 0.0054, -3.85), Stop(5, "D", LAT + 0.10, -3.85)]
        north = Pattern(20, "woro B-D", "voiture_6_places", "D", [4, 5], [0, 900])
        net = Network(stops, [west, north])
        self.assertEqual(net.route((LAT, -3.80), (LAT + 0.10, -3.85), 5 * H), [])


class TaxiPrice(SimpleTestCase):
    """Courbe tirée des estimations de l'usager (terrain-corridor.md, H22)."""
    TREICHVILLE, PLATEAU, COCODY = (5.300, -4.010), (5.322, -4.020), (5.350, -3.990)
    BASSAM, YOPOUGON = (5.201, -3.738), (5.345, -4.075)

    def central(self, a, b):
        low, high = engine.taxi_price(a, b)
        return (low + high) / 2

    def test_matches_user_estimates(self):
        self.assertAlmostEqual(self.central(self.TREICHVILLE, self.PLATEAU), 2000, delta=200)
        self.assertAlmostEqual(self.central(self.TREICHVILLE, self.COCODY), 3000, delta=200)
        self.assertTrue(6000 <= self.central(self.TREICHVILLE, self.BASSAM) <= 8500)
        self.assertTrue(6000 <= self.central(self.YOPOUGON, self.COCODY) <= 8500)

    def test_bounds(self):
        self.assertEqual(engine.taxi_price(self.COCODY, self.COCODY)[0], 500)
        self.assertEqual(engine.taxi_price(self.YOPOUGON, self.BASSAM)[1], 10000)
        low, high = engine.taxi_price(self.TREICHVILLE, self.COCODY)
        self.assertTrue(low < high and low % 100 == 0 and high % 100 == 0)

    def test_whole_trip(self):
        self.assertIsNone(Network.taxi(self.COCODY, (5.351, -3.990)))  # à pied
        taxi = Network.taxi(self.TREICHVILLE, self.PLATEAU)
        self.assertEqual(taxi["prix_fcfa"], list(engine.taxi_price(self.TREICHVILLE, self.PLATEAU)))
        self.assertTrue(taxi["prix_a_negocier"])


class FinalCourse(SimpleTestCase):
    def setUp(self):
        stops, line = west_line()
        self.net = Network(stops, [line])

    def test_course_when_destination_too_far_to_walk(self):
        # Destination 1,1 km après C : trop loin à pied (800 m), assez près pour une course (1,5 km).
        [it] = self.net.route((LAT, -3.80), (LAT, -3.91), 5 * H)
        self.assertTrue(it["avec_course"])
        course = it["etapes"][-1]
        self.assertEqual(course["type"], "course")
        self.assertEqual(course["de"]["nom"], "C")
        self.assertTrue(course["prix_a_negocier"])
        self.assertEqual(course["prix_fcfa"], list(engine.taxi_price((LAT, -3.90), (LAT, -3.91))))
        self.assertEqual(course["duree_s"], engine.woro_s(course["distance_m"]))

    def test_no_course_within_walking_distance(self):
        # 750 m après C : on y va à pied, même si une course serait un peu plus rapide.
        results = self.net.route((LAT, -3.80), (LAT, -3.90677), 5 * H)
        self.assertEqual(len(results), 1)
        self.assertFalse(results[0]["avec_course"])
        self.assertAlmostEqual(results[0]["etapes"][-1]["distance_m"], 750, delta=5)

    def test_beyond_course_range(self):
        self.assertEqual(self.net.route((LAT, -3.80), (LAT, -3.93), 5 * H), [])


class Bassam(SimpleTestCase):
    """Pas de taxi compteur à Grand-Bassam : seulement des woro-woro de 100 à 300 FCFA dans la ville (H23)."""
    GARE, PLAGE, TREICHVILLE = (5.205, -3.745), (5.197, -3.720), (5.300, -4.010)

    def test_inside_bassam(self):
        course = Network.taxi(self.GARE, self.PLAGE)
        self.assertEqual(course["vehicule"], "woro_bassam")
        self.assertEqual(course["prix_fcfa"], [250, 250])  # 2,9 km, hors des quartiers connus
        self.assertFalse(course["prix_a_negocier"])

    def test_no_course_leaving_bassam(self):
        self.assertIsNone(Network.taxi(self.GARE, self.TREICHVILLE))

    def test_taxi_to_bassam(self):
        self.assertEqual(Network.taxi(self.TREICHVILLE, self.GARE)["vehicule"], "woro_woro_intercommunal")

    def test_final_course_in_bassam(self):
        stops = [Stop(1, "Abidjan", 5.30, -3.90), Stop(2, "Gare", 5.205, -3.745)]
        net = Network(stops, [Pattern(10, "gbaka", "gbaka", "Gare", [1, 2], [0, 1800])])
        [it] = net.route((5.30, -3.90), (5.205, -3.735), 5 * H)
        course = it["etapes"][-1]
        self.assertEqual((course["type"], course["vehicule"]), ("course", "woro_bassam"))
        low, high = course["prix_fcfa"]
        self.assertEqual(low, high)
        self.assertIn(low, (100, 200, 250, 300))


class BassamPrice(SimpleTestCase):
    """Prix d'un woro-woro dans Bassam : les trajets payés par l'usager (témoignage, décembre 2026)."""
    ROSIERS, ROSIERS_6 = (5.21446, -3.780448), (5.215332, -3.772955)
    IRMA, ST_ESPRIT, PETIT_MARCHE = (5.211537, -3.742183), (5.21168, -3.757816), (5.21765, -3.735371)
    MOCKEYVILLE, CITY_DIA = (5.216516, -3.761374), (5.2109, -3.7653)
    QUARTIER_FRANCE, MODESTE = (5.196492, -3.736798), (5.222706, -3.825769)

    def test_temoignage(self):
        for a, b, price in [
            (self.ROSIERS, self.IRMA, 250), (self.ROSIERS, self.ST_ESPRIT, 250),
            (self.ROSIERS, self.ROSIERS_6, 100), (self.ROSIERS, self.QUARTIER_FRANCE, 300),
            (self.ROSIERS, self.MODESTE, 300), (self.ROSIERS, self.MOCKEYVILLE, 250),
            (self.ROSIERS, self.CITY_DIA, 200), (self.ROSIERS, self.PETIT_MARCHE, 250),
            (self.IRMA, self.MOCKEYVILLE, 250), (self.IRMA, self.PETIT_MARCHE, 200),
        ]:
            with self.subTest(a=a, b=b):
                self.assertEqual(engine.bassam_price(a, b), price)
                self.assertEqual(engine.bassam_price(b, a), price)

    def test_bout_de_ville_depuis_pres(self):
        """Vers la vieille ville depuis IRMA (1,8 km) : pas le tarif des longues courses (estimation, non vérifiée)."""
        self.assertEqual(engine.bassam_price(self.IRMA, self.QUARTIER_FRANCE), 250)

    def test_direct_course(self):
        it = Network.direct_course(14 * H, Network.taxi(self.ROSIERS, self.IRMA))
        self.assertEqual((it["prix_total_fcfa"], it["prix_a_partir_de"], it["correspondances"]), (250, False, 0))
        self.assertIsNone(it["etapes"][0]["de"])

    def test_rank_direct(self):
        """Le woro-woro direct passe devant le gbaka suivi d'un woro-woro, plus lent : celui-ci est écarté."""
        direct = Network.direct_course(14 * H, Network.taxi(self.ROSIERS, self.IRMA))
        gbaka_course = {"duree_s": direct["duree_s"] + 600, "avec_course": True}
        gbaka_seul = {"duree_s": direct["duree_s"] + 300, "avec_course": False}
        self.assertEqual(Network.rank_direct([gbaka_course, gbaka_seul], direct), [direct, gbaka_seul])


class Walk(SimpleTestCase):
    def test_short_trip(self):
        walk = Network.walk((LAT, -3.80), (LAT, -3.81))  # ≈ 1,1 km à vol d'oiseau
        self.assertAlmostEqual(walk["distance_m"], 1107 * engine.TAXI_ROAD, delta=10)
        self.assertEqual(walk["duree_s"], engine.walk_s(walk["distance_m"]))

    def test_too_far(self):
        self.assertIsNone(Network.walk((LAT, -3.80), (LAT, -3.82)))


class Hop(SimpleTestCase):
    @staticmethod
    def ride(seconds):
        return {"type": "vehicule", "duree_s": seconds}

    def test_short_ride_then_transfer(self):
        self.assertTrue(engine.has_hop([self.ride(60), self.ride(1200)]))
        self.assertTrue(engine.has_hop([self.ride(1200), self.ride(60)]))

    def test_short_single_ride_is_fine(self):
        self.assertFalse(engine.has_hop([self.ride(60)]))
        self.assertFalse(engine.has_hop([self.ride(600), self.ride(1200)]))

    def test_hop_avoided_when_possible(self):
        # Deux façons d'aller de A à C : la ligne directe, ou un saut de 1 min jusqu'à A' puis une ligne plus rapide.
        stops, direct = west_line()
        stops += [Stop(6, "A'", LAT, -3.81)]  # 1,1 km : trop loin pour y aller à pied
        hop = Pattern(30, "saut", "gbaka", "A'", [1, 6], [0, 60])
        fast = Pattern(40, "rapide", "gbaka", "C", [6, 3], [0, 300])
        net = Network(stops, [direct, hop, fast])
        # Avec le saut : environ 22 min, contre 31,5 min en direct. Plus rapide, mais absurde.
        results = net.route((LAT, -3.80), (LAT, -3.90), 5 * H)
        self.assertEqual([r["etapes"][1]["ligne"] for r in results], ["gbaka A-C"])


def make_dataset():
    version = DatasetVersion.objects.create(numero=1, libelle="test", source="test")
    gbaka = Agency.objects.create(version=version, gtfs_id="g", nom="Gbaka X", type=Agency.Type.GBAKA)
    communal = Agency.objects.create(version=version, gtfs_id="w", nom="Woro-woro de Y", type=Agency.Type.WORO_COMMUNAL)
    stops = [StopRow.objects.create(version=version, gtfs_stop_id=str(n), nom=nom, position=Point(lon, LAT))
             for n, (nom, lon) in enumerate([("A", -3.80), ("B", -3.85), ("C", -3.90)])]

    def line(agence, nom, statut=Route.Statut.OK):
        route = Route.objects.create(version=version, gtfs_id=nom, agence=agence, nom=nom, statut=statut)
        trip = Trip.objects.create(ligne=route, gtfs_id=nom, direction="C")
        # Dans le désordre, pour vérifier que le chargement suit la séquence.
        for seq in (2, 0, 1):
            StopTime.objects.create(trajet=trip, arret=stops[seq], sequence=seq, temps_depuis_depart_s=seq * 600)
        return route

    line(gbaka, "gbaka ok")
    line(gbaka, "gbaka à vérifier", Route.Statut.A_VERIFIER)
    line(communal, "woro communal")
    return version, stops


class Loader(TestCase):
    def test_only_usable_lines(self):
        version, stops = make_dataset()
        net = loader.build(version)
        self.assertEqual([p.ligne for p in net.patterns], ["gbaka ok", "woro communal"])
        self.assertEqual(net.patterns[0].stops, [s.pk for s in stops])
        self.assertEqual(net.patterns[0].times, [0, 600, 1200])
        self.assertEqual(len(net.stops), 3)
        self.assertEqual([p.temoignage for p in net.patterns], [False, False])  # hors corridor

    def test_published_version_wins(self):
        old, _ = make_dataset()
        DatasetVersion.objects.create(numero=2, libelle="brouillon", source="test")
        self.assertEqual(loader.current_version().numero, 2)
        old.publiee = True
        old.save()
        self.assertEqual(loader.current_version().numero, 1)


class Api(TestCase):
    url = "/api/itineraries/"

    def setUp(self):
        loader._cache.clear()

    def test_bad_parameters(self):
        r = self.client.get(self.url, {"from": "abc", "to": "5.3", "at": "25:00"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.json()["erreurs"]), {"from", "to", "at"})

    def test_no_data(self):
        r = self.client.get(self.url, {"from": "5.3,-3.8", "to": "5.3,-3.9", "at": "05:00"})
        self.assertEqual(r.status_code, 503)

    @mock.patch.object(loader, "LIGNES_TEMOIGNAGE", {"gbaka ok"})
    def test_itinerary(self):
        make_dataset()
        r = self.client.get(self.url, {"from": "5.3,-3.8", "to": "5.3,-3.9", "at": "04:40"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["version"], 1)
        self.assertIn("estimées", body["avertissement"])
        [it] = body["itineraires"]
        self.assertEqual(it["etapes"][1]["ligne"], "gbaka ok")
        self.assertEqual(it["duree_s"], 450 + 1440)
        self.assertFalse(it["attente_sans_information"])

    def test_itinerary_outside_corridor(self):
        """Hors corridor : attente arbitraire signalée, temps du GTFS, proposé à toute heure."""
        make_dataset()
        [it] = self.client.get(self.url, {"from": "5.3,-3.8", "to": "5.3,-3.9", "at": "02:00"}).json()["itineraires"]
        self.assertTrue(it["attente_sans_information"])
        self.assertTrue(it["duree_trajet_sans_information"])
        wait = next(s for s in it["etapes"] if s["type"] == "attente")
        self.assertEqual(wait["duree_s"], engine.WAIT_UNKNOWN_MIN * 60)


    @mock.patch.object(loader, "LIGNES_TEMOIGNAGE", {"gbaka ok"})
    def test_walking_beats_vehicle(self):
        """A et B à 1,1 km : à pied (≈ 18 min) va plus vite que l'attente plus le gbaka, qui disparaît (H24)."""
        make_dataset()
        body = self.client.get(self.url, {"from": "5.3,-3.8", "to": "5.3,-3.81", "at": "05:00"}).json()
        self.assertIsNotNone(body["a_pied"])
        self.assertTrue(all(it["duree_s"] < body["a_pied"]["duree_s"] for it in body["itineraires"]))

    def test_no_walk_when_far(self):
        make_dataset()
        body = self.client.get(self.url, {"from": "5.3,-3.8", "to": "5.3,-3.9", "at": "05:00"}).json()
        self.assertIsNone(body["a_pied"])
