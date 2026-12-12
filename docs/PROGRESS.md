# PROGRESS — Darna Pâtisserie

| Jalon | Intitulé | Phase | État |
|---|---|---|---|
| J1 | Cadrage | Phase 0 | ✅ Fait |
| J2 | Choix de l'outil | Phase 0 | ✅ Fait |
| — | Positionnement et message | Phase 1 | ✅ Fait |
| — | Direction de design | Phase 2 | ✅ Fait |
| J3 | Installation | Phase 3 | ✅ Fait |
| J4 | Paramétrage | Phase 3 | ✅ Fait |
| J5 | Catalogue | Phase 4 | ✅ Fait |
| J6 | Clients et import | Phase 4 | ✅ Fait |
| J7 | Pages et design | Phases 5 et 6 | ✅ Fait |
| J8 | Commande et paiement | Phase 7 | ✅ Fait |
| J9 | Tests et sécurité | Phase 8 | ✅ Fait |
| J10 | Mise en ligne | Phase 9 | ✅ Fait |

---

## Phase 0 — Entretien de vision (J1, J2) · 08/12/2026

**Produit :** `docs/VISION.md` et `docs/REGLES_GROUPE.md`.

**Décisions :** Darna Pâtisserie, centrée sur les pâtisseries tunisiennes sèches en coffrets cadeaux. Ressenti « luxe artisanal chaleureux » (références de ressenti : Bateel, Ladurée). Public : jeunes urbains qui offrent. Outil : Django + HTMX + Vite. Paiement carte de niveau A (passerelle simulée). COD dans les 24 gouvernorats, plafonné à 300 TND. Hébergement H1 sur Render avec PostgreSQL externe.

### Comment l'expliquer au prof

> **J1 — Cadrage.** Nous avons choisi Darna Pâtisserie, mais limitée aux pâtisseries *sèches* (baklawa, makroudh, kaak warka…). Ce choix a des conséquences techniques. Ces produits se conservent 2 à 3 semaines, donc nous pouvons livrer dans les 24 gouvernorats, proposer le paiement à la livraison et faire 2 tentatives de livraison sans risque pour le produit. Une pâtisserie fraîche nous aurait limités au Grand Tunis, sans possibilité de nouvelle tentative. Notre public, de jeunes urbains qui offrent des coffrets, justifie un design premium pensé d'abord pour le mobile.
>
> **J2 — Choix de l'outil.** Parmi les outils autorisés, Django est le seul qui offre à la fois une administration complète, l'authentification, la protection CSRF et les migrations de base *et* une liberté totale de design. Avec WooCommerce ou Shopify, nous aurions dû contourner la plateforme pour coder notre propre machine à états et notre passerelle. Avec Flask, nous aurions dû réécrire nous-mêmes l'administration et la sécurité. Nous avons pris le niveau de paiement A (passerelle simulée) parce qu'il permet de démontrer chaque règle (signature HMAC, rejeu, double clic, expiration) sans dépendre d'un service externe le jour de l'oral.

---

## Phase 1 — Positionnement et message · 08/12/2026

**Produit :** `docs/POSITIONING.md` : canevas de positionnement, récit de marque SB7, analyse SUCCESs, voix de la marque, microcopie et texte complet de la page d'accueil.

**Décisions :** promesse A, « Ne venez plus jamais les mains vides » (ما تجيش بيدك فارغة). Titres de section bilingues français et arabe. Histoire d'une jeune maison qui a numérisé le carnet de recettes de sa grand-mère. On s'adresse au client en « vous ».

### Comment l'expliquer au prof

> Avant de dessiner le site, nous avons défini **contre quoi** le client nous compare. Il ne nous compare pas à la pâtisserie du quartier, qui vend au kilo, mais au **cadeau qu'on apporte** quand on rend visite : boîte de supermarché, chocolats, fleurs. Ce choix de catégorie (*Obviously Awesome*, April Dunford) justifie un prix au coffret et une présentation soignée. Ensuite, nous avons construit le message selon *StoryBrand* : le client est le héros, qui veut faire honneur à ses hôtes, et la marque n'est que le guide. Enfin, la promesse retourne une règle d'hospitalité que tout Tunisien connaît (« on ne vient pas les mains vides »). Elle est simple, concrète et émotionnelle, donc mémorable (*Made to Stick*). La date de cuisson écrite à la main sur chaque coffret sert de preuve vérifiable. Les avis affichés sont marqués « illustratifs », parce que le site est pédagogique et qu'on ne présente pas de faux avis comme vrais.

---

## Phase 2 — Direction de design et système de design · 08/12/2026

**Produit :** `PRODUCT.md` (vérité produit), `docs/DESIGN_SYSTEM.md`, `frontend/src/styles/tokens.css` (tokens) et les captures `docs/captures/phase2-*.png`.

**Décisions :**
- Univers : « Le Cahier de Mima ».
- Polices : Kalam, Literata et Aref Ruqaa.
- Palette : « Bic bleu sur carreaux », conforme WCAG 2.2 AA.
- Accroche de la page d'accueil : « L'étiquette du cahier ».
- Construction : directement en code, sans maquette image.

### Comment l'expliquer au prof

> Nous avons refusé le design « par défaut » des boutiques de luxe (fond crème, doré, police serif), qui rendrait Darna identique à n'importe quelle confiserie. Nous avons d'abord listé sept univers que tout client tunisien connaît : la boîte de pâtisserie, le plateau de l'Aïd, le cahier d'écolier, les étiquettes bilingues, le margoum… Nous en avons comparé trois sur maquette. Nous avons retenu le **cahier de recettes à carreaux** de la grand-mère, parce qu'il *est* notre histoire de marque et notre preuve : la date de cuisson écrite à la main. Les choix sont mesurables. Chaque couleur de texte a un contraste vérifié par calcul (8,6:1 pour le bleu, 13,2:1 pour le texte, au-dessus du minimum WCAG de 4,5:1). **Un carreau correspond exactement à une ligne de texte** (32 px), ce qui donne un rythme régulier. L'arabe est écrit en *ruq'a*, l'écriture manuscrite apprise à l'école, pour que les titres bilingues semblent écrits de la même main. Enfin, l'animation respecte la préférence système « réduire les animations », et la barre translucide devient opaque si l'utilisateur réduit la transparence.

---

## Phase 3 — Architecture, installation et paramétrage (J3, J4) · 08/12/2026

**Produit :**
- `docs/ARCHITECTURE.md` et `docs/diagrammes/etats-commande.md` (livrable 1 : diagramme d'états carte et COD) ;
- le projet Django 5.2 avec 5 applications : `noyau`, `catalogue`, `livraison`, `commandes`, `facturation` ;
- le front Vite (`frontend/`), le contrôle de santé `/sante/` et le back-office `/gestion/` ;
- les données initiales : taux de TVA 7 % et 19 %, 3 zones de livraison (7 / 9 / 12 TND) et les 24 gouvernorats ;
- 37 tests automatisés, tous verts. Le test de concurrence réelle (T17 en parallèle) se lance sur PostgreSQL.

**Décisions :** montants en millimes entiers ; prix saisis TTC, TVA déduite ligne par ligne ; timbre fiscal de 1,000 TND hors TVA ; SQLite en local et PostgreSQL pour la production et le test de concurrence ; secrets uniquement dans `.env` (non versionné), `.env.example` versionné.

### Comment l'expliquer au prof

> **J3 — Installation.** Le projet est découpé en contextes métier qui ne dépendent les uns des autres que dans un sens : le catalogue ne connaît pas les commandes, et les commandes ne connaissent pas le détail des factures. Les règles les plus importantes, l'argent, la TVA et les transitions de statut, sont écrites en Python pur, sans base de données. On peut donc les tester en quelques millisecondes et les lire sans connaître Django. Tous les secrets sont lus dans des variables d'environnement, et `DEBUG` est désactivé par défaut.
>
> **J4 — Paramétrage.** Nous avons paramétré les règles du groupe à un seul endroit (`settings.DARNA`) : délai de paiement de 15 min, plafond COD de 300 TND, 3 appels, 2 tentatives de livraison, timbre de 1,000 TND. Quatre garanties sont prouvées par des tests :
> 1. **Montants exacts.** Ils sont stockés en millimes entiers, et HT + TVA = TTC sur chaque ligne parce que la TVA est calculée par différence.
> 2. **Statuts contrôlés.** Une seule table liste les transitions permises. Toute autre transition est refusée *et journalisée*.
> 3. **Stock jamais négatif.** La réservation est une seule requête `UPDATE … WHERE stock >= q`. Entre deux acheteurs du dernier coffret, la base n'en laisse passer qu'un. Une contrainte `CHECK` interdit de toute façon un stock négatif.
> 4. **Factures sans trou ni doublon.** Le compteur est incrémenté dans la même transaction que la facture : si la facture échoue, le numéro n'est pas consommé. Une facture ne se supprime jamais ; on la corrige par un avoir (série `AV-`).

---

## Phase 4 — Catalogue, stock, clients et import CSV (J5, J6) · 08/12/2026

**Produit :**
- le catalogue (occasions, types de pâtisserie, fiches complètes) et 24 produits **fictifs** dans `data/demo/catalogue_demo.csv` ;
- l'import CSV avec simulation et rapport (back-office et commande `importer_catalogue`), documenté dans `docs/IMPORT_CSV.md` ;
- les comptes clients : inscription, connexion par e-mail, déconnexion, mot de passe oublié, modification du mot de passe et « Mon compte » ;
- une page boutique filtrable et une fiche produit provisoires (le design définitif arrive en Phase 5) ;
- 76 tests automatisés, tous verts. Captures avant et après correction : `docs/captures/phase4-*.png`.
- 7 défauts trouvés avec les données « pire cas » et corrigés : filtres en ligne défilante sur mobile, titre de fiche réduit sur mobile, photo qui reste à l'écran, caractéristiques empilées sur petit écran, nom limité à 3 lignes et accroche à 2 sur la carte, mot arabe aligné avec le titre, pagination par 24.

**Décisions :**
- catégorie principale par occasion (visite, Aïd, fiançailles et mariages, bureau, heure du thé) et filtre par type de pâtisserie ;
- 24 produits de démonstration ;
- à l'import, un SKU connu est mis à jour et les produits absents du fichier ne sont pas touchés ;
- un compte est obligatoire pour commander.

### Comment l'expliquer au prof

> **J5 — Catalogue.** Nos clients achètent un cadeau *pour une occasion*, pas « une baklawa » : la catégorie principale est donc l'occasion, et le type de pâtisserie sert de filtre. Chaque prix est stocké en millimes et le stock est découpé en deux compteurs, disponible et réservé, que la base interdit de rendre négatifs. Pour éprouver les pages, nous avons créé un jeu de données « pire cas » réaliste : un nom de 120 caractères (la limite du modèle), un prix de 1 999,500 TND, un produit épuisé, un dernier exemplaire, une photo manquante. Nous avons regardé ce qui casse à 320, 768 et 1 440 px avant d'écrire le design définitif.
>
> **J6 — Clients et import.**
>
> **L'import CSV.** La clé unique est le **SKU** : une référence connue met le produit à jour, une nouvelle le crée, et les produits absents du fichier ne sont pas touchés, pour qu'un fichier partiel ne vide pas la boutique. On **simule toujours d'abord**. Le même code tourne dans une transaction qu'on annule à la fin, donc le rapport de simulation est exactement celui du vrai import. Chaque ligne refusée est listée avec toutes ses raisons (occasion inconnue, plus de 3 décimales, stock négatif, SKU en double, formule Excel…), et une ligne fausse n'empêche pas les autres. Le stock du fichier est le stock *compté en atelier* : nous soustrayons ce que des commandes en cours ont déjà réservé, pour ne jamais revendre un coffret promis.
>
> **Les comptes.** On se connecte avec son e-mail. Après 5 échecs en 15 minutes, le compte est protégé, même si le mot de passe suivant est bon. Le site répond la même chose que l'adresse existe ou non, pour ne pas révéler qui est client. Le lien « mot de passe oublié » expire au bout de 2 heures et ne sert qu'une fois.

---

## Phase 5 — Pages, panier et commande jusqu'à la validation (J7) · 08/12/2026

**Produit :**
- la page d'accueil « le cahier de Mima », construite à partir de la maquette approuvée « L'étiquette du cahier » : l'étiquette du cahier en héros, puis une idée par écran (les occasions, la veille de l'Aïd, le carnet, la preuve par la date écrite, les coffrets, les trois gestes, le moment à table, le dernier appel) ;
- le gabarit commun : bandeau pédagogique, marge rouge du cahier, en-tête avec menu mobile et compteur du panier, pied de page avec les pages légales ;
- la boutique et la fiche produit restylées, avec le bouton « Ajouter au panier » ;
- le **panier** : une commande au statut `PANIER` retrouvée par la session, qui survit à la connexion ;
- la **commande** : destinataire, téléphone, gouvernorat (frais recalculés en direct), adresse, carte ou paiement à la livraison, puis `valider_commande` (stock réservé, totaux figés) et une page de confirmation ;
- les pages **Livraison et zones**, **CGV**, **Mentions légales**, **Confidentialité** (entreprise fictive, projet pédagogique) et **Nous écrire** (messages rangés dans le back-office) ;
- la chaîne des photos : `docs/PHOTOS.md` (un prompt par image, 40 images) et la commande `manage.py preparer_photos` (WebP en 1 200, 800 et 480 px, moins de 300 Ko chacun, sans EXIF ni GPS). Tant qu'une photo manque, une étiquette manuscrite la remplace ;
- 101 tests automatisés, tous verts (25 nouveaux : panier, commande, contact, pages). Captures : `docs/captures/phase5-*.png`.

**Décisions :**
- les photos sont générées par l'équipe à partir de nos prompts ;
- la commande va jusqu'à la validation ; le paiement par carte (passerelle de test, notification signée) arrive en Phase 7 ;
- les pages légales nomment une entreprise fictive, présentée comme un projet de cours ;
- le formulaire de contact enregistre les messages dans le back-office, sans e-mail.

### Comment l'expliquer au prof

> **Le design.** Tout le site est un cahier d'écolier : papier à carreaux, encre bleue Bic, marge rouge, notes manuscrites (Kalam), arabe en écriture ruq'a (Aref Ruqaa). Le titre principal dit ce qu'on vend (« Coffrets de pâtisseries tunisiennes à offrir »). La promesse « Ne venez plus jamais les mains vides » est écrite sur l'étiquette, en français et en arabe. Il n'y a pas de faux avis clients : la seule preuve est la date de cuisson écrite à la main sur chaque coffret.
>
> **Le panier.** Le panier est déjà une commande, au statut `PANIER`. Nous gardons son numéro dans la session. À la connexion, Django change la clé de session pour éviter le vol de session, mais garde son contenu, donc le panier suit le client. On ne peut pas modifier le panier de quelqu'un d'autre, et la quantité est plafonnée au stock disponible et à 20 par ligne.
>
> **La validation.** Il faut être connecté. Le serveur recalcule tout et ne fait jamais confiance au navigateur : le total affiché en direct n'est qu'un aperçu. `valider_commande` fige les prix, les frais de la zone et le timbre fiscal, vérifie le plafond du paiement à la livraison (300 TND) puis réserve le stock dans la même transaction. Si un autre client a pris le dernier coffret entre-temps, rien n'est validé et le client voit combien il en reste.
>
> **La sécurité des formulaires.** Chaque formulaire porte le jeton CSRF. Le formulaire de contact est limité à 5 envois par heure et par adresse IP, et un champ piège invisible écarte les robots sans gêner les visiteurs. Nous ne gardons ni l'IP ni le navigateur de l'expéditeur.
>
> **L'accessibilité.** Le site a un lien « Aller au contenu ». Les zones cliquables font au moins 44 px, les contrastes respectent le niveau AA, les sous-titres arabes portent `lang="ar"` et `dir="rtl"`, et les animations sont coupées si le système demande moins de mouvement.

---

## Phase 6 — Mouvement et micro-interactions (J7) · 08/12/2026

**Produit :**
- l'**ajout au panier signé** : la photo du coffret s'envole en arc vers le bouton « Panier », le compteur tourne à l'impact, puis le **tiroir panier** s'ouvre et signale la ligne « ajoutée à l'instant » ;
- le **tiroir panier** : un panneau sur le côté droit sur grand écran, une feuille qui monte du bas sur mobile. On le ferme avec Échap, le voile, le bouton « Fermer » ou en le faisant glisser. Le lien « Panier » de l'en-tête l'ouvre aussi ;
- le **sélecteur de quantité − / +** sur la fiche produit et dans le panier : le chiffre défile dans le sens du geste. Dans le panier, les totaux se mettent à jour sans recharger, et une ligne retirée s'efface pendant que les suivantes remontent ;
- la **commande en trois étapes sur une page** : Destinataire → Livraison → Paiement. Chaque étape se replie en une ligne de résumé avec « Modifier » ;
- l'état **« Vérification en cours »** du bouton de commande : un trait d'encre indéterminé, et un second clic est bloqué ;
- la **frise de suivi** sur la page de la commande, avec ses dates. Le trait vert se trace jusqu'à l'étape en cours ;
- l'**entrée de l'accueil** resserrée : les boutons sont cliquables au bout de 0,5 s au lieu de 1,25 s ;
- 114 tests automatisés, tous verts (13 nouveaux : réponses JSON, CSRF, tiroir, frise, commande en étapes). Captures : `docs/captures/phase6-*.png`.

**Décisions :**
- les « moments signés » sont l'entrée de l'accueil, l'envol vers le panier, le sélecteur et la frise ; le reste n'a qu'un retour au clic et au survol ;
- la bibliothèque est Motion (`animate()`), avec des ressorts plutôt que des durées fixes ;
- l'ajout au panier suit l'ordre « envol, puis tiroir », et le tiroir se ferme en glissant ;
- la commande tient sur une seule page en étapes dépliables, et fonctionne aussi sans JavaScript.

### Comment l'expliquer au prof

> **Pourquoi animer.** Chaque animation répond à une question du client. « Mon clic a-t-il marché ? » : le bouton s'enfonce dès qu'on appuie. « Où est parti mon coffret ? » : la photo vole jusqu'au panier. « Où en est ma commande ? » : la frise se trace jusqu'à l'étape en cours. Les gestes répétés (menu, liens) ne sont pas animés : on ne fait pas attendre quelqu'un qui revient.
>
> **Des ressorts, pas des durées.** Le tiroir obéit à un ressort. Quand on le lâche, il repart à la vitesse du doigt, et on peut le rattraper en pleine fermeture sans saut. Un geste rapide le ferme même sur une courte distance : on projette la position avec la vitesse (la formule d'Apple), comme le défilement d'un téléphone. Si on tire au-delà du bord ouvert, il résiste comme un élastique.
>
> **Le site marche sans JavaScript.** Le script ne fait qu'améliorer des formulaires qui fonctionnent déjà. Il envoie le même POST, avec le même jeton CSRF, en demandant une réponse JSON. Si le réseau échoue, il renvoie le formulaire normalement. Le serveur reste la seule source de vérité : les totaux affichés viennent de sa réponse.
>
> **La fluidité.** On n'anime que `transform` et `opacity`, que le navigateur confie à la carte graphique. Sur un écran à 120 Hz, une image doit être prête en 8 ms. Pendant un glissement, on écrit la position directement sur l'élément, sans passer par une variable CSS héritée qui ferait recalculer tous les enfants.
>
> **L'accessibilité.** Le tiroir est un vrai `<dialog>` : le focus y entre, Échap le ferme, et le focus revient au bouton « Panier ». Si le système demande moins de mouvement, il n'y a plus ni vol ni glissement, seulement des fondus courts. L'état « Vérification en cours » est annoncé aux lecteurs d'écran, et il n'y a pas de fausse barre de progression : le trait d'encre dit seulement « on travaille ».

---

## Phase 7 — Paiement par carte, paiement à la livraison, factures (J8) · 08/12/2026

**Produit :**
- une **banque simulée** à part (`apps/passerelle`) avec sa page de paiement, son API protégée par clé et son secret de signature. Cartes de test : 4242 4242 4242 4242 acceptée, 4000 0000 0000 0002 refusée ;
- le **parcours carte K1 → K9** : validation (stock réservé 15 min), session de paiement avec clé d'idempotence, page de la banque, **notification signée HMAC-SHA256** vérifiée en temps constant, puis référence, paiement, montant et devise ; Payée, stock sorti, facture émise une fois ; page de retour qui ne fait qu'attendre ; rapprochement et expiration ;
- les **erreurs en français** : « La banque a refusé la carte » (avec « Essayer une autre carte », « Payer à la livraison », « Annuler »), « Le paiement par carte est momentanément indisponible » (panier gardé, COD déjà coché), stock épuisé ;
- le **parcours COD C1 → C7** dans l'**atelier** (`/atelier/`) : appels datés (3 sans réponse = annulation), bon de préparation, bon de livraison avec le montant à encaisser, passages du livreur (livré, partiel, absent, refus, adresse erronée), facture à l'encaissement, **caisse du jour** avec les écarts ;
- **factures et avoirs imprimables** (et en PDF par le navigateur), y compris l'avoir partiel ; le client retrouve sa facture depuis sa commande ;
- le **journal des paiements** (atelier et admin, en lecture seule) et son extrait `docs/JOURNAL_PAIEMENT.md` ;
- un **score de risque transparent** sur chaque commande COD (bonus) ;
- 159 tests automatisés, tous verts (45 nouveaux). Captures : `docs/captures/phase7-*.png`.

**Décisions** (valeurs recommandées, prises sans arrêt, voir `docs/REGLES_GROUPE.md`) :
- une carte refusée laisse la commande **Validée** jusqu'à la fin du délai : on peut réessayer, passer en COD ou annuler ;
- banque en panne : commande carte annulée, panier rendu, COD proposé ; disjoncteur 5 échecs / 60 s, pause 30 s ;
- livraison partielle = facture complète + **avoir partiel** ; un écart de caisse ne modifie jamais la facture ;
- documents en HTML imprimable (PDF par le navigateur) plutôt qu'une bibliothèque PDF côté serveur ;
- le back-office est une app « atelier » à part de l'admin Django, pour des écrans pensés pour le téléphone et le comptoir.

### Comment l'expliquer au prof

> **Pourquoi une banque à part.** Une vraie boutique ne voit jamais la carte : le client la tape chez la banque. Notre passerelle est une application séparée, avec sa propre page et ses propres secrets. La boutique ne connaît que deux choses : une clé pour lui parler, et un secret pour vérifier ce qu'elle répond. Dans la base de la boutique, il n'y a aucun numéro de carte, et un test le vérifie.
>
> **Pourquoi la notification, et pas la page de retour.** Le navigateur du client peut mentir, fermer l'onglet, ou perdre le réseau. Seule la banque, de serveur à serveur, peut dire « payé ». Elle signe son message avec un secret partagé (HMAC-SHA256) et l'heure d'envoi. La boutique recalcule la signature et la compare en temps constant, pour qu'on ne puisse pas la deviner caractère par caractère. Ensuite elle vérifie la référence, que ce paiement appartient bien à cette commande, le montant au millime près et la devise. Si quelque chose cloche, elle note le motif dans le journal mais répond seulement « Requête refusée. » : on n'aide pas un attaquant.
>
> **Deux clics, une transaction. Deux notifications, un paiement.** Chaque tentative a une clé d'idempotence (`DAR-XXXXXX-1`). Si le client clique deux fois sur « Payer », la banque reconnaît la clé et renvoie la même session. Si la banque envoie deux fois la même notification, la boutique reconnaît l'identifiant d'événement et ne fait rien la seconde fois : toujours une seule facture.
>
> **Quand la banque tombe.** Chaque appel a un délai maximum (2 s pour se connecter, 5 s pour répondre). Après 5 échecs en une minute, un disjoncteur s'ouvre : pendant 30 s on n'appelle plus la banque, et le client voit tout de suite « momentanément indisponible », avec son panier intact et le paiement à la livraison déjà coché. Si une notification se perd, la commande `rapprocher_paiements` demande à la banque où en sont les paiements et rattrape le retard, avant d'expirer les commandes vraiment impayées. Un paiement arrivé après l'expiration réactive la commande s'il reste du stock, sinon il est remboursé.
>
> **Le paiement à la livraison.** C'est le mode le plus courant en Tunisie, et le plus risqué : le client peut ne pas répondre, être absent ou refuser le colis. L'atelier note chaque appel avec sa date (3 sans réponse : annulation, le stock revient). Le bon de livraison dit au livreur combien encaisser. La facture n'est émise qu'à l'encaissement. Le soir, la caisse compare ce qui était attendu et ce qui a été remis ; un écart est noté mais la facture ne bouge jamais, parce qu'une facture dit ce qui est dû, pas ce qui est rentré.
>
> **Les factures.** Numérotation continue sans trou, TVA calculée ligne par ligne, et jamais de suppression : une annulation ou une livraison partielle donne un avoir, qui crédite sans toucher à la facture.


## Phase 8 — Tests, sécurité et finition (J9) · 08/12/2026

**Produit :**
- **T1 → T18**, les tests du paiement, dans `docs/TESTS_PAIEMENT.md` : chaque test renvoie à ses tests automatisés et à sa capture numérotée (`docs/captures/t00…t18`). T17 (deux clients, un seul dernier coffret) a été joué avec deux navigateurs en même temps ;
- **S1 → S15**, les scénarios de l'oral, dans `docs/SCENARIOS_ORAL.md`, notés OK / Partiel / KO / Non testé, avec le tableau de sécurité ;
- une **passe de sécurité** (`apps/noyau/tests_securite.py`) : back-offices refusés sans connexion, impossible de payer ou d'annuler la commande d'un autre (404), CSRF exigé sur chaque formulaire (403 sans jeton), DEBUG coupé par défaut, secrets lus dans l'environnement, `.env` ignoré par git, historique git scanné sans secret trouvé ;
- trois **défauts trouvés par les tests et corrigés** : une commande échue s'affichait encore « Validée » sur sa page et dans le compte (expiration paresseuse ajoutée) ; « Il ne reste que 0 » devient « vient d'être épuisé » ; le bon de livraison restait introuvable après la livraison ;
- un **jeu de données « pire cas »** (`python manage.py charger_pire_cas --email …`, refusé hors DEBUG) : nom de 120 caractères, adresse de 255 avec de l'arabe, téléphone de 20, neuf lignes, une commande livrée et facturée, une autre à appeler ;
- la **finition** des écrans de la Phase 7, après les revues de design :
  - sur téléphone, un tableau trop large se **fond à droite** tant qu'il reste des colonnes à voir (les montants ne disparaissent plus sans indice) ; les noms très longs tiennent sur deux lignes dans les listes de l'atelier ; les références ne se coupent plus ;
  - **polices auto-hébergées** (Kalam, Literata, Aref Ruqaa) avec des replis aux mêmes mesures : plus de requête vers Google, et la page d'accueil ne saute plus au chargement (décalage cumulé 0,092 → 0,002 sur ordinateur, sous réseau lent) ;
  - la page « Vérification en cours » montre un trait d'encre qui avance entre deux rechargements ;
  - la page de la banque montre que « Cartes de test » s'ouvre ; la page de commande donne le temps de réservation qui reste vraiment, et une commande carte non payée porte le même tampon « À payer » partout ;
- 168 tests automatisés, tous verts (1 ignoré : la concurrence sur PostgreSQL, jouée en Phase 9). Captures : `docs/captures/phase8-*.png`.

**Décisions** (valeurs recommandées, prises sans arrêt) :
- les listes officielles T1–T18 et S1–S15 n'étant pas fournies, elles ont été écrites à partir de la grille de notation ; c'est dit en tête des deux documents ;
- `check --deploy` garde un seul avertissement, le préchargement HSTS, laissé volontairement coupé : il engage le domaine pour des mois ;
- T17 sur PostgreSQL et le test HTTPS sont reportés à la Phase 9 (hébergement), notés « Non testé » ou « Partiel » en attendant ;
- les mesures des polices de repli ont été calculées une fois avec fontTools ; l'outil n'est pas une dépendance du site.

### Comment l'expliquer au prof

> **Tester comme un attaquant, pas comme l'auteur.** L'auteur d'un site le teste avec des données gentilles. Nous avons écrit des tests qui essaient d'entrer sans compte, de payer la commande d'un autre, d'envoyer un formulaire sans jeton CSRF, ou de rejouer une notification de la banque. Chacun doit échouer, et un test automatique le vérifie à chaque modification.
>
> **Le pire client possible.** Nous avons aussi créé le client le plus difficile qu'on puisse imaginer : un nom de 120 caractères, une adresse en français et en arabe, neuf coffrets. Cela a montré qu'un montant pouvait sortir de l'écran du téléphone sans que l'on s'en aperçoive. Maintenant, le tableau se fond sur le bord pour dire « il y a encore quelque chose à droite ».
>
> **Une page qui ne saute pas.** Sur un réseau lent, la page s'affichait d'abord avec une police de secours, puis la vraie police arrivait et tout se décalait : on pouvait toucher le mauvais bouton. Nous hébergeons maintenant nos polices nous-mêmes, et la police de secours est réglée aux mêmes dimensions que la vraie. On l'a mesuré : le décalage a presque disparu.
>
> **Ce qui reste.** Deux points ne peuvent être testés que sur le site en ligne : la course entre deux clients sur une vraie base PostgreSQL, et le HTTPS. Ils sont notés honnêtement « Non testé » et seront faits en Phase 9.

## Phase 9 — Mise en ligne (J10) · 08/12/2026

**Produit :**
- le site est **en ligne** : https://darna-patisserie.onrender.com (Render gratuit, base PostgreSQL chez Neon à Francfort), en HTTPS, `http://` redirigé ;
- un **Blueprint** `render.yaml` et un script `deploiement/build.sh` : tout le service est décrit dans le dépôt, sauf les secrets ; le catalogue de démonstration n'est chargé qu'au premier déploiement (`importer_catalogue --si-vide`), pour ne jamais écraser le stock vendu en ligne ;
- les pages demandées : `CHOIX_NIVEAU.md` (paiement niveau A, ses raisons et ses limites), `CHOIX_HEBERGEMENT.md`, `HEBERGEMENT.md` (étapes E1 → E13, tests H1 → H10, sauvegarde, plan B) et `VARIABLES_ENV.md` (noms sans valeurs) ;
- **H1 → H8 joués contre le site en ligne** : HTTPS, redirection, DEBUG coupé, en-têtes de sécurité, fichiers statiques compressés, back-office et API protégés, notification non signée refusée ;
- la **sauvegarde restaurée sur une copie**, répétée en local avec une nouvelle commande `empreinte_donnees` (nombre de lignes par table, total des commandes, numéros de facture) : origine et copie identiques ; la marche à suivre pour la base Neon (branche à un instant passé) est écrite ;
- le **plan B** : version locale qui fonctionne sans Internet (la banque simulée est sur la même machine), vidéo de 30 s d'un paiement carte (`docs/plan-b/`), captures en ligne `docs/captures/phase9-en-ligne-*.png`.

**Joués ensuite en ligne (08/12/2026) :** H6 (24 coffrets dans Neon), H9 (carte refusée puis acceptée, DAR-PE95RY), H10 (paiement à la livraison confirmé par l'atelier, DAR-PL8MFE) et la restauration Neon sur la branche `restauration-oral` (copie à 21:00, sans les commandes passées après) : **H1 → H10 tous réussis**. Un défaut trouvé pendant ces tests : pas de bouton « Se déconnecter » visible ; il est ajouté sur la page « Mon compte » (en POST, avec jeton CSRF).

**Décisions** (valeurs recommandées) :
- Neon plutôt que la base PostgreSQL gratuite de Render, qui expire ; Render plutôt que PythonAnywhere (accès sortant filtré, pas de PostgreSQL gratuit) ;
- un seul processus gunicorn à 4 fils : la boutique peut appeler sa propre banque pendant une requête, et le cache des limites est en base (`dbcache`) ;
- pas de tâche planifiée (payante sur Render) : l'expiration des commandes se fait à la lecture, le rapprochement à la main ;
- le dépôt GitHub a été poussé une seule fois, avec l'accord de l'équipe, pour que Render puisse construire le site.

### Comment l'expliquer au prof

> **Où est la base ?** Pas sur le serveur. Le disque d'un service Render gratuit est effacé à chaque déploiement : une base SQLite y perdrait toutes les commandes. La base est donc chez Neon, un service PostgreSQL séparé. Le serveur ne connaît que son adresse, rangée dans une variable d'environnement secrète, jamais dans le code.
>
> **Comment le site est construit.** À chaque envoi sur GitHub, Render lit `render.yaml`, installe Python et Node, construit le CSS et le JavaScript, rassemble les fichiers statiques, applique les migrations à la base Neon, puis lance gunicorn. Les secrets (clé Django, clé et secret de la banque) sont tirés au hasard par Render ; le mot de passe de la base est saisi à la main dans son tableau de bord.
>
> **Pourquoi c'est sûr.** Tout passe en HTTPS, `http://` est redirigé, le navigateur est prié de ne plus jamais revenir en HTTP (HSTS), DEBUG est coupé : une erreur affiche une page simple, sans le code. Nous l'avons vérifié sur le site en ligne, pas seulement en local.
>
> **Une sauvegarde qu'on n'a jamais restaurée ne vaut rien.** Nous avons sauvegardé la base, l'avons restaurée dans une base neuve, puis comparé les deux avec une commande qui compte chaque table, additionne les commandes et liste les factures : identiques. En ligne, Neon permet la même chose en créant une copie de la base à un instant passé, sans toucher à la production.
>
> **Si tout tombe le jour de l'oral.** Le site tourne aussi sur notre ordinateur, sans Internet, banque comprise. Et si l'ordinateur tombe, il reste la vidéo et les captures de chaque test.

## Phase 10 — Préparation de l'oral · 08/12/2026

**Produit :** `docs/ORAL.md`, en français : une réponse courte (« l'essentiel », 30 secondes) et une réponse détaillée (« si on creuse ») à chaque question de la fiche d'entretien (base de données, dernier coffret disputé, total de facture, COD, carte, hébergement), un « pourquoi ce choix » pour chaque jalon J1 → J10, et les questions pièges probables. Chaque réponse renvoie à sa preuve (test, capture, document). Suivi d'un quiz de l'équipe jusqu'à des réponses sans hésitation.

## Comptes livreurs · 09/12/2026

**Produit :** un rôle livreur (groupe « Livreurs », créé par migration). À l'expédition, l'atelier confie la commande à un compte livreur (`Commande.livreur`) ou écrit le nom d'un transporteur. Le livreur se connecte, arrive sur `/livreur/` et voit seulement ses colis : adresse, téléphone, montant à encaisser. Il note « Livré » (espèces reçues), « Client absent » ou « Colis refusé » ; c'est le même service `enregistrer_tentative` que l'atelier, donc les mêmes règles (facture, stock, 2 absences, écart noté).

**Sécurité :** colis d'un autre livreur → 404 ; client ou anonyme → 403 / connexion ; un livreur n'entre pas dans l'atelier ; CSRF exigé ; un colis déjà livré ne peut pas être renoté.

**Comptes de démonstration :** `python manage.py creer_livreurs_demo` (Karim, Sami), mot de passe pris dans `LIVREURS_MOT_DE_PASSE` ; sans cette variable, rien n'est créé. Appelé par `deploiement/build.sh`.

**Tests :** 13 nouveaux, 181 au total, OK. Vérifié en local au format téléphone (375 px) : tournée, fiche colis, « Livré » → « Livrée ».

## Un compte, un rôle · 12/12/2026

**Produit :** quatre rôles exclusifs, déduits des droits du compte (`Utilisateur.role`) : client, équipe de l'atelier (`is_staff`), administrateur (`is_superuser`), livreur (groupe « Livreurs », jamais du personnel). Gardes communes dans `apps/comptes/roles.py` : `client_requis`, `equipe_requise`, `livreur_requis`.

**Ce qui change :**
- l'atelier refuse (403) un client ou un livreur connecté, au lieu de l'envoyer sur la connexion de l'administration ;
- `/gestion/` est réservé à l'administrateur ; l'équipe travaille dans `/atelier/` ;
- commande, paiement, confirmation et facture client : comptes clients seulement ; un compte de travail ne remplit pas de panier (le panier est masqué) ;
- après connexion, chacun arrive dans son espace ; le menu et « Mon compte » s'adaptent au rôle ; la page 403 renvoie vers l'espace du compte ;
- l'administration refuse un livreur coché « statut équipe » ; un membre du personnel n'est jamais proposé comme livreur.

**Tests :** 9 nouveaux (matrice des accès compte par compte), 195 au total, OK.
