from datetime import timedelta

from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import LimiteTentatives, Utilisateur

MOT_DE_PASSE = "Portail-ENSPD-2026!"


class LimiteConnexionTests(TestCase):
    def setUp(self):
        self.url = reverse("connexion")
        for matricule, courriel in (("19C078", "a@test.local"), ("20A045", "b@test.local")):
            Utilisateur.objects.create_user(
                username=matricule, email=courriel, password=MOT_DE_PASSE, matricule=matricule
            )

    def essayer(self, identifiant, mot_de_passe=MOT_DE_PASSE):
        return self.client.post(
            self.url, {"identifiant": identifiant, "mot_de_passe": mot_de_passe}
        )

    def rater(self, identifiant, fois):
        for _ in range(fois):
            reponse = self.essayer(identifiant, "mauvais")
            self.assertContains(reponse, "Identifiant ou mot de passe incorrect.")

    def test_cinq_echecs_bloquent_meme_le_bon_mot_de_passe(self):
        self.rater("19C078", 5)
        reponse = self.essayer("19C078")
        self.assertContains(reponse, "Trop de tentatives")
        self.assertEqual(len(mail.outbox), 0)
        self.assertNotIn("otp_user_id", self.client.session)

    def test_le_message_indique_la_duree(self):
        self.rater("19C078", 5)
        self.assertContains(self.essayer("19C078"), "15 minute")

    def test_le_blocage_se_leve(self):
        self.rater("19C078", 5)
        LimiteTentatives.objects.update(bloque_jusqu_a=timezone.now() - timedelta(minutes=1))
        reponse = self.essayer("19C078")
        self.assertRedirects(reponse, reverse("saisie_code"))
        self.assertEqual(len(mail.outbox), 1)

    def test_un_succes_remet_le_compteur_a_zero(self):
        self.rater("19C078", 4)
        self.assertRedirects(self.essayer("19C078"), reverse("saisie_code"))
        self.rater("19C078", 4)
        self.assertRedirects(self.essayer("19C078"), reverse("saisie_code"))

    def test_les_comptes_sont_independants(self):
        self.rater("19C078", 5)
        self.assertRedirects(self.essayer("20A045"), reverse("saisie_code"))

    def test_le_format_de_l_identifiant_ne_contourne_pas_la_limite(self):
        self.rater("19C078", 3)
        self.rater("19c-078", 2)
        self.assertContains(self.essayer("19C078"), "Trop de tentatives")

    def test_un_identifiant_inconnu_est_limite_aussi(self):
        self.rater("INCONNU", 5)
        self.assertContains(self.essayer("INCONNU"), "Trop de tentatives")

    def test_un_identifiant_demesure_est_refuse_proprement(self):
        reponse = self.essayer("A" * 5000)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(LimiteTentatives.objects.count(), 0)