from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from prix.tests import reseau

from . import views
from .models import CorrectionReport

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
