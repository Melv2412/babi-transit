"""Mesure la recherche de lieux (F2, cahier §8.2) : part des requêtes dont le bon lieu sort premier (top-1) ou dans
les trois premiers (top-3), et des phrases correctement découpées en départ et destination.

    python manage.py evaluer_lieux                      # jeu versionné transport/data/requetes_test.json
    python manage.py evaluer_lieux --journal            # vraies requêtes du journal (lieu choisi par l'usager)
    python manage.py evaluer_lieux --sortie rapport.md  # écrit aussi le rapport en Markdown
"""
import json
import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from transport import lieux, phrase
from transport.api import resolve_version
from transport.models import DatasetVersion, SearchLog

TEST_SET = lieux.DATA / "requetes_test.json"


class Command(BaseCommand):
    help = "Top-1 et top-3 de la recherche de lieux, et découpage des phrases."

    def add_arguments(self, parser):
        parser.add_argument("--journal", action="store_true", help="Évaluer le journal de recherche (SearchLog)")
        parser.add_argument("--reseau", type=int, help="Version du réseau (par défaut : publiée, sinon la dernière)")
        parser.add_argument("--sortie", help="Fichier Markdown où écrire le rapport")

    def handle(self, *args, **opts):
        if opts["reseau"]:
            v = DatasetVersion.objects.filter(numero=opts["reseau"]).first()
            if v is None:
                raise CommandError("version inconnue")
        else:
            v = resolve_version(type("R", (), {"query_params": {}})())
        lieux.stop_places(v)  # chargement hors chronométrage
        lieux.poi_index()

        if opts["journal"]:
            cases = [{"q": e.requete, "attendu": [e.choix["nom"]], "source": "journal"}
                     for e in SearchLog.objects.filter(methode=SearchLog.Methode.SAISIE, choix__isnull=False)
                     if e.choix.get("nom")]
            phrases = []
        else:
            data = json.loads(TEST_SET.read_text(encoding="utf-8"))
            cases, phrases = data["requetes"], data["phrases"]
        if not cases:
            raise CommandError("aucune requête à évaluer")

        lines, top1, top3, durations = [], 0, 0, []
        for c in cases:
            t0 = time.perf_counter()
            found, auto = lieux.resolve(v, c["q"], None, 3)
            durations.append(time.perf_counter() - t0)
            wanted = {lieux.normalize(n) for n in c["attendu"]}
            ranks = [i for i, p in enumerate(found) if lieux.normalize(p["nom"]) in wanted
                     and (not c.get("commune") or p["commune"] == c["commune"])]
            rank = ranks[0] + 1 if ranks else None
            top1 += rank == 1
            top3 += rank is not None
            shown = " ; ".join(f"{p['nom']} ({p['commune'] or '?'})" for p in found) or "aucun lieu"
            lines.append(f"| {c['q']} | {rank or '—'} | {'oui' if auto else ''} | {shown} |")

        ok_phrases, phrase_lines = 0, []
        for p in phrases:
            got = phrase.split_regex(p["q"])
            want = None if p["destination"] is None else (p["depart"], p["destination"])
            norm = (lambda pair: pair and tuple(lieux.normalize(x) if x else None for x in pair))
            ok = norm(got) == norm(want)
            ok_phrases += ok
            phrase_lines.append(f"| {p['q']} | {'oui' if ok else 'NON'} | {got[0] if got else '—'} | "
                                f"{got[1] if got else '—'} |")

        n = len(cases)
        durations.sort()
        report = [
            f"# Évaluation de la recherche de lieux ({'journal' if opts['journal'] else 'jeu de test'})",
            "",
            f"Version du réseau : {v.numero}. Requêtes : {n}.",
            "",
            f"- **Top-1 : {top1}/{n} ({100 * top1 / n:.0f} %)**",
            f"- **Top-3 : {top3}/{n} ({100 * top3 / n:.0f} %)**",
            f"- Durée d'une recherche (médiane / la plus longue) : {1000 * durations[n // 2]:.0f} ms / "
            f"{1000 * durations[-1]:.0f} ms",
        ]
        if phrases:
            report.append(f"- Phrases découpées sans le modèle de langage : {ok_phrases}/{len(phrases)}")
        report += ["", "| Requête | Rang du bon lieu | Choisi d'office | Trois premiers proposés |", "|---|---|---|---|",
                   *lines]
        if phrases:
            report += ["", "| Phrase | Correcte | Départ | Destination |", "|---|---|---|---|", *phrase_lines]
        text = "\n".join(report) + "\n"
        if opts["sortie"]:
            Path(opts["sortie"]).write_text(text, encoding="utf-8")
        self.stdout.write(text)
