# Import du catalogue en CSV

Le catalogue peut être chargé ou mis à jour à partir d'un fichier CSV : depuis le back-office (**Produits → Importer un CSV**) ou en ligne de commande. Code : `apps/catalogue/importation.py`. Tests : `apps/catalogue/tests.py`.

## Règles

| Règle | Choix | Pourquoi |
|---|---|---|
| Clé unique | **SKU** (référence produit) | Le nom peut changer ; la référence, jamais. |
| SKU déjà connu | Le produit est **mis à jour** | Mettre à jour prix et stock est l'usage le plus courant. |
| SKU inconnu | Le produit est **créé** | |
| Produit absent du fichier | **Non modifié** | Un fichier partiel (par exemple « les prix de l'Aïd ») ne doit pas vider la boutique. On désactive un produit avec la colonne `actif`. |
| Simulation | **Par défaut** | Le même code s'exécute dans une transaction qui est annulée : le rapport est identique, mais rien n'est écrit. |
| Ligne fausse | **Rejetée avec toutes ses raisons**, le reste est importé | Chaque ligne a son propre point de sauvegarde. |
| SKU en double dans le fichier | La première ligne est retenue, les suivantes sont rejetées | |
| Stock | Le fichier donne le **stock compté en atelier**. Le disponible devient « compté − réservé ». | Une commande validée a déjà réservé ses coffrets : l'inventaire ne doit pas les revendre. Un comptage inférieur aux réservations est refusé. |
| Journal | Chaque import (simulé ou réel) est enregistré : date, auteur, fichier, chiffres, lignes rejetées. Le contenu du fichier n'est pas conservé. | Traçabilité. |

## Format

- Encodage **UTF-8** (Excel : « CSV UTF-8 »). Un autre encodage est refusé, sinon les accents et l'arabe sont abîmés.
- Séparateur **point-virgule** (Excel en français) ou **virgule** : il est détecté à partir de la ligne d'en-tête.
- Au plus 2 Mo et 5 000 lignes.

| Colonne | Obligatoire | Format | Exemple |
|---|---|---|---|
| `sku` | oui | minuscules, chiffres, tirets ; 40 caractères au plus | `vis-assortiment-12` |
| `nom` | oui | 120 caractères au plus | `Le coffret de la visite, 12 pièces` |
| `occasion` | oui | `visite`, `aid`, `fete`, `bureau`, `the` | `visite` |
| `prix_ttc` | oui | dinars, 3 décimales au plus, entre 0,001 et 2 000 TND | `32,000` |
| `tva` | oui | `patisserie` (7 %) ou `livraison` (19 %) | `patisserie` |
| `stock_physique` | oui | entier, de 0 à 100 000 | `40` |
| `poids_g` | oui | grammes, de 1 à 20 000 | `380` |
| `nom_ar` | non | 120 caractères au plus | `علبة الزيارة` |
| `types` | non | séparés par `\|` : `baklawa`, `makroudh`, `kaak-warka`, `ghraiba`, `mlabes`, `bjaouia`, `samsa`, `kaber-louz`, `assortiment` | `baklawa\|makroudh` |
| `actif`, `en_vedette` | non | `oui` / `non` | `oui` |
| `nb_pieces`, `conservation_jours` | non | entier | `12` |
| `accroche`, `description`, `ingredients`, `allergenes`, `photo` | non | texte | |

**Sécurité :** un texte qui commence par `=`, `+` ou `@` est refusé. Sinon, une formule de tableur (« injection CSV ») pourrait s'exécuter le jour où quelqu'un rouvre une exportation dans Excel.

## Utilisation

```powershell
.venv\Scripts\python manage.py importer_catalogue data\demo\catalogue_demo.csv
```

```powershell
.venv\Scripts\python manage.py importer_catalogue data\demo\catalogue_demo.csv --appliquer
```

La première commande simule, la seconde écrit en base.

## Fichiers fournis

- `data/demo/catalogue_demo.csv` : les 24 produits **fictifs** de démonstration.
- `data/demo/catalogue_avec_erreurs.csv` : 10 lignes pour la démonstration à l'oral (1 mise à jour, 2 créations, 7 rejets aux raisons différentes).

Aucun fichier de clients réels ne va dans le dépôt : `data/clients/` et `*.clients.csv` sont exclus par `.gitignore`.
