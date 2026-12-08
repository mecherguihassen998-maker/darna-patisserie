"""Paiement par carte de bout en bout : boutique -> passerelle -> notification signée -> boutique.

Le réseau est remplacé par un client en mémoire (apps.noyau.essais.Reseau) : les vraies vues de la
banque et le vrai webhook de la boutique sont appelés, avec les vrais en-têtes et la vraie signature.
"""

import json
import re
import time
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.catalogue.models import Produit
from apps.commandes import services as commandes
from apps.commandes.etats import Statut
from apps.commandes.models import Commande, EtatStock
from apps.commandes.tests import fabriquer_client, fabriquer_panier, fabriquer_produit
from apps.facturation.models import Facture
from apps.livraison.models import Gouvernorat
from apps.noyau import http
from apps.passerelle import services as banque
from apps.passerelle.models import EtatPasserelle, Notification, Paiement

from . import services
from .disjoncteur import PASSERELLE as disjoncteur
from .models import JournalPaiement, Resultat, StatutTentative, TentativePaiement

ACCEPTEE, REFUSEE = "4242 4242 4242 4242", "4000 0000 0000 0002"


class BaseCarte(TestCase):
    def setUp(self):
        cache.clear()
        self.reseau = http.transport
        self.reseau.panne = self.reseau.perdre_notifications = False
        self.produit = fabriquer_produit(stock=5)
        self.client_compte = fabriquer_client()
        self.client.force_login(self.client_compte)

    def commande_validee(self, quantite=2):
        panier = fabriquer_panier((self.produit, quantite))
        return commandes.valider_commande(panier.pk, "carte", acteur="test")

    def payer(self, commande, carte=ACCEPTEE):
        """Le client clique « Payer », arrive sur la page de la banque et saisit la carte."""
        reponse = self.client.post(reverse("paiement:payer", args=[commande.reference]))
        page_banque = reponse["Location"].replace("http://testserver", "")
        return self.client.post(page_banque, {"numero": carte, "expiration": "08/29", "cvc": "123"})

    def recharger(self, commande):
        commande.refresh_from_db()
        self.produit.refresh_from_db()
        return commande


class CarteAccepteeTests(BaseCarte):
    def test_4242_payee_stock_sorti_facture_unique(self):
        commande = self.commande_validee()
        retour = self.payer(commande)
        self.assertTrue(retour["Location"].endswith(reverse("paiement:retour", args=[commande.reference])))
        self.recharger(commande)
        self.assertEqual(commande.statut, Statut.PAYEE)
        self.assertEqual(commande.etat_stock, EtatStock.CONSOMME)
        self.assertEqual((self.produit.stock, self.produit.stock_reserve), (3, 0))
        self.assertEqual(Facture.objects.filter(commande=commande).count(), 1)
        entree = JournalPaiement.objects.get()
        self.assertEqual((entree.resultat, entree.motif, entree.montant), (Resultat.ACCEPTE, "paiement_accepte", commande.total_ttc))

    def test_la_page_de_retour_mene_a_la_confirmation_payee(self):
        commande = self.commande_validee()
        self.payer(commande)
        page = self.client.get(reverse("paiement:retour", args=[commande.reference]), follow=True)
        self.assertContains(page, "Paiement reçu")
        self.assertContains(page, "facture")

    def test_le_client_voit_sa_facture_et_pas_celle_d_un_autre(self):
        commande = self.commande_validee()
        self.payer(commande)
        self.assertContains(self.client.get(reverse("atelier:facture_client", args=[commande.reference])), commande.facture.numero)
        autre = fabriquer_client("autre@example.tn")
        self.client.force_login(autre)
        self.assertEqual(self.client.get(reverse("atelier:facture_client", args=[commande.reference])).status_code, 404)


class CarteRefuseeTests(BaseCarte):
    def test_4000_refusee_la_commande_reste_validee(self):
        commande = self.commande_validee()
        self.payer(commande, REFUSEE)
        self.recharger(commande)
        self.assertEqual(commande.statut, Statut.VALIDEE)
        self.assertEqual(commande.etat_stock, EtatStock.RESERVE)
        self.assertEqual(TentativePaiement.objects.get().statut, StatutTentative.REFUSEE)
        page = self.client.get(reverse("paiement:retour", args=[commande.reference]))
        self.assertContains(page, "La banque a refusé la carte.")
        self.assertContains(page, "Payer à la livraison")

    def test_apres_un_refus_une_autre_carte_ouvre_une_nouvelle_tentative(self):
        commande = self.commande_validee()
        self.payer(commande, REFUSEE)
        self.payer(commande, ACCEPTEE)
        self.assertEqual(self.recharger(commande).statut, Statut.PAYEE)
        self.assertEqual(list(commande.tentatives.values_list("numero", "statut")),
                         [(2, StatutTentative.ACCEPTEE), (1, StatutTentative.REFUSEE)])
        self.assertEqual(Paiement.objects.count(), 2)

    def test_numero_inconnu_rien_ne_change(self):
        commande = self.commande_validee()
        reponse = self.payer(commande, "5555 5555 5555 4444")
        self.assertContains(reponse, "pas une carte de test")
        self.assertEqual(Paiement.objects.get().statut, "en_attente")
        self.assertFalse(Notification.objects.exists())

    def test_passer_en_livraison_rend_le_panier_en_cod(self):
        commande = self.commande_validee()
        self.payer(commande, REFUSEE)
        reponse = self.client.post(reverse("paiement:passer_en_livraison", args=[commande.reference]))
        self.assertRedirects(reponse, reverse("commandes:passer_commande") + "?mode=cod", fetch_redirect_response=False)
        self.assertEqual(self.recharger(commande).statut, Statut.ANNULEE)
        self.assertEqual(self.produit.stock_reserve, 0)
        panier = Commande.objects.get(statut=Statut.PANIER)
        self.assertEqual(panier.lignes.get().quantite, 2)
        page = self.client.get(reverse("commandes:passer_commande") + "?mode=cod")
        self.assertEqual(page.context["form"].initial["mode_paiement"], "cod")


class IdempotenceEtRejeuTests(BaseCarte):
    def test_double_clic_sur_payer_une_seule_transaction(self):
        commande = self.commande_validee()
        premier = self.client.post(reverse("paiement:payer", args=[commande.reference]))
        second = self.client.post(reverse("paiement:payer", args=[commande.reference]))
        self.assertEqual(premier["Location"], second["Location"])
        self.assertEqual(TentativePaiement.objects.count(), 1)
        self.assertEqual(Paiement.objects.count(), 1)

    def test_la_banque_renvoie_la_meme_session_pour_la_meme_cle(self):
        commande = self.commande_validee()
        a, cree_a = banque.creer_paiement(cle_idempotence="k-1", reference=commande.reference, montant=commande.total_ttc,
                                          devise="TND", url_retour="http://x/r", url_notification="http://x/n")
        b, cree_b = banque.creer_paiement(cle_idempotence="k-1", reference=commande.reference, montant=commande.total_ttc,
                                          devise="TND", url_retour="http://x/r", url_notification="http://x/n")
        self.assertEqual((a.pk, cree_a, cree_b), (b.pk, True, False))
        with self.assertRaises(banque.DemandeInvalide):  # même clé, autre montant : refusé
            banque.creer_paiement(cle_idempotence="k-1", reference=commande.reference, montant=1, devise="TND",
                                  url_retour="http://x/r", url_notification="http://x/n")

    def test_rejouer_la_notification_ne_change_rien(self):
        commande = self.commande_validee()
        self.payer(commande)
        notification = Notification.objects.get()
        for _ in range(2):
            self.assertTrue(banque.envoyer(notification))  # la banque renvoie le même événement
        self.assertEqual(Facture.objects.count(), 1)
        self.assertEqual((self.recharger(commande).statut, self.produit.stock), (Statut.PAYEE, 3))
        self.assertEqual(list(JournalPaiement.objects.order_by("pk").values_list("motif", flat=True)),
                         ["paiement_accepte", "deja_traite", "deja_traite"])


class WebhookTests(BaseCarte):
    def notifier(self, corps: dict, *, secret_ok=True, horodatage=None):
        brut = json.dumps(corps).encode()
        signature = banque.signer(brut, horodatage) if secret_ok else "t=1,v1=" + "0" * 64
        return self.client.post(reverse("paiement:notification"), brut, content_type="application/json",
                                headers={"X-Passerelle-Signature": signature})

    def corps(self, commande, tentative, **modif):
        return {"evenement_id": "evt_test", "type": "paiement.accepte", "paiement_id": tentative.identifiant_passerelle,
                "reference": commande.reference, "montant": commande.total_ttc, "devise": "TND", **modif}

    def preparer(self):
        commande = self.commande_validee()
        self.client.post(reverse("paiement:payer", args=[commande.reference]))
        return commande, TentativePaiement.objects.get()

    def test_signature_invalide_refusee_sans_explication(self):
        commande, tentative = self.preparer()
        reponse = self.notifier(self.corps(commande, tentative), secret_ok=False)
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(reponse.content.decode(), "Requête refusée.")
        self.assertEqual(self.recharger(commande).statut, Statut.VALIDEE)
        self.assertEqual(JournalPaiement.objects.get().motif, "signature_invalide")

    def test_horodatage_trop_ancien_refuse(self):
        commande, tentative = self.preparer()
        self.assertEqual(self.notifier(self.corps(commande, tentative), horodatage=int(time.time()) - 3600).status_code, 400)
        self.assertEqual(JournalPaiement.objects.get().motif, "horodatage_hors_delai")

    def test_montant_devise_reference_paiement_verifies(self):
        commande, tentative = self.preparer()
        cas = [({"montant": commande.total_ttc - 1}, "montant_incorrect"), ({"devise": "EUR"}, "devise_incorrecte"),
               ({"reference": "DAR-INCONNU"}, "reference_inconnue"), ({"paiement_id": "pay_autre"}, "paiement_inconnu")]
        for i, (modif, motif) in enumerate(cas):
            with self.subTest(motif=motif):
                reponse = self.notifier(self.corps(commande, tentative, evenement_id=f"evt_{i}", **modif))
                self.assertEqual(reponse.status_code, 400)
                self.assertEqual(JournalPaiement.objects.latest("pk").motif, motif)
        self.assertEqual(self.recharger(commande).statut, Statut.VALIDEE)

    def test_get_refuse_et_pas_de_csrf_requis_pour_la_banque(self):
        self.assertEqual(self.client.get(reverse("paiement:notification")).status_code, 405)
        commande, tentative = self.preparer()
        from django.test import Client
        strict = Client(enforce_csrf_checks=True)
        brut = json.dumps(self.corps(commande, tentative)).encode()
        reponse = strict.post(reverse("paiement:notification"), brut, content_type="application/json",
                              headers={"X-Passerelle-Signature": banque.signer(brut)})
        self.assertEqual(reponse.status_code, 200)

    def test_aucun_numero_de_carte_stocke_nulle_part(self):
        commande = self.commande_validee()
        self.payer(commande)
        self.assertEqual(Paiement.objects.get().carte_fin, "4242")
        textes = [n.corps for n in Notification.objects.all()]
        textes += [json.dumps(list(JournalPaiement.objects.values()), default=str), json.dumps(list(TentativePaiement.objects.values()), default=str)]
        for texte in textes:
            self.assertIsNone(re.search(r"\d{12,19}", texte.replace(" ", "")))


class PanneEtDisjoncteurTests(BaseCarte):
    def donnees(self, mode="carte"):
        return {"nom_destinataire": "Ines Ben Salah", "telephone": "22 123 456",
                "gouvernorat": Gouvernorat.objects.get(nom="Sousse").pk, "adresse": "12 rue des Oliviers, Sousse", "mode_paiement": mode}

    def remplir_panier(self):
        self.client.post(reverse("commandes:ajouter", args=[self.produit.sku]), {"quantite": 2})

    def test_banque_injoignable_message_clair_panier_garde_cod_propose(self):
        self.remplir_panier()
        self.reseau.panne = True
        page = self.client.post(reverse("commandes:passer_commande"), self.donnees())
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "momentanément indisponible")
        self.assertEqual(page.context["form"]["mode_paiement"].value(), "cod")
        self.assertEqual(Commande.objects.get(statut=Statut.ANNULEE).etat_stock, EtatStock.LIBERE)
        self.assertEqual(Commande.objects.get(statut=Statut.PANIER).lignes.get().quantite, 2)
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.stock_reserve, 0)
        # le client choisit le COD : ça marche avec le même panier
        self.client.post(reverse("commandes:passer_commande"), self.donnees("cod"))
        self.assertTrue(Commande.objects.filter(statut=Statut.A_CONFIRMER).exists())

    def test_panne_simulee_dans_l_admin_de_la_banque(self):
        EtatPasserelle.objects.update_or_create(pk=1, defaults={"en_panne": True})
        commande = self.commande_validee()
        reponse = self.client.post(reverse("paiement:payer", args=[commande.reference]), follow=True)
        self.assertContains(reponse, "ne répond pas")
        self.assertEqual(self.recharger(commande).statut, Statut.VALIDEE)

    def test_le_disjoncteur_s_ouvre_apres_5_echecs_puis_n_appelle_plus(self):
        self.reseau.panne = True
        commande = self.commande_validee()
        for _ in range(5):
            self.client.post(reverse("paiement:payer", args=[commande.reference]))
        self.assertEqual(disjoncteur.etat(), "ouvert")
        appels = len(self.reseau.appels)
        self.remplir_panier()
        page = self.client.post(reverse("commandes:passer_commande"), self.donnees())
        self.assertContains(page, "momentanément indisponible")
        self.assertEqual(len([a for a in self.reseau.appels[appels:] if a[1].startswith("/passerelle/")]), 0)
        self.assertFalse(Commande.objects.filter(statut=Statut.VALIDEE).exclude(pk=commande.pk).exists())

    def test_demi_ouvert_un_essai_reussi_referme(self):
        for _ in range(5):
            disjoncteur.echec()
        cache.set(disjoncteur._ouvert_le, time.time() - 31, None)
        self.assertEqual(disjoncteur.etat(), "demi-ouvert")
        commande = self.commande_validee()
        self.client.post(reverse("paiement:payer", args=[commande.reference]))
        self.assertEqual(disjoncteur.etat(), "ferme")


class RetourEtRapprochementTests(BaseCarte):
    def test_la_page_de_retour_n_ecrit_rien_et_le_rapprochement_paie(self):
        self.reseau.perdre_notifications = True
        commande = self.commande_validee()
        self.payer(commande)
        page = self.client.get(reverse("paiement:retour", args=[commande.reference]))
        self.assertContains(page, "Vérification en cours")
        self.assertContains(page, 'http-equiv="refresh"')
        self.assertEqual(self.recharger(commande).statut, Statut.VALIDEE)  # le navigateur ne paie jamais
        Commande.objects.filter(pk=commande.pk).update(expire_le=timezone.now() - timedelta(minutes=1))
        entrees = services.rapprocher()
        self.assertEqual([e.motif for e in entrees], ["paiement_tardif_reactive"])
        self.assertEqual(self.recharger(commande).statut, Statut.PAYEE)

    def test_la_confirmation_affiche_une_commande_echue_comme_expiree(self):  # T8, vérification paresseuse
        commande = self.commande_validee()
        Commande.objects.filter(pk=commande.pk).update(expire_le=timezone.now() - timedelta(seconds=1))
        page = self.client.get(reverse("commandes:confirmation", args=[commande.reference]))
        self.assertContains(page, "Le délai de paiement est passé.")
        self.assertEqual(self.recharger(commande).statut, Statut.EXPIREE)
        self.assertEqual(self.produit.stock_reserve, 0)

    def test_retour_sans_payer(self):
        commande = self.commande_validee()
        self.client.post(reverse("paiement:payer", args=[commande.reference]))
        page = self.client.get(reverse("paiement:retour", args=[commande.reference]))
        self.assertContains(page, "Le paiement n'a pas été fait.")

    def test_paiement_tardif_stock_parti_rembourse(self):
        self.reseau.perdre_notifications = True
        commande = self.commande_validee(quantite=5)
        self.payer(commande)
        commandes.expirer_commandes_echues(maintenant=timezone.now() + timedelta(minutes=16))
        Produit.objects.filter(pk=self.produit.pk).update(stock=0)  # vendu à quelqu'un d'autre
        self.reseau.perdre_notifications = False
        banque.envoyer(Notification.objects.get())
        self.assertEqual(self.recharger(commande).statut, Statut.REMBOURSEE)
        self.assertEqual(JournalPaiement.objects.latest("pk").motif, "paiement_tardif_rembourse")

    def test_annulee_puis_payee_dans_un_autre_onglet(self):
        commande = self.commande_validee()
        reponse = self.client.post(reverse("paiement:payer", args=[commande.reference]))
        page_banque = reponse["Location"].replace("http://testserver", "")
        self.client.post(reverse("paiement:annuler", args=[commande.reference]))
        self.client.post(page_banque, {"numero": ACCEPTEE, "expiration": "08/29", "cvc": "123"})
        self.assertEqual(self.recharger(commande).statut, Statut.ANNULEE)
        self.assertEqual(JournalPaiement.objects.get().motif, "commande_annulee_a_rembourser")


class PasserelleApiTests(TestCase):
    def test_cle_api_obligatoire(self):
        reponse = self.client.post("/passerelle/api/paiements/", b"{}", content_type="application/json",
                                   headers={"Authorization": "Bearer mauvaise", "Idempotency-Key": "x"})
        self.assertEqual(reponse.status_code, 401)

    def test_cle_d_idempotence_obligatoire(self):
        from django.conf import settings
        reponse = self.client.post("/passerelle/api/paiements/", b"{}", content_type="application/json",
                                   headers={"Authorization": f"Bearer {settings.PASSERELLE['CLE_API']}"})
        self.assertEqual(reponse.status_code, 400)
