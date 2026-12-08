import threading
from datetime import timedelta
from itertools import product
from unittest import skipUnless

from django.db import close_old_connections, connection
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from apps.catalogue.models import Occasion, Produit, TauxTVA
from apps.catalogue.stock import StockInsuffisant
from apps.comptes.models import Utilisateur
from apps.facturation.models import Avoir, Facture
from apps.livraison.models import Gouvernorat

from . import services
from .etats import FINAUX, TRANSITIONS, ModePaiement, Statut, TransitionRefusee, decider
from .models import Commande, EtatStock, JournalTransition, LigneCommande

CARTE, COD = ModePaiement.CARTE, ModePaiement.COD


# --- Fabriques de test ------------------------------------------------------------------

def fabriquer_produit(sku="coffret-visite", prix=45_000, stock=10):
    return Produit.objects.create(
        sku=sku, nom=sku.replace("-", " ").title(), prix_ttc_millimes=prix, stock=stock, poids_g=400,
        taux_tva=TauxTVA.objects.get(code="patisserie"), occasion=Occasion.objects.get(slug="visite"),
    )


def fabriquer_client(email="ines@example.tn"):
    client, _ = Utilisateur.objects.get_or_create(email=email, defaults={"first_name": "Ines", "telephone": "+21622123456"})
    return client


def fabriquer_panier(*lignes, gouvernorat="Tunis", client=True):
    commande = Commande.objects.create(
        client=fabriquer_client() if client else None,
        gouvernorat=Gouvernorat.objects.get(nom=gouvernorat), nom_destinataire="Ines Ben Salah",
        telephone="+216 00 000 000", adresse="Rue de test, Ariana",
    )
    for produit, quantite in lignes:
        LigneCommande.objects.create(commande=commande, produit=produit, quantite=quantite)
    return commande


def recharger(*objets):
    for o in objets:
        o.refresh_from_db()


# --- La table de transitions (fonction pure) ---------------------------------------------

class MachineAEtatsTests(SimpleTestCase):
    def test_chaque_transition_de_la_table_est_acceptee_pour_ses_modes(self):
        for (depuis, vers), regle in TRANSITIONS.items():
            for mode in regle.modes:
                decider(depuis, vers, mode)  # ne lève pas

    def test_toute_transition_hors_table_est_refusee(self):
        for depuis, vers, mode in product(Statut, Statut, ModePaiement):
            regle = TRANSITIONS.get((depuis, vers))
            if regle and mode in regle.modes and depuis not in FINAUX:
                continue
            with self.assertRaises(TransitionRefusee, msg=f"{depuis}->{vers} ({mode})"):
                decider(depuis, vers, mode)

    def test_les_statuts_finaux_n_ont_aucune_sortie(self):
        for final in FINAUX:
            self.assertFalse([v for (d, v) in TRANSITIONS if d == final])

    def test_le_mode_de_paiement_est_respecte(self):
        with self.assertRaises(TransitionRefusee):
            decider(Statut.PANIER, Statut.VALIDEE, COD)
        with self.assertRaises(TransitionRefusee):
            decider(Statut.PANIER, Statut.A_CONFIRMER, CARTE)


# --- Validation ------------------------------------------------------------------------

class ValidationTests(TestCase):
    def setUp(self):
        self.coffret = fabriquer_produit(stock=5)

    def test_validation_carte_reserve_le_stock_et_fige_le_total(self):
        panier = fabriquer_panier((self.coffret, 2))
        avant = timezone.now()
        commande = services.valider_commande(panier.pk, CARTE, acteur="client")
        recharger(self.coffret)
        self.assertEqual((self.coffret.stock, self.coffret.stock_reserve), (3, 2))
        self.assertEqual(commande.statut, Statut.VALIDEE)
        self.assertEqual(commande.total_ttc, 2 * 45_000 + 7_000 + 1_000)
        self.assertTrue(commande.reference.startswith("DAR-"))
        self.assertAlmostEqual(commande.expire_le - avant, timedelta(minutes=15), delta=timedelta(seconds=5))

    def test_le_panier_ne_reserve_rien(self):
        fabriquer_panier((self.coffret, 3))
        recharger(self.coffret)
        self.assertEqual((self.coffret.stock, self.coffret.stock_reserve), (5, 0))

    def test_cod_au_dessus_du_plafond_est_refuse_sans_rien_reserver(self):
        cher = fabriquer_produit("plateau-fiancailles", prix=160_000, stock=5)
        panier = fabriquer_panier((cher, 2))  # 320 + 7 + 1 > 300 TND
        with self.assertRaisesMessage(services.ValidationImpossible, "limité à 300,000 TND"):
            services.valider_commande(panier.pk, COD, acteur="client")
        recharger(cher, panier)
        self.assertEqual((cher.stock_reserve, panier.statut), (0, Statut.PANIER))

    def test_un_compte_est_obligatoire_pour_valider(self):
        panier = fabriquer_panier((self.coffret, 1), client=False)
        with self.assertRaisesMessage(services.ValidationImpossible, "Connectez-vous"):
            services.valider_commande(panier.pk, CARTE, acteur="client")
        recharger(self.coffret)
        self.assertEqual(self.coffret.stock_reserve, 0)

    def test_panier_vide_refuse(self):
        panier = fabriquer_panier()
        with self.assertRaisesMessage(services.ValidationImpossible, "vide"):
            services.valider_commande(panier.pk, CARTE, acteur="client")

    def test_stock_insuffisant_sur_une_ligne_annule_toutes_les_reservations(self):
        rare = fabriquer_produit("petit-mot", prix=18_500, stock=1)
        panier = fabriquer_panier((self.coffret, 2), (rare, 2))
        with self.assertRaises(StockInsuffisant):
            services.valider_commande(panier.pk, CARTE, acteur="client")
        recharger(self.coffret, rare)
        self.assertEqual((self.coffret.stock, self.coffret.stock_reserve, rare.stock), (5, 0, 1))

    def test_dernier_article_un_seul_gagnant(self):  # T17, version séquentielle
        dernier = fabriquer_produit("coffret-aid", stock=1)
        a, b = fabriquer_panier((dernier, 1)), fabriquer_panier((dernier, 1))
        services.valider_commande(a.pk, CARTE, acteur="client")
        with self.assertRaises(StockInsuffisant):
            services.valider_commande(b.pk, COD, acteur="client")
        recharger(dernier)
        self.assertEqual((dernier.stock, dernier.stock_reserve), (0, 1))

    def test_double_validation_refusee_et_journalisee(self):
        panier = fabriquer_panier((self.coffret, 1))
        services.valider_commande(panier.pk, CARTE, acteur="client")
        with self.assertRaises(TransitionRefusee):
            services.valider_commande(panier.pk, CARTE, acteur="client")
        refus = JournalTransition.objects.get(commande=panier, accepte=False)
        self.assertEqual((refus.depuis, refus.vers), (Statut.VALIDEE, Statut.VALIDEE))


# --- Cycle de vie : carte -----------------------------------------------------------------

class CycleCarteTests(TestCase):
    def setUp(self):
        self.coffret = fabriquer_produit(stock=4)
        self.commande = services.valider_commande(fabriquer_panier((self.coffret, 2)).pk, CARTE, acteur="client")

    def test_paiement_consomme_la_reservation_et_emet_la_facture(self):
        services.changer_statut(self.commande.pk, Statut.PAYEE, acteur="passerelle")
        recharger(self.coffret, self.commande)
        self.assertEqual((self.coffret.stock, self.coffret.stock_reserve), (2, 0))
        self.assertEqual(self.commande.etat_stock, EtatStock.CONSOMME)
        facture = Facture.objects.get(commande=self.commande)
        self.assertEqual(facture.total_ttc, self.commande.total_ttc)

    def test_transition_interdite_refusee_et_journalisee(self):
        with self.assertRaises(TransitionRefusee):
            services.changer_statut(self.commande.pk, Statut.LIVREE, acteur="admin:test")
        recharger(self.commande)
        self.assertEqual(self.commande.statut, Statut.VALIDEE)
        self.assertTrue(JournalTransition.objects.filter(commande=self.commande, accepte=False, vers=Statut.LIVREE).exists())

    def test_expiration_libere_le_stock(self):
        plus_tard = self.commande.expire_le + timedelta(seconds=1)
        self.assertEqual(services.expirer_commandes_echues(plus_tard), [self.commande.reference])
        recharger(self.coffret, self.commande)
        self.assertEqual((self.commande.statut, self.coffret.stock, self.coffret.stock_reserve), (Statut.EXPIREE, 4, 0))

    def test_verification_paresseuse_a_la_lecture(self):
        services.expirer_si_echue(self.commande, self.commande.expire_le + timedelta(minutes=1))
        recharger(self.commande)
        self.assertEqual(self.commande.statut, Statut.EXPIREE)

    def test_paiement_tardif_reactive_si_stock_disponible(self):
        services.changer_statut(self.commande.pk, Statut.EXPIREE, acteur="systeme:expiration")
        commande = services.traiter_paiement_tardif(self.commande.pk, acteur="passerelle")
        recharger(self.coffret)
        self.assertEqual(commande.statut, Statut.PAYEE)
        self.assertEqual((self.coffret.stock, self.coffret.stock_reserve), (2, 0))
        self.assertTrue(Facture.objects.filter(commande=commande).exists())

    def test_paiement_tardif_rembourse_si_stock_epuise(self):
        services.changer_statut(self.commande.pk, Statut.EXPIREE, acteur="systeme:expiration")
        Produit.objects.filter(pk=self.coffret.pk).update(stock=1)  # vendu à quelqu'un d'autre entre-temps
        commande = services.traiter_paiement_tardif(self.commande.pk, acteur="passerelle")
        self.assertEqual(commande.statut, Statut.REMBOURSEE)
        self.assertFalse(Facture.objects.filter(commande=commande).exists())

    def test_retour_intact_remet_en_stock_et_emet_un_avoir(self):
        for statut in (Statut.PAYEE, Statut.EN_PREPARATION, Statut.EXPEDIEE, Statut.LIVREE, Statut.RETOURNEE):
            services.changer_statut(self.commande.pk, statut, acteur="admin:test")
        recharger(self.coffret)
        self.assertEqual(self.coffret.stock, 4)
        avoir = Avoir.objects.get(facture__commande=self.commande)
        self.assertEqual(avoir.total_ttc, self.commande.total_ttc)

    def test_retour_abime_ne_remet_pas_en_stock(self):
        for statut in (Statut.PAYEE, Statut.EN_PREPARATION, Statut.EXPEDIEE, Statut.LIVREE):
            services.changer_statut(self.commande.pk, statut, acteur="admin:test")
        services.changer_statut(self.commande.pk, Statut.RETOURNEE, acteur="admin:test", intact=False)
        recharger(self.coffret)
        self.assertEqual(self.coffret.stock, 2)
        self.assertTrue(Avoir.objects.filter(facture__commande=self.commande).exists())


# --- Cycle de vie : paiement à la livraison ----------------------------------------------

class CycleCODTests(TestCase):
    def setUp(self):
        self.coffret = fabriquer_produit(stock=3)
        self.commande = services.valider_commande(fabriquer_panier((self.coffret, 1)).pk, COD, acteur="client")

    def test_facture_emise_seulement_a_la_livraison_encaissee(self):
        for statut in (Statut.EN_PREPARATION, Statut.EXPEDIEE):
            services.changer_statut(self.commande.pk, statut, acteur="admin:test")
            self.assertFalse(Facture.objects.filter(commande=self.commande).exists())
        services.changer_statut(self.commande.pk, Statut.LIVREE, acteur="livreur", motif="Encaissé 53,000")
        recharger(self.coffret)
        self.assertEqual((self.coffret.stock, self.coffret.stock_reserve), (2, 0))
        self.assertTrue(Facture.objects.filter(commande=self.commande).exists())

    def test_colis_retourne_libere_la_reservation_sans_facture(self):
        for statut in (Statut.EN_PREPARATION, Statut.EXPEDIEE, Statut.RETOURNEE):
            services.changer_statut(self.commande.pk, statut, acteur="admin:test")
        recharger(self.coffret)
        self.assertEqual((self.coffret.stock, self.coffret.stock_reserve), (3, 0))
        self.assertFalse(Facture.objects.filter(commande=self.commande).exists())

    def test_annulation_puis_relance_est_idempotente(self):
        services.changer_statut(self.commande.pk, Statut.ANNULEE, acteur="admin:test")
        with self.assertRaises(TransitionRefusee):  # statut final
            services.changer_statut(self.commande.pk, Statut.ANNULEE, acteur="admin:test")
        recharger(self.coffret)
        self.assertEqual((self.coffret.stock, self.coffret.stock_reserve), (3, 0))


# --- T17 : deux acheteurs, le dernier coffret, en parallèle (PostgreSQL) -----------------

@skipUnless(connection.vendor == "postgresql", "Verrous de ligne réels : lancer avec DATABASE_URL=postgres://… (voir docs)")
class ConcurrenceDernierArticleTests(TransactionTestCase):
    def test_deux_acheteurs_simultanes_un_seul_reussit(self):
        dernier = fabriquer_produit("coffret-aid-dernier", stock=1)
        paniers = [fabriquer_panier((dernier, 1)).pk for _ in range(2)]
        depart = threading.Barrier(2)
        resultats = []

        def acheter(pk):
            try:
                depart.wait()
                services.valider_commande(pk, CARTE, acteur="client")
                resultats.append("ok")
            except StockInsuffisant:
                resultats.append("rupture")
            finally:
                close_old_connections()
                connection.close()

        fils = [threading.Thread(target=acheter, args=(pk,)) for pk in paniers]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        recharger(dernier)
        self.assertEqual(sorted(resultats), ["ok", "rupture"])
        self.assertEqual((dernier.stock, dernier.stock_reserve), (0, 1))
