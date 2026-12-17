"""Pastilles de statut des listes de l'admin (styles : transport/static/babi/admin.css)."""
from django.utils.html import format_html


def badge(texte, ton):
    """ton : ok (vert), wait (jaune, en attente), ko (rouge), off (gris, sans suite)."""
    return format_html('<span class="bt-badge bt-badge--{}">{}</span>', ton, texte)
