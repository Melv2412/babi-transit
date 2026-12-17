from django.conf import settings
from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView

from comptes import views as comptes
from corrections import views as corrections
from prix import views as prix
from routing import views as routing_views
from temps import views as temps
from transport import api

admin.site.site_header = "Babi Transit"
admin.site.site_title = "Admin Babi Transit"
admin.site.index_title = "Tableau de bord"
admin.site.site_url = settings.SITE_PUBLIC_URL

urlpatterns = [
    path("admin/", admin.site.urls),
    path("explorer/", TemplateView.as_view(template_name="transport/explorer.html"), name="explorer"),
    path("api/versions/", api.versions),
    path("api/versions/compare/", api.compare_versions),
    path("api/corrections/", corrections.corrections),
    path("api/corrections/open/", corrections.open_corrections),
    path("api/corrections/mine/", corrections.my_corrections),
    path("api/corrections/<int:pk>/confirm/", corrections.confirm),
    path("api/routes/", api.routes),
    path("api/routes/<int:pk>/", api.route_detail),
    path("api/routes/<slug:slug>/", api.route_detail),
    path("api/stops/", api.stops),
    path("api/stops/<int:pk>/", api.stop_detail),
    path("api/stops/<slug:slug>/", api.place_detail),
    path("api/places/resolve/", api.places_resolve),
    path("api/query/parse/", api.query_parse),
    path("api/query/log/", api.query_log),
    path("api/export/gtfs/", api.export_dataset),
    path("api/itineraries/", routing_views.itineraries),
    path("api/auth/register/", comptes.Inscription.as_view()),
    path("api/auth/login/", comptes.Connexion.as_view()),
    path("api/auth/refresh/", comptes.Rafraichir.as_view()),
    path("api/auth/logout/", comptes.Deconnexion.as_view()),
    path("api/auth/me/", comptes.Moi.as_view()),
    path("api/fares/", prix.fares),
    path("api/fares/mine/", prix.my_fares),
    path("api/fares/<int:pk>/", prix.fare_detail),
    path("api/waits/", temps.waits),
    path("api/waits/<int:pk>/", temps.wait_detail),
    path("api/durations/", temps.durations),
    path("api/durations/<int:pk>/", temps.duration_detail),
]
