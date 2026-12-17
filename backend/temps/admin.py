from django.contrib import admin

from .models import DurationReport, WaitReport


class SignalementAdmin(admin.ModelAdmin):
    """Pas de modération à l'envoi : l'administrateur rejette ici un signalement manifestement faux."""
    list_filter = ("statut", "tranche")
    search_fields = ("libelle", "ligne_gtfs_id")
    list_editable = ("statut",)


@admin.register(WaitReport)
class WaitReportAdmin(SignalementAdmin):
    list_display = ("libelle", "attente_min", "tranche", "statut", "signale_le", "user")
    readonly_fields = ("user", "ligne_gtfs_id", "arret_gtfs_stop_id", "direction", "version_numero", "libelle",
                       "attente_min", "tranche", "signale_le")
    date_hierarchy = "signale_le"


@admin.register(DurationReport)
class DurationReportAdmin(SignalementAdmin):
    list_display = ("libelle", "duree_s", "tranche", "statut", "monte_le", "user")
    readonly_fields = ("user", "ligne_gtfs_id", "depuis_gtfs_stop_id", "vers_gtfs_stop_id", "direction",
                       "version_numero", "libelle", "monte_le", "arrive_le", "duree_s", "duree_gtfs_s", "tranche",
                       "cree_le")
    date_hierarchy = "monte_le"
