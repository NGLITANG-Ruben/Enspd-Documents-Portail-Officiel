from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from comptes.models import Utilisateur

from .droits import categories_autorisees, peut_gerer
from .models import Annonce, Categorie, Like

MOT_DE_PASSE = "MotDePasse!12345"
R = Utilisateur.Role


def utilisateur(username, role=R.ETUDIANT, valide=True):
    return Utilisateur.objects.create_user(
        username=username,
        email=f"{username.lower()}@test.local",
        password=MOT_DE_PASSE,
        role=role,
        statut_compte=(
            Utilisateur.StatutCompte.VALIDE if valide else Utilisateur.StatutCompte.EN_ATTENTE
        ),
    )


def annonce(auteur=None, **extra):
    donnees = {
        "titre": "Relevés disponibles",
        "contenu": "Les relevés sont à la porte 12.",
        "categorie": Categorie.RETRAIT,
    }
    donnees.update(extra)
    return Annonce.objects.create(auteur=auteur, **donnees)


def formulaire(**extra):
    donnees = {
        "titre": "Quitus à signer",
        "categorie": "retrait",
        "service": "Scolarité",
        "lieu": "Porte 12",
        "contenu": "Les quitus sont signés à la porte 12.",
    }
    donnees.update(extra)
    return donnees


class ModeleTests(TestCase):
    def test_ordre_epinglees_puis_plus_recentes(self):
        ancienne = annonce(titre="Ancienne épinglée", epinglee=True)
        Annonce.objects.filter(pk=ancienne.pk).update(
            date_publication=timezone.now() - timedelta(days=10)
        )
        annonce(titre="A")
        annonce(titre="B")
        attendu = ["Ancienne épinglée", "B", "A"]
        self.assertEqual(list(Annonce.objects.values_list("titre", flat=True)), attendu)
        avec_likes = Annonce.objects.pour(utilisateur("19C078"))
        self.assertEqual([a.titre for a in avec_likes], attendu)

    def test_une_annonce_archivee_perd_son_epinglage(self):
        a = annonce(epinglee=True)
        a.archivee = True
        a.save()
        a.refresh_from_db()
        self.assertFalse(a.epinglee)

    def test_un_seul_like_par_utilisateur_et_annonce(self):
        a, u = annonce(), utilisateur("19C078")
        Like.objects.create(annonce=a, utilisateur=u)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Like.objects.create(annonce=a, utilisateur=u)

    def test_actives_et_archivees(self):
        en_ligne = annonce(titre="En ligne")
        rangee = annonce(titre="Rangée", archivee=True)
        self.assertEqual(list(Annonce.objects.actives()), [en_ligne])
        self.assertEqual(list(Annonce.objects.archivees()), [rangee])

    def test_le_compteur_de_partages_part_de_zero(self):
        self.assertEqual(annonce().nb_partages, 0)

    def test_nombre_de_likes_et_indicateur_par_utilisateur(self):
        a = annonce()
        u1, u2, u3 = utilisateur("E1"), utilisateur("E2"), utilisateur("E3")
        Like.objects.create(annonce=a, utilisateur=u1)
        Like.objects.create(annonce=a, utilisateur=u2)
        vue_u1 = Annonce.objects.pour(u1).get(pk=a.pk)
        vue_u3 = Annonce.objects.pour(u3).get(pk=a.pk)
        self.assertEqual((vue_u1.nb_likes, vue_u1.aime), (2, True))
        self.assertEqual((vue_u3.nb_likes, vue_u3.aime), (2, False))


class DroitsTests(TestCase):
    def test_categories_par_role(self):
        attendu = {
            R.ETUDIANT: set(),
            R.AGENT_SCOLARITE: {"retrait"},
            R.AGENT_STAGES: {"stages", "retrait"},
            R.AGENT_AFFAIRES: {"officielle", "concours"},
            R.SUPER_ADMIN: {"officielle", "retrait", "stages", "concours"},
        }
        for role, categories in attendu.items():
            with self.subTest(role=role.value):
                u = utilisateur(f"U_{role.value}", role)
                self.assertEqual(set(categories_autorisees(u)), categories)

    def test_peut_gerer(self):
        a = annonce(categorie=Categorie.OFFICIELLE)
        self.assertTrue(peut_gerer(utilisateur("AFF", R.AGENT_AFFAIRES), a))
        self.assertTrue(peut_gerer(utilisateur("ADM", R.SUPER_ADMIN), a))
        self.assertFalse(peut_gerer(utilisateur("SCOL", R.AGENT_SCOLARITE), a))
        self.assertFalse(peut_gerer(utilisateur("E1"), a))


class AdministrationTests(TestCase):
    def test_liste_dans_l_administration(self):
        racine = Utilisateur.objects.create_superuser(
            username="ROOT", email="root@test.local", password=MOT_DE_PASSE
        )
        annonce()
        self.client.force_login(racine)
        reponse = self.client.get(reverse("admin:annonces_annonce_changelist"))
        self.assertEqual(reponse.status_code, 200)

class AccesTests(TestCase):
    def setUp(self):
        self.a = annonce(titre="Annonce visible")

    def test_visiteur_redirige_vers_la_connexion(self):
        for nom, args in (("annonces", []), ("annonce_detail", [self.a.pk])):
            with self.subTest(vue=nom):
                reponse = self.client.get(reverse(nom, args=args))
                self.assertEqual(reponse.status_code, 302)
                self.assertIn(reverse("connexion"), reponse["Location"])

    def test_compte_non_valide_renvoye_vers_l_espace(self):
        en_attente = utilisateur("21B112", valide=False)
        refuse = utilisateur("22A031", valide=False)
        Utilisateur.objects.filter(pk=refuse.pk).update(
            statut_compte=Utilisateur.StatutCompte.REFUSE
        )
        for u in (en_attente, refuse):
            with self.subTest(utilisateur=u.username):
                self.client.force_login(u)
                for nom, args in (("annonces", []), ("annonce_detail", [self.a.pk])):
                    reponse = self.client.get(reverse(nom, args=args))
                    self.assertRedirects(
                        reponse, reverse("espace"), fetch_redirect_response=False
                    )

    def test_comptes_valides_de_tous_les_roles(self):
        for role in R:
            with self.subTest(role=role.value):
                self.client.force_login(utilisateur(f"V_{role.value}", role))
                reponse = self.client.get(reverse("annonces"))
                self.assertContains(reponse, "Annonce visible")

    def test_annonce_inconnue(self):
        self.client.force_login(utilisateur("19C078"))
        self.assertEqual(self.client.get(reverse("annonce_detail", args=[9999])).status_code, 404)


class ListeTests(TestCase):
    def setUp(self):
        self.client.force_login(utilisateur("19C078"))

    def titres(self, **params):
        reponse = self.client.get(reverse("annonces"), params)
        return [a.titre for a in reponse.context["annonces"]]

    def test_epinglees_d_abord_puis_les_plus_recentes(self):
        vieille = annonce(titre="Épinglée", epinglee=True)
        Annonce.objects.filter(pk=vieille.pk).update(
            date_publication=timezone.now() - timedelta(days=5)
        )
        annonce(titre="Ancienne")
        annonce(titre="Récente")
        self.assertEqual(self.titres(), ["Épinglée", "Récente", "Ancienne"])

    def test_les_archivees_sont_masquees_puis_consultables(self):
        annonce(titre="En ligne")
        annonce(titre="Rangée", archivee=True)
        self.assertEqual(self.titres(), ["En ligne"])
        self.assertEqual(self.titres(archives="1"), ["Rangée"])

    def test_filtre_par_categorie(self):
        annonce(titre="Stage", categorie=Categorie.STAGES)
        annonce(titre="Concours", categorie=Categorie.CONCOURS)
        self.assertEqual(self.titres(categorie="stages"), ["Stage"])
        self.assertEqual(set(self.titres(categorie="inconnue")), {"Stage", "Concours"})

    def test_pagination(self):
        for i in range(11):
            annonce(titre=f"Annonce {i}")
        premiere = self.client.get(reverse("annonces"))
        self.assertEqual(len(premiere.context["annonces"]), 10)
        self.assertEqual(len(self.client.get(reverse("annonces"), {"page": 2}).context["annonces"]), 1)

    def test_message_quand_il_n_y_a_rien(self):
        self.assertContains(self.client.get(reverse("annonces")), "Aucune annonce")

    def test_likes_affiches_par_utilisateur(self):
        a = annonce()
        Like.objects.create(annonce=a, utilisateur=Utilisateur.objects.get(username="19C078"))
        Like.objects.create(annonce=a, utilisateur=utilisateur("20A045"))
        ligne = self.client.get(reverse("annonces")).context["annonces"][0]
        self.assertEqual((ligne.nb_likes, ligne.aime), (2, True))

    def test_le_contenu_html_est_echappe(self):
        a = annonce(titre="<b>Titre</b>", contenu='<script>alert("x")</script>')
        for reponse in (
            self.client.get(reverse("annonces")),
            self.client.get(reverse("annonce_detail", args=[a.pk])),
        ):
            self.assertNotContains(reponse, '<script>alert("x")</script>')
            self.assertNotContains(reponse, "<b>Titre</b>")
            self.assertContains(reponse, "&lt;b&gt;Titre&lt;/b&gt;")


class LikeTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.a = annonce()
        self.url = reverse("annonce_aimer", args=[self.a.pk])

    def nombre(self):
        return Like.objects.filter(annonce=self.a).count()

    def test_aimer_puis_retirer(self):
        self.client.force_login(self.etudiant)
        self.client.post(self.url)
        self.assertEqual(self.nombre(), 1)
        self.client.post(self.url)
        self.assertEqual(self.nombre(), 0)

    def test_un_like_par_utilisateur(self):
        self.client.force_login(self.etudiant)
        self.client.post(self.url)
        self.client.force_login(utilisateur("20A045"))
        self.client.post(self.url)
        self.assertEqual(self.nombre(), 2)

    def test_retour_vers_la_page_d_origine(self):
        self.client.force_login(self.etudiant)
        reponse = self.client.post(self.url, {"retour": "/annonces/?page=2"})
        self.assertRedirects(reponse, "/annonces/?page=2", fetch_redirect_response=False)

    def test_pas_de_redirection_vers_un_site_externe(self):
        self.client.force_login(self.etudiant)
        for adresse in ("https://exemple.org/piege", "//exemple.org/piege"):
            with self.subTest(adresse=adresse):
                reponse = self.client.post(self.url, {"retour": adresse})
                self.assertRedirects(
                    reponse,
                    reverse("annonce_detail", args=[self.a.pk]),
                    fetch_redirect_response=False,
                )

    def test_methode_get_refusee(self):
        self.client.force_login(self.etudiant)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_visiteur_et_compte_non_valide(self):
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.client.force_login(utilisateur("21B112", valide=False))
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.assertEqual(self.nombre(), 0)

    def test_annonce_inconnue(self):
        self.client.force_login(self.etudiant)
        reponse = self.client.post(reverse("annonce_aimer", args=[9999]))
        self.assertEqual(reponse.status_code, 404)


class PartageTests(TestCase):
    def setUp(self):
        self.a = annonce()
        self.url = reverse("annonce_partager", args=[self.a.pk])

    def compteur(self):
        self.a.refresh_from_db()
        return self.a.nb_partages

    def test_une_copie_par_session_et_par_annonce(self):
        self.client.force_login(utilisateur("19C078"))
        premiere = self.client.post(self.url)
        self.assertEqual(premiere.json(), {"nb_partages": 1})
        seconde = self.client.post(self.url)
        self.assertEqual(seconde.json(), {"nb_partages": 1})
        self.assertEqual(self.compteur(), 1)

    def test_les_utilisateurs_s_additionnent(self):
        self.client.force_login(utilisateur("19C078"))
        self.client.post(self.url)
        self.client.force_login(utilisateur("20A045"))
        reponse = self.client.post(self.url)
        self.assertEqual(reponse.json(), {"nb_partages": 2})

    def test_deux_annonces_distinctes_comptent_separement(self):
        autre = annonce(titre="Autre")
        self.client.force_login(utilisateur("19C078"))
        self.client.post(self.url)
        self.client.post(reverse("annonce_partager", args=[autre.pk]))
        autre.refresh_from_db()
        self.assertEqual((self.compteur(), autre.nb_partages), (1, 1))

    def test_visiteur_methode_get_et_annonce_inconnue(self):
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.client.force_login(utilisateur("19C078"))
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(
            self.client.post(reverse("annonce_partager", args=[9999])).status_code, 404
        )
        self.assertEqual(self.compteur(), 0)


class PublicationTests(TestCase):
    def setUp(self):
        self.scol = utilisateur("AGSCOL", R.AGENT_SCOLARITE)
        self.stages = utilisateur("AGSTAGE", R.AGENT_STAGES)
        self.affaires = utilisateur("AGAFF", R.AGENT_AFFAIRES)
        self.admin = utilisateur("ADMIN1", R.SUPER_ADMIN)

    def test_acces_au_formulaire(self):
        url = reverse("annonce_creer")
        self.assertEqual(self.client.get(url).status_code, 302)
        for qui, code in (
            (utilisateur("19C078"), 403),
            (self.scol, 200),
            (self.stages, 200),
            (self.affaires, 200),
            (self.admin, 200),
        ):
            with self.subTest(utilisateur=qui.username):
                self.client.force_login(qui)
                self.assertEqual(self.client.get(url).status_code, code)

    def test_publication_enregistre_l_auteur(self):
        self.client.force_login(self.scol)
        reponse = self.client.post(reverse("annonce_creer"), formulaire())
        a = Annonce.objects.get()
        self.assertRedirects(reponse, reverse("annonce_detail", args=[a.pk]))
        self.assertEqual((a.auteur, a.categorie, a.lieu), (self.scol, "retrait", "Porte 12"))
        self.assertFalse(a.epinglee or a.archivee)

    def test_chaque_role_ne_publie_que_ses_categories(self):
        attendu = {
            self.scol: {"retrait"},
            self.stages: {"stages", "retrait"},
            self.affaires: {"officielle", "concours"},
            self.admin: {"officielle", "retrait", "stages", "concours"},
        }
        for qui, permises in attendu.items():
            for categorie in ("officielle", "retrait", "stages", "concours"):
                with self.subTest(role=qui.role, categorie=categorie):
                    Annonce.objects.all().delete()
                    self.client.force_login(qui)
                    self.client.post(
                        reverse("annonce_creer"), formulaire(categorie=categorie)
                    )
                    self.assertEqual(Annonce.objects.count(), 1 if categorie in permises else 0)

    def test_le_formulaire_n_offre_que_les_categories_permises(self):
        self.client.force_login(self.affaires)
        form = self.client.get(reverse("annonce_creer")).context["form"]
        self.assertEqual({v for v, _ in form.fields["categorie"].choices}, {"officielle", "concours"})

    def test_titre_et_contenu_obligatoires(self):
        self.client.force_login(self.scol)
        for champ in ("titre", "contenu"):
            with self.subTest(champ=champ):
                reponse = self.client.post(reverse("annonce_creer"), formulaire(**{champ: ""}))
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(Annonce.objects.count(), 0)

    def test_publication_epinglee(self):
        self.client.force_login(self.scol)
        self.client.post(reverse("annonce_creer"), formulaire(epinglee="on"))
        self.assertTrue(Annonce.objects.get().epinglee)


class ModificationTests(TestCase):
    def setUp(self):
        self.scol = utilisateur("AGSCOL", R.AGENT_SCOLARITE)
        self.stages = utilisateur("AGSTAGE", R.AGENT_STAGES)
        self.affaires = utilisateur("AGAFF", R.AGENT_AFFAIRES)
        self.a = annonce(auteur=self.stages, categorie=Categorie.RETRAIT, titre="Avant")
        self.url = reverse("annonce_modifier", args=[self.a.pk])

    def test_un_agent_autorise_modifie_l_annonce_d_un_collegue(self):
        self.client.force_login(self.scol)
        reponse = self.client.post(self.url, formulaire(titre="Après"))
        self.assertRedirects(reponse, reverse("annonce_detail", args=[self.a.pk]))
        self.a.refresh_from_db()
        self.assertEqual(self.a.titre, "Après")
        self.assertEqual(self.a.auteur, self.stages)

    def test_categorie_non_permise_refusee(self):
        self.client.force_login(self.scol)
        self.client.post(self.url, formulaire(categorie="officielle"))
        self.a.refresh_from_db()
        self.assertEqual((self.a.categorie, self.a.titre), ("retrait", "Avant"))

    def test_hors_perimetre_et_acces_interdits(self):
        self.client.force_login(self.affaires)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, formulaire(titre="Piège")).status_code, 403)
        self.client.force_login(utilisateur("19C078"))
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.a.refresh_from_db()
        self.assertEqual(self.a.titre, "Avant")

    def test_le_formulaire_est_pre_rempli(self):
        self.client.force_login(self.scol)
        self.assertContains(self.client.get(self.url), "Avant")


class ArchivageEtEpinglageTests(TestCase):
    def setUp(self):
        self.scol = utilisateur("AGSCOL", R.AGENT_SCOLARITE)
        self.affaires = utilisateur("AGAFF", R.AGENT_AFFAIRES)
        self.a = annonce(categorie=Categorie.RETRAIT)
        self.archiver = reverse("annonce_archiver", args=[self.a.pk])
        self.epingler = reverse("annonce_epingler", args=[self.a.pk])

    def etat(self):
        self.a.refresh_from_db()
        return self.a.archivee, self.a.epinglee

    def test_archiver_puis_remettre_en_ligne(self):
        self.client.force_login(self.scol)
        self.client.post(self.archiver)
        self.assertEqual(self.etat(), (True, False))
        self.client.post(self.archiver)
        self.assertEqual(self.etat(), (False, False))

    def test_archiver_retire_l_epinglage(self):
        Annonce.objects.filter(pk=self.a.pk).update(epinglee=True)
        self.client.force_login(self.scol)
        self.client.post(self.archiver)
        self.assertEqual(self.etat(), (True, False))

    def test_epingler_puis_desepingler(self):
        self.client.force_login(self.scol)
        self.client.post(self.epingler)
        self.assertEqual(self.etat(), (False, True))
        self.client.post(self.epingler)
        self.assertEqual(self.etat(), (False, False))

    def test_une_annonce_archivee_ne_s_epingle_pas(self):
        Annonce.objects.filter(pk=self.a.pk).update(archivee=True)
        self.client.force_login(self.scol)
        reponse = self.client.post(self.epingler, follow=True)
        self.assertContains(reponse, "ne peut pas être épinglée")
        self.assertEqual(self.etat(), (True, False))

    def test_hors_perimetre_etudiant_visiteur_et_get(self):
        self.client.force_login(self.affaires)
        self.assertEqual(self.client.post(self.archiver).status_code, 403)
        self.assertEqual(self.client.post(self.epingler).status_code, 403)
        self.client.force_login(utilisateur("19C078"))
        self.assertEqual(self.client.post(self.archiver).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.post(self.archiver).status_code, 302)
        self.client.force_login(self.scol)
        self.assertEqual(self.client.get(self.archiver).status_code, 405)
        self.assertEqual(self.client.get(self.epingler).status_code, 405)
        self.assertEqual(self.etat(), (False, False))

    def test_les_boutons_de_gestion_selon_le_role(self):
        self.client.force_login(self.scol)
        self.assertContains(self.client.get(reverse("annonces")), self.archiver)
        self.client.force_login(self.affaires)
        self.assertNotContains(self.client.get(reverse("annonces")), self.archiver)
        self.client.force_login(utilisateur("19C078"))
        self.assertNotContains(self.client.get(reverse("annonces")), self.archiver)


class MenuTests(TestCase):
    def test_lien_du_menu_selon_le_compte(self):
        self.client.force_login(utilisateur("19C078"))
        self.assertContains(self.client.get(reverse("espace")), 'href="/annonces/"')
        self.client.force_login(utilisateur("21B112", valide=False))
        self.assertNotContains(self.client.get(reverse("espace")), 'href="/annonces/"')


class BandeauTests(TestCase):
    def setUp(self):
        self.client.force_login(utilisateur("19C078"))
        self.url = reverse("mes_demandes")

    def test_pas_de_bandeau_sans_annonce(self):
        self.assertNotContains(self.client.get(self.url), "data-bandeau-annonce")

    def test_le_bandeau_montre_l_annonce_epinglee_avant_la_plus_recente(self):
        vieille = annonce(titre="Annonce épinglée", epinglee=True)
        Annonce.objects.filter(pk=vieille.pk).update(
            date_publication=timezone.now() - timedelta(days=3)
        )
        annonce(titre="Annonce récente")
        reponse = self.client.get(self.url)
        self.assertContains(reponse, "data-bandeau-annonce")
        self.assertContains(reponse, "Annonce épinglée")
        self.assertNotContains(reponse, "Annonce récente")

    def test_une_annonce_archivee_n_est_jamais_dans_le_bandeau(self):
        annonce(titre="Rangée", archivee=True)
        self.assertNotContains(self.client.get(self.url), "data-bandeau-annonce")

    def test_lien_vers_l_annonce(self):
        a = annonce(titre="Lien")
        self.assertContains(
            self.client.get(self.url), reverse("annonce_detail", args=[a.pk])
        )