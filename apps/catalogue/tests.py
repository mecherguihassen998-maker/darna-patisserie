from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.comptes.models import Utilisateur

from . import stock
from .importation import FichierInvalide, importer_catalogue
from .models import ImportCatalogue, Produit
from .templatetags.darna import accord, poids, tnd

DEMO = Path(settings.BASE_DIR, "data", "demo", "catalogue_demo.csv").read_bytes()
ENTETE = "sku;nom;occasion;types;prix_ttc;tva;stock_physique;poids_g\n"


def csv(*lignes: str, entete: str = ENTETE) -> bytes:
    return (entete + "\n".join(lignes) + "\n").encode("utf-8")


def raisons_de_rejet(rapport) -> list[str]:
    return [raison for rejet in rapport.rejetees for raison in rejet.raisons]


LIGNE_VALIDE = "vis-test;Coffret test;visite;baklawa|makroudh;32,000;patisserie;10;380"


class ImportCatalogueTests(TestCase):
    def test_le_fichier_de_demo_cree_24_produits(self):
        rapport = importer_catalogue(DEMO, simulation=False)
        self.assertEqual((len(rapport.crees), len(rapport.rejetees)), (24, 0))
        assiette = Produit.objects.get(sku="vis-assortiment-12")
        self.assertEqual((assiette.prix_ttc_millimes, assiette.stock, assiette.nom_ar), (32_000, 40, "علبة الزيارة، 12 قطعة"))
        self.assertEqual(assiette.types.count(), 5)

    def test_reimporter_le_meme_fichier_ne_change_rien(self):
        importer_catalogue(DEMO, simulation=False)
        rapport = importer_catalogue(DEMO, simulation=False)
        self.assertEqual((len(rapport.inchanges), len(rapport.mis_a_jour), len(rapport.crees)), (24, 0, 0))

    def test_la_simulation_n_ecrit_rien_mais_donne_le_meme_rapport(self):
        simulation = importer_catalogue(DEMO, simulation=True)
        self.assertEqual(Produit.objects.count(), 0)
        reel = importer_catalogue(DEMO, simulation=False)
        self.assertEqual(simulation.en_dict(), reel.en_dict())

    def test_upsert_met_a_jour_et_laisse_les_produits_absents(self):
        importer_catalogue(DEMO, simulation=False)
        rapport = importer_catalogue(csv("vis-assortiment-12;Le coffret de la visite;visite;assortiment;33,500;patisserie;40;380"), simulation=False)
        self.assertEqual(rapport.mis_a_jour, ["vis-assortiment-12"])
        self.assertEqual(Produit.objects.get(sku="vis-assortiment-12").prix_ttc_millimes, 33_500)
        self.assertEqual(Produit.objects.count(), 24)  # les 23 autres sont intacts
        self.assertTrue(Produit.objects.get(sku="aid-plateau-classique-1kg").actif)

    def test_chaque_erreur_est_expliquee(self):
        cas = {
            "the-x;Kaak;the;;12,5005;patisserie;5;250": "3 décimales",
            "the-x;Kaak;ramadan;;12,000;patisserie;5;250": "occasion « ramadan » inconnu",
            "the-x;Kaak;the;baklava;12,000;patisserie;5;250": "type(s) inconnu(s) : baklava",
            "the-x;Kaak;the;;12,000;luxe;5;250": "taux de TVA « luxe » inconnu",
            "the-x;Kaak;the;;12,000;patisserie;-4;250": "hors limites",
            "the-x;Kaak;the;;12,000;patisserie;dix;250": "n'est pas un nombre entier",
            "the-x;Kaak;the;;4500000;patisserie;5;250": "virgule oubliée",
            "the-x;Kaak;the;;0;patisserie;5;250": "supérieur à 0",
            "the-x;Kaak;the;;12,000;patisserie;5;0": "poids_g : 0 hors limites",
            ";Kaak;the;;12,000;patisserie;5;250": "sku : obligatoire",
            "The X;Kaak;the;;12,000;patisserie;5;250": "minuscules, chiffres et tirets",
            "the-x;=HYPERLINK(1);the;;12,000;patisserie;5;250": "formule de tableur refusée",
            "the-x;Kaak;the;;12,000;patisserie;5;250;en trop": "Trop de cellules",
        }
        for ligne, attendu in cas.items():
            with self.subTest(ligne=ligne):
                rapport = importer_catalogue(csv(ligne), simulation=False)
                self.assertEqual(len(rapport.rejetees), 1)
                self.assertIn(attendu, " | ".join(raisons_de_rejet(rapport)))
        self.assertEqual(Produit.objects.count(), 0)

    def test_toutes_les_raisons_d_une_ligne_sont_listees(self):
        rapport = importer_catalogue(csv("The X;Kaak;ramadan;;0;luxe;dix;0"), simulation=True)
        self.assertEqual(len(rapport.rejetees[0].raisons), 6)

    def test_une_ligne_fausse_n_empeche_pas_les_autres(self):
        rapport = importer_catalogue(csv(LIGNE_VALIDE, "vis-faux;Faux;ramadan;;1,000;patisserie;1;10"), simulation=False)
        self.assertEqual((rapport.crees, len(rapport.rejetees)), (["vis-test"], 1))

    def test_sku_en_double_dans_le_fichier(self):
        rapport = importer_catalogue(csv(LIGNE_VALIDE, LIGNE_VALIDE), simulation=False)
        self.assertEqual(rapport.crees, ["vis-test"])
        self.assertIn("déjà présent ligne 2", raisons_de_rejet(rapport)[0])

    def test_le_stock_du_fichier_est_le_stock_compte_en_atelier(self):
        importer_catalogue(csv(LIGNE_VALIDE), simulation=False)
        produit = Produit.objects.get(sku="vis-test")
        with transaction.atomic():
            stock.reserver([(produit.pk, 4)])  # une commande en cours réserve 4 coffrets
        importer_catalogue(csv(LIGNE_VALIDE.replace(";10;", ";7;")), simulation=False)
        produit.refresh_from_db()
        self.assertEqual((produit.stock, produit.stock_reserve), (3, 4))  # 7 comptés = 3 disponibles + 4 réservés

    def test_un_inventaire_inferieur_aux_reservations_est_refuse(self):
        importer_catalogue(csv(LIGNE_VALIDE), simulation=False)
        produit = Produit.objects.get(sku="vis-test")
        with transaction.atomic():
            stock.reserver([(produit.pk, 4)])
        rapport = importer_catalogue(csv(LIGNE_VALIDE.replace(";10;", ";2;")), simulation=False)
        self.assertIn("déjà réservés", raisons_de_rejet(rapport)[0])
        produit.refresh_from_db()
        self.assertEqual((produit.stock, produit.stock_reserve), (6, 4))

    def test_virgule_comme_separateur_acceptee(self):
        entete = ENTETE.replace(";", ",")
        rapport = importer_catalogue(csv('vis-test,Coffret test,visite,baklawa,"32,000",patisserie,10,380', entete=entete), simulation=False)
        self.assertEqual(rapport.crees, ["vis-test"])
        self.assertEqual(Produit.objects.get().prix_ttc_millimes, 32_000)

    def test_fichier_refuse_en_entier(self):
        with self.assertRaisesMessage(FichierInvalide, "UTF-8"):
            importer_catalogue((ENTETE + "vis-test;Pâtisserie;visite;;1,000;patisserie;1;10\n").encode("cp1252"))
        with self.assertRaisesMessage(FichierInvalide, "Colonnes obligatoires absentes : prix_ttc"):
            importer_catalogue(b"sku;nom;occasion;tva;stock_physique;poids_g\n")

    def test_chaque_import_est_journalise(self):
        importer_catalogue(DEMO, simulation=True, nom_fichier="demo.csv", auteur="test")
        importer_catalogue(DEMO, simulation=False, nom_fichier="demo.csv", auteur="test")
        self.assertEqual(list(ImportCatalogue.objects.order_by("cree_le").values_list("simulation", "nb_crees")), [(True, 24), (False, 24)])


class EcranImportAdminTests(TestCase):
    def setUp(self):
        self.client.force_login(Utilisateur.objects.create_superuser("admin@darna.example", "un-mot-de-passe-long"))
        self.url = reverse("admin:catalogue_produit_importer")

    def test_simuler_puis_importer(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        envoi = lambda action: self.client.post(self.url, {"action": action, "fichier": SimpleUploadedFile("demo.csv", DEMO)})
        reponse = envoi("simuler")
        self.assertContains(reponse, "Simulation : rien n'a été écrit")
        self.assertEqual(Produit.objects.count(), 0)
        envoi("importer")
        self.assertEqual(Produit.objects.count(), 24)

    def test_reserve_au_personnel(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)


class BoutiqueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        importer_catalogue(DEMO, simulation=False)

    def test_liste_filtrable_par_occasion_et_par_type(self):
        self.assertContains(self.client.get(reverse("catalogue:liste")), "23 coffrets")  # le produit inactif est masqué
        self.assertContains(self.client.get(reverse("catalogue:liste"), {"occasion": "fete"}), "5 coffrets")
        self.assertContains(self.client.get(reverse("catalogue:liste"), {"occasion": "visite", "type": "baklawa"}), "3 coffrets")

    def test_fiche_produit_et_rupture(self):
        self.assertContains(self.client.get(reverse("catalogue:fiche", args=["vis-kaak-warka-350"])), "Épuisé pour l'instant")
        self.assertEqual(self.client.get(reverse("catalogue:fiche", args=["the-samsa-pistache-ete"])).status_code, 404)

    def test_pagination_par_24_en_gardant_les_filtres(self):
        reponse = self.client.get(reverse("catalogue:liste"))
        self.assertEqual(len(reponse.context["page"].object_list), 23)  # 23 produits actifs : une seule page
        self.assertNotContains(reponse, 'class="pagination"')
        with self.settings(DEBUG=True):
            reponse = self.client.get(reverse("catalogue:liste"), {"donnees": "mille", "page": 2})
        self.assertContains(reponse, "Page 2 sur 42")
        self.assertContains(reponse, "?donnees=mille&amp;page=3")

    @override_settings(DEBUG=False)
    def test_la_bascule_de_donnees_est_inactive_en_production(self):
        reponse = self.client.get(reverse("catalogue:liste"), {"donnees": "pire"})
        self.assertContains(reponse, "23 coffrets")
        self.assertNotContains(reponse, "bascule-dev")


class AffichageTests(TestCase):
    def test_montants_poids_et_accords(self):
        self.assertEqual(tnd(1_999_500), "1 999,500 TND")
        self.assertEqual([poids(380), poids(1500), poids(6000)], ["380 g", "1,5 kg", "6 kg"])
        self.assertEqual([accord(0, "coffret", "coffrets"), accord(1, "coffret", "coffrets"), accord(2, "coffret", "coffrets")],
                         ["0 coffret", "1 coffret", "2 coffrets"])
        self.assertEqual(accord(1000, "coffret", "coffrets"), "1 000 coffrets")
