from django.contrib import admin

from .models import FareReport


@admin.register(FareReport)
class FareReportAdmin(admin.ModelAdmin):
    """Au-delà de 5 prix aberrants sur un tronçon en 60 jours, c'est ici que l'administrateur tranche (RG04) :
    passer un signalement « à vérifier » en « valide », ou le rejeter."""
    list_display = ("libelle", "montant_fcfa", "reference_fcfa", "statut", "paye_le", "user")
    list_filter = ("statut", "type_vehicule")
    search_fields = ("libelle", "ligne_gtfs_id")
    list_editable = ("statut",)
    readonly_fields = ("user", "ligne_gtfs_id", "depuis_gtfs_stop_id", "vers_gtfs_stop_id", "depuis_lieu", "vers_lieu", "type_vehicule",
                       "version_numero", "libelle", "montant_fcfa", "paye_le", "cree_le", "reference_fcfa")
    date_hierarchy = "paye_le"
