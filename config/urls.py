from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("verification/", include("verification.urls")),
    path("catalogue/", include("catalogue.urls")),
    path("demandes/", include("demandes.urls")),
    path("annonces/", include("annonces.urls")),    
    path("", include("comptes.urls")),
]