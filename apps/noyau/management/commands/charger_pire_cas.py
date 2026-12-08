"""Jeu de données « pire cas » pour éprouver l'atelier, les bons et la facture (développement seulement).

Crée, pour le compte indiqué, deux commandes contre-remboursement remplies jusqu'aux limites
du schéma : nom de 120 caractères, adresse de 255, téléphone de 20, nom en arabe, une ligne
par produit en stock. La première est livrée (donc facturée), la seconde attend l'appel.

    python manage.py charger_pire_cas --email demo.capture@darna.example
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.catalogue.models import Produit
from apps.commandes import services as commandes
from apps.commandes.models import Commande, LigneCommande
from apps.comptes.models import Utilisateur
from apps.livraison import services as livraison
from apps.livraison.services import montant_a_encaisser
from apps.livraison.models import Gouvernorat

NOM = "Aleksandra Wiśniewska-Kowalczyk épouse Ben Abdelkader-Bouguerra (عائلة بن عبد القادر بوقرة), chez Mme Jo"[:120]
ADRESSE = (
    "Résidence Les Jardins d'El Menzah, bloc C, escalier 4, 3e étage, appartement 12, "
    "rue Abou el Kacem Chebbi prolongée (derrière la pharmacie de nuit), "
    "2037 El Menzah VII, نهج أبو القاسم الشابي، المنزه السابع، أريانة"
)[:255]
TELEPHONE = "+216 (0)71 123 456 7"[:20]


class Command(BaseCommand):
    help = "Crée deux commandes « pire cas » (DEBUG uniquement)."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)

    def handle(self, *args, email, **options):
        if not settings.DEBUG:
            raise CommandError("Jeu de données de développement : refusé hors DEBUG.")
        client = Utilisateur.objects.get(email=email)
        # Le plafond du paiement à la livraison borne le total : on prend les produits les moins
        # chers jusqu'à s'en approcher, pour un maximum de lignes.
        plafond = commandes.regles()["COD_MONTANT_MAX_MILLIMES"] - 40_000
        produits, total = [], 0
        for produit in Produit.objects.filter(stock__gte=2).order_by("prix_ttc_millimes"):
            if total + produit.prix_ttc_millimes > plafond:
                break
            produits.append(produit)
            total += produit.prix_ttc_millimes
        if not produits:
            raise CommandError("Aucun produit en stock.")
        references = []
        for _ in range(2):
            panier = Commande.objects.create(
                client=client, gouvernorat=Gouvernorat.objects.order_by("-nom").first(),
                nom_destinataire=NOM, telephone=TELEPHONE, adresse=ADRESSE,
            )
            for produit in produits:
                LigneCommande.objects.create(commande=panier, produit=produit, quantite=1)
            references.append(commandes.valider_commande(panier.pk, "cod", acteur="pire-cas"))
        livree, en_attente = references
        livraison.enregistrer_appel(livree.pk, "confirme", agent="Aleksandra Wiśniewska-Kowalczyk")
        livraison.expedier(livree.pk, agent="Aleksandra Wiśniewska-Kowalczyk", livreur="Bartholomew Fitzgerald-Northwind")
        livree.refresh_from_db()
        livraison.enregistrer_tentative(livree.pk, "livre", livreur="Bartholomew Fitzgerald-Northwind",
                                        montant_encaisse=montant_a_encaisser(livree))
        for commande in (livree, en_attente):
            commande.refresh_from_db()
            self.stdout.write(f"{commande.reference} · {commande.get_statut_display()} · {commande.lignes.count()} lignes")
