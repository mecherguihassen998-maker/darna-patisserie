"""Import du catalogue depuis un fichier CSV.

Règles (docs/IMPORT_CSV.md) :

- **Clé unique : le SKU.** Un SKU connu met le produit à jour, un SKU nouveau le crée.
  Les produits absents du fichier ne sont **pas** touchés : un fichier partiel ne vide pas la boutique.
- **Simulation d'abord.** Le mode simulation exécute exactement le même code dans une
  transaction, puis l'annule : le rapport est identique à celui d'un vrai import, rien n'est écrit.
- **Une ligne fausse ne bloque pas les autres.** Elle est rejetée avec *toutes* ses raisons,
  et le reste du fichier est importé.
- **Le stock du fichier est le stock compté en atelier.** Le disponible devient
  « compté − déjà réservé par des commandes en cours ».
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from typing import Callable

from django.db import transaction

from apps.noyau.argent import Montant, MontantInvalide

from .models import ImportCatalogue, Occasion, Produit, TauxTVA, TypePatisserie
from .stock import InventaireSousReservations, fixer_stock_physique

TAILLE_MAX_OCTETS = 2 * 1024 * 1024
LIGNES_MAX = 5_000
PRIX_MAX_MILLIMES = 2_000_000          # 2 000 TND : au-delà, c'est presque sûrement une virgule oubliée
STOCK_MAX = 100_000
POIDS_MAX_G = 20_000
SEPARATEUR_TYPES = "|"

COLONNES_OBLIGATOIRES = ("sku", "nom", "occasion", "prix_ttc", "tva", "stock_physique", "poids_g")
COLONNES_FACULTATIVES = (
    "nom_ar", "types", "actif", "nb_pieces", "conservation_jours",
    "en_vedette", "accroche", "description", "ingredients", "allergenes", "photo",
)
COLONNES_CONNUES = COLONNES_OBLIGATOIRES + COLONNES_FACULTATIVES

_SKU = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_DEBUT_DE_FORMULE = ("=", "+", "@")    # injection de formule si le fichier est rouvert dans un tableur
_OUI = {"oui", "o", "1", "vrai", "true", "yes"}
_NON = {"non", "n", "0", "faux", "false", "no"}


class FichierInvalide(Exception):
    """Le fichier entier est refusé (encodage, colonnes manquantes, taille) : aucune ligne n'est lue."""


class ValeurInvalide(Exception):
    pass


# --- Rapport ------------------------------------------------------------------------------

@dataclass
class LigneRejetee:
    numero: int
    sku: str
    raisons: list[str]


@dataclass
class RapportImport:
    simulation: bool
    crees: list[str] = field(default_factory=list)
    mis_a_jour: list[str] = field(default_factory=list)
    inchanges: list[str] = field(default_factory=list)
    rejetees: list[LigneRejetee] = field(default_factory=list)
    colonnes_ignorees: list[str] = field(default_factory=list)

    def classer(self, sku: str, resultat: str) -> None:
        {"cree": self.crees, "mis_a_jour": self.mis_a_jour, "inchange": self.inchanges}[resultat].append(sku)

    @property
    def lignes_lues(self) -> int:
        return len(self.crees) + len(self.mis_a_jour) + len(self.inchanges) + len(self.rejetees)

    def en_dict(self) -> dict:
        return {
            "crees": self.crees, "mis_a_jour": self.mis_a_jour, "inchanges": self.inchanges,
            "rejetees": [{"ligne": r.numero, "sku": r.sku, "raisons": r.raisons} for r in self.rejetees],
            "colonnes_ignorees": self.colonnes_ignorees,
        }


# --- Point d'entrée -----------------------------------------------------------------------

def importer_catalogue(contenu: bytes, *, simulation: bool = True, nom_fichier: str = "", auteur: str = "") -> RapportImport:
    entetes, lignes = lire_csv(contenu)
    rapport = RapportImport(simulation=simulation, colonnes_ignorees=[e for e in entetes if e not in COLONNES_CONNUES])
    referentiels = Referentiels.charger()

    with transaction.atomic():
        _importer_lignes(lignes, entetes, referentiels, rapport)
        if simulation:
            transaction.set_rollback(True)

    _journaliser(rapport, nom_fichier, auteur)
    return rapport


def _importer_lignes(lignes, entetes, referentiels, rapport: RapportImport) -> None:
    premiere_ligne_par_sku: dict[str, int] = {}
    for numero, brute in lignes:
        sku = (brute.get("sku") or "").strip()
        valeurs, raisons = analyser_ligne(brute, entetes, referentiels)
        if sku and sku in premiere_ligne_par_sku:
            raisons.append(f"SKU en double dans le fichier (déjà présent ligne {premiere_ligne_par_sku[sku]})")
        premiere_ligne_par_sku.setdefault(sku, numero)
        if raisons:
            rapport.rejetees.append(LigneRejetee(numero, sku, raisons))
            continue
        try:
            with transaction.atomic():  # point de sauvegarde : un échec n'annule que cette ligne
                resultat = enregistrer_produit(valeurs)
        except InventaireSousReservations as erreur:
            rapport.rejetees.append(LigneRejetee(numero, sku, [str(erreur)]))
            continue
        rapport.classer(sku, resultat)


def _journaliser(rapport: RapportImport, nom_fichier: str, auteur: str) -> None:
    ImportCatalogue.objects.create(
        nom_fichier=nom_fichier[:200], auteur=auteur[:150], simulation=rapport.simulation,
        nb_crees=len(rapport.crees), nb_mis_a_jour=len(rapport.mis_a_jour),
        nb_inchanges=len(rapport.inchanges), nb_rejetees=len(rapport.rejetees), rapport=rapport.en_dict(),
    )


# --- Lecture du fichier -------------------------------------------------------------------

def lire_csv(contenu: bytes) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
    if len(contenu) > TAILLE_MAX_OCTETS:
        raise FichierInvalide(f"Fichier trop lourd (maximum {TAILLE_MAX_OCTETS // (1024 * 1024)} Mo).")
    texte = _decoder(contenu)
    premiere_ligne = texte.split("\n", 1)[0]
    separateur = ";" if premiere_ligne.count(";") >= premiere_ligne.count(",") else ","
    lecteur = csv.DictReader(io.StringIO(texte, newline=""), delimiter=separateur)
    entetes = [(e or "").strip().lower() for e in (lecteur.fieldnames or [])]
    manquantes = [c for c in COLONNES_OBLIGATOIRES if c not in entetes]
    if manquantes:
        raise FichierInvalide(f"Colonnes obligatoires absentes : {', '.join(manquantes)}.")
    lecteur.fieldnames = entetes

    lignes = []
    for brute in lecteur:
        if not any((v or "").strip() for k, v in brute.items() if k is not None):
            continue  # ligne vide
        lignes.append((lecteur.line_num, brute))
        if len(lignes) > LIGNES_MAX:
            raise FichierInvalide(f"Trop de lignes (maximum {LIGNES_MAX}). Découpez le fichier.")
    return entetes, lignes


def _decoder(contenu: bytes) -> str:
    try:
        return contenu.decode("utf-8-sig")
    except UnicodeDecodeError as erreur:
        raise FichierInvalide(
            "Le fichier doit être enregistré en UTF-8 (dans Excel : « CSV UTF-8 (délimité par des virgules) »), "
            "sinon les accents et l'arabe sont abîmés."
        ) from erreur


# --- Analyse d'une ligne ------------------------------------------------------------------

@dataclass(frozen=True)
class Referentiels:
    occasions: dict[str, Occasion]
    types: dict[str, TypePatisserie]
    taux: dict[str, TauxTVA]

    @classmethod
    def charger(cls) -> Referentiels:
        return cls(
            occasions={o.slug: o for o in Occasion.objects.all()},
            types={t.slug: t for t in TypePatisserie.objects.all()},
            taux={t.code: t for t in TauxTVA.objects.all()},
        )


def analyser_ligne(brute: dict, entetes: list[str], ref: Referentiels) -> tuple[dict, list[str]]:
    """Renvoie (valeurs propres, raisons de rejet). Toutes les erreurs de la ligne sont listées, pas seulement la première."""
    if brute.get(None):  # les colonnes sont décalées : les autres messages seraient trompeurs
        return {}, ["Trop de cellules sur cette ligne : un séparateur en trop dans un texte ? Mettez ce texte entre guillemets."]

    raisons: list[str] = []
    valeurs: dict = {}
    for colonne, convertir in CONVERTISSEURS.items():
        if colonne not in entetes:
            continue
        cellule = (brute.get(colonne) or "").strip()
        try:
            valeurs[colonne] = convertir(cellule, ref)
        except ValeurInvalide as erreur:
            raisons.append(f"{colonne} : {erreur}")
    return valeurs, raisons


# Chaque convertisseur reçoit la cellule nettoyée et lève ValeurInvalide avec un message lisible.

def _texte(longueur_max: int, obligatoire: bool = False) -> Callable:
    def convertir(cellule: str, _ref) -> str:
        if obligatoire and not cellule:
            raise ValeurInvalide("obligatoire")
        if len(cellule) > longueur_max:
            raise ValeurInvalide(f"{len(cellule)} caractères, maximum {longueur_max}")
        if cellule.startswith(_DEBUT_DE_FORMULE):
            raise ValeurInvalide("commence par =, + ou @ (formule de tableur refusée)")
        return cellule
    return convertir


def _entier(minimum: int, maximum: int, obligatoire: bool) -> Callable:
    def convertir(cellule: str, _ref) -> int | None:
        if not cellule:
            if obligatoire:
                raise ValeurInvalide("obligatoire")
            return None
        if not re.fullmatch(r"-?\d+", cellule):
            raise ValeurInvalide(f"« {cellule} » n'est pas un nombre entier")
        nombre = int(cellule)
        if not minimum <= nombre <= maximum:
            raise ValeurInvalide(f"{nombre} hors limites ({minimum} à {maximum})")
        return nombre
    return convertir


def _booleen(par_defaut: bool) -> Callable:
    def convertir(cellule: str, _ref) -> bool:
        if not cellule:
            return par_defaut
        if cellule.lower() in _OUI:
            return True
        if cellule.lower() in _NON:
            return False
        raise ValeurInvalide(f"« {cellule} » : écrivez oui ou non")
    return convertir


def _sku(cellule: str, _ref) -> str:
    if not cellule:
        raise ValeurInvalide("obligatoire")
    if len(cellule) > 40 or not _SKU.fullmatch(cellule):
        raise ValeurInvalide(f"« {cellule} » : minuscules, chiffres et tirets seulement (40 caractères maximum)")
    return cellule


def _prix(cellule: str, _ref) -> int:
    if not cellule:
        raise ValeurInvalide("obligatoire")
    try:
        millimes = Montant.depuis_dinars(cellule).millimes
    except MontantInvalide:
        raise ValeurInvalide(f"« {cellule} » illisible : écrivez le prix en dinars avec 3 décimales, ex. 45,000") from None
    if millimes <= 0:
        raise ValeurInvalide("doit être supérieur à 0")
    if millimes > PRIX_MAX_MILLIMES:
        raise ValeurInvalide(f"{Montant(millimes)} dépasse {Montant(PRIX_MAX_MILLIMES)} : virgule oubliée ?")
    return millimes


def _reference(dictionnaire_du_referentiel: str, libelle: str) -> Callable:
    def convertir(cellule: str, ref: Referentiels):
        connus = getattr(ref, dictionnaire_du_referentiel)
        if cellule not in connus:
            raise ValeurInvalide(f"{libelle} « {cellule} » inconnu(e). Valeurs permises : {', '.join(sorted(connus))}")
        return connus[cellule]
    return convertir


def _types(cellule: str, ref: Referentiels) -> list[TypePatisserie]:
    slugs = [s.strip() for s in cellule.split(SEPARATEUR_TYPES) if s.strip()]
    inconnus = [s for s in slugs if s not in ref.types]
    if inconnus:
        raise ValeurInvalide(f"type(s) inconnu(s) : {', '.join(inconnus)}. Valeurs permises : {', '.join(sorted(ref.types))}")
    return [ref.types[s] for s in dict.fromkeys(slugs)]


CONVERTISSEURS: dict[str, Callable] = {
    "sku": _sku,
    "nom": _texte(120, obligatoire=True),
    "nom_ar": _texte(120),
    "occasion": _reference("occasions", "occasion"),
    "types": _types,
    "prix_ttc": _prix,
    "tva": _reference("taux", "taux de TVA"),
    "stock_physique": _entier(0, STOCK_MAX, obligatoire=True),
    "actif": _booleen(par_defaut=True),
    "poids_g": _entier(1, POIDS_MAX_G, obligatoire=True),
    "nb_pieces": _entier(1, 1_000, obligatoire=False),
    "conservation_jours": _entier(1, 90, obligatoire=False),
    "en_vedette": _booleen(par_defaut=False),
    "accroche": _texte(160),
    "description": _texte(2_000),
    "ingredients": _texte(1_000),
    "allergenes": _texte(200),
    "photo": _texte(200),
}

# Colonne du fichier -> champ du modèle (quand les noms diffèrent).
_CHAMP_DU_MODELE = {"prix_ttc": "prix_ttc_millimes", "tva": "taux_tva"}
_HORS_CHAMPS_SIMPLES = {"sku", "types", "stock_physique"}


# --- Écriture -----------------------------------------------------------------------------

def enregistrer_produit(valeurs: dict) -> str:
    """Crée ou met à jour (« upsert ») un produit par son SKU. Renvoie 'cree', 'mis_a_jour' ou 'inchange'."""
    produit = Produit.objects.select_for_update().filter(sku=valeurs["sku"]).first()
    est_nouveau = produit is None
    if est_nouveau:
        produit = Produit(sku=valeurs["sku"], stock=0)

    a_change = _appliquer_champs_simples(produit, valeurs)
    if est_nouveau or a_change:
        produit.save()
    a_change |= _appliquer_types(produit, valeurs)
    a_change |= _appliquer_stock(produit, valeurs["stock_physique"])

    if est_nouveau:
        return "cree"
    return "mis_a_jour" if a_change else "inchange"


def _appliquer_champs_simples(produit: Produit, valeurs: dict) -> bool:
    a_change = False
    for colonne, valeur in valeurs.items():
        if colonne in _HORS_CHAMPS_SIMPLES or valeur is None:
            continue
        champ = _CHAMP_DU_MODELE.get(colonne, colonne)
        if getattr(produit, champ, None) != valeur:
            setattr(produit, champ, valeur)
            a_change = True
    return a_change


def _appliquer_types(produit: Produit, valeurs: dict) -> bool:
    if "types" not in valeurs:
        return False
    voulus = {t.pk for t in valeurs["types"]}
    if set(produit.types.values_list("pk", flat=True)) == voulus:
        return False
    produit.types.set(voulus)
    return True


def _appliquer_stock(produit: Produit, physique: int) -> bool:
    produit.refresh_from_db(fields=["stock", "stock_reserve"])
    if produit.stock_physique == physique:
        return False
    fixer_stock_physique(produit.pk, physique)
    return True
