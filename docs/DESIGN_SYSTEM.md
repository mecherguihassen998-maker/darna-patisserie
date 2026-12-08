# Système de design — Darna Pâtisserie

> Phase 2 du 08/12/2026. Les tokens se trouvent dans `frontend/src/styles/tokens.css` et le contrat de direction dans `.impeccable/surfaces/templates-home-html.md`.
> Le fichier `DESIGN.md` (format impeccable) sera **généré à la fin de la Phase 5**, à partir du site réellement construit. La méthode impeccable interdit d'écrire ce règlement avant le build, pour qu'il décrive la réalité et non une intention.

## 1. L'univers : « Le Cahier de Mima »

Le site est le **cahier de recettes à carreaux** de Mima Zohra : écrit au stylo Bic bleu, avec une marge rouge, des photos scotchées et des notes manuscrites dans la marge.

- **Pourquoi** : l'univers prolonge directement l'histoire de marque (le carnet numérisé par Salma et Karim) et la preuve (« Cuit le mardi 3. Signé S.B. », écrit à la main). Tout Tunisien a eu ce cahier à l'école.
- **Ce que nous refusons** : le standard de la catégorie (fond crème, or, serif chic, grande photo plein écran), indiscernable de toutes les maisons de luxe.
- **Comment il a été choisi** : la méthode impeccable a tiré une direction au sort parmi nos sept candidates tunisiennes (pour casser les automatismes) et l'a confrontée à six « mondes » challengers. Trois directions ont été montrées avec des maquettes : la boîte de pâtisserie, le cahier et les nuits de Ramadan. Vous avez choisi le cahier.

## 2. Typographie

| Rôle | Police | Usage | Pourquoi |
|---|---|---|---|
| Titres et notes | **Kalam** 400/700 | H1, H2, notes de marge, liens d'accent | Une écriture au stylo lisible, qui est la voix du cahier |
| Lecture et interface | **Literata** 400/600 (axe optique) | Texte courant, boutons, formulaires, prix | Un serif de lecture conçu pour l'écran, calme sous l'écriture manuscrite |
| Arabe | **Aref Ruqaa** 400/700 | Titres bilingues, devise | Le *ruq'a* est l'écriture manuscrite apprise à l'école : même main que Kalam |

**Échelle fluide (390 → 1440 px)** :
- Display : 44 → 84 px, interligne 1,14, approche −0,01 em.
- H2 : 32 → 48 px.
- H3 : 22 → 26 px.
- Texte : 17 → 18 px.
- Labels : 13 px en capitales, approche +0,08 em.
- La longueur de ligne ne dépasse pas 62 caractères.

**Règle du cahier** : **un carreau = une ligne de texte**, soit 32 px sur ordinateur et 28 px sur mobile. Le texte est posé sur les lignes du quadrillage.

## 3. Couleurs — « Bic bleu sur carreaux »

| Token | Valeur | Rôle | Contraste sur papier |
|---|---|---|---|
| `--paper` | #f7f7f2 | Fond papier | — |
| `--grid` | #c9d3ea | Carreaux (décoratif) | — |
| `--ink` | #1b3fa0 | Bic bleu : titres, liens, bouton | **8,63:1** AAA |
| `--text` | #2b2b2b | Texte courant | **13,18:1** AAA |
| `--text-muted` | #5b5b57 | Texte secondaire | **6,35:1** AA |
| `--margin` | #c4302f | Marge rouge, corrections, erreurs | **5,13:1** AA |
| `--correct` | #2f6b3a | Stylo vert du maître : succès, « validé » | **5,95:1** AA |
| `--on-ink` | #ffffff | Texte sur bouton bleu | **9,27:1** AAA |

Les ratios ont été calculés par script, selon la formule de luminance relative du WCAG 2.2. Le rouge n'est jamais le seul signal d'une erreur : il s'accompagne toujours d'un texte et d'une icône.

## 4. Espacements, rayons, ombres

- **Espacements** (base 8, alignés sur les demi-carreaux) : 4 · 8 · 16 · 24 · 32 · 48 · 64 · 96 · 128 px.
- **Rayons** : 0 pour le papier, coupé droit. 2 px pour les boutons et les champs. Rond seulement pour les tampons et l'étiquette.
- **Ombres** (du papier scotché sur du papier, jamais de verre qui flotte) :
  - `--shadow-1` pour une photo scotchée ;
  - `--shadow-2` pour une carte soulevée ;
  - `--shadow-3` pour le tiroir du panier.
  
  Chaque ombre a deux couches, une nette et une diffuse, teintées de bleu encre.

## 5. Matières et mouvement (apple-design)

- **Barre de navigation translucide** : papier à 78 % d'opacité, avec un flou de 16 px. Le contenu défile dessous, et un fondu remplace la bordure dure en bas de la barre.
- **Mouvement** : des ressorts pour tout ce qu'on touche, amortis par défaut (sans rebond). Un léger rebond n'apparaît qu'après un geste lancé, par exemple le tiroir du panier qu'on jette. Les courbes CSS sont `expo-out`, jamais `linear` ni `ease`. Le retour visuel se fait à l'appui, pas au relâchement.
- **Variantes d'accessibilité** :
  - `prefers-reduced-motion` : les mouvements sont remplacés par de simples fondus enchaînés ;
  - `prefers-reduced-transparency` : la barre devient opaque ;
  - `prefers-contrast: more` : les carreaux et le texte secondaire sont renforcés.
- **Focus** : un anneau bleu de 3 px, détaché du composant par 3 px de papier, visible partout.

## 6. Page d'accueil : l'accroche retenue

« **L'étiquette du cahier** » : l'étiquette d'écolier de la couverture, remplie à la main. NOM : Mima Zohra — Sfax. DEVISE : ما تجيش بيدك فارغة. MATIÈRE : *Ne venez plus jamais les mains vides.* Elle est suivie de la phrase produit et du bouton « Composer mon coffret ». Une seule photo de coffret est scotchée à droite.

- Capture retenue : `docs/captures/phase2-hero-etiquette.png`
- Variantes écartées : `phase2-hero-variante-collee.png` et `phase2-hero-variante-recette.png`
