from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from .models import Contributeur

MDP = "gbaka-yop-2026"


class ComptesTests(TestCase):
    def setUp(self):
        cache.clear()  # remet à zéro la limitation de débit entre deux tests
        self.c = APIClient()

    def inscrire(self, **extra):
        data = {"pseudo": "Melv", "email": "Melv@Example.com", "password": MDP, "accepte_licence": True, **extra}
        return self.c.post("/api/auth/register/", data, format="json")

    def test_inscription_renvoie_profil_et_jetons(self):
        r = self.inscrire()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["user"]["pseudo"], "Melv")
        self.assertEqual(r.data["user"]["email"], "melv@example.com")
        self.assertIn("access", r.data)
        self.assertIn("refresh", r.data)
        self.assertIsNotNone(Contributeur.objects.get(pseudo="Melv").licence_acceptee_le)

    def test_pseudo_unique_sans_casse(self):
        self.inscrire()
        r = self.inscrire(pseudo="MELV", email="autre@example.com")
        self.assertEqual(r.status_code, 400)
        self.assertIn("pseudo", r.data)

    def test_email_unique_sans_casse(self):
        self.inscrire()
        r = self.inscrire(pseudo="Autre", email=" MELV@example.COM ")
        self.assertEqual(r.status_code, 400)
        self.assertIn("email", r.data)

    def test_licence_obligatoire(self):
        r = self.inscrire(accepte_licence=False)
        self.assertEqual(r.status_code, 400)
        self.assertIn("accepte_licence", r.data)

    def test_pseudo_invalide(self):
        for pseudo in ["ab", "avec espace", "<script>"]:
            self.assertEqual(self.inscrire(pseudo=pseudo).status_code, 400, pseudo)

    def test_mot_de_passe_faible(self):
        for mdp in ["court", "12345678901", "password123"]:
            r = self.inscrire(password=mdp)
            self.assertEqual(r.status_code, 400, mdp)
            self.assertIn("password", r.data)
        self.assertFalse(Contributeur.objects.exists())

    def test_connexion(self):
        self.inscrire()
        ok = self.c.post("/api/auth/login/", {"email": "MELV@example.com", "password": MDP}, format="json")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data["user"]["pseudo"], "Melv")
        ko = self.c.post("/api/auth/login/", {"email": "melv@example.com", "password": "mauvais-mdp"}, format="json")
        self.assertEqual(ko.status_code, 401)
        inconnu = self.c.post("/api/auth/login/", {"email": "x@example.com", "password": MDP}, format="json")
        self.assertEqual(inconnu.status_code, 401)
        self.assertEqual(ko.data, inconnu.data)  # ne dit pas si l'email existe

    def test_moi(self):
        access = self.inscrire().data["access"]
        self.assertEqual(self.c.get("/api/auth/me/").status_code, 401)
        self.c.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        r = self.c.get("/api/auth/me/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["pseudo"], "Melv")
        self.c.credentials(HTTP_AUTHORIZATION="Bearer nimporte.quoi.ici")
        self.assertEqual(self.c.get("/api/auth/me/").status_code, 401)

    def test_rafraichir_tourne_et_revoque(self):
        refresh = self.inscrire().data["refresh"]
        r = self.c.post("/api/auth/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertNotEqual(r.data["refresh"], refresh)
        rejoue = self.c.post("/api/auth/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(rejoue.status_code, 401)
        self.assertEqual(self.c.post("/api/auth/refresh/", {}, format="json").status_code, 401)

    def test_deconnexion_revoque(self):
        refresh = self.inscrire().data["refresh"]
        self.assertEqual(self.c.post("/api/auth/logout/", {"refresh": refresh}, format="json").status_code, 204)
        self.assertEqual(self.c.post("/api/auth/refresh/", {"refresh": refresh}, format="json").status_code, 401)
        # Deuxième déconnexion : toujours 204.
        self.assertEqual(self.c.post("/api/auth/logout/", {"refresh": refresh}, format="json").status_code, 204)

    def test_compte_desactive(self):
        refresh = self.inscrire().data["refresh"]
        Contributeur.objects.get().user.__class__.objects.update(is_active=False)
        self.assertEqual(self.c.post("/api/auth/refresh/", {"refresh": refresh}, format="json").status_code, 401)
        ko = self.c.post("/api/auth/login/", {"email": "melv@example.com", "password": MDP}, format="json")
        self.assertEqual(ko.status_code, 401)

    def test_consultation_sans_compte(self):
        """RG01 : consulter ne demande jamais de compte."""
        for url in ["/api/routes/", "/api/places/resolve/?q=rosiers"]:
            self.assertNotIn(self.c.get(url).status_code, (401, 403), url)


@override_settings(BFF_SECRET="secret-de-test")
class LimitationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.c = APIClient()
        # Horloge figée : la limite est de 20/min et chaque tentative hache un mot de passe ; sur un poste chargé les
        # 21 essais dépassaient la minute, la fenêtre se vidait et le 429 attendu n'arrivait jamais.
        horloge = patch.object(SimpleRateThrottle, "timer", return_value=1_000_000.0)
        horloge.start()
        self.addCleanup(horloge.stop)

    def login(self, **headers):
        return self.c.post("/api/auth/login/", {"email": "x@example.com", "password": "x"}, format="json", **headers)

    def test_limite_par_adresse(self):
        codes = [self.login().status_code for _ in range(21)]
        self.assertEqual(codes[:20], [401] * 20)
        self.assertEqual(codes[20], 429)

    def test_bff_signe_separe_les_visiteurs(self):
        bff = {"HTTP_X_BT_BFF": "secret-de-test"}
        for _ in range(20):
            self.login(HTTP_X_BT_CLIENT_IP="1.1.1.1", **bff)
        self.assertEqual(self.login(HTTP_X_BT_CLIENT_IP="1.1.1.1", **bff).status_code, 429)
        self.assertEqual(self.login(HTTP_X_BT_CLIENT_IP="2.2.2.2", **bff).status_code, 401)

    def test_entete_sans_secret_ignore(self):
        for i in range(20):
            self.login(HTTP_X_BT_CLIENT_IP=f"9.9.9.{i}", HTTP_X_BT_BFF="faux")
        self.assertEqual(self.login(HTTP_X_BT_CLIENT_IP="8.8.8.8").status_code, 429)
