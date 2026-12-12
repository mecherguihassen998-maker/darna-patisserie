"""Passe de sécurité (Phase 8) : accès, CSRF, secrets, réglages de production."""

import subprocess
from pathlib import Path

from django.conf import settings
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.commandes import services as commandes
from apps.commandes.tests import fabriquer_client, fabriquer_panier, fabriquer_produit

RACINE = Path(settings.BASE_DIR)


class AccesTests(TestCase):
    def test_back_offices_refuses_sans_connexion(self):
        for url in ["/gestion/", "/gestion/commandes/commande/", "/gestion/paiement/journalpaiement/", "/atelier/", "/atelier/caisse/", "/atelier/paiements/"]:
            with self.subTest(url=url):
                reponse = self.client.get(url)
                self.assertEqual(reponse.status_code, 302)
                self.assertRegex(reponse["Location"], r"login|connexion")

    def test_pages_client_refusees_sans_connexion(self):
        produit = fabriquer_produit()
        commande = commandes.valider_commande(fabriquer_panier((produit, 1)).pk, "carte", acteur="test")
        for url in [reverse("commandes:confirmation", args=[commande.reference]), reverse("paiement:retour", args=[commande.reference]),
                    reverse("atelier:facture_client", args=[commande.reference])]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 302)

    def test_on_ne_paie_pas_la_commande_d_un_autre(self):
        produit = fabriquer_produit()
        commande = commandes.valider_commande(fabriquer_panier((produit, 1)).pk, "carte", acteur="test")
        self.client.force_login(fabriquer_client("intrus@example.tn"))
        self.assertEqual(self.client.post(reverse("paiement:payer", args=[commande.reference])).status_code, 404)
        self.assertEqual(self.client.post(reverse("paiement:annuler", args=[commande.reference])).status_code, 404)


class CSRFTests(TestCase):
    def setUp(self):
        self.strict = Client(enforce_csrf_checks=True)
        self.strict.force_login(fabriquer_client())

    def test_formulaires_sans_jeton_refuses(self):
        produit = fabriquer_produit()
        commande = commandes.valider_commande(fabriquer_panier((produit, 1)).pk, "carte", acteur="test")
        for url in [reverse("commandes:ajouter", args=[produit.sku]), reverse("commandes:passer_commande"),
                    reverse("paiement:payer", args=[commande.reference]), reverse("paiement:annuler", args=[commande.reference]),
                    reverse("comptes:deconnexion")]:
            with self.subTest(url=url):
                self.assertEqual(self.strict.post(url, {}).status_code, 403)

    def test_la_page_de_la_banque_exige_aussi_un_jeton(self):
        from apps.passerelle.services import creer_paiement
        paiement, _ = creer_paiement(cle_idempotence="k", reference="DAR-X", montant=1000, devise="TND",
                                     url_retour="http://x/r", url_notification="http://x/n")
        self.assertEqual(self.strict.post(reverse("passerelle:payer", args=[paiement.identifiant]), {}).status_code, 403)


class ReglagesTests(TestCase):
    def test_debug_desactive_par_defaut(self):
        import environ
        self.assertFalse(environ.Env(DEBUG=(bool, False)).bool("DEBUG_INEXISTANT", default=False))
        self.assertIn('DEBUG=(bool, False)', (RACINE / "darna" / "settings.py").read_text(encoding="utf-8"))

    def test_secrets_lus_dans_l_environnement_et_env_ignore(self):
        reglages = (RACINE / "darna" / "settings.py").read_text(encoding="utf-8")
        for nom in ["SECRET_KEY", "PASSERELLE_CLE_API", "PASSERELLE_SECRET_WEBHOOK"]:
            self.assertIn(f'env("{nom}")', reglages)
        exemple = (RACINE / ".env.example").read_text(encoding="utf-8")
        self.assertIn("PASSERELLE_CLE_API=\n", exemple)
        ignore = subprocess.run(["git", "check-ignore", ".env", "data/clients/x.csv", "db.sqlite3"], cwd=RACINE, capture_output=True, text=True)
        self.assertEqual(len(ignore.stdout.split()), 3)

    @override_settings(DEBUG=False)
    def test_page_d_erreur_sans_detail_technique(self):
        reponse = self.client.get("/cette-page-n-existe-pas/")
        self.assertEqual(reponse.status_code, 404)
        self.assertNotContains(reponse, "Traceback", status_code=404)
        self.assertNotContains(reponse, "URLconf", status_code=404)
