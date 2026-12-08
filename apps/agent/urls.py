from django.urls import path

from . import views

app_name = "agent"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("scanner/", views.scan, name="scan"),
    path("scanner/verifier/", views.lookup, name="lookup"),
    path("scanner/ouvrir/", views.open_gate, name="open"),
    path("entree/", views.walk_in, name="walkin"),
    path("incident/", views.incident, name="incident"),
    path("historique/", views.history, name="history"),
]
