from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from prix.tests import reseau

from . import calcul
from .models import DurationReport, Statut, WaitReport

User = get_user_model()


class Tranches(SimpleTestCase):
    def test_tranche_a_l_heure_d_abidjan(self):
        for heure, tranche in ((4, "04-06"), (5, "04-06"), (6, "06-12"), (11, "06-12"), (12, "12-16"), (16, "16-20"),
                               (20, "20-22"), (22, "22-24"), (23, "22-24"), (0, "00-04"), (3, "00-04")):
            quand = timezone.now().replace(hour=heure, minute=30)  # Abidjan = UTC
            self.assertEqual(calcul.tranche_de(quand), tranche, heure)

    def test_resume(self):
        self.assertEqual(calcul.resume([])["statut"], "inconnu")
        self.assertEqual(calcul.resume([(1, 10)])["statut"], "non_confirme")
        self.assertEqual(calcul.resume([(1, 10), (1, 20), (1, 30)])["statut"], "non_confirme")  # un seul contributeur
        r = calcul.resume([(1, 10), (2, 20), (3, 30)])
        self.assertEqual((r["statut"], r["mediane"], r["nb_contributeurs"]), ("confirme", 20, 3))


class TempsApi(TestCase):
    def setUp(self):
        self.lignes, self.stops = reseau(1)
        self.users = [User.objects.create(username=f"u{i}@example.com") for i in range(4)]
        self.c = APIClient()
        self.ligne = self.lignes["gbaka-1"]  # arrêts A -> B -> C, sens « C », 600 s entre deux arrêts

    def attente(self, user=0, minutes=15, arret="A", **kw):
        self.c.force_authenticate(self.users[user])
        data = {"ligne": self.ligne.pk, "arret": self.stops[arret].pk, "direction": "C", "attente_min": minutes}
        return self.c.post("/api/waits/", {**data, **kw}, format="json")

    def duree(self, user=0, minutes=25, de="A", a="B", debut=timedelta(minutes=40), **kw):
        self.c.force_authenticate(self.users[user])
        monte = timezone.now() - debut
        data = {"ligne": self.ligne.pk, "depuis": self.stops[de].pk, "vers": self.stops[a].pk, "direction": "C",
                "monte_le": monte.isoformat(), "arrive_le": (monte + timedelta(minutes=minutes)).isoformat()}
        return self.c.post("/api/durations/", {**data, **kw}, format="json")

    def lire(self, url, **params):
        self.c.force_authenticate(None)
        return self.c.get(url, {"ligne": self.ligne.pk, "direction": "C", **params}).json()

    def tranche(self, reponse, nom):
        return next(t for t in reponse["tranches"] if t["tranche"] == nom)

    # attente
    def test_signaler_une_attente(self):
        r = self.attente(minutes=20)
        self.assertEqual(r.status_code, 201, r.data)
        w = WaitReport.objects.get()
        self.assertEqual((w.ligne_gtfs_id, w.arret_gtfs_stop_id, w.direction, w.attente_min),
                         ("gbaka-1", "A", "C", 20))
        self.assertEqual(w.tranche, calcul.tranche_de(w.signale_le))
        lu = self.lire("/api/waits/")
        self.assertEqual([t["tranche"] for t in lu["tranches"]], calcul.TRANCHES)
        t = self.tranche(lu, w.tranche)
        self.assertEqual((t["statut"], t["mediane"], t["nb_signalements"]), ("non_confirme", 20, 1))
        autre = next(t for t in lu["tranches"] if t["tranche"] != w.tranche)
        self.assertEqual(autre["statut"], "inconnu")

    def test_trois_contributeurs_confirment_l_attente(self):
        for u, minutes in ((0, 10), (1, 20), (2, 30)):
            self.attente(user=u, minutes=minutes)
        t = self.tranche(self.lire("/api/waits/"), calcul.tranche_de(timezone.now()))
        self.assertEqual((t["statut"], t["mediane"]), ("confirme", 20))

    def test_attente_hors_bornes(self):
        for minutes in (-1, 241, "abc", None):
            self.assertEqual(self.attente(minutes=minutes).status_code, 400, minutes)
        self.assertEqual(self.attente(minutes=0).status_code, 201)
        self.assertEqual(self.attente(user=1, minutes=240).status_code, 201)

    def test_attente_mauvais_sens_ou_arret(self):
        self.assertEqual(self.attente(direction="Ailleurs").status_code, 400)
        self.assertEqual(self.attente(arret="B", ligne=9999).status_code, 404)

    def test_attente_sans_compte(self):
        self.c.force_authenticate(None)
        r = self.c.post("/api/waits/", {"ligne": self.ligne.pk, "arret": self.stops["A"].pk, "direction": "C",
                                        "attente_min": 5}, format="json")
        self.assertIn(r.status_code, (401, 403))

    def test_une_attente_par_arret_et_par_heure(self):
        premiere = self.attente()
        self.assertEqual(self.attente().status_code, 429)
        self.assertEqual(self.attente(arret="B").status_code, 201)  # autre arrêt
        self.c.delete(f"/api/waits/{premiere.data['id']}/")
        self.assertEqual(self.attente().status_code, 201)  # supprimé : ne compte plus

    def test_trente_par_jour_attentes_et_durees_confondues(self):
        maintenant = timezone.now()
        for i in range(29):
            WaitReport.objects.create(user=self.users[0], ligne_gtfs_id=f"l{i}", arret_gtfs_stop_id="A",
                                      version_numero=1, libelle="t", attente_min=5, tranche="06-12",
                                      signale_le=maintenant - timedelta(hours=2))
        DurationReport.objects.create(
            user=self.users[0], ligne_gtfs_id="x", depuis_gtfs_stop_id="A", vers_gtfs_stop_id="B", version_numero=1,
            libelle="t", monte_le=maintenant, arrive_le=maintenant, duree_s=600, duree_gtfs_s=600, tranche="06-12",
            cree_le=maintenant - timedelta(hours=2))
        self.assertEqual(self.attente().status_code, 429)

    def test_suppression_dans_l_heure(self):
        w = self.attente(user=0)
        self.c.force_authenticate(self.users[1])
        self.assertEqual(self.c.delete(f"/api/waits/{w.data['id']}/").status_code, 404)  # pas le sien
        self.c.force_authenticate(self.users[0])
        WaitReport.objects.filter(pk=w.data["id"]).update(signale_le=timezone.now() - timedelta(hours=2))
        self.assertEqual(self.c.delete(f"/api/waits/{w.data['id']}/").status_code, 403)  # gelé
        WaitReport.objects.filter(pk=w.data["id"]).update(signale_le=timezone.now())
        self.assertEqual(self.c.delete(f"/api/waits/{w.data['id']}/").status_code, 204)
        self.assertEqual(WaitReport.objects.get().statut, Statut.SUPPRIME)
        self.assertEqual(self.tranche(self.lire("/api/waits/"), calcul.tranche_de(timezone.now()))["statut"],
                         "inconnu")

    def test_fenetre_de_60_jours(self):
        WaitReport.objects.create(user=self.users[0], ligne_gtfs_id="gbaka-1", arret_gtfs_stop_id="A", direction="C",
                                  version_numero=1, libelle="t", attente_min=5, tranche="06-12",
                                  signale_le=timezone.now() - timedelta(days=61))
        self.assertTrue(all(t["statut"] == "inconnu" for t in self.lire("/api/waits/")["tranches"]))

    # durée
    def test_signaler_une_duree(self):
        r = self.duree(minutes=25)
        self.assertEqual(r.status_code, 201, r.data)
        d = DurationReport.objects.get()
        self.assertEqual((d.duree_s, d.duree_gtfs_s, d.direction), (25 * 60, 600, "C"))
        pair = self.tranche(self.lire("/api/durations/", depuis=self.stops["A"].pk, vers=self.stops["B"].pk), d.tranche)
        self.assertEqual((pair["mediane"], pair["nb_signalements"]), (25.0, 1))
        facteur = self.lire("/api/durations/")
        self.assertEqual(facteur["unite"], "facteur")
        self.assertEqual(self.tranche(facteur, d.tranche)["mediane"], 2.5)  # 25 min réelles pour 10 min de GTFS

    def test_duree_invalide(self):
        quand = timezone.now()
        for kw in ({"minutes": 0}, {"minutes": 361}, {"debut": timedelta(hours=13)},
                   {"arrive_le": (quand + timedelta(hours=1)).isoformat()}, {"monte_le": "hier"},
                   {"de": "B", "a": "A"}, {"de": "A", "a": "A"}):
            self.assertEqual(self.duree(**kw).status_code, 400, kw)

    def test_duree_sans_compte(self):
        self.c.force_authenticate(None)
        self.assertIn(self.c.post("/api/durations/", {}, format="json").status_code, (401, 403))

    def test_une_duree_par_troncon_et_par_heure(self):
        self.assertEqual(self.duree().status_code, 201)
        self.assertEqual(self.duree().status_code, 429)
        self.assertEqual(self.duree(de="B", a="C").status_code, 201)

    def test_suppression_d_une_duree(self):
        d = self.duree()
        self.assertEqual(self.c.delete(f"/api/durations/{d.data['id']}/").status_code, 204)
        self.assertTrue(all(t["statut"] == "inconnu" for t in self.lire("/api/durations/")["tranches"]))


class Calibrage(TestCase):
    """calibrage() ne garde que les tranches confirmées, en facteurs et en minutes."""

    def setUp(self):
        self.lignes, self.stops = reseau(1)
        self.ligne = self.lignes["gbaka-1"]
        self.users = [User.objects.create(username=f"c{i}@example.com") for i in range(3)]
        self.now = timezone.now().replace(hour=8, minute=0)

    def attente(self, user, minutes):
        WaitReport.objects.create(user=user, ligne_gtfs_id=self.ligne.gtfs_id, arret_gtfs_stop_id="A",
                                  direction="C", version_numero=1, libelle="t", attente_min=minutes,
                                  tranche="06-12", signale_le=self.now, statut=Statut.VALIDE)

    def duree(self, user, duree_s):
        DurationReport.objects.create(user=user, ligne_gtfs_id=self.ligne.gtfs_id, depuis_gtfs_stop_id="A",
                                      vers_gtfs_stop_id="B", direction="C", version_numero=1, libelle="t",
                                      monte_le=self.now, arrive_le=self.now, duree_s=duree_s, duree_gtfs_s=600,
                                      tranche="06-12", cree_le=self.now, statut=Statut.VALIDE)

    def test_pas_confirme_rien_a_lire(self):
        self.attente(self.users[0], 10)
        self.attente(self.users[1], 20)
        cal = calcul.calibrage(self.ligne.version, self.now)
        self.assertEqual((cal.waits, cal.factors), ({}, {}))

    def test_confirme(self):
        for user, minutes, duree in zip(self.users, (10, 20, 30), (900, 1200, 1500)):
            self.attente(user, minutes)
            self.duree(user, duree)
        cal = calcul.calibrage(self.ligne.version, self.now)
        cle = (self.ligne.pk, "C")
        self.assertEqual(cal.waits[cle][1][1], 20)  # tranche 06-12 = indice 1, médiane
        self.assertEqual(cal.factors[cle][1][1], 2.0)  # 1200 s pour 600 s de GTFS
        self.assertEqual(calcul.TRANCHES[1], "06-12")


class JourDeLaSemaine(TestCase):
    """Semaine et week-end : le jour est enregistré à l'envoi, et le calibrage ne lit que le bon type de jour
    (plus les signalements d'avant la distinction, qui comptent dans les deux)."""

    def setUp(self):
        self.lignes, self.stops = reseau(1)
        self.ligne = self.lignes["gbaka-1"]
        self.users = [User.objects.create(username=f"j{i}@example.com") for i in range(3)]
        self.now = timezone.now().replace(hour=8, minute=0)

    def attente(self, user, minutes, jour):
        WaitReport.objects.create(user=user, ligne_gtfs_id=self.ligne.gtfs_id, arret_gtfs_stop_id="A",
                                  direction="C", version_numero=1, libelle="t", attente_min=minutes,
                                  tranche="06-12", jour_type=jour, signale_le=self.now, statut=Statut.VALIDE)

    def test_jour_type_de(self):
        from datetime import datetime, timezone as tz
        self.assertEqual(calcul.jour_type_de(datetime(2026, 12, 18, 9, 0, tzinfo=tz.utc)), "semaine")  # vendredi
        self.assertEqual(calcul.jour_type_de(datetime(2026, 12, 19, 9, 0, tzinfo=tz.utc)), "weekend")  # samedi
        self.assertEqual(calcul.jour_type_de(datetime(2026, 12, 20, 9, 0, tzinfo=tz.utc)), "weekend")  # dimanche
        self.assertEqual(calcul.jour_type_de(datetime(2026, 12, 21, 9, 0, tzinfo=tz.utc)), "semaine")  # lundi

    def test_chaque_type_de_jour_a_ses_signalements(self):
        for user, minutes in zip(self.users, (10, 20, 30)):
            self.attente(user, minutes, "semaine")
        cle = (self.ligne.pk, "C")
        self.assertEqual(calcul.calibrage(self.ligne.version, self.now, "semaine").waits[cle][1][1], 20)
        self.assertEqual(calcul.calibrage(self.ligne.version, self.now, "weekend").waits, {})
        self.assertEqual(calcul.calibrage(self.ligne.version, self.now).waits[cle][1][1], 20)  # sans filtre : tous

    def test_les_anciens_signalements_comptent_dans_les_deux(self):
        for user, minutes in zip(self.users, (10, 20, 30)):
            self.attente(user, minutes, "")
        cle = (self.ligne.pk, "C")
        for jour in ("semaine", "weekend"):
            self.assertEqual(calcul.calibrage(self.ligne.version, self.now, jour).waits[cle][1][1], 20)

    def test_le_weekend_ne_melange_pas_les_jours(self):
        self.attente(self.users[0], 10, "semaine")
        self.attente(self.users[1], 20, "weekend")
        self.attente(self.users[2], 30, "weekend")
        cle = (self.ligne.pk, "C")
        self.assertEqual(calcul.calibrage(self.ligne.version, self.now, "weekend").waits, {})  # 2 contributeurs
        self.assertEqual(calcul.calibrage(self.ligne.version, self.now, "semaine").waits, {})  # 1 contributeur
        self.assertEqual(calcul.calibrage(self.ligne.version, self.now).waits[cle][1][1], 20)  # 3 en tout
