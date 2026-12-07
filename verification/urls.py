from django.urls import path

from . import views

urlpatterns = [
    path("inscriptions/", views.inscriptions_en_attente, name="inscriptions_en_attente"),
    path("inscriptions/<int:pk>/decision/", views.decision_inscription, name="decision_inscription"),
    path("inscriptions/<int:pk>/preuve/", views.preuve_inscription, name="preuve_inscription"),
]