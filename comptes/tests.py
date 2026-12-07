from django.test import TestCase
from django.urls import reverse

from .models import Utilisateur


def creer(role, username):
    return Utilisateur.objects.create_user(
        username=username,
        email=f"{username.lower()}@test.local",
        password="MotDePasse!12345",
        role=role,
    )


class AccesParRoleTests(TestCase):
    def setUp(self):
        self.url = reverse("inscriptions_en_attente")

    def test_visiteur_redirige_vers_la_connexion(self):
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("connexion"), reponse["Location"])

    def test_etudiant_refuse(self):
        self.client.force_login(creer(Utilisateur.Role.ETUDIANT, "19C078"))
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_agent_stages_refuse(self):
        self.client.force_login(creer(Utilisateur.Role.AGENT_STAGES, "AGSTAGE"))
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_agent_scolarite_accepte(self):
        self.client.force_login(creer(Utilisateur.Role.AGENT_SCOLARITE, "AGSCOL"))
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_super_admin_accepte(self):
        self.client.force_login(creer(Utilisateur.Role.SUPER_ADMIN, "ADMIN1"))
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_un_etudiant_ne_peut_pas_valider_un_compte(self):
        cible = creer(Utilisateur.Role.ETUDIANT, "20A045")
        self.client.force_login(creer(Utilisateur.Role.ETUDIANT, "19C078"))
        reponse = self.client.post(
            reverse("decision_inscription", args=[cible.pk]), {"action": "valider"}
        )
        self.assertEqual(reponse.status_code, 403)
        cible.refresh_from_db()
        self.assertEqual(cible.statut_compte, Utilisateur.StatutCompte.EN_ATTENTE)