from django.db import transaction
from django.test import TestCase

from apps.commandes import services
from apps.commandes.etats import ModePaiement, Statut
from apps.commandes.tests import fabriquer_panier, fabriquer_produit

from .models import Facture, SuppressionInterdite
from .services import IncoherenceMontant, emettre_avoir, emettre_facture, prochain_numero


def commande_payee(produit, quantite=1):
    commande = services.valider_commande(fabriquer_panier((produit, quantite)).pk, ModePaiement.CARTE, acteur="client")
    return services.changer_statut(commande.pk, Statut.PAYEE, acteur="passerelle")


class NumerotationTests(TestCase):
    def test_numeros_continus_par_serie(self):
        coffret = fabriquer_produit(stock=10)
        numeros = [commande_payee(coffret).facture.numero for _ in range(3)]
        annee = numeros[0].split("-")[1]
        self.assertEqual(numeros, [f"F-{annee}-00000{i}" for i in (1, 2, 3)])

    def test_un_echec_ne_laisse_pas_de_trou(self):
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                prochain_numero("F", 2026)
                raise RuntimeError("la création de la facture échoue")
        with transaction.atomic():
            self.assertEqual(prochain_numero("F", 2026), "F-2026-000001")

    def test_les_avoirs_ont_leur_propre_serie(self):
        facture = commande_payee(fabriquer_produit(stock=2)).facture
        avoir = emettre_avoir(facture, "Annulation client")
        self.assertTrue(avoir.numero.startswith("AV-"))
        self.assertTrue(avoir.numero.endswith("000001"))


class FactureTests(TestCase):
    def setUp(self):
        self.commande = commande_payee(fabriquer_produit(stock=5), quantite=2)

    def test_une_seule_facture_par_commande(self):
        self.assertEqual(emettre_facture(self.commande).pk, self.commande.facture.pk)
        self.assertEqual(Facture.objects.filter(commande=self.commande).count(), 1)

    def test_ht_plus_tva_plus_timbre_egale_ttc(self):
        f = self.commande.facture
        self.assertEqual(f.total_ht + f.total_tva + f.timbre_fiscal, f.total_ttc)
        self.assertEqual(f.total_ttc, self.commande.total_ttc)
        self.assertEqual(set(f.ventilation), {"700", "1900"})
        for ligne in f.lignes.all():
            self.assertEqual(ligne.ht + ligne.tva, ligne.ttc)

    def test_une_facture_ne_se_supprime_pas(self):
        with self.assertRaises(SuppressionInterdite):
            self.commande.facture.delete()

    def test_total_incoherent_refuse(self):
        autre = services.valider_commande(fabriquer_panier((fabriquer_produit("autre", stock=1), 1)).pk, ModePaiement.CARTE, acteur="client")
        autre.total_ttc += 1  # simulation d'une corruption du total figé
        with self.assertRaises(IncoherenceMontant):
            emettre_facture(autre)
