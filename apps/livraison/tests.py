"""Paiement à la livraison : appels, préparation, passages du livreur, caisse, cas particuliers."""

import datetime as dt

from django.test import TestCase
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
