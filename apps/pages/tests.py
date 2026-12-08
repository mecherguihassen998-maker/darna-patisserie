from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import MessageContact
from .views import CONTACT_PAR_IP


class PagesPubliquesTests(TestCase):
    def test_toutes_les_pages_repondent(self):
        for nom in ["accueil", "pages:livraison", "pages:contact", "pages:cgv", "pages:mentions", "pages:confidentialite"]:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom)).status_code, 200)

    def test_accueil_nomme_la_categorie_et_porte_le_bandeau(self):
        page = self.client.get(reverse("accueil"))
        self.assertContains(page, '<h1 id="titre-heros" class="etiquette__titre">Coffrets de pâtisseries tunisiennes à offrir.</h1>', html=False)
        self.assertContains(page, "Site pédagogique")
        self.assertContains(page, "Composer mon coffret")

    def test_livraison_liste_les_trois_zones(self):
        page = self.client.get(reverse("pages:livraison"))
        for zone in ["Grand Tunis", "Côte", "Intérieur et Sud"]:
            self.assertContains(page, zone)

    def test_pages_legales_disent_que_l_entreprise_est_fictive(self):
        for nom in ["pages:cgv", "pages:mentions", "pages:confidentialite"]:
            self.assertContains(self.client.get(reverse(nom)), "fictive")


class ContactTests(TestCase):
    def setUp(self):
        cache.clear()

    def envoyer(self, **autres):
        donnees = {"nom": "Rania", "email": "rania@example.tn", "sujet": "evenement", "message": "60 pièces pour samedi ?", "site_web": ""}
        return self.client.post(reverse("pages:contact"), donnees | autres)

    def test_message_enregistre(self):
        self.assertRedirects(self.envoyer(reference_commande=" dar-abc123 "), reverse("pages:contact"))
        message = MessageContact.objects.get()
        self.assertEqual(message.reference_commande, "DAR-ABC123")

    def test_robot_ignore_en_silence(self):
        self.assertRedirects(self.envoyer(site_web="https://spam.example"), reverse("pages:contact"))
        self.assertFalse(MessageContact.objects.exists())

    def test_limite_par_ip(self):
        for _ in range(CONTACT_PAR_IP.essais_max):
            self.envoyer()
        reponse = self.envoyer()
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Réessayez dans")
        self.assertEqual(MessageContact.objects.count(), CONTACT_PAR_IP.essais_max)

    @override_settings(CSRF_COOKIE_SECURE=False)
    def test_csrf_exige(self):
        client = self.client_class(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse("pages:contact"), {"nom": "x"}).status_code, 403)
