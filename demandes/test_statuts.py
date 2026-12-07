from unittest import mock

from django.core import mail
from django.test import TestCase

from .models import Demande, HistoriqueStatut, Statut
from .notifications import construire
from .services import ALPHABET_CODE, TRANSITIONS, TransitionInterdite, changer_statut
from .tests import demande, utilisateur
from comptes.models import Utilisateur


def avec_statut(d, statut):
    Demande.objects.filter(pk=d.pk).update(statut=statut)
    d.refresh_from_db()
    return d


class BaseTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.agent = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)

    def nouvelle(self, statut=Statut.SOUMISE):
        Demande.objects.all().delete()
        return avec_statut(demande(self.etudiant), statut)

    def changer(self, d, statut, commentaire="Commentaire", **kw):
        with self.captureOnCommitCallbacks(execute=True):
            return changer_statut(d, statut, self.agent, commentaire, **kw)


class TransitionsTests(BaseTests):
    def test_toutes_les_transitions_autorisees_fonctionnent(self):
        for ancien, cibles in TRANSITIONS.items():
            for cible in cibles:
                with self.subTest(ancien=ancien, cible=cible):
                    resultat = self.changer(self.nouvelle(ancien), cible)
                    self.assertEqual(resultat.statut, cible)

    def test_toutes_les_autres_transitions_sont_refusees(self):
        for ancien in Statut:
            for cible in Statut:
                if cible in TRANSITIONS.get(ancien, ()):
                    continue
                with self.subTest(ancien=ancien, cible=cible):
                    d = self.nouvelle(ancien)
                    with self.assertRaises(TransitionInterdite):
                        self.changer(d, cible)
                    d.refresh_from_db()
                    self.assertEqual(d.statut, ancien)
                    self.assertEqual(HistoriqueStatut.objects.count(), 0)
                    self.assertEqual(len(mail.outbox), 0)

    def test_les_statuts_finaux_sont_definitifs(self):
        for final in (Statut.RETIREE, Statut.REJETEE, Statut.ANNULEE):
            self.assertNotIn(final, TRANSITIONS)

    def test_motif_obligatoire_pour_rejeter(self):
        d = self.nouvelle(Statut.EN_VERIFICATION)
        with self.assertRaises(TransitionInterdite):
            self.changer(d, Statut.REJETEE, "   ")
        resultat = self.changer(d, Statut.REJETEE, "Document introuvable")
        self.assertEqual(resultat.motif_rejet, "Document introuvable")

    def test_code_et_lieu_generes_a_la_mise_a_disposition(self):
        d = self.nouvelle(Statut.EN_ATTENTE_SIGNATURE)
        resultat = self.changer(d, Statut.PRETE_A_RETIRER)
        self.assertEqual(len(resultat.code_retrait), 8)
        self.assertTrue(set(resultat.code_retrait) <= set(ALPHABET_CODE))
        self.assertEqual(resultat.lieu_retrait, "Service scolarité")

    def test_lieu_choisi_par_l_agent(self):
        d = self.nouvelle(Statut.EN_ATTENTE_SIGNATURE)
        resultat = self.changer(d, Statut.PRETE_A_RETIRER, lieu="Porte 12")
        self.assertEqual(resultat.lieu_retrait, "Porte 12")

    def test_historique_enregistre(self):
        d = self.nouvelle(Statut.SOUMISE)
        self.changer(d, Statut.EN_VERIFICATION, "Prise en charge")
        ligne = HistoriqueStatut.objects.get()
        self.assertEqual(ligne.ancien_statut, Statut.SOUMISE)
        self.assertEqual(ligne.nouveau_statut, Statut.EN_VERIFICATION)
        self.assertEqual(ligne.auteur, self.agent)
        self.assertEqual(ligne.commentaire, "Prise en charge")


class NotificationsTests(BaseTests):
    def test_un_mail_par_changement(self):
        d = self.nouvelle(Statut.SOUMISE)
        self.changer(d, Statut.EN_VERIFICATION, "")
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.etudiant.email])
        self.assertIn(d.numero_suivi, message.subject)

    def test_mail_de_mise_a_disposition_contient_code_et_lieu(self):
        d = self.nouvelle(Statut.EN_ATTENTE_SIGNATURE)
        resultat = self.changer(d, Statut.PRETE_A_RETIRER, "", lieu="Porte 12")
        corps = mail.outbox[0].body
        self.assertIn(resultat.code_retrait, corps)
        self.assertIn("Porte 12", corps)

    def test_mail_de_rejet_contient_le_motif(self):
        d = self.nouvelle(Statut.EN_VERIFICATION)
        self.changer(d, Statut.REJETEE, "Document introuvable")
        self.assertIn("Document introuvable", mail.outbox[0].body)

    def test_mail_de_correction_contient_la_precision_de_l_agent(self):
        d = self.nouvelle(Statut.EN_VERIFICATION)
        self.changer(d, Statut.PIECES_A_CORRIGER, "Quitus illisible")
        self.assertIn("Quitus illisible", mail.outbox[0].body)

    def test_chaque_statut_a_un_message(self):
        d = self.nouvelle(Statut.SOUMISE)
        d = Demande.objects.select_related("type_document", "etudiant").get(pk=d.pk)
        for statut in Statut:
            with self.subTest(statut=statut):
                d.statut = statut
                sujet, corps = construire(d)
                self.assertIn(d.numero_suivi, sujet)
                self.assertIn(d.numero_suivi, corps)

    def test_une_panne_d_envoi_ne_bloque_pas_le_changement(self):
        d = self.nouvelle(Statut.SOUMISE)
        with mock.patch("demandes.notifications.send_mail", side_effect=OSError("smtp")):
            with self.assertLogs("demandes.notifications", level="ERROR"):
                resultat = self.changer(d, Statut.EN_VERIFICATION, "")
        self.assertEqual(resultat.statut, Statut.EN_VERIFICATION)
        self.assertEqual(HistoriqueStatut.objects.count(), 1)