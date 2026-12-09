"""Paiement à la livraison : appels, préparation, passages du livreur, caisse, cas particuliers."""

import datetime as dt

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.commandes import services as commandes
from apps.commandes.etats import Statut
from apps.commandes.models import EtatStock
from apps.commandes.tests import fabriquer_client, fabriquer_panier, fabriquer_produit
from apps.comptes.models import Utilisateur
from apps.facturation.models import Avoir, Facture

from . import services
from .models import TentativeLivraison


class BaseCOD(TestCase):
    def setUp(self):
        self.produit = fabriquer_produit(stock=10)
        self.autre = fabriquer_produit(sku="coffret-aid", prix=30_000, stock=10)

    def commande(self, *lignes):
        panier = fabriquer_panier(*(lignes or [(self.produit, 2)]))
        return commandes.valider_commande(panier.pk, "cod", acteur="test")

    def stock(self, produit=None):
        produit = produit or self.produit
        produit.refresh_from_db()
        return produit.stock, produit.stock_reserve

    def jusqu_a_expediee(self, commande):
        services.enregistrer_appel(commande.pk, "confirme", agent="Salma")
        return services.expedier(commande.pk, agent="Salma", livreur="Karim")


class AppelsTests(BaseCOD):
    def test_trois_appels_sans_reponse_annulent_et_liberent(self):
        commande = self.commande()
        for _ in range(2):
            self.assertEqual(services.enregistrer_appel(commande.pk, "injoignable", agent="Salma").statut, Statut.A_CONFIRMER)
        self.assertEqual(services.enregistrer_appel(commande.pk, "injoignable", agent="Salma").statut, Statut.ANNULEE)
        self.assertEqual(self.stock(), (10, 0))
        self.assertEqual(commande.appels.count(), 3)
        self.assertIn("3 appels sans réponse", commande.journal.last().motif)

    def test_confirme_passe_en_preparation(self):
        commande = self.commande()
        self.assertEqual(services.enregistrer_appel(commande.pk, "confirme", agent="Salma").statut, Statut.EN_PREPARATION)

    def test_annulation_avant_preparation(self):
        commande = self.commande()
        self.assertEqual(services.enregistrer_appel(commande.pk, "annule", agent="Salma").statut, Statut.ANNULEE)
        self.assertEqual(self.stock(), (10, 0))


class LivraisonTests(BaseCOD):
    def test_livree_encaissee_facture_emise_stock_sorti(self):
        commande = self.jusqu_a_expediee(self.commande())
        services.enregistrer_tentative(commande.pk, "livre", livreur="Karim", montant_encaisse=commande.total_ttc)
        commande.refresh_from_db()
        self.assertEqual((commande.statut, commande.etat_stock), (Statut.LIVREE, EtatStock.CONSOMME))
        self.assertEqual(Facture.objects.get(commande=commande).total_ttc, commande.total_ttc)
        self.assertEqual(self.stock(), (8, 0))

    def test_ecart_de_caisse_ne_change_pas_la_facture(self):
        commande = self.jusqu_a_expediee(self.commande())
        services.enregistrer_tentative(commande.pk, "livre", livreur="Karim", montant_encaisse=commande.total_ttc - 5_000)
        facture = Facture.objects.get(commande=commande)
        self.assertEqual(facture.total_ttc, commande.total_ttc)
        self.assertEqual(TentativeLivraison.objects.get().ecart, -5_000)
        self.assertIn("écart de caisse", commande.journal.last().motif)

    def test_absent_deux_fois_retournee_reservation_liberee(self):
        commande = self.jusqu_a_expediee(self.commande())
        self.assertEqual(services.enregistrer_tentative(commande.pk, "absent", livreur="Karim").statut, Statut.EXPEDIEE)
        self.assertEqual(services.enregistrer_tentative(commande.pk, "absent", livreur="Karim").statut, Statut.RETOURNEE)
        self.assertEqual(self.stock(), (10, 0))
        self.assertFalse(Facture.objects.exists())

    def test_refus_du_colis(self):
        commande = self.jusqu_a_expediee(self.commande())
        self.assertEqual(services.enregistrer_tentative(commande.pk, "refus", livreur="Karim").statut, Statut.RETOURNEE)
        self.assertEqual(self.stock(), (10, 0))

    def test_adresse_erronee_on_corrige_et_on_repasse(self):
        commande = self.jusqu_a_expediee(self.commande())
        self.assertEqual(services.enregistrer_tentative(commande.pk, "adresse", livreur="Karim").statut, Statut.EXPEDIEE)
        services.corriger_adresse(commande.pk, "15 rue de Marseille, Tunis", agent="Salma")
        commande.refresh_from_db()
        self.assertEqual(commande.adresse, "15 rue de Marseille, Tunis")
        services.enregistrer_tentative(commande.pk, "livre", livreur="Karim", montant_encaisse=commande.total_ttc)
        self.assertEqual(Facture.objects.count(), 1)

    def test_livraison_partielle_avoir_et_remise_en_stock(self):
        commande = self.jusqu_a_expediee(self.commande((self.produit, 2), (self.autre, 1)))
        ligne_autre = commande.lignes.get(produit=self.autre)
        attendu = commande.total_ttc - 30_000
        services.enregistrer_tentative(commande.pk, "partiel", livreur="Karim", montant_encaisse=attendu, non_livres={ligne_autre.pk: 1})
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Statut.LIVREE)
        avoir = Avoir.objects.get()
        self.assertEqual(avoir.total_ttc, 30_000)
        self.assertEqual(avoir.total_ht + avoir.total_tva, 30_000)
        self.assertEqual(self.stock(self.autre), (10, 0))  # le coffret non livré revient en vente
        self.assertEqual(TentativeLivraison.objects.get().montant_attendu, attendu)

    def test_carte_rien_a_encaisser(self):
        panier = fabriquer_panier((self.produit, 1))
        commande = commandes.valider_commande(panier.pk, "carte", acteur="test")
        commandes.changer_statut(commande.pk, Statut.PAYEE, acteur="test")
        self.assertEqual(services.montant_a_encaisser(commande), 0)


class CaisseTests(BaseCOD):
    def test_rapport_par_livreur_avec_ecart(self):
        a = self.jusqu_a_expediee(self.commande())
        b = self.jusqu_a_expediee(self.commande((self.autre, 1)))
        services.enregistrer_tentative(a.pk, "livre", livreur="Karim", montant_encaisse=a.total_ttc)
        services.enregistrer_tentative(b.pk, "livre", livreur="Karim", montant_encaisse=b.total_ttc)
        jour = timezone.localdate()
        services.enregistrer_remise(jour, "Karim", a.total_ttc + b.total_ttc - 2_000, par="Salma")
        [ligne] = services.rapport_caisse(jour)
        self.assertEqual((ligne.livraisons, ligne.attendu, ligne.ecart), (2, a.total_ttc + b.total_ttc, -2_000))
        self.assertEqual(sum(f.total_ttc for f in Facture.objects.all()), a.total_ttc + b.total_ttc)  # factures intactes

    def test_journee_vide(self):
        self.assertEqual(services.rapport_caisse(dt.date(2026, 1, 1)), [])


class ModificationTests(BaseCOD):
    def test_changement_avant_expedition_recalcule_et_rereserve(self):
        commande = self.commande((self.produit, 2), (self.autre, 1))
        ligne = commande.lignes.get(produit=self.produit)
        ligne_autre = commande.lignes.get(produit=self.autre)
        modifiee = services.modifier_avant_expedition(commande.pk, {ligne.pk: 3, ligne_autre.pk: 0}, agent="Salma")
        self.assertEqual(modifiee.total_ttc, 3 * 45_000 + modifiee.frais_livraison_ttc + modifiee.timbre_fiscal)
        self.assertEqual(self.stock(), (7, 3))
        self.assertEqual(self.stock(self.autre), (10, 0))

    def test_au_dela_du_plafond_tout_est_annule(self):
        commande = self.commande()
        ligne = commande.lignes.get()
        with self.assertRaises(services.OperationImpossible):
            services.modifier_avant_expedition(commande.pk, {ligne.pk: 7}, agent="Salma")
        commande.refresh_from_db()
        self.assertEqual((commande.lignes.get().quantite, self.stock()), (2, (8, 2)))

    def test_interdit_apres_expedition(self):
        commande = self.jusqu_a_expediee(self.commande())
        with self.assertRaises(services.OperationImpossible):
            services.modifier_avant_expedition(commande.pk, {commande.lignes.get().pk: 1}, agent="Salma")


class RisqueTests(BaseCOD):
    def test_commandes_repetees_et_historique(self):
        premiere = self.commande()
        seconde = self.commande((self.autre, 1))
        risque = services.score_risque(seconde)
        self.assertTrue(any("en 24 h" in r for r in risque.raisons))
        self.assertGreaterEqual(risque.score, 25)
        self.assertEqual(risque.niveau, "faible" if risque.score < 30 else "moyen")
        self.assertIsNotNone(premiere)


class AtelierTests(BaseCOD):
    def setUp(self):
        super().setUp()
        self.equipe = Utilisateur.objects.create_user("salma@darna.example", "Atelier-2026!", is_staff=True, first_name="Salma")

    def test_reserve_a_l_equipe(self):
        self.client.force_login(fabriquer_client())
        self.assertEqual(self.client.get(reverse("atelier:tableau")).status_code, 302)

    def test_parcours_complet_depuis_l_atelier(self):
        commande = self.commande()
        self.client.force_login(self.equipe)
        page = reverse("atelier:commande", args=[commande.reference])
        self.assertContains(self.client.get(reverse("atelier:tableau")), commande.reference)
        self.client.post(page, {"action": "appel", "resultat": "confirme", "note": ""})
        self.assertContains(self.client.get(reverse("atelier:bon_preparation", args=[commande.reference])), "Bon de préparation")
        self.client.post(page, {"action": "expedier", "livreur": "Karim"})
        bon = self.client.get(reverse("atelier:bon_livraison", args=[commande.reference]))
        self.assertContains(bon, "À encaisser en espèces")
        self.client.post(page, {"action": "tentative", "resultat": "livre", "livreur": "Karim", "montant_encaisse": "98,000", "intact": "on"})
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Statut.LIVREE)
        facture = Facture.objects.get()
        self.assertContains(self.client.get(reverse("atelier:facture", args=[facture.numero])), facture.numero)
        caisse = self.client.get(reverse("atelier:caisse"))
        self.assertContains(caisse, "Karim")
        self.client.post(reverse("atelier:caisse"), {"livreur": "Karim", "montant_remis": "98,000"})
        self.assertContains(self.client.get(reverse("atelier:caisse")), "juste")

    def test_les_formulaires_d_action_s_affichent_selon_le_statut(self):
        commande = self.commande()
        self.client.force_login(self.equipe)
        page = self.client.get(reverse("atelier:commande", args=[commande.reference]))
        self.assertContains(page, "Noter l'appel")
        self.assertContains(page, "Annuler la commande")
        self.assertNotContains(page, "Noter le passage")

    def test_action_refusee_affiche_un_message(self):
        commande = self.commande()
        self.client.force_login(self.equipe)
        page = self.client.post(reverse("atelier:commande", args=[commande.reference]), {"action": "expedier", "livreur": "Karim"}, follow=True)
        self.assertContains(page, "Action refusée")


class TourneeLivreurTests(BaseCOD):
    """Comptes livreurs : chacun voit seulement ses colis et note lui-même « livré », « absent » ou « refusé »."""

    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import Group

        from apps.comptes.models import GROUPE_LIVREURS
        groupe = Group.objects.get(name=GROUPE_LIVREURS)  # créé par la migration
        self.karim = Utilisateur.objects.create_user("livreur.karim@darna.example", "Livreur-2026!", first_name="Karim")
        self.sami = Utilisateur.objects.create_user("livreur.sami@darna.example", "Livreur-2026!", first_name="Sami")
        self.karim.groups.add(groupe)
        self.sami.groups.add(groupe)
        self.equipe = Utilisateur.objects.create_user("salma@darna.example", "Atelier-2026!", is_staff=True, first_name="Salma")

    def confiee_a(self, livreur):
        commande = self.commande()
        services.enregistrer_appel(commande.pk, "confirme", agent="Salma")
        return services.expedier(commande.pk, agent="Salma", livreur=livreur.first_name, compte=livreur)

    def test_l_atelier_confie_le_colis_a_un_compte_livreur(self):
        commande = self.commande()
        services.enregistrer_appel(commande.pk, "confirme", agent="Salma")
        self.client.force_login(self.equipe)
        self.client.post(reverse("atelier:commande", args=[commande.reference]), {"action": "expedier", "compte_livreur": self.karim.pk})
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Statut.EXPEDIEE)
        self.assertEqual(commande.livreur, self.karim)

    def test_expedition_sans_livreur_ni_transporteur_refusee(self):
        commande = self.commande()
        services.enregistrer_appel(commande.pk, "confirme", agent="Salma")
        self.client.force_login(self.equipe)
        page = self.client.post(reverse("atelier:commande", args=[commande.reference]), {"action": "expedier"})
        self.assertContains(page, "Choisissez un livreur")
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Statut.EN_PREPARATION)

    def test_le_livreur_ne_voit_que_ses_colis(self):
        a_karim, a_sami = self.confiee_a(self.karim), self.confiee_a(self.sami)
        self.client.force_login(self.karim)
        page = self.client.get(reverse("livraison:tournee"))
        self.assertContains(page, a_karim.reference)
        self.assertNotContains(page, a_sami.reference)
        self.assertContains(page, "98,000")
        self.assertEqual(self.client.get(reverse("livraison:course", args=[a_sami.reference])).status_code, 404)

    def test_livre_par_le_livreur_commande_livree_et_facturee(self):
        commande = self.confiee_a(self.karim)
        self.client.force_login(self.karim)
        self.client.post(reverse("livraison:course", args=[commande.reference]),
                         {"resultat": "livre", "montant_encaisse": "98,000", "intact": "on"})
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Statut.LIVREE)
        self.assertTrue(Facture.objects.filter(commande=commande).exists())
        passage = TentativeLivraison.objects.get(commande=commande)
        self.assertEqual((passage.livreur, passage.montant_encaisse), ("Karim", 98_000))
        self.assertEqual(self.stock(), (8, 0))

    def test_ecart_declare_par_le_livreur_ne_change_pas_la_facture(self):
        commande = self.confiee_a(self.karim)
        self.client.force_login(self.karim)
        self.client.post(reverse("livraison:course", args=[commande.reference]), {"resultat": "livre", "montant_encaisse": "95,000"})
        self.assertEqual(TentativeLivraison.objects.get(commande=commande).ecart, -3_000)
        self.assertEqual(Facture.objects.get(commande=commande).total_ttc, 98_000)

    def test_deux_absences_renvoient_le_colis(self):
        commande = self.confiee_a(self.karim)
        self.client.force_login(self.karim)
        page = reverse("livraison:course", args=[commande.reference])
        self.client.post(page, {"resultat": "absent", "intact": "on"})
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Statut.EXPEDIEE)
        self.client.post(page, {"resultat": "absent", "intact": "on"})
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Statut.RETOURNEE)
        self.assertFalse(Facture.objects.filter(commande=commande).exists())

    def test_refus_du_colis_par_le_livreur(self):
        commande = self.confiee_a(self.karim)
        self.client.force_login(self.karim)
        self.client.post(reverse("livraison:course", args=[commande.reference]), {"resultat": "refus", "intact": "on"})
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Statut.RETOURNEE)
        self.assertEqual(self.stock(), (10, 0))

    def test_colis_deja_livre_ne_peut_pas_etre_renote(self):
        commande = self.confiee_a(self.karim)
        self.client.force_login(self.karim)
        page = reverse("livraison:course", args=[commande.reference])
        self.client.post(page, {"resultat": "livre", "montant_encaisse": "98,000"})
        self.assertNotContains(self.client.get(page), "Noter le passage")
        self.client.post(page, {"resultat": "refus"})
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Statut.LIVREE)
        self.assertEqual(TentativeLivraison.objects.filter(commande=commande).count(), 1)

    def test_acces_reserve_aux_livreurs(self):
        self.assertEqual(self.client.get(reverse("livraison:tournee")).status_code, 302)  # anonyme : connexion
        self.client.force_login(fabriquer_client())
        self.assertEqual(self.client.get(reverse("livraison:tournee")).status_code, 403)
        self.client.force_login(self.karim)
        self.assertEqual(self.client.get(reverse("atelier:tableau")).status_code, 302)  # pas d'atelier pour un livreur

    def test_le_livreur_arrive_sur_sa_tournee_apres_connexion(self):
        page = self.client.post(reverse("comptes:connexion"), {"username": "livreur.karim@darna.example", "password": "Livreur-2026!"})
        self.assertRedirects(page, reverse("livraison:tournee"))

    def test_csrf_exige_sur_le_passage(self):
        from django.test import Client
        commande = self.confiee_a(self.karim)
        navigateur = Client(enforce_csrf_checks=True)
        navigateur.force_login(self.karim)
        reponse = navigateur.post(reverse("livraison:course", args=[commande.reference]), {"resultat": "livre"})
        self.assertEqual(reponse.status_code, 403)


class CommandeLivreursDemoTests(TestCase):
    def test_sans_mot_de_passe_rien_n_est_cree(self):
        from io import StringIO

        from django.core.management import call_command
        sortie = StringIO()
        with self.settings():
            import os
            ancien = os.environ.pop("LIVREURS_MOT_DE_PASSE", None)
            try:
                call_command("creer_livreurs_demo", stdout=sortie)
            finally:
                if ancien is not None:
                    os.environ["LIVREURS_MOT_DE_PASSE"] = ancien
        self.assertFalse(Utilisateur.objects.filter(email__startswith="livreur.").exists())

    def test_cree_deux_livreurs_idempotent(self):
        from io import StringIO

        from django.core.management import call_command
        for _ in range(2):
            call_command("creer_livreurs_demo", mot_de_passe="Essai-Livreur-2026", stdout=StringIO())
        livreurs = Utilisateur.objects.filter(email__startswith="livreur.")
        self.assertEqual(livreurs.count(), 2)
        self.assertTrue(all(u.est_livreur and not u.is_staff for u in livreurs))


@override_settings(DEBUG=False)
class PagesErreurTests(BaseCOD):
    """Pages d'erreur du site (et non le texte brut de Django) ; un livreur reçoit 404 pour le colis d'un autre."""

    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import Group

        from apps.comptes.models import GROUPE_LIVREURS
        self.karim = Utilisateur.objects.create_user("livreur.karim@darna.example", "Livreur-2026!", first_name="Karim")
        self.sami = Utilisateur.objects.create_user("livreur.sami@darna.example", "Livreur-2026!", first_name="Sami")
        groupe = Group.objects.get(name=GROUPE_LIVREURS)
        self.karim.groups.add(groupe)
        self.sami.groups.add(groupe)

    def test_adresse_inconnue_page_404_du_site(self):
        page = self.client.get("/cette-page-n-existe-pas/")
        self.assertEqual(page.status_code, 404)
        self.assertContains(page, "Cette page n'existe pas", status_code=404)
        self.assertContains(page, "Voir les coffrets", status_code=404)

    def test_colis_d_un_autre_livreur_page_404_du_site(self):
        commande = self.commande()
        services.enregistrer_appel(commande.pk, "confirme", agent="Salma")
        services.expedier(commande.pk, agent="Salma", livreur="Sami", compte=self.sami)
        self.client.force_login(self.karim)
        page = self.client.get(reverse("livraison:course", args=[commande.reference]))
        self.assertContains(page, "Cette page n'existe pas", status_code=404)

    def test_client_sur_la_tournee_page_403_du_site(self):
        self.client.force_login(fabriquer_client())
        page = self.client.get(reverse("livraison:tournee"))
        self.assertContains(page, "Accès réservé", status_code=403)

    def test_echec_csrf_page_403_du_site(self):
        from django.test import Client
        navigateur = Client(enforce_csrf_checks=True)
        navigateur.force_login(self.karim)
        page = navigateur.post(reverse("livraison:tournee"), {})
        self.assertContains(page, "Le formulaire a expiré", status_code=403)

    def test_page_500_autonome(self):
        from django.template import loader
        gabarit = loader.get_template("500.html")
        html = gabarit.render({})
        self.assertIn("Un souci de notre côté", html)
        self.assertNotIn("{%", html)
