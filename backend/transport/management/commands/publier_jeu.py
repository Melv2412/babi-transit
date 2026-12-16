"""Publication ouverte du jeu de données (F13) : écrit le jeu d'une version dans un dossier.

    manage.py publier_jeu --sortie /app/publication [--reseau 7]
"""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from routing.loader import current_version
from transport import publication
from transport.models import DatasetVersion


class Command(BaseCommand):
    help = "Écrit le jeu de données publié (GTFS corrigé, prix, attentes, corrections, README) dans un dossier."

    def add_arguments(self, parser):
        parser.add_argument("--sortie", required=True, help="Dossier de sortie (créé s'il manque).")
        parser.add_argument("--reseau", type=int, help="Numéro de version ; par défaut la version publiée.")

    def handle(self, sortie, reseau=None, **options):
        version = DatasetVersion.objects.filter(numero=reseau).first() if reseau else current_version()
        if version is None:
            raise CommandError("version introuvable")
        files = publication.fichiers(version)
        root = Path(sortie)
        for path, text in files.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="")
        (root / "babi-transit-gtfs.zip").write_bytes(publication.gtfs_zip(files))
        self.stdout.write(f"v{version.numero} : {len(files)} fichiers et babi-transit-gtfs.zip dans {root}")
