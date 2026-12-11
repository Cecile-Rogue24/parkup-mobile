from django.urls import path

from . import views

app_name = "auto"
urlpatterns = [
    path("service-worker.js", views.service_worker, name="service_worker"),
    path("", views.plan, name="plan"),
    path("reserver/<int:place_id>/", views.reserve, name="reserve"),
    path("reserver/<int:place_id>/devis/", views.quote_view, name="quote"),
    path("paiement/<int:pk>/", views.payment, name="payment"),
    path("pass/<int:pk>/", views.pass_view, name="pass"),
    path("pass/<int:pk>/prolonger/", views.extend_view, name="extend"),
    path("pass/<int:pk>/annuler/", views.cancel_view, name="cancel"),
    path("reservations/", views.my_reservations, name="reservations"),
    path("notifications/", views.notifications, name="notifications"),
    path("profil/", views.profile, name="profile"),
]
