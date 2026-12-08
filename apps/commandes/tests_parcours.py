"""Parcours client par le navigateur (client de test Django) : panier, commande, confirmation."""

from django.test import TestCase
from django.urls import reverse

from apps.catalogue.models import Produit
from apps.livraison.models import Gouvernorat

from .etats import Statut
from .models import Commande
from .panier import QUANTITE_MAX_PAR_LIGNE
from .tests import fabriquer_client, fabriquer_produit


class PanierTests(TestCase):
    def setUp(self):
        self.produit = fabriquer_produit(stock=5)

    def ajouter(self, quantite=1, sku=None):
        return self.client.post(reverse("commandes:ajouter", args=[sku or self.produit.sku]), {"quantite": quantite})

    def test_ajout_cree_un_panier_et_compte_les_articles(self):
        reponse = self.ajouter(2)
        self.assertRedirects(reponse, reverse("commandes:panier"))
        panier = Commande.objects.get()
        self.assertEqual(panier.statut, Statut.PANIER)
        self.assertEqual(panier.lignes.get().quantite, 2)
        page = self.client.get(reverse("commandes:panier"))
        self.assertEqual(page.context["panier_nombre"], 2)
        self.assertContains(page, self.produit.nom)

    def test_deux_ajouts_cumulent_la_meme_ligne(self):
        self.ajouter(1)
        self.ajouter(2)
        self.assertEqual(Commande.objects.get().lignes.get().quantite, 3)

    def test_quantite_plafonnee_au_stock(self):
        self.ajouter(50)
        self.assertEqual(Commande.objects.get().lignes.get().quantite, 5)

    def test_quantite_plafonnee_par_ligne(self):
        self.produit.stock = 500
        self.produit.save()
        self.ajouter(500)
        self.assertEqual(Commande.objects.get().lignes.get().quantite, QUANTITE_MAX_PAR_LIGNE)

    def test_produit_epuise_refuse(self):
        epuise = fabriquer_produit(sku="epuise", stock=0)
        reponse = self.ajouter(1, sku=epuise.sku)
        self.assertRedirects(reponse, reverse("catalogue:fiche", args=[epuise.sku]))
        self.assertFalse(Commande.objects.filter(lignes__isnull=False).exists())

    def test_ajout_en_get_refuse(self):
        self.assertEqual(self.client.get(reverse("commandes:ajouter", args=[self.produit.sku])).status_code, 405)

    def test_modifier_et_retirer_une_ligne(self):
        self.ajouter(1)
        ligne = Commande.objects.get().lignes.get()
        self.client.post(reverse("commandes:modifier_ligne", args=[ligne.pk]), {"quantite": 4})
        ligne.refresh_from_db()
        self.assertEqual(ligne.quantite, 4)
        self.client.post(reverse("commandes:modifier_ligne", args=[ligne.pk]), {"retirer": "1"})
        self.assertFalse(Commande.objects.get().lignes.exists())

    def test_on_ne_touche_pas_au_panier_d_un_autre(self):
        autre = self.client_class()
        autre.post(reverse("commandes:ajouter", args=[self.produit.sku]), {"quantite": 1})
        ligne_autre = Commande.objects.get().lignes.get()
        self.ajouter(1)  # crée notre propre panier
        self.client.post(reverse("commandes:modifier_ligne", args=[ligne_autre.pk]), {"retirer": "1"})
        ligne_autre.refresh_from_db()  # toujours là
        self.assertEqual(Commande.objects.count(), 2)

    def test_le_panier_survit_a_la_connexion(self):
        self.ajouter(2)
        client = fabriquer_client()
        client.set_password("Makroudh-2026!")
        client.save()
        self.client.post(reverse("comptes:connexion"), {"username": client.email, "password": "Makroudh-2026!"})
        panier = self.client.get(reverse("commandes:panier"))
        self.assertEqual(panier.context["resume"].nombre_articles, 2)
        self.assertEqual(Commande.objects.get().client, client)


class PasserCommandeTests(TestCase):
    def setUp(self):
        self.produit = fabriquer_produit(prix=45_000, stock=5)
        self.utilisateur = fabriquer_client()
        self.client.force_login(self.utilisateur)
        self.client.post(reverse("commandes:ajouter", args=[self.produit.sku]), {"quantite": 2})

    def donnees(self, **autres):
        base = {"nom_destinataire": "Ines Ben Salah", "telephone": "22 123 456",
                "gouvernorat": Gouvernorat.objects.get(nom="Sfax").pk, "adresse": "Route de Tunis, près du lycée",
                "mode_paiement": "cod"}
        return base | autres

    def test_il_faut_etre_connecte(self):
        self.client.logout()
        reponse = self.client.get(reverse("commandes:passer_commande"))
        self.assertRedirects(reponse, f"{reverse('comptes:connexion')}?next={reverse('commandes:passer_commande')}")

    def test_validation_cod_reserve_le_stock_et_affiche_la_confirmation(self):
        reponse = self.client.post(reverse("commandes:passer_commande"), self.donnees(), follow=True)
        commande = Commande.objects.get()
        self.assertEqual(commande.statut, Statut.A_CONFIRMER)
        self.assertEqual(commande.telephone, "+21622123456")
        self.assertEqual(commande.total_ttc, 90_000 + 9_000 + 1_000)  # 2 coffrets + zone Côte + timbre
        self.assertContains(reponse, commande.reference)
        self.produit.refresh_from_db()
        self.assertEqual((self.produit.stock, self.produit.stock_reserve), (3, 2))
        self.assertEqual(reponse.context["panier_nombre"], 0)  # un nouveau panier vide

    def test_validation_carte(self):
        self.client.post(reverse("commandes:passer_commande"), self.donnees(mode_paiement="carte"))
        self.assertEqual(Commande.objects.get().statut, Statut.VALIDEE)

    def test_plafond_cod_affiche_l_erreur_sans_rien_valider(self):
        cher = fabriquer_produit(sku="plateau-fiancailles", prix=320_000, stock=3)
        self.client.post(reverse("commandes:ajouter", args=[cher.sku]), {"quantite": 1})
        reponse = self.client.post(reverse("commandes:passer_commande"), self.donnees())
        self.assertContains(reponse, "limité à")
        self.assertEqual(Commande.objects.get().statut, Statut.PANIER)

    def test_telephone_invalide(self):
        reponse = self.client.post(reverse("commandes:passer_commande"), self.donnees(telephone="123"))
        self.assertContains(reponse, "8 chiffres")
        self.assertEqual(Commande.objects.get().statut, Statut.PANIER)

    def test_stock_parti_entre_temps(self):
        Produit.objects.filter(pk=self.produit.pk).update(stock=1)
        reponse = self.client.post(reverse("commandes:passer_commande"), self.donnees())
        self.assertContains(reponse, "Il ne reste que 1")
        self.assertEqual(Commande.objects.get().statut, Statut.PANIER)

    def test_panier_vide_renvoie_au_catalogue(self):
        Commande.objects.get().lignes.all().delete()
        self.assertRedirects(self.client.get(reverse("commandes:passer_commande")), reverse("catalogue:liste"))

    def test_confirmation_reservee_au_proprietaire(self):
        self.client.post(reverse("commandes:passer_commande"), self.donnees())
        reference = Commande.objects.get().reference
        self.client.force_login(fabriquer_client("autre@example.tn"))
        self.assertEqual(self.client.get(reverse("commandes:confirmation", args=[reference])).status_code, 404)
