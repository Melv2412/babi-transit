from unittest import mock

from django.contrib.gis.geos import LineString, Point
from django.test import SimpleTestCase, TestCase

from . import api
from .models import Agency, DatasetVersion, Route, Stop, StopTime, Trip
from .slugs import place_slugs, route_slugs

LAT = 5.30


class Slugs(SimpleTestCase):
    def test_ascii(self):
        self.assertEqual(route_slugs([("1", "gbaka : Treichville Gare de Bassam ↔ Grand-Bassam")]),
                         {"1": "gbaka-treichville-gare-de-bassam-grand-bassam"})
        self.assertEqual(place_slugs([("1", "Feu de pâtisserie", -4.0, LAT)]), {"1": "feu-de-patisserie"})

    def test_both_sides_of_the_road_are_one_place(self):
        # Un arrêt par sens, à 30 m l'un de l'autre : même lieu.
        slugs = place_slugs([("a", "Grand Carrefour", -4.0, LAT), ("b", "Grand Carrefour", -4.0, LAT + 0.0003)])
        self.assertEqual(slugs, {"a": "grand-carrefour", "b": "grand-carrefour"})

    def test_far_homonyms_are_distinct(self):
        slugs = place_slugs([("b", "Carrefour Mosquée", -3.74, 5.20), ("a", "Carrefour Mosquée", -3.93, 5.25)])
        self.assertEqual(slugs, {"a": "carrefour-mosquee", "b": "carrefour-mosquee-2"})

    def test_homonym_routes(self):
        self.assertEqual(route_slugs([("2", "X ↔ Y"), ("1", "X ↔ Y")]), {"1": "x-y", "2": "x-y-2"})


class Search(SimpleTestCase):
    def score(self, query, name):
        return api._score(api._norm(query), api._norm(name))

    def test_accents_and_case(self):
        self.assertEqual(self.score("MOSQUEE", "Mosquée"), 1.0)

    def test_prefix_and_words(self):
        self.assertEqual(self.score("les rosier", "Les Rosiers"), 0.95)
        self.assertEqual(self.score("gare bassam", "Gare de Bassam"), 0.85)

    def test_typo(self):
        self.assertGreaterEqual(self.score("koumasi", "Grand Carrefour de Koumassi"), 0.6)

    def test_unrelated(self):
        self.assertLess(self.score("grand feu", "Feu de pâtisserie"), 0.6)
        self.assertLess(self.score("esatic", "Sotici"), 0.6)


class PlacesApi(TestCase):
    def setUp(self):
        v = DatasetVersion.objects.create(numero=1, libelle="t", source="t")
        agence = Agency.objects.create(version=v, gtfs_id="g", nom="Gbaka", type=Agency.Type.GBAKA)
        self.stops = [Stop.objects.create(version=v, gtfs_stop_id=gid, nom=nom, slug=slug, position=Point(lon, lat))
                      for gid, nom, slug, lon, lat in [
                          ("1", "Les Rosiers", "les-rosiers", -3.788, 5.2136),
                          ("2", "Grand Carrefour", "grand-carrefour", -4.0015, 5.2987),
                          ("3", "Grand Carrefour", "grand-carrefour", -4.0016, 5.2985),
                          ("4", "Les Rosiers Bis", "les-rosiers-bis", -3.70, 5.20)]]
        route = Route.objects.create(version=v, gtfs_id="r", agence=agence, nom="gbaka : A ↔ B", slug="gbaka-a-b")
        for direction, order in (("B", [0, 1]), ("A", [2, 0])):
            trip = Trip.objects.create(ligne=route, gtfs_id=direction, direction=direction)
            for seq, i in enumerate(order):
                StopTime.objects.create(trajet=trip, arret=self.stops[i], sequence=seq, temps_depuis_depart_s=seq * 1800)

    def test_resolve(self):
        r = self.client.get("/api/places/resolve/", {"q": "rosiers", "limit": 5}).json()
        self.assertEqual([p["slug"] for p in r["lieux"]], ["les-rosiers", "les-rosiers-bis"])  # sans ligne : derrière
        self.assertEqual(r["lieux"][0]["nb_lignes"], 1)

    def test_near_me(self):
        r = self.client.get("/api/places/resolve/", {"lat": 5.2140, "lng": -3.7885, "limit": 5}).json()
        # Rosiers Bis n'a pas de ligne, Grand Carrefour est à plus de 2 km.
        self.assertEqual([p["slug"] for p in r["lieux"]], ["les-rosiers"])
        self.assertLess(r["lieux"][0]["distance_m"], 100)

    def test_place_groups_both_directions(self):
        r = self.client.get("/api/stops/grand-carrefour/").json()
        self.assertEqual(len(r["arrets"]), 2)
        [ligne] = r["lignes"]
        self.assertEqual(sorted(ligne["directions"]), ["A", "B"])
        self.assertEqual(self.client.get("/api/stops/inconnu/").status_code, 404)

    @mock.patch.object(api, "LIGNES_TEMOIGNAGE", {"r"})
    def test_route_by_slug(self):
        r = self.client.get("/api/routes/gbaka-a-b/").json()
        self.assertEqual([s["direction"] for s in r["sens"]], ["A", "B"])
        west = next(s for s in r["sens"] if s["direction"] == "B")  # Rosiers -> Grand Carrefour : vers l'ouest
        self.assertEqual(west["tranches"]["duree_gtfs_min"], 30)
        self.assertEqual(west["tranches"]["attentes"][0]["fourchette_min"], [5, 10])
        self.assertEqual(west["arrets"][1]["slug"], "grand-carrefour")

    def test_routes_list_light(self):
        # 3 points alignés à 1 m près : le point du milieu disparaît, les coordonnées sont arrondies.
        Trip.objects.filter(gtfs_id="B").update(shape=LineString((-4.0, 5.3), (-3.9000004, 5.30000001), (-3.8, 5.3)))
        r = self.client.get("/api/routes/").json()
        self.assertEqual(r["features"][0]["geometry"]["coordinates"], [[[-4.0, 5.3], [-3.8, 5.3]]])
        r = self.client.get("/api/routes/", {"trace": "0"}).json()
        self.assertIsNone(r["features"][0]["geometry"])
        self.assertEqual(r["features"][0]["properties"]["slug"], "gbaka-a-b")

    def test_route_without_testimony(self):
        r = self.client.get("/api/routes/gbaka-a-b/").json()
        self.assertNotIn("tranches", r["sens"][0])
        self.assertIn("Pas encore de témoignage", r["tranches_source"])
