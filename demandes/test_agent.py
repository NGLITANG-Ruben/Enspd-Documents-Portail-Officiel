from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

import warnings

from django.core.paginator import UnorderedObjectListWarning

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

    def test_les_plus_recentes_d_abord(self):
        ancienne = self.creer()
        recente = self.creer()
        ordre = [d.numero_suivi for d in self.reponse().context["lignes"]]
        self.assertEqual(ordre, [recente.numero_suivi, ancienne.numero_suivi])

    def test_pagination_sans_avertissement_d_ordre(self):
        self.creer()
        with warnings.catch_warnings():
            warnings.simplefilter("error", UnorderedObjectListWarning)
            self.assertEqual(self.reponse().status_code, 200)

class ActionsTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.agent = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)
        self.d = demande(self.etudiant)

    def agir(self, action, qui=None, suivre=False, **post):
        self.client.force_login(qui or self.agent)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                reverse("agent_action", args=[self.d.pk]),
                {"action": action, **post},
                follow=suivre,
            )

    def statut(self):
        self.d.refresh_from_db()
        return self.d.statut

    def test_parcours_jusqu_a_la_mise_a_disposition(self):
        self.agir("prendre_en_charge")
        self.assertEqual(self.statut(), Statut.EN_VERIFICATION)
        self.agir("valider_pieces")
        self.assertEqual(self.statut(), Statut.EN_ATTENTE_SIGNATURE)
        self.agir("mettre_a_disposition", lieu="Porte 12")
        self.assertEqual(self.statut(), Statut.PRETE_A_RETIRER)
        self.assertEqual(len(self.d.code_retrait), 8)
        self.assertEqual(self.d.lieu_retrait, "Porte 12")
        self.assertEqual(HistoriqueStatut.objects.filter(demande=self.d).count(), 3)
        self.assertEqual(len(mail.outbox), 3)

    def test_correction_exige_un_commentaire(self):
        avec_statut(self.d, Statut.EN_VERIFICATION)
        reponse = self.agir("demander_correction", suivre=True, commentaire="  ")
        self.assertContains(reponse, "obligatoire")
        self.assertEqual(self.statut(), Statut.EN_VERIFICATION)
        self.assertEqual(len(mail.outbox), 0)
        self.agir("demander_correction", commentaire="Quitus illisible")
        self.assertEqual(self.statut(), Statut.PIECES_A_CORRIGER)
        self.assertIn("Quitus illisible", mail.outbox[0].body)

    def test_rejet_exige_un_motif(self):
        avec_statut(self.d, Statut.EN_VERIFICATION)
        self.agir("rejeter")
        self.assertEqual(self.statut(), Statut.EN_VERIFICATION)
        self.agir("rejeter", commentaire="Document introuvable")
        self.assertEqual(self.statut(), Statut.REJETEE)
        self.assertEqual(self.d.motif_rejet, "Document introuvable")

    def test_action_devenue_impossible(self):
        reponse = self.agir("valider_pieces", suivre=True)
        self.assertContains(reponse, "plus possible")
        self.assertEqual(self.statut(), Statut.SOUMISE)
        self.assertEqual(HistoriqueStatut.objects.count(), 0)

    def test_l_agent_ne_peut_pas_utiliser_les_actions_de_l_etudiant(self):
        avec_statut(self.d, Statut.PIECES_A_CORRIGER)
        self.agir("prendre_en_charge")
        self.assertEqual(self.statut(), Statut.PIECES_A_CORRIGER)

    def test_action_inconnue(self):
        self.assertEqual(self.agir("supprimer").status_code, 400)
        self.assertEqual(self.statut(), Statut.SOUMISE)

    def test_la_methode_get_est_refusee(self):
        self.client.force_login(self.agent)
        reponse = self.client.get(reverse("agent_action", args=[self.d.pk]))
        self.assertEqual(reponse.status_code, 405)

    def test_visiteur_redirige(self):
        reponse = self.client.post(
            reverse("agent_action", args=[self.d.pk]), {"action": "prendre_en_charge"}
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(self.statut(), Statut.SOUMISE)

    def test_etudiant_et_agent_affaires_refuses(self):
        for role, nom in (
            (Utilisateur.Role.ETUDIANT, "E1"),
            (Utilisateur.Role.AGENT_AFFAIRES, "AGAFF"),
        ):
            with self.subTest(role=role):
                reponse = self.agir("prendre_en_charge", qui=utilisateur(nom, role))
                self.assertEqual(reponse.status_code, 403)
                self.assertEqual(self.statut(), Statut.SOUMISE)

    def test_proprietaire_ne_peut_pas_traiter_sa_propre_demande(self):
        reponse = self.agir("prendre_en_charge", qui=self.etudiant)
        self.assertEqual(reponse.status_code, 403)
        self.assertEqual(self.statut(), Statut.SOUMISE)

    def test_agent_d_un_autre_service_recoit_404(self):
        agent_stages = utilisateur("AGSTAGE", Utilisateur.Role.AGENT_STAGES)
        reponse = self.agir("prendre_en_charge", qui=agent_stages)
        self.assertEqual(reponse.status_code, 404)
        self.assertEqual(self.statut(), Statut.SOUMISE)

    def test_le_super_admin_peut_traiter(self):
        self.agir("prendre_en_charge", qui=utilisateur("ADMIN1", Utilisateur.Role.SUPER_ADMIN))
        self.assertEqual(self.statut(), Statut.EN_VERIFICATION)


class PanneauAgentTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.agent = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)
        self.d = demande(self.etudiant)

    def page(self, qui):
        self.client.force_login(qui)
        return self.client.get(reverse("demande_detail", args=[self.d.pk]))

    def test_boutons_de_l_agent_selon_le_statut(self):
        self.assertContains(self.page(self.agent), "Prendre en charge")
        self.assertNotContains(self.page(self.agent), "Valider les pièces")
        avec_statut(self.d, Statut.EN_VERIFICATION)
        self.assertContains(self.page(self.agent), "Valider les pièces")
        self.assertNotContains(self.page(self.agent), 'name="lieu"')
        avec_statut(self.d, Statut.EN_ATTENTE_SIGNATURE)
        self.assertContains(self.page(self.agent), 'name="lieu"')

    def test_aucun_bouton_sur_une_demande_terminee(self):
        avec_statut(self.d, Statut.RETIREE)
        self.assertNotContains(self.page(self.agent), "Traitement")

    def test_l_etudiant_ne_voit_pas_le_panneau(self):
        reponse = self.page(self.etudiant)
        self.assertNotContains(reponse, "Prendre en charge")
        self.assertNotContains(reponse, "Traitement")


class RetraitTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        Utilisateur.objects.filter(pk=self.etudiant.pk).update(
            matricule="19C078", first_name="Ruben", last_name="Nglitang"
        )
        self.agent = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)
        self.d = demande(self.etudiant)
        Demande.objects.filter(pk=self.d.pk).update(
            statut=Statut.PRETE_A_RETIRER, code_retrait="ABCD2345"
        )
        self.client.force_login(self.agent)
        self.url = reverse("agent_retrait")

    def statut(self):
        self.d.refresh_from_db()
        return self.d.statut

    def chercher(self, code, confirmer=False):
        donnees_post = {"code": code}
        if confirmer:
            donnees_post["confirmer"] = "1"
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.url, donnees_post)

    def test_page_accessible(self):
        self.assertContains(self.client.get(self.url), "Code de retrait")

    def test_la_recherche_affiche_la_demande_sans_la_modifier(self):
        reponse = self.chercher("ABCD2345")
        self.assertContains(reponse, "Nglitang")
        self.assertContains(reponse, "Relevé de notes")
        self.assertContains(reponse, "Confirmer la remise")
        self.assertEqual(self.statut(), Statut.PRETE_A_RETIRER)

    def test_confirmation_enregistre_le_retrait(self):
        reponse = self.chercher("ABCD2345", confirmer=True)
        self.assertRedirects(reponse, reverse("agent_liste"))
        self.assertEqual(self.statut(), Statut.RETIREE)
        ligne = HistoriqueStatut.objects.get(demande=self.d)
        self.assertEqual(ligne.nouveau_statut, Statut.RETIREE)
        self.assertEqual(ligne.auteur, self.agent)
        self.assertEqual(len(mail.outbox), 1)

    def test_le_code_est_tolerant_a_la_saisie(self):
        self.assertContains(self.chercher(" abcd-2345 "), "Confirmer la remise")

    def test_code_inconnu(self):
        reponse = self.chercher("ZZZZ9999", confirmer=True)
        self.assertContains(reponse, "Code inconnu")
        self.assertEqual(self.statut(), Statut.PRETE_A_RETIRER)

    def test_code_trop_court(self):
        self.assertContains(self.chercher("ABC"), "8 caractères")
        self.assertEqual(self.statut(), Statut.PRETE_A_RETIRER)

    def test_un_code_ne_sert_qu_une_fois(self):
        self.chercher("ABCD2345", confirmer=True)
        reponse = self.chercher("ABCD2345", confirmer=True)
        self.assertContains(reponse, "Code inconnu")
        self.assertEqual(HistoriqueStatut.objects.filter(demande=self.d).count(), 1)

    def test_code_d_une_demande_non_prete(self):
        avec_statut(self.d, Statut.EN_VERIFICATION)
        self.assertContains(self.chercher("ABCD2345", confirmer=True), "Code inconnu")
        self.assertEqual(self.statut(), Statut.EN_VERIFICATION)

    def test_code_d_un_autre_service(self):
        lettre = demande(
            self.etudiant, "Lettre de recommandation", periode=Periode.SUR_DEMANDE
        )
        Demande.objects.filter(pk=lettre.pk).update(
            statut=Statut.PRETE_A_RETIRER, code_retrait="WXYZ6789"
        )
        self.assertContains(self.chercher("WXYZ6789", confirmer=True), "Code inconnu")
        lettre.refresh_from_db()
        self.assertEqual(lettre.statut, Statut.PRETE_A_RETIRER)

    def test_le_super_admin_peut_confirmer(self):
        self.client.force_login(utilisateur("ADMIN1", Utilisateur.Role.SUPER_ADMIN))
        self.chercher("ABCD2345", confirmer=True)
        self.assertEqual(self.statut(), Statut.RETIREE)

    def test_acces_refuse_aux_autres_roles(self):
        for role, nom in (
            (Utilisateur.Role.ETUDIANT, "E1"),
            (Utilisateur.Role.AGENT_AFFAIRES, "AGAFF"),
        ):
            with self.subTest(role=role):
                self.client.force_login(utilisateur(nom, role))
                self.assertEqual(self.client.get(self.url).status_code, 403)
                reponse = self.client.post(self.url, {"code": "ABCD2345", "confirmer": "1"})
                self.assertEqual(reponse.status_code, 403)
        self.assertEqual(self.statut(), Statut.PRETE_A_RETIRER)

    def test_visiteur_redirige(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_le_lien_apparait_sur_l_espace_de_l_agent(self):
        self.assertContains(self.client.get(reverse("espace")), "Retrait au guichet")


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class ScenarioCompletTests(TestCase):
    """Parcours complet par les pages : de la demande de l'étudiant à la remise au guichet."""

    def post(self, nom_url, donnees_post, args=None):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse(nom_url, args=args), donnees_post)

    def test_de_la_demande_au_retrait(self):
        etudiant = utilisateur("19C078")
        agent = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)

        self.client.force_login(etudiant)
        self.post("nouvelle_demande", {**donnees(), "quitus": fichier()})
        d = Demande.objects.get()
        self.assertEqual(d.statut, Statut.SOUMISE)

        self.client.force_login(agent)
        self.assertContains(
            self.client.get(reverse("agent_liste")), d.numero_suivi
        )
        self.post("agent_action", {"action": "prendre_en_charge"}, [d.pk])
        self.post("agent_action", {"action": "valider_pieces"}, [d.pk])
        self.post(
            "agent_action", {"action": "mettre_a_disposition", "lieu": "Porte 12"}, [d.pk]
        )
        d.refresh_from_db()
        self.assertEqual(d.statut, Statut.PRETE_A_RETIRER)
        detail_agent = self.client.get(reverse("demande_detail", args=[d.pk]))
        self.assertNotContains(detail_agent, d.code_retrait)

        self.client.force_login(etudiant)
        detail_etudiant = self.client.get(reverse("demande_detail", args=[d.pk]))
        self.assertContains(detail_etudiant, d.code_retrait)
        self.assertContains(detail_etudiant, "Porte 12")

        self.client.force_login(agent)
        self.post("agent_retrait", {"code": d.code_retrait, "confirmer": "1"})
        d.refresh_from_db()
        self.assertEqual(d.statut, Statut.RETIREE)
        self.assertEqual(
            list(d.historique.values_list("nouveau_statut", flat=True)),
            [
                Statut.SOUMISE, Statut.EN_VERIFICATION, Statut.EN_ATTENTE_SIGNATURE,
                Statut.PRETE_A_RETIRER, Statut.RETIREE,
            ],
        )
        self.assertEqual(len(mail.outbox), 5)
        self.assertTrue(all(m.to == [etudiant.email] for m in mail.outbox))

        self.client.force_login(etudiant)
        self.post("nouvelle_demande", {**donnees(), "quitus": fichier()})
        self.assertEqual(Demande.objects.count(), 2)