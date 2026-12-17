from django.contrib.admin import helpers
from django.contrib.gis import admin
from django.db import transaction
from django.template.response import TemplateResponse

from . import models
from .badges import badge
from .compare import compare

admin.site.register(models.Agency)


class BrouillonSeulement:
    """Une version publiée est immuable (F11) : on ne retouche que les brouillons."""

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and not (obj and obj.version.publiee)

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and not (obj and obj.version.publiee)


@admin.register(models.DatasetVersion)
class DatasetVersionAdmin(admin.ModelAdmin):
    list_display = ("numero", "libelle", "etat", "copie_de", "cree_le")
    readonly_fields = ("numero", "sha256_source", "cree_le", "publiee", "rapport", "copie_de")
    actions = ["publier"]

    @admin.display(description="État", ordering="publiee")
    def etat(self, obj):
        if obj.publiee:
            return badge("En ligne", "ok")
        en_ligne = models.DatasetVersion.objects.filter(publiee=True).values_list("numero", flat=True).first()
        if en_ligne is None or obj.numero > en_ligne:
            return badge("Brouillon", "wait")
        return badge("Archivée", "off")

    @admin.action(description="Publier cette version (l'app l'utilise à la place de la précédente)")
    def publier(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, "Choisis une seule version à publier.", level="error")
            return
        v = queryset.get()
        if v.publiee:
            self.message_user(request, f"La version {v.numero} est déjà publiée.", level="warning")
            return
        if "confirmer" not in request.POST:
            # F11 : comparer avec la version courante avant publication.
            old = (models.DatasetVersion.objects.filter(publiee=True).first()
                   or models.DatasetVersion.objects.filter(numero__lt=v.numero).order_by("-numero").first())
            return TemplateResponse(request, "admin/transport/publier.html", {
                **self.admin_site.each_context(request), "title": f"Publier la version {v.numero} ?",
                "version": v, "ancienne": old, "diff": compare(old, v) if old else None,
                "journal": v.corrections.exclude(
                    description__in=old.corrections.values("description") if old else []).order_by("cree_le"),
                "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME, "opts": self.model._meta,
            })
        with transaction.atomic():
            models.DatasetVersion.objects.exclude(pk=v.pk).update(publiee=False)
            models.DatasetVersion.objects.filter(pk=v.pk).update(publiee=True)
        self.message_user(request, f"Version {v.numero} publiée.")


@admin.register(models.Correction)
class CorrectionAdmin(admin.ModelAdmin):
    list_display = ("description", "type", "version")
    list_filter = ("version", "type")


@admin.register(models.Stop)
class StopAdmin(BrouillonSeulement, admin.GISModelAdmin):
    list_display = ("nom", "alias", "version")
    list_filter = ("version",)
    search_fields = ("nom", "gtfs_stop_id")


@admin.register(models.Route)
class RouteAdmin(BrouillonSeulement, admin.ModelAdmin):
    list_display = ("nom", "agence", "etat", "version")
    list_filter = ("version", "statut", "agence__type")
    search_fields = ("nom",)

    @admin.display(description="Statut", ordering="statut")
    def etat(self, obj):
        return badge("Utilisable", "ok") if obj.statut == models.Route.Statut.OK else badge("À vérifier", "wait")


@admin.register(models.Repere)
class RepereAdmin(admin.GISModelAdmin):
    """Lieux connus ajoutés à la main : la recherche les propose en moins d'une minute."""
    list_display = ("nom", "categorie", "commune", "etat", "modifie_le")
    list_filter = ("actif", "categorie", "commune")
    search_fields = ("nom", "alias")
    readonly_fields = ("cree_le", "modifie_le")
    fields = ("nom", "alias", "categorie", "position", "commune", "actif", "cree_le", "modifie_le")
    # Carte centrée sur Abidjan, entre Yopougon et Grand-Bassam.
    gis_widget_kwargs = {"attrs": {"default_lat": 5.32, "default_lon": -3.98, "default_zoom": 11}}

    @admin.display(description="Recherche", ordering="actif")
    def etat(self, obj):
        return badge("Proposé", "ok") if obj.actif else badge("Retiré", "off")


@admin.register(models.SearchLog)
class SearchLogAdmin(admin.ModelAdmin):
    """Journal de recherche (F2), en lecture seule."""
    list_display = ("le", "requete", "methode", "choix")
    list_filter = ("methode",)
    search_fields = ("requete",)
    readonly_fields = ("le", "requete", "methode", "propositions", "choix")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
