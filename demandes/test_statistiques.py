from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from comptes.models import Utilisateur

from .models import Demande, HistoriqueStatut, Periode, Statut
from .statistiques import calculer
from .test_agent_regles import vieillir
from .test_parcours import avec_statut
from .tests import demande, utilisateur


class CalculTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")

    def test_base_vide(self):
        s = calculer()
        self.assertEqual((s["total"], s["en_cours"], s["en_retard"]), (0, 0, 0))
        self.assertIsNone(s["delai_moyen_jours"])
        self.assertTrue(all(ligne["nombre"] == 0 for ligne in s["statuts"]))
        self.assertEqual(len(s["statuts"]), len(Statut.choices))
        self.assertEqual(len(s["documents"]), 9)

    def donnees(self):
        d1 = demande(self.etudiant, annee="2021-2022")
        vieillir(d1, 10)
        d2 = avec_statut(demande(self.etudiant, annee="2022-2023"), Statut.EN_VERIFICATION)
        d3 = demande(
            self.etudiant, "Lettre de recommandation", periode=Periode.SUR_DEMANDE
        )
        d4 = avec_statut(demande(self.etudiant, annee="2023-2024"), Statut.RETIREE)
        Demande.objects.filter(pk=d4.pk).update(
            date_creation=timezone.now() - timedelta(days=40)
        )
        return d1, d2, d3, d4

    def test_comptages_globaux(self):
        self.donnees()
        s = calculer()
        self.assertEqual(s["total"], 4)
        self.assertEqual(s["en_cours"], 3)
        self.assertEqual(s["en_retard"], 1)
        self.assertEqual(s["derniers_30_jours"], 3)

    def test_comptages_par_statut(self):
        self.donnees()
        par_statut = {ligne["libelle"]: ligne["nombre"] for ligne in calculer()["statuts"]}
        self.assertEqual(par_statut["Soumise"], 2)
        self.assertEqual(par_statut["En vérification"], 1)
        self.assertEqual(par_statut["Retirée"], 1)
        self.assertEqual(par_statut["Rejetée"], 0)

    def test_comptages_par_service(self):
        self.donnees()
        services = {ligne["libelle"]: ligne for ligne in calculer()["services"]}
        self.assertEqual(
            (services["Scolarité"]["total"], services["Scolarité"]["en_cours"],
             services["Scolarité"]["en_retard"]),
            (3, 2, 1),
        )
        self.assertEqual(
            (services["Stages"]["total"], services["Stages"]["en_cours"],
             services["Stages"]["en_retard"]),
            (1, 1, 0),
        )

    def test_comptages_par_document(self):
        self.donnees()
        documents = calculer()["documents"]
        self.assertEqual(documents[0], {"nom": "Relevé de notes", "nombre": 3})
        self.assertEqual(documents[1], {"nom": "Lettre de recommandation", "nombre": 1})
        self.assertEqual(sum(ligne["nombre"] for ligne in documents), 4)

    def test_comptes_a_valider(self):
        en_attente = utilisateur("21B112", valide=False)
        Utilisateur.objects.filter(pk=en_attente.pk).update(email_verifie=True)
        utilisateur("22A031", valide=False)  # e-mail non vérifié : pas encore à contrôler
        self.assertEqual(calculer()["comptes_a_valider"], 1)

    def test_delai_moyen_jusqu_a_la_mise_a_disposition(self):
        base = timezone.now() - timedelta(days=30)
        for jours, annee in ((4, "2021-2022"), (2, "2022-2023")):
            d = demande(self.etudiant, annee=annee)
            Demande.objects.filter(pk=d.pk).update(
                date_creation=base, statut=Statut.PRETE_A_RETIRER
            )
            ligne = HistoriqueStatut.objects.create(
                demande=d, nouveau_statut=Statut.PRETE_A_RETIRER
            )
            HistoriqueStatut.objects.filter(pk=ligne.pk).update(
                date=base + timedelta(days=jours)
            )
        self.assertEqual(calculer()["delai_moyen_jours"], 3.0)


class VueTests(TestCase):
    def setUp(self):
        self.url = reverse("statistiques")

    def test_visiteur_redirige(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_seul_le_super_admin_y_accede(self):
        R = Utilisateur.Role
        for role, code in (
            (R.ETUDIANT, 403), (R.AGENT_SCOLARITE, 403), (R.AGENT_STAGES, 403),
            (R.AGENT_AFFAIRES, 403), (R.SUPER_ADMIN, 200),
        ):
            with self.subTest(role=role.value):
                self.client.force_login(utilisateur(f"U_{role.value}", role))
                self.assertEqual(self.client.get(self.url).status_code, code)

    def test_la_page_affiche_les_chiffres(self):
        demande(utilisateur("19C078"))
        self.client.force_login(utilisateur("ADMIN1", Utilisateur.Role.SUPER_ADMIN))
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.context["s"]["total"], 1)
        self.assertContains(reponse, "Relevé de notes")
        self.assertContains(reponse, "Scolarité")

    def test_le_lien_apparait_sur_l_espace_du_super_admin_seulement(self):
        self.client.force_login(utilisateur("ADMIN1", Utilisateur.Role.SUPER_ADMIN))
        self.assertContains(self.client.get(reverse("espace")), self.url)
        self.client.force_login(utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE))
        self.assertNotContains(self.client.get(reverse("espace")), self.url)