"""Compare deux versions du jeu de données.

    python manage.py compare_versions 4 5          # de la version 4 vers la version 5
    python manage.py compare_versions 5            # de la version publiée (sinon la précédente) vers la 5
    python manage.py compare_versions 4 5 --json   # résultat complet en JSON
"""
import json

from django.core.management.base import BaseCommand, CommandError

from transport.compare import compare
from transport.models import DatasetVersion


def get(numero):
    try:
        return DatasetVersion.objects.get(numero=numero)
    except DatasetVersion.DoesNotExist:
        raise CommandError(f"version inconnue : {numero}")


class Command(BaseCommand):
    help = "Compare deux versions : arrêts, lignes et trajets ajoutés, supprimés ou modifiés."

    def add_arguments(self, parser):
        parser.add_argument("numeros", nargs="+", type=int)
        parser.add_argument("--json", action="store_true")

    def handle(self, numeros, json=False, **options):
        if len(numeros) > 2:
            raise CommandError("une ou deux versions")
        new = get(numeros[-1])
        if len(numeros) == 2:
            old = get(numeros[0])
        else:
            old = (DatasetVersion.objects.filter(publiee=True).exclude(pk=new.pk).first()
                   or DatasetVersion.objects.filter(numero__lt=new.numero).order_by("-numero").first())
            if old is None:
                raise CommandError("aucune version à laquelle comparer")
        d = compare(old, new)
        if json:
            self.stdout.write(dumps(d))
            return
        self.stdout.write(f"De la version {d['de']} vers la version {d['vers']}")
        if d["identique"]:
            self.stdout.write("Aucune différence.")
            return
        for k, n in d["resume"].items():
            if n:
                self.stdout.write(f"  {k.replace('_', ' ')} : {n}")
        for r in d["arrets"]["renommes"]:
            self.stdout.write(f"  arrêt renommé : {r['avant']} → {r['apres']}")
        for t in d["trajets"]:
            parts = []
            if t["arrets_ajoutes"]:
                parts.append(f"+{len(t['arrets_ajoutes'])} arrêts")
            if t["arrets_retires"]:
                parts.append(f"-{len(t['arrets_retires'])} arrêts")
            if t["ordre_change"]:
                parts.append("ordre changé")
            if t["temps_changes"]:
                parts.append(f"{len(t['temps_changes'])} temps changés")
            self.stdout.write(f"  {t['ligne']} → {t['direction']} : {', '.join(parts)}")


def dumps(d):
    return json.dumps(d, ensure_ascii=False, indent=2)
