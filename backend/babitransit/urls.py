from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView

from routing import views as routing_views
from transport import api

urlpatterns = [
    path("admin/", admin.site.urls),
    path("explorer/", TemplateView.as_view(template_name="transport/explorer.html"), name="explorer"),
    path("api/versions/", api.versions),
    path("api/versions/compare/", api.compare_versions),
    path("api/corrections/", api.corrections),
    path("api/routes/", api.routes),
    path("api/routes/<int:pk>/", api.route_detail),
    path("api/routes/<slug:slug>/", api.route_detail),
    path("api/stops/", api.stops),
    path("api/stops/<int:pk>/", api.stop_detail),
    path("api/stops/<slug:slug>/", api.place_detail),
    path("api/places/resolve/", api.places_resolve),
    path("api/itineraries/", routing_views.itineraries),
]
