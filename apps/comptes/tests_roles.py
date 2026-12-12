"""Un compte, un rôle : chacun garde son espace et n'entre pas dans celui des autres."""

import json

from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.atelier.forms import comptes_livreurs
from apps.commandes import services as commandes
from apps.commandes.models import Commande
from apps.commandes.tests import fabriquer_client, fabriquer_panier, fabriquer_produit

from .admin import UtilisateurForm
from .models import GROUPE_LIVREURS, Role, Utilisateur

MDP = "Roles-Darna-2026!"


class RolesTests(TestCase):
    def setUp(self):
        self.produit = fabriquer_produit()
        self.cliente = fabriquer_client()
        self.cliente.set_password(MDP)
        self.cliente.save()
        self.equipe = Utilisateur.objects.create_user("salma@darna.example", MDP, is_staff=True, first_name="Salma")
        self.admin = Utilisateur.objects.create_superuser("gerant@darna.example", MDP, first_name="Gérant")
        self.livreur = Utilisateur.objects.create_user("livreur.karim@darna.example", MDP, first_name="Karim")
        self.groupe, _ = Group.objects.get_or_create(name=GROUPE_LIVREURS)
        self.livreur.groups.add(self.groupe)
        self.commande = commandes.valider_commande(fabriquer_panier((self.produit, 1)).pk, "carte", acteur="test")
        self.cod = commandes.valider_commande(fabriquer_panier((self.produit, 1)).pk, "cod", acteur="test")
        Commande.objects.filter(pk=self.cod.pk).update(livreur=self.livreur)

    def statut(self, compte, url, methode="get"):
        self.client.logout()
        if compte:
            self.client.force_login(compte)
        return getattr(self.client, methode)(url).status_code

    def test_un_seul_role_par_compte(self):
        self.assertEqual([u.role for u in (self.cliente, self.equipe, self.admin, self.livreur)],
                         [Role.CLIENT, Role.EQUIPE, Role.ADMIN, Role.LIVREUR])
        self.assertTrue(self.cliente.est_client and not self.cliente.est_equipe and not self.cliente.est_livreur)
        self.assertTrue(self.equipe.est_equipe and not self.equipe.est_client and not self.equipe.est_livreur)
        self.assertTrue(self.livreur.est_livreur and not self.livreur.est_client and not self.livreur.est_equipe)

    def test_matrice_des_acces(self):
        ref = self.commande.reference
        atelier = [reverse("atelier:tableau"), reverse("atelier:caisse"), reverse("atelier:journal_paiement"),
                   reverse("atelier:commande", args=[ref])]
        tournee = [reverse("livraison:tournee"), reverse("livraison:course", args=[self.cod.reference])]
        client = [reverse("commandes:passer_commande"), reverse("commandes:confirmation", args=[ref]),
                  reverse("paiement:retour", args=[ref])]
        attendu = {  # 200 : ouvert ; 403 : refusé ; 302 : envoyé se connecter
            "cliente": {"atelier": 403, "tournee": 403, "client": None, "gestion": 302},
            "equipe": {"atelier": 200, "tournee": 403, "client": 403, "gestion": 302},
            "admin": {"atelier": 200, "tournee": 403, "client": 403, "gestion": 200},
            "livreur": {"atelier": 403, "tournee": 200, "client": 403, "gestion": 302},
        }
        for nom, regles in attendu.items():
            compte = getattr(self, nom)
            for espace, urls in {"atelier": atelier, "tournee": tournee, "client": client, "gestion": ["/gestion/"]}.items():
                for url in urls:
                    with self.subTest(compte=nom, url=url):
                        code = self.statut(compte, url)
                        if regles[espace] is None:
                            self.assertNotEqual(code, 403)
                        else:
                            self.assertEqual(code, regles[espace])

    def test_la_cliente_voit_sa_commande(self):
        self.assertEqual(self.statut(self.cliente, reverse("commandes:confirmation", args=[self.commande.reference])), 200)

    def test_les_comptes_de_travail_ne_paient_ni_n_annulent(self):
        ref = self.commande.reference
        for compte in (self.equipe, self.admin, self.livreur):
            for nom in ("payer", "annuler", "passer_en_livraison"):
                with self.subTest(compte=compte.email, action=nom):
                    self.assertEqual(self.statut(compte, reverse(f"paiement:{nom}", args=[ref]), "post"), 403)

    def test_les_comptes_de_travail_ne_remplissent_pas_de_panier(self):
        url = reverse("commandes:ajouter", args=[self.produit.sku])
        for compte in (self.equipe, self.admin, self.livreur):
            with self.subTest(compte=compte.email):
                self.client.force_login(compte)
                reponse = self.client.post(url, {"quantite": 1}, HTTP_ACCEPT="application/json")
                self.assertEqual(reponse.status_code, 403)
                self.assertIn("compte de travail", json.loads(reponse.content)["message"])
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.post(url, {"quantite": 1}, HTTP_ACCEPT="application/json").status_code, 200)

    def test_les_comptes_de_travail_n_ouvrent_pas_le_panier(self):
        espaces = {self.equipe: "atelier:tableau", self.admin: "atelier:tableau", self.livreur: "livraison:tournee"}
        for compte, espace in espaces.items():
            with self.subTest(compte=compte.email):
                self.client.force_login(compte)
                for url in (reverse("commandes:panier"), reverse("commandes:tiroir")):
                    self.assertRedirects(self.client.get(url), reverse(espace), fetch_redirect_response=False)
                modif = self.client.post(reverse("commandes:modifier_ligne", args=[1]), {"quantite": 2},
                                         HTTP_ACCEPT="application/json")
                self.assertEqual(modif.status_code, 403)
                fiche = self.client.get(reverse("catalogue:fiche", args=[self.produit.sku]))
                self.assertNotContains(fiche, "Ajouter au panier")
                self.assertContains(fiche, "Compte de travail")
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(reverse("commandes:panier")).status_code, 200)
        self.assertContains(self.client.get(reverse("catalogue:fiche", args=[self.produit.sku])), "Ajouter au panier")

    def test_chacun_arrive_dans_son_espace_apres_connexion(self):
        for compte, page in [(self.cliente, "comptes:tableau_de_bord"), (self.equipe, "atelier:tableau"),
                             (self.admin, "atelier:tableau"), (self.livreur, "livraison:tournee")]:
            with self.subTest(compte=compte.email):
                self.client.logout()
                reponse = self.client.post(reverse("comptes:connexion"), {"username": compte.email, "password": MDP})
                self.assertRedirects(reponse, reverse(page), fetch_redirect_response=False)

    def test_mon_compte_selon_le_role(self):
        self.client.force_login(self.equipe)
        page = self.client.get(reverse("comptes:tableau_de_bord"))
        self.assertContains(page, "Mon espace de travail")
        self.assertNotContains(page, "Mes commandes")
        self.assertNotContains(page, 'class="entete__panier"')
        self.client.force_login(self.cliente)
        self.assertContains(self.client.get(reverse("comptes:tableau_de_bord")), "Mes commandes")

    def test_un_livreur_ne_peut_pas_etre_du_personnel(self):
        donnees = {"email": self.livreur.email, "first_name": "Karim", "last_name": "", "telephone": "",
                   "is_active": True, "is_staff": True, "is_superuser": False, "groups": [self.groupe.pk],
                   "user_permissions": [], "date_joined": timezone.now()}
        form = UtilisateurForm(donnees, instance=self.livreur)
        self.assertFalse(form.is_valid())
        self.assertIn("Un livreur ne peut pas être du personnel", str(form.errors))
        donnees["is_staff"] = False
        self.assertTrue(UtilisateurForm(donnees, instance=self.livreur).is_valid())

    def test_un_membre_du_personnel_n_est_jamais_propose_comme_livreur(self):
        self.equipe.groups.add(self.groupe)  # même ajouté au groupe par erreur
        self.assertFalse(Utilisateur.objects.get(pk=self.equipe.pk).est_livreur)
        self.assertEqual(list(comptes_livreurs()), [self.livreur])
