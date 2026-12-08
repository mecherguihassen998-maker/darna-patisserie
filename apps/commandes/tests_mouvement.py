"""Phase 6 : les réponses JSON du panier (tiroir, sélecteur de quantité), la frise de suivi,
et le repli sans JavaScript de la commande en étapes."""

from django.test import TestCase
from django.urls import reverse

from apps.livraison.models import Gouvernorat

from .etats import ModePaiement, Statut
from .frise import frise
from .models import Commande
from .services import changer_statut, valider_commande
from .tests import fabriquer_client, fabriquer_panier, fabriquer_produit

JSON = {"HTTP_ACCEPT": "application/json"}


class PanierJsonTests(TestCase):
    def setUp(self):
        self.produit = fabriquer_produit(stock=5)

    def ajouter(self, quantite=1):
        return self.client.post(reverse("commandes:ajouter", args=[self.produit.sku]), {"quantite": quantite}, **JSON)

    def test_ajout_renvoie_le_compte_et_le_tiroir(self):
        donnees = self.ajouter(2).json()
        self.assertTrue(donnees["ok"])
        self.assertEqual(donnees["nombre"], 2)
        self.assertEqual(donnees["articles"], "2 articles")
        self.assertIn(self.produit.nom, donnees["tiroir"])
        self.assertIn("tiroir__ligne--ajout", donnees["tiroir"])   # la ligne ajoutée est signalée

    def test_ajout_refuse_en_json_sans_redirection(self):
        self.produit.stock = 0
        self.produit.save()
        reponse = self.ajouter()
        self.assertIn(reponse.status_code, (404, 409))

    def test_sans_json_le_formulaire_reste_classique(self):
        self.assertRedirects(self.client.post(reverse("commandes:ajouter", args=[self.produit.sku]), {"quantite": 1}),
                             reverse("commandes:panier"))

    def test_tiroir_vide_puis_rempli(self):
        self.assertContains(self.client.get(reverse("commandes:tiroir")), "encore blanche")
        self.ajouter(1)
        self.assertContains(self.client.get(reverse("commandes:tiroir")), self.produit.nom)

    def test_modifier_une_ligne_en_json(self):
        self.ajouter(1)
        ligne = Commande.objects.get().lignes.get()
        donnees = self.client.post(reverse("commandes:modifier_ligne", args=[ligne.pk]), {"quantite": 3}, **JSON).json()
        self.assertEqual(donnees["ligne"]["quantite"], 3)
        self.assertEqual(donnees["nombre"], 3)
        donnees = self.client.post(reverse("commandes:modifier_ligne", args=[ligne.pk]), {"retirer": "1"}, **JSON).json()
        self.assertIsNone(donnees["ligne"])
        self.assertTrue(donnees["vide"])

    def test_json_exige_le_jeton_csrf(self):
        client = self.client_class(enforce_csrf_checks=True)
        reponse = client.post(reverse("commandes:ajouter", args=[self.produit.sku]), {"quantite": 1}, **JSON)
        self.assertEqual(reponse.status_code, 403)


class FriseTests(TestCase):
    def commande(self, mode):
        panier = fabriquer_panier((fabriquer_produit(), 1))
        return valider_commande(panier.pk, mode, acteur="test")

    def test_cod_tout_juste_recue(self):
        etapes = frise(self.commande(ModePaiement.COD))
        self.assertEqual([e.etat for e in etapes], ["en_cours", "a_venir", "a_venir", "a_venir"])
        self.assertIsNotNone(etapes[0].date)

    def test_carte_payee_puis_en_preparation(self):
        commande = self.commande(ModePaiement.CARTE)
        changer_statut(commande.pk, Statut.PAYEE, acteur="test")
        commande = changer_statut(commande.pk, Statut.EN_PREPARATION, acteur="test")
        self.assertEqual([e.etat for e in frise(commande)], ["fait", "fait", "en_cours", "a_venir", "a_venir"])

    def test_annulee_s_arrete(self):
        commande = self.commande(ModePaiement.COD)
        commande = changer_statut(commande.pk, Statut.ANNULEE, acteur="test")
        etapes = frise(commande)
        self.assertEqual([e.etat for e in etapes], ["fait", "arret"])
        self.assertEqual(etapes[-1].libelle, "Commande annulée")

    def test_livree_tout_est_fait(self):
        commande = self.commande(ModePaiement.COD)
        for statut in (Statut.EN_PREPARATION, Statut.EXPEDIEE, Statut.LIVREE):
            commande = changer_statut(commande.pk, statut, acteur="test")
        self.assertEqual({e.etat for e in frise(commande)}, {"fait"})


class CommandeEnEtapesTests(TestCase):
    def setUp(self):
        self.produit = fabriquer_produit(stock=5)
        self.client.force_login(fabriquer_client())
        self.client.post(reverse("commandes:ajouter", args=[self.produit.sku]), {"quantite": 1})

    def test_trois_etapes_sur_une_page(self):
        page = self.client.get(reverse("commandes:passer_commande"))
        self.assertContains(page, "commande--etapes")
        for titre in ("Le destinataire", "La livraison", "Le paiement"):
            self.assertContains(page, titre)

    def test_avec_erreurs_toutes_les_etapes_restent_ouvertes(self):
        donnees = {"nom_destinataire": "Ines", "telephone": "123", "gouvernorat": Gouvernorat.objects.get(nom="Sfax").pk,
                   "adresse": "Route de Tunis", "mode_paiement": "cod"}
        page = self.client.post(reverse("commandes:passer_commande"), donnees)
        self.assertNotContains(page, "commande--etapes")

    def test_la_confirmation_affiche_la_frise(self):
        donnees = {"nom_destinataire": "Ines", "telephone": "22 123 456", "gouvernorat": Gouvernorat.objects.get(nom="Sfax").pk,
                   "adresse": "Route de Tunis", "mode_paiement": "cod"}
        page = self.client.post(reverse("commandes:passer_commande"), donnees, follow=True)
        self.assertContains(page, 'aria-current="step"')
        self.assertContains(page, "Commande reçue, appel de confirmation")
