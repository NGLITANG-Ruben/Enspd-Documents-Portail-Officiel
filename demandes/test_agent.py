from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from comptes.models import Utilisateur

from .models import Demande, HistoriqueStatut, Periode, Statut
from .test_agent_regles import vieillir
from .test_parcours import avec_statut
from .tests import MEDIA_TEST, demande, donnees, fichier, utilisateur


class AccesTableauTests(TestCase):
    def test_visiteur_redirige_vers_la_connexion(self):
        reponse = self.client.get(reverse("agent_liste"))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("connexion"), reponse["Location"])

    def test_acces_par_role(self):
        attendu = {
            Utilisateur.Role.ETUDIANT: 403,
            Utilisateur.Role.AGENT_AFFAIRES: 403,
            Utilisateur.Role.AGENT_SCOLARITE: 200,
            Utilisateur.Role.AGENT_STAGES: 200,
            Utilisateur.Role.SUPER_ADMIN: 200,
        }
        for role, code in attendu.items():
            with self.subTest(role=role.value):
                self.client.force_login(utilisateur(f"U_{role.value}", role))
                self.assertEqual(self.client.get(reverse("agent_liste")).status_code, code)

    def test_le_lien_apparait_sur_l_espace_des_agents_seulement(self):
        self.client.force_login(utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE))
        self.assertContains(self.client.get(reverse("espace")), "Demandes à traiter")
        self.client.force_login(utilisateur("E1"))
        self.assertNotContains(self.client.get(reverse("espace")), "Demandes à traiter")


class TableauTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        Utilisateur.objects.filter(pk=self.etudiant.pk).update(
            matricule="19C078", first_name="Ruben", last_name="Nglitang"
        )
        self.agent = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)
        self.client.force_login(self.agent)
        self.n = 0

    def creer(self, statut=Statut.SOUMISE, etudiant=None):
        self.n += 1
        d = demande(etudiant or self.etudiant, annee=f"20{self.n:02d}-20{self.n + 1:02d}")
        return avec_statut(d, statut)

    def reponse(self, **params):
        return self.client.get(reverse("agent_liste"), params)

    def numeros(self, **params):
        return {d.numero_suivi for d in self.reponse(**params).context["lignes"]}

    def test_filtre_par_statut(self):
        a = self.creer(Statut.SOUMISE)
        b = self.creer(Statut.EN_VERIFICATION)
        self.assertEqual(self.numeros(), {a.numero_suivi, b.numero_suivi})
        self.assertEqual(self.numeros(statut="en_verification"), {b.numero_suivi})

    def test_statut_inconnu_ignore(self):
        a = self.creer()
        self.assertEqual(self.numeros(statut="nimportequoi"), {a.numero_suivi})

    def test_recherche_par_nom_matricule_et_numero(self):
        a = self.creer()
        autre = utilisateur("20A045")
        Utilisateur.objects.filter(pk=autre.pk).update(
            matricule="20A045", first_name="Jean", last_name="Mballa"
        )
        b = self.creer(etudiant=autre)
        self.assertEqual(self.numeros(q="nglitang"), {a.numero_suivi})
        self.assertEqual(self.numeros(q="20a045"), {b.numero_suivi})
        self.assertEqual(self.numeros(q=b.numero_suivi), {b.numero_suivi})
        self.assertEqual(self.numeros(q="introuvable"), set())

    def test_ne_montre_que_les_demandes_du_service(self):
        a = self.creer()
        lettre = demande(
            self.etudiant, "Lettre de recommandation", periode=Periode.SUR_DEMANDE
        )
        self.assertEqual(self.numeros(), {a.numero_suivi})
        self.client.force_login(utilisateur("ADMIN1", Utilisateur.Role.SUPER_ADMIN))
        self.assertEqual(self.numeros(), {a.numero_suivi, lettre.numero_suivi})

    def test_filtre_et_badge_en_retard(self):
        vieille = self.creer(Statut.SOUMISE)
        vieillir(vieille, 10)
        recente = self.creer(Statut.SOUMISE)
        self.assertEqual(self.numeros(statut="en_retard"), {vieille.numero_suivi})
        self.assertEqual(
            self.numeros(), {vieille.numero_suivi, recente.numero_suivi}
        )
        self.assertContains(self.reponse(), "text-bg-warning")

    def test_pas_de_badge_sans_retard(self):
        self.creer(Statut.SOUMISE)
        self.assertNotContains(self.reponse(), "text-bg-warning")

    def test_compteurs(self):
        self.creer(Statut.SOUMISE)
        self.creer(Statut.SOUMISE)
        self.creer(Statut.EN_VERIFICATION)
        self.creer(Statut.EN_ATTENTE_SIGNATURE)
        self.creer(Statut.RETIREE)
        vieille = self.creer(Statut.SOUMISE)
        vieillir(vieille, 12)
        self.assertEqual(
            self.reponse().context["compteurs"],
            {"soumises": 3, "en_verification": 1, "a_signer": 1, "en_retard": 1},
        )

    def test_pagination(self):
        for _ in range(25):
            self.creer()
        premiere = self.reponse()
        self.assertEqual(len(premiere.context["lignes"]), 20)
        self.assertEqual(len(self.reponse(page=2).context["lignes"]), 5)
        self.assertContains(premiere, "Suivante")