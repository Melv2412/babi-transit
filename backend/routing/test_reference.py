"""Trajets de référence sur le vrai réseau : à chaque `manage.py test`, le moteur est vérifié sur le GTFS 2023
corrigé (même recette que la version publiée) contre ce que le terrain attend (routing/reference/trajets.json).

Une modification du moteur ou des corrections du GTFS qui casse un trajet connu fait échouer la suite.
Le test est sauté si les données brutes ne sont pas montées (/data, voir docker-compose.yml).
"""
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase, tag

from transport.models import DatasetVersion

GTFS = Path("/data/raw/gtfs-2023/extracted")
CORRECTIONS = Path(settings.BASE_DIR) / "transport" / "corrections" / "gtfs-2023.json"


@tag("reference")
class TrajetsDeReference(TestCase):
    @classmethod
    def setUpTestData(cls):
        if not GTFS.is_dir():
            cls.version = None
            return
        call_command("import_gtfs", str(GTFS), "--libelle", "GTFS 2023 corrigé (test)",
                     "--corrections", str(CORRECTIONS), stdout=StringIO())
        cls.version = DatasetVersion.objects.get()

    def test_trajets_conformes(self):
        if self.version is None:
            self.skipTest(f"GTFS absent : {GTFS}")
        out = StringIO()
        try:
            call_command("check_reference_trips", "--jeu", str(self.version.numero), "--strict", stdout=out)
        except SystemExit:
            self.fail("Trajets de référence non conformes :\n" + out.getvalue())
        self.assertIn("conforme(s)", out.getvalue())
