# Photos du site : prompts à générer

Le site affiche une étiquette écrite à la main tant qu'une photo manque ; il ne casse jamais. Dès qu'un fichier arrive au bon endroit, il remplace l'étiquette, sans toucher au code.

## Comment faire

1. Générez chaque image avec le prompt ci-dessous (ChatGPT, Midjourney, Firefly…), au **format indiqué**, en haute définition (au moins 1600 px de large).
2. Enregistrez-la dans `data/photos_sources/` sous le **nom exact** indiqué, en PNG ou JPG. Ce dossier est ignoré par git.
3. Lancez :

   ```powershell
   .venv\Scripts\python -m pip install -r requirements-dev.txt
   .venv\Scripts\python manage.py preparer_photos
   ```

   La commande écrit trois WebP par photo dans `static/` (1 200, 800 et 480 px de large, chacun sous 300 Ko, sans les métadonnées EXIF ni GPS). Le site choisit la bonne taille selon l'écran (`srcset`).
4. Committez les fichiers `static/**/*.webp`.

## Le style commun (à coller au début de chaque prompt)

> Photographie culinaire documentaire, lumière naturelle de fin de matinée venant d'une fenêtre à gauche, ombres douces. Pâtisseries tunisiennes artisanales, faites à la main, légèrement irrégulières, jamais parfaites. Couleurs chaudes et naturelles : miel, amande, pistache, beige. Fond : nappe en lin écru ou table en bois clair d'une maison tunisienne. Pas de texte, pas de logo, pas de marque, pas de visage reconnaissable. Rendu réaliste, pas d'aspect 3D ni de rendu plastique, grain photo léger.

Ajoutez ensuite la ligne propre à chaque image.

## Page d'accueil (`data/photos_sources/maison/`)

| Fichier | Format | Ce que montre la photo |
|---|---|---|
| `heros-coffret.png` | portrait 5:7 | Un coffret en carton kraft ouvert, vu de trois quarts en plongée, rempli de baklawa, makroudh, kaak warka et ghraiba en rangées, une ficelle de coton dénouée à côté. |
| `vitrine-vide.png` | paysage 4:3 | La vitrine d'une pâtisserie de quartier le soir, presque vide : quelques plateaux en inox avec des miettes, une lumière de néon froide, ambiance de veille de fête. |
| `carnet-mima.png` | paysage 4:3 | Un vieux cahier d'écolier à petits carreaux ouvert sur une table, couvert de recettes écrites au stylo bille bleu (écriture illisible, juste des lignes manuscrites), une tache de miel dans la marge, un verre à thé à côté. |
| `couvercle-date.png` | carré 1:1 | Gros plan sur le couvercle kraft d'un coffret, avec une inscription manuscrite au stylo bleu. **Écrivez vous-même** « Cuit le mardi 3 — Signé S.B. » sur un vrai carton et photographiez-le, ou retouchez l'image : les générateurs écrivent mal le texte. |
| `dattes-kebili.png` | carré 1:1 | Un petit bol en terre cuite rempli de dattes deglet nour translucides, encore sur leur branchette. |
| `amandes-sfax.png` | carré 1:1 | Des amandes entières et des amandes émondées dans une coupelle, quelques-unes renversées sur le lin. |
| `zhar-nabeul.png` | carré 1:1 | Une petite bouteille en verre d'eau de fleur d'oranger, sans étiquette, entourée de fleurs d'oranger blanches. |
| `etape-choisir.png` | paysage 4:3 | Plusieurs coffrets fermés de tailles différentes, alignés sur une étagère en bois, ficelés de coton. |
| `etape-mot.png` | paysage 4:3 | Une main qui écrit au stylo bleu sur une petite carte blanche posée sur un coffret fermé (texte illisible). |
| `etape-livraison.png` | paysage 4:3 | Un coffret ficelé tendu sur le pas d'une porte tunisienne bleue et blanche, seules les mains sont visibles. |
| `table-famille.png` | paysage 16:10 | Une table de famille vue d'en haut : un coffret ouvert au milieu, des verres de thé à la menthe, des mains qui se servent (aucun visage). |

## Occasions (`data/photos_sources/occasions/`)

Format portrait 4:5.

| Fichier | Ce que montre la photo |
|---|---|
| `visite.png` | Un coffret ficelé posé sur un plateau en cuivre, devant une porte d'entrée, avec des babouches à côté. |
| `aid.png` | Un grand plateau doré couvert de rangées de pâtisseries variées, sur une nappe brodée, au matin. |
| `fete.png` | Un plateau gravé de mlabes blancs et de kaak warka glacés, avec du tulle et des fleurs blanches autour. |
| `bureau.png` | Une boîte ouverte au milieu d'une table de réunion en bois, entre des carnets et des tasses de café. |
| `the.png` | Une théière tunisienne et un verre de thé à la menthe à côté d'une petite boîte de ghraiba. |

## Coffrets (`data/photos_sources/produits/`)

Format carré 1:1, le coffret ou les pièces au centre, vus en plongée à 45°, sur le lin écru. Le nom du fichier est le SKU du catalogue.

| Fichier | Ce que montre la photo |
|---|---|
| `vis-assortiment-12.png` | Un coffret kraft de 12 pièces assorties (baklawa, makroudh, ghraiba, kaber louz, kaak warka, bjaouia), deux de chaque, en rangées. |
| `vis-baklawa-amande-400.png` | Une boîte de 16 losanges de baklawa aux amandes, feuilletage doré et brillant de sirop. |
| `vis-makroudh-dattes-500.png` | 20 makroudh en losange, dorés et luisants de miel, la farce de dattes visible sur une pièce coupée. |
| `vis-ghraiba-homs-300.png` | 18 ghraiba au pois chiche, petits dômes clairs et sableux, l'un d'eux fendu. |
| `vis-kaak-warka-350.png` | 14 anneaux de kaak warka blancs, non colorés, l'un cassé pour montrer la farce d'amande. |
| `vis-petit-mot-6.png` | Une petite boîte de 6 pièces assorties avec une carte blanche vierge glissée dedans. |
| `aid-plateau-classique-1kg.png` | Un plateau doré de 42 pièces en rangées serrées : baklawa, makroudh, kaak warka, ghraiba, bjaouia. |
| `aid-baklawa-pistache-500.png` | 20 losanges de baklawa à la pistache, la farce verte bien visible sur la tranche. |
| `aid-kaber-louz-400.png` | 24 boules de pâte d'amande roulées dans le sucre glace, dans des caissettes plissées blanches. |
| `aid-bjaouia-400.png` | 20 petits dômes bruns de fruits secs au miel, chacun avec un éclat de pistache dessus. |
| `aid-samsa-amande-500.png` | 24 triangles de samsa dorés, brillants de miel, parsemés de sésame. |
| `fete-plateau-fiancailles-1500.png` | Un grand plateau gravé de 60 pièces : baklawa royale, mlabes blancs, kaber louz, bjaouia, très ordonné. |
| `fete-mlabes-blancs-500.png` | Des mlabes blancs (dragées d'amande nacrées) dans une coupe en verre ciselé. |
| `fete-baklawa-royale-1kg.png` | Une boîte rigide de 40 pièces de baklawa royale, tranche à trois couches (amande, noisette, pistache). |
| `fete-boites-invites-50.png` | Des dizaines de petites boîtes blanches de 4 pièces, fermées d'un ruban, avec une carte vierge chacune. |
| `fete-kaak-warka-blanc-700.png` | Des anneaux de kaak warka glacés de sucre blanc, chacun avec une perle argentée. |
| `bur-boite-partage-30.png` | Une grande boîte ouverte de 30 pièces rangées par recette : ghraiba, makroudh, samsa, baklawa. |
| `bur-ghraiba-trio-450.png` | Trois rangées de ghraiba de couleurs différentes : pois chiche (clair), sorgho (brun), amande (blanc). |
| `bur-makroudh-mini-60.png` | 60 mini makroudh en bouchées, serrés dans une boîte rectangulaire. |
| `bur-coffret-merci-10.png` | Un coffret de 10 pièces avec une carte manuscrite posée dessus (écriture illisible). |
| `the-ghraiba-sorgho-250.png` | 15 ghraiba brunes au sorgho à côté d'un verre de thé. |
| `the-makroudh-amande-400.png` | 16 makroudh blancs à l'amande, pâte plus fine et pâle. |
| `the-baklawa-sesame-300.png` | 12 pièces de baklawa au sésame grillé, peu sirupeuses. |
| `the-samsa-pistache-ete.png` | 20 triangles de samsa à la pistache, sous une lumière d'été plus vive. |

## Ce que l'on dit de ces images

Les photos sont générées par IA et ne montrent pas de vrais produits. Le pied de page et les mentions légales le disent.
