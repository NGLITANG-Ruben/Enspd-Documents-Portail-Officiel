from django.test import TestCase
from django.urls import reverse

from comptes.models import Utilisateur

from .models import TypeDocument


class CatalogueTests(TestCase):
    def test_les_neuf_documents_sont_charges(self):
        self.assertEqual(TypeDocument.objects.count(), 9)

    def test_visiteur_redirige_vers_la_connexion(self):
        reponse = self.client.get(reverse("catalogue"))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("connexion"), reponse["Location"])

    def test_etudiant_voit_le_catalogue(self):
        etudiant = Utilisateur.objects.create_user(
            username="19C078", email="e@test.local", password="MotDePasse!12345"
        )
        self.client.force_login(etudiant)
        reponse = self.client.get(reverse("catalogue"))
        self.assertContains(reponse, "Relevé de notes")
        self.assertContains(reponse, "Certificat de scolarité")
        self.assertNotContains(reponse, "Indisponible")

    def test_document_indisponible_est_signale(self):
        TypeDocument.objects.filter(nom="Relevé de notes").update(disponible=False)
        etudiant = Utilisateur.objects.create_user(
            username="19C078", email="e@test.local", password="MotDePasse!12345"
        )
        self.client.force_login(etudiant)
        self.assertContains(self.client.get(reverse("catalogue")), "Indisponible")