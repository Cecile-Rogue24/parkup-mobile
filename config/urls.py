from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("", include("apps.core.urls")),
    path("compte/", include("apps.accounts.urls")),
    path("app/", include("apps.automobiliste.urls")),
    path("agent/", include("apps.agent.urls")),
    path("exploitant/", include("apps.exploitant.urls")),
    path("admin/", admin.site.urls),  # Super Admin
]
