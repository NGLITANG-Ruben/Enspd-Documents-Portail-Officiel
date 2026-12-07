from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from comptes.models import Utilisateur

from .models import Demande, HistoriqueStatut, PieceJointe, Statut
from .tests import MEDIA_TEST, MOT_DE_PASSE, demande, donnees, fichier, utilisateur


def avec_statut(d, statut):
    Demande.objects.filter(pk=d.pk).update(statut=statut)
    d.refresh_from_db()
    return d


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class AnnulationTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.autre = utilisateur("20A045")
        self.d = demande(self.etudiant)
        self.url = reverse("annuler_demande", args=[self.d.pk])

    def statut(self):
        self.d.refresh_from_db()
        return self.d.statut

    def test_annulation_par_le_proprietaire(self):
        self.client.force_login(self.etudiant)
        with self.captureOnCommitCallbacks(execute=True):
            reponse = self.client.post(self.url)
        self.assertRedirects(reponse, reverse("demande_detail", args=[self.d.pk]))
        self.assertEqual(self.statut(), Statut.ANNULEE)
        ligne = HistoriqueStatut.objects.get()
        self.assertEqual(ligne.nouveau_statut, Statut.ANNULEE)
        self.assertEqual(ligne.auteur, self.etudiant)
        self.assertEqual(len(mail.outbox), 1)

    def test_refusee_apres_la_prise_en_charge(self):
        avec_statut(self.d, Statut.EN_VERIFICATION)
        self.client.force_login(self.etudiant)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.url)
        self.assertEqual(self.statut(), Statut.EN_VERIFICATION)
        self.assertEqual(len(mail.outbox), 0)

    def test_autre_etudiant_recoit_404(self):
        self.client.force_login(self.autre)
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.assertEqual(self.statut(), Statut.SOUMISE)

    def test_la_methode_get_est_refusee(self):
        self.client.force_login(self.etudiant)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.statut(), Statut.SOUMISE)

    def test_visiteur_redirige(self):
        reponse = self.client.post(self.url)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(self.statut(), Statut.SOUMISE)

    def test_agent_refuse(self):
        self.client.force_login(utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE))
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.assertEqual(self.statut(), Statut.SOUMISE)

    def test_nouvelle_demande_possible_apres_annulation(self):
        self.client.force_login(self.etudiant)
        self.client.post(self.url)
        demande(self.etudiant)
        self.assertEqual(Demande.objects.count(), 2)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class RedepotTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.autre = utilisateur("20A045")
        self.d = avec_statut(demande(self.etudiant), Statut.PIECES_A_CORRIGER)
        self.url = reverse("redepot_pieces", args=[self.d.pk])
        self.client.force_login(self.etudiant)

    def statut(self):
        self.d.refresh_from_db()
        return self.d.statut

    def test_page_accessible_au_proprietaire(self):
        self.assertContains(self.client.get(self.url), self.d.numero_suivi)

    def test_redepot_remet_la_demande_en_verification(self):
        with self.captureOnCommitCallbacks(execute=True):
            reponse = self.client.post(self.url, {"quitus": fichier("nouveau.pdf")})
        self.assertRedirects(reponse, reverse("demande_detail", args=[self.d.pk]))
        self.assertEqual(self.statut(), Statut.EN_VERIFICATION)
        self.assertEqual(self.d.pieces.count(), 1)
        self.assertEqual(
            HistoriqueStatut.objects.get().nouveau_statut, Statut.EN_VERIFICATION
        )
        self.assertEqual(len(mail.outbox), 1)

    def test_sans_fichier_refuse(self):
        reponse = self.client.post(self.url, {})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self.statut(), Statut.PIECES_A_CORRIGER)
        self.assertEqual(PieceJointe.objects.count(), 0)

    def test_mauvais_format_refuse(self):
        reponse = self.client.post(
            self.url, {"quitus": fichier("nouveau.docx", b"PK\x03\x04")}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self.statut(), Statut.PIECES_A_CORRIGER)

    def test_refuse_si_aucune_correction_n_est_attendue(self):
        avec_statut(self.d, Statut.EN_VERIFICATION)
        reponse = self.client.post(self.url, {"quitus": fichier("nouveau.pdf")})
        self.assertRedirects(
            reponse, reverse("demande_detail", args=[self.d.pk]), fetch_redirect_response=False
        )
        self.assertEqual(self.statut(), Statut.EN_VERIFICATION)
        self.assertEqual(PieceJointe.objects.count(), 0)

    def test_autre_etudiant_recoit_404(self):
        self.client.force_login(self.autre)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(
            self.client.post(self.url, {"quitus": fichier("x.pdf")}).status_code, 404
        )
        self.assertEqual(PieceJointe.objects.count(), 0)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class CreationEtDetailTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.agent = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)

    def detail(self, qui, d):
        self.client.force_login(qui)
        return self.client.get(reverse("demande_detail", args=[d.pk]))

    def test_creation_enregistre_l_historique_et_envoie_un_mail(self):
        self.client.force_login(self.etudiant)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("nouvelle_demande"), {**donnees(), "quitus": fichier()})
        d = Demande.objects.get()
        ligne = HistoriqueStatut.objects.get(demande=d)
        self.assertEqual(ligne.ancien_statut, "")
        self.assertEqual(ligne.nouveau_statut, Statut.SOUMISE)
        self.assertEqual(ligne.auteur, self.etudiant)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(d.numero_suivi, mail.outbox[0].subject)

    def test_le_code_de_retrait_n_est_visible_que_du_proprietaire(self):
        d = demande(self.etudiant)
        Demande.objects.filter(pk=d.pk).update(
            statut=Statut.PRETE_A_RETIRER, code_retrait="ABCD2345", lieu_retrait="Porte 12"
        )
        proprietaire = self.detail(self.etudiant, d)
        self.assertContains(proprietaire, "ABCD2345")
        self.assertContains(proprietaire, "Porte 12")
        self.assertNotContains(self.detail(self.agent, d), "ABCD2345")

    def test_l_historique_est_affiche(self):
        d = demande(self.etudiant)
        HistoriqueStatut.objects.create(
            demande=d,
            nouveau_statut=Statut.SOUMISE,
            auteur=self.etudiant,
            commentaire="Commentaire visible dans l'historique",
        )
        self.assertContains(
            self.detail(self.etudiant, d), "Commentaire visible dans l'historique"
        )

    def test_boutons_selon_le_statut(self):
        d = demande(self.etudiant)
        self.assertContains(self.detail(self.etudiant, d), "Annuler la demande")
        avec_statut(d, Statut.EN_VERIFICATION)
        self.assertNotContains(self.detail(self.etudiant, d), "Annuler la demande")
        avec_statut(d, Statut.PIECES_A_CORRIGER)
        self.assertContains(self.detail(self.etudiant, d), "Déposer une nouvelle pièce")

    def test_les_boutons_sont_absents_pour_l_agent(self):
        d = demande(self.etudiant)
        self.assertNotContains(self.detail(self.agent, d), "Annuler la demande")


class AdministrationTests(TestCase):
    def test_le_statut_n_est_plus_modifiable_dans_l_administration(self):
        racine = Utilisateur.objects.create_superuser(
            username="ROOT", email="root@test.local", password=MOT_DE_PASSE
        )
        d = demande(utilisateur("19C078"))
        self.client.force_login(racine)
        reponse = self.client.get(reverse("admin:demandes_demande_change", args=[d.pk]))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, 'name="statut"')