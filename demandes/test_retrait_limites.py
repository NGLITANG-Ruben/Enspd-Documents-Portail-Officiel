from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from comptes.models import LimiteTentatives, Utilisateur

from .models import Demande, Statut
from .tests import demande, utilisateur


class LimiteRetraitTests(TestCase):
    def setUp(self):
        self.agent = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)
        self.d = demande(utilisateur("19C078"))
        Demande.objects.filter(pk=self.d.pk).update(
            statut=Statut.PRETE_A_RETIRER, code_retrait="ABCD2345"
        )
        self.client.force_login(self.agent)
        self.url = reverse("agent_retrait")

    def chercher(self, code, confirmer=False):
        donnees = {"code": code}
        if confirmer:
            donnees["confirmer"] = "1"
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.url, donnees)

    def rater(self, fois):
        for _ in range(fois):
            self.assertContains(self.chercher("ZZZZ9999"), "Code inconnu")

    def statut(self):
        self.d.refresh_from_db()
        return self.d.statut

    def test_dix_echecs_bloquent_meme_le_bon_code(self):
        self.rater(10)
        reponse = self.chercher("ABCD2345", confirmer=True)
        self.assertContains(reponse, "Trop de codes incorrects")
        self.assertEqual(self.statut(), Statut.PRETE_A_RETIRER)

    def test_le_blocage_se_leve(self):
        self.rater(10)
        LimiteTentatives.objects.update(bloque_jusqu_a=timezone.now() - timedelta(minutes=1))
        reponse = self.chercher("ABCD2345", confirmer=True)
        self.assertRedirects(reponse, reverse("agent_liste"))
        self.assertEqual(self.statut(), Statut.RETIREE)

    def test_un_code_valide_remet_le_compteur_a_zero(self):
        self.rater(9)
        self.assertContains(self.chercher("ABCD2345"), "Confirmer la remise")
        self.rater(9)
        reponse = self.chercher("ABCD2345", confirmer=True)
        self.assertRedirects(reponse, reverse("agent_liste"))

    def test_chaque_agent_a_son_propre_compteur(self):
        self.rater(10)
        autre = utilisateur("AGSCOL2", Utilisateur.Role.AGENT_SCOLARITE)
        self.client.force_login(autre)
        self.assertContains(self.chercher("ABCD2345"), "Confirmer la remise")