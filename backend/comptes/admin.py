from django.contrib import admin

from .models import Contributeur


@admin.register(Contributeur)
class ContributeurAdmin(admin.ModelAdmin):
    list_display = ("pseudo", "user", "cree_le")
    search_fields = ("pseudo", "user__email")
    readonly_fields = ("licence_acceptee_le", "cree_le")
