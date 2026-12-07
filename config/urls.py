from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("verification/", include("verification.urls")),
    path("", include("comptes.urls")),
]