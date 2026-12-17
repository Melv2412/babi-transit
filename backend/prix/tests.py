from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from transport.models import Agency, DatasetVersion, Route, Stop, StopTime, Trip

from .calcul import quantile
from .models import FareReport

User = get_user_model()
S = FareReport.Statut


def reseau(numero):
    """Une version : gbaka A → B → C, voiture 6 places V, woro-woro communal W (identifiants GTFS fixes)."""
    v = DatasetVersion.objects.create(numero=numero, libelle="t", source="t")
    agences = {t: Agency.objects.create(version=v, gtfs_id=t, nom=t, type=t)
               for t in (Agency.Type.GBAKA, Agency.Type.VOITURE_6, Agency.Type.WORO_COMMUNAL)}
    stops = {gid: Stop.objects.create(version=v, gtfs_stop_id=gid, nom=f"Arrêt {gid}", slug=gid.lower(),
                                      position=Point(-4 + i / 100, 5.3)) for i, gid in enumerate("ABC")}
    lignes = {}
    for gid, type_ in (("gbaka-1", Agency.Type.GBAKA), ("v6-1", Agency.Type.VOITURE_6), ("w-1", Agency.Type.WORO_COMMUNAL)):
        lignes[gid] = Route.objects.create(version=v, gtfs_id=gid, agence=agences[type_], nom=f"Ligne {gid}")
        trip = Trip.objects.create(ligne=lignes[gid], gtfs_id="t", direction="C")
        for seq, s in enumerate("ABC"):
            StopTime.objects.create(trajet=trip, arret=stops[s], sequence=seq, temps_depuis_depart_s=seq * 600)
    return lignes, stops


class PrixTests(TestCase):
    def setUp(self):
        self.lignes, self.stops = reseau(1)
        self.users = [User.objects.create(username=f"u{i}@example.com") for i in range(8)]  # sans mot de passe : rapide
        self.c = APIClient()

    def troncon(self, de="A", a="B", ligne="gbaka-1", stops=None, lignes=None):
        stops, lignes = stops or self.stops, lignes or self.lignes
        return {"ligne": lignes[ligne].pk, "depuis": stops[de].pk, "vers": stops[a].pk}

    def signaler(self, user, montant, **kw):
        self.c.force_authenticate(self.users[user] if isinstance(user, int) else user)
        data = {**self.troncon(**{k: v for k, v in kw.items() if k in ("de", "a", "ligne")}), "montant_fcfa": montant}
        data.update({k: v for k, v in kw.items() if k == "paye_le"})
        return self.c.post("/api/fares/", data, format="json")

    def prix(self, **kw):
        self.c.force_authenticate(None)
        return self.c.get("/api/fares/", self.troncon(**kw)).json()

    def ancien(self, user, montant, jours=0, heures=0, statut=S.VALIDE, de="A", a="B"):
        """Un signalement daté du passé, créé directement."""
        quand = timezone.now() - timedelta(days=jours, hours=heures)
        return FareReport.objects.create(
            user=self.users[user], ligne_gtfs_id="gbaka-1", depuis_gtfs_stop_id=de, vers_gtfs_stop_id=a,
            type_vehicule="gbaka", version_numero=1, libelle="t", montant_fcfa=montant, paye_le=quand, cree_le=quand,
            statut=statut)

    # Montants ronds (centaines ; 250 pour un woro-woro communal) et courses désignées par leurs lieux
    """Montants ronds (centaines ; 250 pour un woro-woro communal) et courses désignées par leurs lieux."""

    def test_montant_non_rond_refuse(self):
        r = self.signaler(0, 350)
        self.assertEqual(r.status_code, 400)
        self.assertIn("montant_fcfa", r.data)
        self.assertEqual(self.signaler(0, 300).status_code, 201)
        self.assertEqual(self.signaler(1, 250).status_code, 400)  # gbaka : pas de 250
        self.assertEqual(self.signaler(2, 250, ligne="w-1").status_code, 201)  # woro-woro communal

    def test_prix_affiche_arrondi(self):
        for user, montant in ((0, 500), (1, 600)):
            self.ancien(user, montant)
        self.assertEqual(self.prix()["mediane"], 600)  # 550 -> 600 (0,5 vers le haut)

    def test_course(self):
        self.c.force_authenticate(self.users[0])
        course = {"vehicule": "woro_bassam", "depuis_lieu": "Rosiers", "vers_lieu": "  IRMA ", "montant_fcfa": 250}
        r = self.c.post("/api/fares/", course, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        f = FareReport.objects.get()
        self.assertEqual((f.ligne_gtfs_id, f.depuis_lieu, f.vers_lieu, f.type_vehicule), ("", "rosiers", "irma", "woro_bassam"))
        self.assertEqual(r.data["prix"]["mediane"], 250)
        lu = self.c.get("/api/fares/", {"vehicule": "woro_bassam", "depuis_lieu": "ROSIERS", "vers_lieu": "irma"}).json()
        self.assertEqual((lu["mediane"], lu["nb_signalements"]), (250, 1))
        autre = self.c.get("/api/fares/", {"vehicule": "woro_bassam", "depuis_lieu": "irma", "vers_lieu": "rosiers"}).json()
        self.assertEqual(autre["statut"], "inconnu")  # le sens compte

    def test_course_refus(self):
        self.c.force_authenticate(self.users[0])
        r = self.c.post("/api/fares/", {"vehicule": "bateau", "depuis_lieu": "a", "vers_lieu": "b", "montant_fcfa": 500}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.c.post("/api/fares/", {"vehicule": "woro_bassam", "depuis_lieu": "a", "montant_fcfa": 200}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("vers_lieu", r.data)
        r = self.c.post("/api/fares/", {"vehicule": "woro_woro_intercommunal", "depuis_lieu": "a", "vers_lieu": "b",
                                        "montant_fcfa": 250}, format="json")
        self.assertEqual(r.status_code, 400)  # 250 : seulement pour un woro-woro communal

    # F7, CA05, CA06, CA06b
    def test_signaler_puis_prix_non_confirme(self):
        self.assertEqual(self.prix()["statut"], "inconnu")
        r = self.signaler(0, 300)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["statut"], S.VALIDE)
        self.assertEqual(r.data["prix"]["statut"], "non_confirme")
        f = FareReport.objects.get()
        self.assertEqual((f.ligne_gtfs_id, f.depuis_gtfs_stop_id, f.vers_gtfs_stop_id), ("gbaka-1", "A", "B"))
        self.assertLess(abs((f.paye_le - timezone.now()).total_seconds()), 5)
        p = self.prix()
        self.assertEqual((p["statut"], p["mediane"], p["nb_signalements"]), ("non_confirme", 300, 1))

    def test_trois_contributeurs_confirment(self):
        for u, m in ((0, 200), (1, 300), (2, 400)):
            self.signaler(u, m)
        p = self.prix()
        # 250 et 350 arrondis à la centaine (0,5 vers le haut)
        self.assertEqual((p["statut"], p["mediane"], p["p25"], p["p75"]), ("confirme", 300, 300, 400))

    def test_le_meme_contributeur_ne_confirme_pas(self):
        self.ancien(0, 300, heures=5)
        self.ancien(0, 300, heures=3)
        self.signaler(0, 300)
        self.assertEqual(self.prix()["statut"], "non_confirme")

    def test_fenetre_de_60_jours(self):
        self.ancien(0, 300, jours=61)
        self.assertEqual(self.prix()["statut"], "inconnu")

    def test_tronçon_dirige(self):
        self.signaler(0, 300)
        self.assertEqual(self.prix(de="A", a="C")["statut"], "inconnu")

    # RG02
    def test_bornes(self):
        for m in (49, 5001, "abc", None):
            self.assertEqual(self.signaler(0, m).status_code, 400, m)
        self.assertEqual(self.signaler(0, 100).status_code, 201)
        self.assertEqual(self.signaler(1, 5000).status_code, 201)

    # RG05
    def test_un_par_troncon_et_par_heure(self):
        first = self.signaler(0, 300)
        self.assertEqual(self.signaler(0, 300).status_code, 429)
        self.assertEqual(self.signaler(0, 300, de="B", a="C").status_code, 201)  # autre tronçon
        self.c.delete(f"/api/fares/{first.data['id']}/")
        self.assertEqual(self.signaler(0, 300).status_code, 201)  # supprimé : ne compte plus (RG13)

    def test_trente_par_jour(self):
        for h in range(30):
            self.ancien(0, 300, heures=2 + h * 0.5, de=f"x{h}")
        self.assertEqual(self.signaler(0, 300).status_code, 429)
        self.assertEqual(self.signaler(1, 300).status_code, 201)

    # RG04, CA07, CA07b
    def test_aberrant_exclu(self):
        for u in range(3):
            self.ancien(u, 300, heures=3)
        haut = self.signaler(3, 5000)
        self.assertEqual(haut.data["statut"], S.A_VERIFIER)
        self.assertIn("en vérification", haut.data["message"])
        self.assertEqual(FareReport.objects.get(pk=haut.data["id"]).reference_fcfa, 300)
        self.assertEqual(self.signaler(4, 100).data["statut"], S.A_VERIFIER)
        self.assertEqual(self.signaler(5, 600).data["statut"], S.VALIDE)  # le double tout juste : accepté
        p = self.prix()
        self.assertEqual((p["statut"], p["mediane"], p["nb_signalements"]), ("confirme", 300, 4))

    # RG04, CA07c
    def test_aberrant_confirme_par_deux_contributeurs_valides(self):
        for u in range(3):
            self.ancien(u, 300, heures=3)
        for u in (4, 5):
            self.ancien(u, 200, heures=3, de="B", a="C")  # ont déjà un signalement valide
        self.signaler(3, 5000)
        self.signaler(4, 4500)
        self.assertEqual(self.prix()["mediane"], 300)  # un seul confirmateur : ancien prix
        self.assertEqual(self.signaler(5, 4800).status_code, 201)
        p = self.prix()
        self.assertEqual((p["statut"], p["mediane"]), ("confirme", 4800))
        # Le nouveau prix devient la référence : 5 000 est maintenant normal.
        self.assertEqual(self.signaler(6, 5000).data["statut"], S.VALIDE)

    def test_confirmateurs_sans_signalement_valide(self):
        for u in range(3):
            self.ancien(u, 300, heures=3)
        for u in (3, 4, 5):
            self.signaler(u, 5000)
        self.assertEqual(self.prix()["mediane"], 300)

    def test_confirmateur_hors_tolerance(self):
        for u in range(3):
            self.ancien(u, 300, heures=3)
        for u in (4, 5):
            self.ancien(u, 200, heures=3, de="B", a="C")
        self.signaler(3, 5000)
        self.signaler(4, 4000)  # -20 % : dans la tolérance
        self.signaler(5, 3500)  # -30 % : hors tolérance
        self.assertEqual(self.prix()["mediane"], 300)

    def test_au_dela_de_cinq_aberrants_admin(self):
        for u in range(3):
            self.ancien(u, 300, heures=3)
        for u in range(8):
            self.ancien(u, 200, heures=3, de="B", a="C")  # tous ont un signalement valide
        for u in range(3, 8):
            self.ancien(u, 5000, heures=2, statut=S.A_VERIFIER)
        self.assertEqual(self.prix()["mediane"], 5000)  # 5 aberrants : confirmation automatique
        self.ancien(0, 5000, heures=1, statut=S.A_VERIFIER)  # 6e aberrant
        self.assertEqual(self.prix()["mediane"], 300)  # l'administrateur doit trancher

    def test_en_verification_avec_reference_de_la_ligne(self):
        self.ancien(0, 300, heures=3, de="B", a="C")
        r = self.signaler(1, 5000)  # pas de prix sur A → B : référence = la ligne
        self.assertEqual(r.data["statut"], S.A_VERIFIER)
        self.assertEqual(self.prix()["statut"], "en_verification")
        self.assertIsNone(self.prix()["mediane"])

    def test_sans_aucune_reference(self):
        self.assertEqual(self.signaler(0, 5000).data["statut"], S.VALIDE)

    # RG13
    def test_suppression(self):
        r = self.signaler(0, 300)
        self.c.force_authenticate(self.users[1])
        self.assertEqual(self.c.delete(f"/api/fares/{r.data['id']}/").status_code, 404)
        self.c.force_authenticate(self.users[0])
        self.assertEqual(self.c.delete(f"/api/fares/{r.data['id']}/").status_code, 204)
        self.assertEqual(self.prix()["statut"], "inconnu")
        gele = self.ancien(0, 300, heures=1.1)
        self.c.force_authenticate(self.users[0])
        self.assertEqual(self.c.delete(f"/api/fares/{gele.pk}/").status_code, 403)

    def test_supprime_ne_confirme_pas(self):
        for u in range(3):
            self.signaler(u, 300)
        self.c.force_authenticate(self.users[2])
        self.c.delete(f"/api/fares/{FareReport.objects.get(user=self.users[2]).pk}/")
        self.assertEqual(self.prix()["statut"], "non_confirme")

    # Tronçon, heure, droits
    def test_troncon_invalide(self):
        self.assertEqual(self.signaler(0, 300, de="B", a="A").status_code, 400)  # sens inverse
        self.assertEqual(self.signaler(0, 300, ligne="w-1").status_code, 201)  # woro-woro communal : par tronçon
        self.c.force_authenticate(self.users[0])
        r = self.c.post("/api/fares/", {"ligne": 999999, "depuis": 1, "vers": 2, "montant_fcfa": 300}, format="json")
        self.assertEqual(r.status_code, 404)

    def test_voiture_6_places_prix_par_ligne(self):
        self.signaler(0, 500, ligne="v6-1", de="A", a="B")
        p = self.prix(ligne="v6-1", de="B", a="C")
        self.assertEqual((p["statut"], p["mediane"]), ("non_confirme", 500))
        f = FareReport.objects.get()
        self.assertEqual((f.depuis_gtfs_stop_id, f.vers_gtfs_stop_id), ("", ""))

    def test_heure_du_paiement(self):
        now = timezone.now()
        ok = self.signaler(0, 300, paye_le=(now - timedelta(minutes=90)).isoformat())
        self.assertEqual(ok.status_code, 201)
        for paye in [(now - timedelta(hours=3)).isoformat(), (now + timedelta(hours=1)).isoformat(),
                     "2026-12-15T10:00:00", "hier"]:
            self.assertEqual(self.signaler(1, 300, paye_le=paye).status_code, 400, paye)

    def test_signaler_demande_un_compte(self):
        self.c.force_authenticate(None)
        r = self.c.post("/api/fares/", {**self.troncon(), "montant_fcfa": 300}, format="json")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.c.get("/api/fares/mine/").status_code, 401)

    def test_identifiants_stables_entre_versions(self):
        self.signaler(0, 300)
        lignes2, stops2 = reseau(2)
        p = self.prix(stops=stops2, lignes=lignes2)
        self.assertEqual((p["statut"], p["mediane"]), ("non_confirme", 300))

    def test_mes_signalements(self):
        self.signaler(0, 300)
        gone = self.signaler(0, 200, de="B", a="C")
        self.c.delete(f"/api/fares/{gone.data['id']}/")
        self.signaler(1, 200)
        self.c.force_authenticate(self.users[0])
        mine = self.c.get("/api/fares/mine/").data["signalements"]
        self.assertEqual([m["montant_fcfa"] for m in mine], [300])
        self.assertEqual(mine[0]["libelle"], "Ligne gbaka-1 · Arrêt A → Arrêt B")


class Quantile(TestCase):
    def test_interpolation(self):
        self.assertEqual(quantile([100, 200, 300, 400], 0.25), 175)
        self.assertEqual(quantile([300], 0.75), 300)


class AffichageTests(TestCase):
    """F4 : prix sur les étapes d'itinéraire et les pages de ligne."""

    def setUp(self):
        self.lignes, self.stops = reseau(1)
        self.users = [User.objects.create(username=f"u{i}@example.com") for i in range(3)]

    def report(self, user, montant, ligne="gbaka-1", de="A", a="B", statut=S.VALIDE):
        quand = timezone.now() - timedelta(hours=1)
        FareReport.objects.create(
            user=self.users[user], ligne_gtfs_id=ligne, depuis_gtfs_stop_id=de, vers_gtfs_stop_id=a,
            type_vehicule="gbaka", version_numero=1, libelle="t", montant_fcfa=montant, paye_le=quand, cree_le=quand,
            statut=statut)

    def etape(self, ligne, de, a):
        return {"type": "vehicule", "ligne_id": self.lignes[ligne].pk,
                "montee": {"id": self.stops[de].pk}, "descente": {"id": self.stops[a].pk}}

    def test_itineraire_total_si_tous_les_prix_sont_connus(self):
        from .affichage import prix_itineraires
        for u, m in ((0, 200), (1, 300)):
            self.report(u, m)
        self.report(0, 500, ligne="v6-1", de="", a="")
        connu = {"etapes": [self.etape("gbaka-1", "A", "B"), {"type": "marche"}, self.etape("v6-1", "B", "C")]}
        inconnu = {"etapes": [self.etape("gbaka-1", "B", "C")]}
        course = {"etapes": [self.etape("gbaka-1", "A", "B"),
                             {"type": "course", "prix_fcfa": [500, 1000], "prix_a_negocier": True}]}
        woro = {"etapes": [self.etape("gbaka-1", "A", "B"),
                           {"type": "course", "prix_fcfa": [250, 250], "prix_a_negocier": False}]}
        prix_itineraires([connu, inconnu, course, woro])
        self.assertEqual(connu["etapes"][0]["prix"]["mediane"], 300)  # 250 arrondi à 300
        self.assertEqual(connu["etapes"][2]["prix"]["mediane"], 500)  # voiture 6 places : prix de la ligne
        self.assertEqual((connu["prix_total_fcfa"], connu["prix_a_partir_de"]), (800, False))
        self.assertEqual(inconnu["etapes"][0]["prix"]["statut"], "inconnu")
        self.assertIsNone(inconnu["prix_total_fcfa"])
        self.assertEqual((course["prix_total_fcfa"], course["prix_a_partir_de"]), (800, True))
        self.assertEqual((woro["prix_total_fcfa"], woro["prix_a_partir_de"]), (550, False))  # woro-woro de Bassam

    def test_aberrant_seul_en_verification(self):
        from .affichage import prix_itineraires
        self.report(0, 3000, statut=S.A_VERIFIER)
        it = {"etapes": [self.etape("gbaka-1", "A", "B")]}
        prix_itineraires([it])
        self.assertEqual(it["etapes"][0]["prix"]["statut"], "en_verification")
        self.assertIsNone(it["prix_total_fcfa"])

    def test_page_de_ligne(self):
        self.report(0, 200)
        self.report(1, 300, de="A", a="C")
        self.report(2, 300, de="A", a="C")
        p = APIClient().get(f"/api/routes/{self.lignes['gbaka-1'].pk}/").json()["prix"]
        self.assertIsNone(p["ligne"])
        self.assertEqual([(t["depuis"]["nom"], t["vers"]["nom"], t["nb_signalements"]) for t in p["troncons"]],
                         [("Arrêt A", "Arrêt C", 2), ("Arrêt A", "Arrêt B", 1)])
        self.assertEqual(p["troncons"][0]["depuis"]["id"], self.stops["A"].pk)
        v6 = APIClient().get(f"/api/routes/{self.lignes['v6-1'].pk}/").json()["prix"]
        self.assertEqual(v6["ligne"]["statut"], "inconnu")
        self.assertEqual(v6["ligne"]["indicatif_fcfa"], [800, 1200])

    def test_prix_indicatif_voiture_6_places(self):
        from .affichage import prix_itineraires
        for u, m in ((0, 200), (1, 300)):
            self.report(u, m)
        seule = {"etapes": [self.etape("v6-1", "A", "B")]}
        mixte = {"etapes": [self.etape("gbaka-1", "A", "B"), self.etape("v6-1", "B", "C")]}
        gbaka_inconnu = {"etapes": [self.etape("gbaka-1", "B", "C"), self.etape("v6-1", "A", "C")]}
        prix_itineraires([seule, mixte, gbaka_inconnu])
        self.assertEqual(seule["etapes"][0]["prix"]["indicatif_fcfa"], [800, 1200])
        self.assertIsNone(mixte["etapes"][0]["prix"]["indicatif_fcfa"])  # gbaka : pas de prix indicatif
        self.assertEqual((seule["prix_total_fcfa"], seule["prix_indicatif_fcfa"]), (None, [800, 1200]))
        self.assertEqual(mixte["prix_indicatif_fcfa"], [1100, 1500])
        self.assertIsNone(gbaka_inconnu["prix_indicatif_fcfa"])

    def test_signalement_remplace_le_prix_indicatif(self):
        from .affichage import prix_itineraires
        self.report(0, 1000, ligne="v6-1", de="", a="")
        it = {"etapes": [self.etape("v6-1", "A", "B")]}
        prix_itineraires([it])
        self.assertIsNone(it["etapes"][0]["prix"]["indicatif_fcfa"])
        self.assertEqual((it["prix_total_fcfa"], it["prix_indicatif_fcfa"]), (1000, None))

