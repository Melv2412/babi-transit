from django.contrib import admin
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone

from .models import CorrectionReport
from .views import PRIORITE, resume


@admin.register(CorrectionReport)
class CorrectionReportAdmin(admin.ModelAdmin):
    """File de modération (F11) : en attente d'abord, les plus confirmés en tête (RG07).
    Valider ne modifie pas encore le réseau : la correction est reportée à la main dans la liste de
    corrections de l'import, puis une nouvelle version est publiée (RG08)."""
    list_display = ("libelle", "type", "apercu", "nb_confirmations", "statut", "cree_le", "user")
    list_filter = ("statut", "type")
    search_fields = ("libelle", "ligne_gtfs_id")
    readonly_fields = ("user", "type", "ligne_gtfs_id", "arrets_gtfs_ids", "version_numero", "libelle", "position",
                       "payload", "nb_confirmations", "cree_le", "decide_le")
    fields = readonly_fields + ("statut", "note_admin")
    actions = ["valider", "rejeter"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _en_attente=Case(When(statut="en_attente", then=Value(0)), default=Value(1), output_field=IntegerField()),
            _prioritaire=Case(When(nb_confirmations__gte=PRIORITE - 1, then=Value(0)), default=Value(1),
                              output_field=IntegerField()),
        ).order_by("_en_attente", "_prioritaire", "cree_le")

    @admin.display(description="Signalement")
    def apercu(self, obj):
        return resume(obj)

    def save_model(self, request, obj, form, change):
        if "statut" in form.changed_data and obj.statut != CorrectionReport.Statut.EN_ATTENTE:
            obj.decide_le = timezone.now()
        super().save_model(request, obj, form, change)

    def _decider(self, queryset, statut):
        queryset.filter(statut=CorrectionReport.Statut.EN_ATTENTE).update(statut=statut, decide_le=timezone.now())

    @admin.action(description="Valider les signalements choisis")
    def valider(self, request, queryset):
        self._decider(queryset, CorrectionReport.Statut.VALIDE)

    @admin.action(description="Rejeter les signalements choisis")
    def rejeter(self, request, queryset):
        self._decider(queryset, CorrectionReport.Statut.REJETE)
