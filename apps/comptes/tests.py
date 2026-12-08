from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .models import Utilisateur
from .telephone import afficher_telephone, normaliser_telephone

MOT_DE_PASSE = "Makroudh-de-Kairouan-2026"


def inscription(**surcharges):
    donnees = {
        "first_name": "Ines", "last_name": "Ben Salah", "email": "Ines.BenSalah@Example.tn", "telephone": "22 123 456",
        "password1": MOT_DE_PASSE, "password2": MOT_DE_PASSE, "accepte_cgv": "on",
    }
    return {**donnees, **surcharges}


class TelephoneTests(SimpleTestCase):
    def test_formes_acceptees(self):
        for saisie in ("22123456", "22 123 456", "+216 22 123 456", "00216-22.123.456"):
            with self.subTest(saisie=saisie):
                self.assertEqual(normaliser_telephone(saisie), "+21622123456")
        self.assertEqual(afficher_telephone("+21622123456"), "+216 22 123 456")

    def test_formes_refusees(self):
        for saisie in ("", "2212345", "221234567", "12345678", "+33 6 12 34 56 78"):
            with self.subTest(saisie=saisie), self.assertRaises(ValidationError):
                normaliser_telephone(saisie)


class InscriptionTests(TestCase):
    def test_inscription_cree_le_compte_et_connecte(self):
        reponse = self.client.post(reverse("comptes:inscription"), inscription())
        self.assertRedirects(reponse, reverse("comptes:tableau_de_bord"))
        client = Utilisateur.objects.get()
        self.assertEqual((client.email, client.telephone), ("ines.bensalah@example.tn", "+21622123456"))
        page = self.client.get(reverse("comptes:tableau_de_bord"))
        self.assertContains(page, "Bonjour Ines")
        # La déconnexion est visible depuis le compte, et se fait en POST.
        self.assertContains(page, f'action="{reverse("comptes:deconnexion")}"')
        self.assertContains(page, "Se déconnecter")
        self.assertRedirects(self.client.post(reverse("comptes:deconnexion")), reverse("accueil"))
        self.assertEqual(self.client.get(reverse("comptes:tableau_de_bord")).status_code, 302)

    def test_une_adresse_par_compte_quelle_que_soit_la_casse(self):
        Utilisateur.objects.create_user("ines.bensalah@example.tn", MOT_DE_PASSE)
        reponse = self.client.post(reverse("comptes:inscription"), inscription(email="INES.BENSALAH@example.tn"))
        self.assertContains(reponse, "Un compte existe déjà")
        self.assertEqual(Utilisateur.objects.count(), 1)

    def test_cgv_obligatoires(self):
        donnees = inscription()
        del donnees["accepte_cgv"]
        self.assertContains(self.client.post(reverse("comptes:inscription"), donnees), "accepter les conditions générales")

    def test_mot_de_passe_trop_faible_refuse(self):
        reponse = self.client.post(reverse("comptes:inscription"), inscription(password1="12345678", password2="12345678"))
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(Utilisateur.objects.exists())


class ConnexionTests(TestCase):
    def setUp(self):
        cache.clear()
        Utilisateur.objects.create_user("ines@example.tn", MOT_DE_PASSE, first_name="Ines")
        self.url = reverse("comptes:connexion")

    def connexion(self, mot_de_passe, email="Ines@Example.tn"):
        return self.client.post(self.url, {"username": email, "password": mot_de_passe})

    def test_connexion_par_email_sans_tenir_compte_de_la_casse(self):
        self.assertRedirects(self.connexion(MOT_DE_PASSE), reverse("comptes:tableau_de_bord"))

    def test_message_identique_que_le_compte_existe_ou_non(self):
        self.assertContains(self.connexion("mauvais"), "Adresse e-mail ou mot de passe incorrect.")
        self.assertContains(self.connexion("mauvais", email="inconnu@example.tn"), "Adresse e-mail ou mot de passe incorrect.")

    def test_cinq_echecs_bloquent_le_compte_meme_avec_le_bon_mot_de_passe(self):
        for _ in range(5):
            self.connexion("mauvais")
        reponse = self.connexion(MOT_DE_PASSE)
        self.assertContains(reponse, "Trop de tentatives de connexion")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_une_connexion_reussie_remet_le_compteur_a_zero(self):
        for _ in range(4):
            self.connexion("mauvais")
        self.connexion(MOT_DE_PASSE)
        self.client.logout()
        for _ in range(4):
            self.connexion("mauvais")
        self.assertRedirects(self.connexion(MOT_DE_PASSE), reverse("comptes:tableau_de_bord"))

    def test_deconnexion_uniquement_en_post(self):
        self.client.force_login(Utilisateur.objects.get())
        self.assertEqual(self.client.get(reverse("comptes:deconnexion")).status_code, 405)
        self.client.post(reverse("comptes:deconnexion"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_redirection_externe_refusee(self):
        reponse = self.client.post(self.url, {"username": "ines@example.tn", "password": MOT_DE_PASSE, "next": "https://pirate.example/"})
        self.assertRedirects(reponse, reverse("comptes:tableau_de_bord"))


class MotDePasseOublieTests(TestCase):
    def setUp(self):
        cache.clear()
        Utilisateur.objects.create_user("ines@example.tn", MOT_DE_PASSE)
        self.url = reverse("comptes:mdp_oublie")

    def test_le_lien_recu_permet_de_changer_le_mot_de_passe(self):
        self.assertRedirects(self.client.post(self.url, {"email": "INES@example.tn"}), reverse("comptes:mdp_envoye"))
        self.assertEqual(len(mail.outbox), 1)
        lien = next(l for l in mail.outbox[0].body.splitlines() if "/mot-de-passe/nouveau/" in l).strip()
        chemin = lien.split("testserver", 1)[1]
        formulaire = self.client.get(chemin, follow=True)
        nouveau = "Baklawa-a-la-pistache-2027"
        self.client.post(formulaire.redirect_chain[-1][0], {"new_password1": nouveau, "new_password2": nouveau})
        self.assertTrue(Utilisateur.objects.get().check_password(nouveau))

    def test_adresse_inconnue_meme_reponse_et_aucun_email(self):
        self.assertRedirects(self.client.post(self.url, {"email": "inconnu@example.tn"}), reverse("comptes:mdp_envoye"))
        self.assertEqual(len(mail.outbox), 0)

    def test_au_plus_cinq_demandes_par_heure(self):
        for _ in range(8):
            self.client.post(self.url, {"email": "ines@example.tn"})
        self.assertEqual(len(mail.outbox), 5)


class AccesTests(TestCase):
    def test_pages_protegees(self):
        self.assertRedirects(self.client.get(reverse("comptes:tableau_de_bord")), f"{reverse('comptes:connexion')}?next=/compte/")
        self.assertEqual(self.client.get("/gestion/").status_code, 302)  # S-scénario : back-office refusé sans connexion

    def test_un_client_n_entre_pas_dans_le_back_office(self):
        self.client.force_login(Utilisateur.objects.create_user("ines@example.tn", MOT_DE_PASSE))
        self.assertEqual(self.client.get("/gestion/").status_code, 302)
