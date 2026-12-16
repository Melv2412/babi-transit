import io
import json
from unittest import mock

from django.contrib.gis.geos import LineString, Point
from django.test import SimpleTestCase, TestCase

from . import api, lieux, phrase
from .models import Agency, DatasetVersion, Route, SearchLog, Stop, StopTime, Trip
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
        return lieux.text_score(lieux.normalize(query), lieux.normalize(name))

    def test_accents_and_case(self):
        self.assertEqual(self.score("MOSQUEE", "Mosquée"), 1.0)

    def test_prefix_and_words(self):
        self.assertEqual(self.score("les rosier", "Les Rosiers"), 0.95)
        self.assertEqual(self.score("gare bassam", "Gare de Bassam"), 1.0)  # petits mots ignorés
        self.assertEqual(self.score("bassam gare", "Gare de Bassam"), 0.85)

    def test_abbreviations(self):
        self.assertEqual(self.score("carref sicogi", "Carrefour Sicogi"), 1.0)
        self.assertEqual(self.score("st jean", "Saint-Jean"), 1.0)
        self.assertEqual(self.score("ndotre", "N'Dotré"), 1.0)
        self.assertEqual(self.score("deux plateaux", "II Plateaux"), 1.0)

    def test_typo(self):
        self.assertGreaterEqual(self.score("koumasi", "Grand Carrefour de Koumassi"), 0.6)

    def test_unrelated(self):
        self.assertLess(self.score("grand feu", "Feu de pâtisserie"), 0.6)
        self.assertLess(self.score("esatic", "Sotici"), 0.6)

    def test_commune_in_query(self):
        self.assertEqual(lieux.find_commune("sicogi yopougon"), ("Yopougon", "sicogi"))
        self.assertEqual(lieux.find_commune(lieux.normalize("Port-Bouët phare")), ("Port-Bouët", "phare"))
        self.assertEqual(lieux.find_commune("gare bassam"), (None, "gare bassam"))  # Bassam seul : la gare d'Adjamé…

    def test_zones(self):
        self.assertEqual(lieux.zone_of(5.2906, -3.9988), "Treichville")  # ESATIC
        self.assertEqual(lieux.zone_of(5.3600, -4.0800), "Yopougon")
        self.assertIsNone(lieux.zone_of(6.82, -5.28))  # Yamoussoukro

    def test_points_of_interest(self):
        names = {e["nom"] for e in lieux.poi_index().entries}
        self.assertIn("Palais de la Culture d'Abidjan", names)
        self.assertIn("Cocody", names)  # les communes elles-mêmes
        self.assertNotIn("Marché", names)  # nom trop vague


class Phrases(SimpleTestCase):
    def test_split(self):
        cases = {
            "de Yop Sicogi à l'ESATIC": ("yop sicogi", "l esatic"),
            "je veux aller au Plateau depuis Abobo gare": ("abobo gare", "plateau"),
            "Riviera 2 -> Treichville": ("riviera 2", "treichville"),
            "aller à Gare de Bassam": (None, "gare de bassam"),
            "je pars de Cocody Angré pour aller à Treichville": ("cocody angre", "treichville"),
            "yop à plateau stp": ("yop", "plateau"),
        }
        for text, want in cases.items():
            self.assertEqual(phrase.split_regex(text), want, text)

    def test_no_split(self):
        self.assertIsNone(phrase.split_regex("ESATIC"))
        self.assertIsNone(phrase.split_regex("Terminus 27 Niangon Sud à Gauche à droite"))  # deux « à » : ambigu

    def test_llm_needs_key(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            self.assertIsNone(phrase.split_llm("de yop à treich"))

    def test_llm_answer_is_checked(self):
        answer = {"choices": [{"message": {"content": json.dumps(
            {"depart": " Yop ", "destination": "Treichville", "commune_depart": "Yopougon", "x": 1})}}]}
        reply = mock.MagicMock()
        reply.__enter__.return_value = io.BytesIO(json.dumps(answer).encode())
        with mock.patch.dict("os.environ", {"GROQ_API_KEY": "k"}), \
                mock.patch("urllib.request.urlopen", return_value=reply) as call:
            got = phrase.split_llm("je quitte yop je pars treich")
        self.assertEqual(got, {"depart": "Yop", "destination": "Treichville", "commune_depart": "Yopougon",
                               "commune_destination": None})
        self.assertEqual(call.call_args.kwargs["timeout"], phrase.GROQ_TIMEOUT_S)

    def test_llm_failure(self):
        with mock.patch.dict("os.environ", {"GROQ_API_KEY": "k"}), \
                mock.patch("urllib.request.urlopen", side_effect=TimeoutError):
            self.assertIsNone(phrase.split_llm("de yop à treich"))


class PlacesApi(TestCase):
    def setUp(self):
        # Points d'intérêt réduits à un seul : les vrais (des « Rosiers » à Cocody…) brouilleraient le classement.
        esatic = {"type": "lieu", "id": "n1", "slug": None, "nom": "École Supérieure Africaine des TIC",
                  "alias": ["ESATIC"], "categorie": "École supérieure", "commune": "Treichville", "quartier": None,
                  "lat": 5.2906, "lon": -3.9988, "notoriete": 0.6, "nb_lignes": None}
        patcher = mock.patch.object(lieux, "poi_index", return_value=lieux.Index([esatic]))
        patcher.start()
        self.addCleanup(patcher.stop)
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
        r = self.client.get("/api/places/resolve/", {"q": "rosiers", "limit": 8}).json()
        stops = [p["slug"] for p in r["lieux"] if p["type"] == "arret"]
        self.assertEqual(stops, ["les-rosiers", "les-rosiers-bis"])  # sans ligne : derrière
        self.assertEqual(r["lieux"][0]["nb_lignes"], 1)
        self.assertEqual(r["lieux"][0]["commune"], "Grand-Bassam")  # déduite des contours OSM

    def test_points_of_interest_and_auto(self):
        r = self.client.get("/api/places/resolve/", {"q": "esatic"}).json()
        self.assertTrue(r["auto"])
        [p] = r["lieux"]
        self.assertEqual((p["type"], p["categorie"], p["commune"]), ("lieu", "École supérieure", "Treichville"))
        r = self.client.get("/api/places/resolve/", {"q": "grand carrefour"}).json()
        self.assertEqual(r["lieux"][0]["slug"], "grand-carrefour")

    def test_parse(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            r = self.client.post("/api/query/parse/", {"q": "de Rosiers à l'ESATIC"}, content_type="application/json")
        r = r.json()
        self.assertEqual(r["methode"], "regex")
        self.assertEqual(r["depart"]["lieux"][0]["slug"], "les-rosiers")
        self.assertEqual(r["destination"]["lieux"][0]["categorie"], "École supérieure")
        self.assertTrue(r["destination"]["auto"])
        self.assertEqual(self.client.post("/api/query/parse/", {}, content_type="application/json").status_code, 400)

    def test_parse_falls_back_to_llm(self):
        llm = {"depart": None, "destination": "ESATIC", "commune_depart": None, "commune_destination": None}
        with mock.patch.dict("os.environ", {"GROQ_API_KEY": "k"}), \
                mock.patch.object(phrase, "split_llm", return_value=llm) as call:
            r = self.client.post("/api/query/parse/", {"q": "mon école là-bas ESATIC"},
                                 content_type="application/json").json()
        call.assert_called_once()
        self.assertEqual(r["methode"], "ia")
        self.assertIsNone(r["depart"])
        self.assertEqual(r["destination"]["texte"], "ESATIC")

    def test_log(self):
        body = {"requete": "rosiers", "propositions": [{"type": "arret", "slug": "les-rosiers", "nom": "Les Rosiers",
                                                        "lat": 5.2}], "choix": {"type": "arret", "slug": "les-rosiers",
                                                                                "nom": "Les Rosiers"}}
        self.assertEqual(self.client.post("/api/query/log/", body, content_type="application/json").status_code, 201)
        entry = SearchLog.objects.get()
        self.assertEqual(entry.methode, "saisie")
        self.assertEqual(entry.propositions, [{"type": "arret", "slug": "les-rosiers", "nom": "Les Rosiers"}])
        bad = {"requete": "x", "propositions": "pas une liste"}
        self.assertEqual(self.client.post("/api/query/log/", bad, content_type="application/json").status_code, 400)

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
