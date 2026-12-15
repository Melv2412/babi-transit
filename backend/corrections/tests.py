from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.test import TestCase
from rest_framework.test import APIClient

from prix.tests import reseau

from . import views
from .models import CorrectionReport
from transport.models import DatasetVersion

User = get_user_model()
S = CorrectionReport.Statut
POINT = {"lat": 5.31, "lon": -3.99}


class CorrectionTests(TestCase):
    def setUp(self):
        self.lignes, self.stops = reseau(1)
        self.users = [User.objects.create(username=f"u{i}@example.com") for i in range(4)]
        self.c = APIClient()

    def post(self, user, **data):
        self.c.force_authenticate(self.users[user])
        return self.c.post("/api/corrections/", data, format="json")

    def ouverts(self, **params):
        self.c.force_authenticate(None)
        return self.c.get("/api/corrections/open/", params).json()["signalements"]

    def test_compte_obligatoire(self):
        r = self.c.post("/api/corrections/", {"type": "ligne_inexistante", "ligne": self.lignes["gbaka-1"].pk},
                        format="json")
        self.assertEqual(r.status_code, 401)  # RG01

    def test_journal_des_corrections_toujours_public(self):
        r = self.c.get("/api/corrections/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["corrections"], [])

    def test_arret_manquant(self):
        r = self.post(0, type="arret_manquant", ligne=self.lignes["gbaka-1"].pk, nom="Carrefour Chien", position=POINT)
        self.assertEqual(r.status_code, 201, r.content)
        report = CorrectionReport.objects.get()
        self.assertEqual((report.ligne_gtfs_id, report.payload["nom"], report.statut),
                         ("gbaka-1", "Carrefour Chien", S.EN_ATTENTE))
        self.assertEqual((report.position.y, report.position.x), (5.31, -3.99))
        self.assertEqual(r.json()["position"], POINT)

    def test_validation_selon_le_type(self):
        ligne = self.lignes["gbaka-1"].pk
        cas = [
            ({"type": "inconnu"}, "type"),
            ({"type": "arret_manquant", "ligne": ligne, "nom": "X"}, "position"),
            ({"type": "arret_manquant", "ligne": ligne, "position": POINT}, "nom"),
            ({"type": "arret_manquant", "ligne": ligne, "nom": "X", "position": {"lat": 6.8, "lon": -5.3}}, "position"),
            ({"type": "ligne_modifiee", "ligne": ligne}, "description"),
            ({"type": "nom_arret", "lieu": "a"}, "alias"),
            ({"type": "nouvelle_ligne", "vehicule": "taxi", "depart": "A", "arrivee": "B"}, "vehicule"),
            ({"type": "nouvelle_ligne", "vehicule": "gbaka", "depart": "A"}, "arrivee"),
        ]
        for data, champ in cas:
            with self.subTest(data=data):
                r = self.post(0, **data)
                self.assertEqual(r.status_code, 400)
                self.assertIn(champ, r.json())
        self.assertEqual(self.post(0, type="nom_arret", lieu="inconnu", alias="Y").status_code, 404)
        self.assertFalse(CorrectionReport.objects.exists())

    def test_lieu_et_nouvelle_ligne(self):
        self.assertEqual(self.post(0, type="nom_arret", lieu="a", alias="Carrefour Motar").status_code, 201)
        self.assertEqual(self.post(0, type="arret_deplace", lieu="b", position=POINT).status_code, 201)
        r = self.post(0, type="nouvelle_ligne", vehicule="gbaka", depart="Adjamé", arrivee="Anyama", arrets="Abobo")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["resume"], "Nouvelle ligne : Adjamé → Anyama")
        self.assertEqual([s["resume"] for s in self.ouverts(lieu="a")], ["Aussi appelé « Carrefour Motar »"])
        self.assertEqual(len(self.ouverts()), 1)  # sans cible : les nouvelles lignes proposées

    def test_doublon_et_limite_par_jour(self):
        ligne = self.lignes["gbaka-1"].pk
        self.assertEqual(self.post(0, type="ligne_inexistante", ligne=ligne).status_code, 201)
        self.assertEqual(self.post(0, type="ligne_inexistante", ligne=ligne).status_code, 409)
        self.assertEqual(self.post(1, type="ligne_inexistante", ligne=ligne).status_code, 201)  # un autre : accepté
        with mock.patch.object(views, "PAR_JOUR", 2):
            self.assertEqual(self.post(0, type="nom_arret", lieu="a", alias="Z").status_code, 201)
            self.assertEqual(self.post(0, type="nom_arret", lieu="b", alias="Z").status_code, 429)

    def test_confirmation(self):
        rid = self.post(0, type="ligne_inexistante", ligne=self.lignes["gbaka-1"].pk).json()["id"]
        url = f"/api/corrections/{rid}/confirm/"
        self.c.force_authenticate(self.users[0])
        self.assertEqual(self.c.post(url).status_code, 400)  # son propre signalement
        self.c.force_authenticate(self.users[1])
        self.assertEqual(self.c.post(url).json()["nb_confirmations"], 1)
        self.assertEqual(self.c.post(url).json()["nb_confirmations"], 1)  # une fois par contributeur
        self.c.force_authenticate(self.users[2])
        self.assertEqual(self.c.post(url).json()["nb_confirmations"], 2)
        self.c.force_authenticate(None)
        self.assertEqual(self.c.post(url).status_code, 401)
        self.assertEqual(self.ouverts(ligne=self.lignes["gbaka-1"].pk)[0]["nb_confirmations"], 2)

        CorrectionReport.objects.filter(pk=rid).update(statut=S.REJETE)
        self.c.force_authenticate(self.users[3])
        self.assertEqual(self.c.post(url).status_code, 409)
        self.assertEqual(self.ouverts(ligne=self.lignes["gbaka-1"].pk), [])  # traité : plus affiché

    def test_mes_signalements_sans_auteur_public(self):
        self.post(0, type="ligne_inexistante", ligne=self.lignes["gbaka-1"].pk)
        self.post(1, type="ligne_inexistante", ligne=self.lignes["v6-1"].pk)
        self.c.force_authenticate(self.users[0])
        mine = self.c.get("/api/corrections/mine/").json()["signalements"]
        self.assertEqual([m["libelle"] for m in mine], ["Ligne gbaka-1"])
        public = self.ouverts(ligne=self.lignes["gbaka-1"].pk)[0]
        self.assertNotIn("user", public)


class ModerationTests(TestCase):
    """F11 : copie de la version publiée en brouillon, application des signalements, journal, fusion."""

    def setUp(self):
        from . import moderation
        self.m = moderation
        self.lignes, self.stops = reseau(1)
        self.users = [User.objects.create(username=f"u{i}@example.com") for i in range(3)]

    def report(self, type_, user=0, **kw):
        return CorrectionReport.objects.create(user=self.users[user], type=type_, version_numero=1, libelle="x", **kw)

    def appliquer(self, *reports):
        return self.m.appliquer(list(reports), "admin")

    def passages(self, numero, ligne="gbaka-1"):
        from transport.models import StopTime
        return list(StopTime.objects.filter(trajet__ligne__version__numero=numero, trajet__ligne__gtfs_id=ligne)
                    .order_by("sequence").values_list("arret__nom", "temps_depuis_depart_s"))

    def test_brouillon_copie_la_version_en_service(self):
        from transport.models import DatasetVersion, Route, Stop, StopTime
        v, remarque = self.m.brouillon()
        self.assertIn("marquée publiée", remarque)  # rien n'était publié : la v1, en service, le devient
        self.assertTrue(DatasetVersion.objects.get(numero=1).publiee)
        self.assertEqual((v.numero, v.copie_de, v.publiee), (2, 1, False))
        for model, filtre in ((Stop, "version"), (Route, "version"), (StopTime, "trajet__ligne__version")):
            self.assertEqual(model.objects.filter(**{filtre: v}).count(),
                             model.objects.filter(**{f"{filtre}__numero": 1}).count())
        self.assertEqual(self.passages(2), self.passages(1))
        self.assertEqual(self.m.brouillon()[0], v)  # réutilisé tant qu'il n'est pas publié

    def test_arret_manquant(self):
        r = self.report("arret_manquant", ligne_gtfs_id="gbaka-1", payload={"nom": "Carrefour Chien"},
                        position=Point(-3.9975, 5.3))
        v, _, faits, refus = self.appliquer(r)
        self.assertEqual((len(faits), refus), (1, []))
        self.assertEqual(self.passages(2), [("Arrêt A", 0), ("Carrefour Chien", 150), ("Arrêt B", 600),
                                            ("Arrêt C", 1200)])
        self.assertEqual(len(self.passages(1)), 3)  # la version publiée ne bouge pas
        r.refresh_from_db()
        self.assertEqual((r.statut, r.appliquee_dans), (S.VALIDE, 2))
        self.assertFalse(views._public(r)["corrigee"])  # pas encore publiée
        DatasetVersion.objects.filter(numero=2).update(publiee=True)
        self.assertTrue(views._public(r)["corrigee"])
        [journal] = v.corrections.all()
        self.assertIn("Carrefour Chien", journal.description)
        self.assertIn(f"n°{r.pk}", journal.source)
        self.assertNotIn("u0@", journal.source)  # pas d'auteur dans le journal publié (RG14)

    def test_arret_trop_loin_de_la_ligne(self):
        r = self.report("arret_manquant", ligne_gtfs_id="gbaka-1", payload={"nom": "Loin"},
                        position=Point(-3.99, 5.33))
        _, _, faits, [(refuse, raison)] = self.appliquer(r)
        self.assertEqual(faits, [])
        self.assertIn("m du trajet", raison)
        r.refresh_from_db()
        self.assertIsNone(r.appliquee_dans)

    def test_arret_deplace_et_alias(self):
        from transport.models import Stop
        deplace = self.report("arret_deplace", arrets_gtfs_ids=["A"], position=Point(-4.0, 5.301))
        alias = self.report("nom_arret", user=1, arrets_gtfs_ids=["B"], payload={"alias": "Carrefour Motar"})
        self.appliquer(deplace, alias)
        a = Stop.objects.get(version__numero=2, gtfs_stop_id="A")
        self.assertAlmostEqual(a.position.y, 5.301)
        self.assertEqual(Stop.objects.get(version__numero=1, gtfs_stop_id="A").position.y, 5.3)
        self.assertEqual(Stop.objects.get(version__numero=2, gtfs_stop_id="B").alias, ["Carrefour Motar"])
        lieux = self.client.get("/api/places/resolve/", {"q": "motar", "version": 2}).json()["lieux"]
        self.assertEqual(lieux[0]["slug"], "b")
        self.assertEqual(self.client.get("/api/stops/b/", {"version": 2}).json()["alias"], ["Carrefour Motar"])

    def test_ligne_disparue_et_saisie_a_la_main(self):
        from transport.models import Route
        disparue = self.report("ligne_inexistante", ligne_gtfs_id="v6-1")
        modifiee = self.report("ligne_modifiee", ligne_gtfs_id="w-1", payload={"description": "passe par B2"},
                               note_admin="Trajet de w-1 corrigé : passe par B2.")
        _, _, faits, [(r, raison)] = self.appliquer(disparue, modifiee)
        self.assertEqual((faits, r), ([disparue], modifiee))
        self.assertIn("à la main", raison)
        self.assertFalse(Route.objects.filter(version__numero=2, gtfs_id="v6-1").exists())
        self.assertTrue(Route.objects.filter(version__numero=1, gtfs_id="v6-1").exists())
        v, _ = self.m.noter_a_la_main([modifiee], "admin")
        self.assertIn("passe par B2", v.corrections.get(type="signalement_ligne_modifiee").description)

    def test_fusion_des_doublons(self):
        from .models import Confirmation
        premier = self.report("ligne_inexistante", ligne_gtfs_id="gbaka-1")
        second = self.report("ligne_inexistante", user=1, ligne_gtfs_id="gbaka-1")
        Confirmation.objects.create(report=second, user=self.users[2])
        second.nb_confirmations = 1
        second.save()
        garde = self.m.fusionner([premier, second])
        self.assertEqual(garde, second)  # le plus confirmé
        self.assertEqual(garde.nb_confirmations, 2)  # u2, plus u0 l'auteur du doublon
        premier.refresh_from_db()
        self.assertEqual((premier.statut, premier.fusionne_avec), (S.FUSIONNE, second))

    def test_version_publiee_non_modifiable(self):
        from django.contrib import admin as django_admin
        from django.test import RequestFactory
        from transport.models import Stop
        self.m.brouillon()
        request = RequestFactory().get("/")
        request.user = User.objects.create(username="admin", is_superuser=True, is_staff=True)
        stop_admin = django_admin.site._registry[Stop]
        self.assertFalse(stop_admin.has_change_permission(request, Stop.objects.get(version__numero=1, gtfs_stop_id="A")))
        self.assertTrue(stop_admin.has_change_permission(request, Stop.objects.get(version__numero=2, gtfs_stop_id="A")))

    def test_parcours_admin(self):
        """Liste de modération, « Valider et appliquer », puis publication du brouillon après comparaison."""
        from transport.models import DatasetVersion
        admin_user = User.objects.create(username="admin", is_superuser=True, is_staff=True)
        self.client.force_login(admin_user)
        r = self.report("nom_arret", arrets_gtfs_ids=["C"], payload={"alias": "Gare Sud"})
        self.assertEqual(self.client.get("/admin/corrections/correctionreport/").status_code, 200)
        self.assertEqual(self.client.get(f"/admin/corrections/correctionreport/{r.pk}/change/").status_code, 200)
        reponse = self.client.post("/admin/corrections/correctionreport/",
                                   {"action": "appliquer", "_selected_action": [r.pk]}, follow=True)
        self.assertContains(reponse, "appliqué(s) dans la version 2")
        brouillon = DatasetVersion.objects.get(numero=2)
        url = "/admin/transport/datasetversion/"
        apercu = self.client.post(url, {"action": "publier", "_selected_action": [brouillon.pk]})
        self.assertContains(apercu, "Publier la version 2")
        self.assertContains(apercu, "Gare Sud")  # dans les autres noms et dans le journal
        self.client.post(url, {"action": "publier", "_selected_action": [brouillon.pk], "confirmer": "1"})
        self.assertEqual(list(DatasetVersion.objects.filter(publiee=True).values_list("numero", flat=True)), [2])
        self.assertEqual(self.client.get("/api/stops/c/").json()["alias"], ["Gare Sud"])
