from decimal import ROUND_HALF_UP, Decimal

from django.test import SimpleTestCase

from .argent import Montant, MontantInvalide
from .tva import LigneTaxable, ht_depuis_ttc, ventiler


class MontantTests(SimpleTestCase):
    def test_lecture_et_affichage_en_millimes(self):
        self.assertEqual(Montant.depuis_dinars("12,500").millimes, 12_500)
        self.assertEqual(Montant.depuis_dinars("1250.5").millimes, 1_250_500)
        self.assertEqual(str(Montant(1_250_500)), "1 250,500 TND")
        self.assertEqual(str(Montant(-7_000)), "-7,000 TND")

    def test_les_floats_sont_refuses(self):
        with self.assertRaises(MontantInvalide):
            Montant.depuis_dinars(12.5)
        with self.assertRaises(MontantInvalide):
            Montant(12.5)

    def test_plus_de_trois_decimales_refuse(self):
        with self.assertRaises(MontantInvalide):
            Montant.depuis_dinars("1,2345")

    def test_valeurs_non_finies_refusees(self):
        for saisie in ("Infinity", "-inf", "NaN"):
            with self.subTest(saisie=saisie), self.assertRaises(MontantInvalide):
                Montant.depuis_dinars(saisie)

    def test_arithmetique_entiere(self):
        self.assertEqual(Montant(45_000) * 3 + Montant(7_000), Montant(142_000))


class TVATests(SimpleTestCase):
    def test_ht_plus_tva_egale_ttc_sur_toutes_les_valeurs(self):
        for taux in (0, 700, 1300, 1900):
            for ttc in range(0, 30_001, 7):
                ligne = LigneTaxable("x", 1, ttc, taux)
                self.assertEqual(ligne.ht + ligne.tva, ttc)

    def test_arrondi_identique_a_un_calcul_decimal_de_reference(self):
        for taux in (700, 1900):
            for ttc in range(0, 50_001, 13):
                attendu = (Decimal(ttc) / (Decimal(1) + Decimal(taux) / 10_000)).quantize(Decimal(1), ROUND_HALF_UP)
                self.assertEqual(ht_depuis_ttc(ttc, taux), int(attendu), f"ttc={ttc} taux={taux}")

    def test_facture_a_deux_taux_et_timbre(self):
        # 2 coffrets à 45,000 (7 %) + 1 boîte à 18,500 (7 %) + livraison 7,000 (19 %) + timbre 1,000
        lignes = [
            LigneTaxable("Coffret de la Visite", 2, 45_000, 700),
            LigneTaxable("Le Petit Mot", 1, 18_500, 700),
            LigneTaxable("Livraison Grand Tunis", 1, 7_000, 1900),
        ]
        v = ventiler(lignes, timbre_millimes=1_000)
        self.assertEqual(v.total_ttc, 116_500)
        t7, t19 = v.par_taux
        self.assertEqual((t7.taux_pb, t7.ht, t7.tva, t7.ttc), (700, 101_402, 7_098, 108_500))
        self.assertEqual((t19.taux_pb, t19.ht, t19.tva, t19.ttc), (1900, 5_882, 1_118, 7_000))
        self.assertEqual(v.total_ht + v.total_tva + v.timbre, v.total_ttc)
