from django.contrib import admin, messages
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone

from transport.badges import badge

from . import moderation
from .models import CorrectionReport
from .views import PRIORITE, resume

S = CorrectionReport.Statut


@admin.register(CorrectionReport)
class CorrectionReportAdmin(admin.ModelAdmin):
    """File de modération (F11) : en attente d'abord, les plus confirmés en tête (RG07).

    1. « Valider et appliquer dans le brouillon » : copie la version publiée (une fois) et y applique les
       signalements qui se traitent seuls ; ligne modifiée et nouvelle ligne se reportent à la main dans le
       brouillon, puis « Noter comme reporté à la main ».
    2. Vérifier le brouillon, puis le publier depuis Versions (comparaison avant publication).
    """
    list_display = ("libelle", "type", "apercu", "nb_confirmations", "etat", "appliquee_dans", "cree_le", "user")
    list_filter = ("statut", "type")
    search_fields = ("libelle", "ligne_gtfs_id")
    readonly_fields = ("user", "type", "ligne_gtfs_id", "arrets_gtfs_ids", "version_numero", "libelle", "position",
                       "payload", "nb_confirmations", "cree_le", "decide_le", "appliquee_dans", "fusionne_avec")
    fields = readonly_fields + ("statut", "note_admin")
    actions = ["appliquer", "noter_a_la_main", "fusionner", "valider", "rejeter"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _en_attente=Case(When(statut="en_attente", then=Value(0)), default=Value(1), output_field=IntegerField()),
            _prioritaire=Case(When(nb_confirmations__gte=PRIORITE - 1, then=Value(0)), default=Value(1),
                              output_field=IntegerField()),
        ).order_by("_en_attente", "_prioritaire", "cree_le")

    @admin.display(description="Signalement")
    def apercu(self, obj):
        return resume(obj)

    @admin.display(description="Statut", ordering="statut")
    def etat(self, obj):
        ton = {S.EN_ATTENTE: "wait", S.VALIDE: "ok", S.REJETE: "ko"}.get(obj.statut, "off")
        return badge({S.EN_ATTENTE: "En attente", S.FUSIONNE: "Fusionné"}.get(obj.statut, obj.get_statut_display()), ton)

    def save_model(self, request, obj, form, change):
        if "statut" in form.changed_data and obj.statut != S.EN_ATTENTE:
            obj.decide_le = timezone.now()
        super().save_model(request, obj, form, change)

    def _brouillon_pret(self, request, v, remarque):
        self.message_user(request, f"{remarque}Brouillon : version {v.numero}. Vérifie-le, puis publie-le depuis "
                                   f"Versions (action « Publier »).")

    @admin.action(description="Valider et appliquer dans le brouillon")
    def appliquer(self, request, queryset):
        reports = list(moderation.a_traiter(queryset))
        if not reports:
            self.message_user(request, "Rien à appliquer : choisis des signalements en attente ou validés, "
                                       "pas encore appliqués.", level=messages.WARNING)
            return
        try:
            v, remarque, faits, refus = moderation.appliquer(reports, request.user.get_username())
        except moderation.Inapplicable as e:
            self.message_user(request, str(e), level=messages.ERROR)
            return
        if faits:
            self.message_user(request, f"{len(faits)} signalement(s) appliqué(s) dans la version {v.numero}.")
        for r, raison in refus:
            self.message_user(request, f"Non appliqué : {resume(r)} ({r.libelle}) : {raison}.",
                              level=messages.WARNING)
        self._brouillon_pret(request, v, remarque)

    @admin.action(description="Noter comme reporté à la main dans le brouillon (texte : note de l'admin)")
    def noter_a_la_main(self, request, queryset):
        reports = list(moderation.a_traiter(queryset))
        if not reports:
            self.message_user(request, "Rien à noter.", level=messages.WARNING)
            return
        try:
            v, remarque = moderation.noter_a_la_main(reports, request.user.get_username())
        except moderation.Inapplicable as e:
            self.message_user(request, str(e), level=messages.ERROR)
            return
        self.message_user(request, f"{len(reports)} signalement(s) consigné(s) dans le journal de la version {v.numero}.")
        self._brouillon_pret(request, v, remarque)

    @admin.action(description="Fusionner les doublons (garde le plus confirmé)")
    def fusionner(self, request, queryset):
        reports = list(queryset.filter(statut=S.EN_ATTENTE))
        if len(reports) < 2:
            self.message_user(request, "Choisis au moins deux signalements en attente.", level=messages.WARNING)
            return
        if len({(r.type, r.ligne_gtfs_id, tuple(r.arrets_gtfs_ids)) for r in reports}) > 1:
            self.message_user(request, "Ce ne sont pas des doublons : même type et même cible attendus.",
                              level=messages.ERROR)
            return
        garde = moderation.fusionner(reports)
        self.message_user(request, f"Gardé : n°{garde.pk}, {garde.nb_confirmations} confirmation(s).")

    def _decider(self, queryset, statut):
        queryset.filter(statut=S.EN_ATTENTE).update(statut=statut, decide_le=timezone.now())

    @admin.action(description="Valider sans appliquer")
    def valider(self, request, queryset):
        self._decider(queryset, S.VALIDE)

    @admin.action(description="Rejeter")
    def rejeter(self, request, queryset):
        self._decider(queryset, S.REJETE)
