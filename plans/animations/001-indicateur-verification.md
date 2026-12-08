# 001 · Indicateur d'attente sur la page « Vérification en cours »

Gravité : MEDIUM (catégorie 8, occasion manquée · Nielsen n° 1, visibilité de l'état)
Statut : DONE (Phase 8)

## Constat
`templates/paiement/retour.html` (état `verification`) recharge la page toutes les 3 s
(`<meta http-equiv="refresh" content="3">`) mais rien ne bouge entre deux rechargements :
la page paraît figée au moment exact où le client hésite à payer une deuxième fois.

## Correctif
Réutiliser le trait d'encre du bouton « Vérification en cours » (`frontend/src/styles/mouvement.css`,
`.trait-encre` + `@keyframes trait`, 1,1 s, `var(--ease-inout)`, `transform` seulement) sous le tampon :

- gabarit : `<span class="trait-encre trait-encre--page" aria-hidden="true"></span>` après `<p class="tampon">` ;
- CSS : `.trait-encre--page { display: block; width: 48px; margin-block: var(--s-3); background: var(--grid); }`,
  `.trait-encre--page::after { background: var(--ink); animation: trait 1.1s var(--ease-inout) infinite; }`.

Pas de nouveau jeton, pas de nouvelle courbe. Mouvement réduit : la règle globale de `tokens.css`
ramène l'animation à une itération de 1 ms, le texte « se met à jour toute seule » suffit.

## Vérification
Page `/paiement/retour/<ref>/` en état vérification : le trait glisse en continu, sans décalage de mise en page
(la hauteur est fixe : 2 px + marges) ; avec `prefers-reduced-motion: reduce`, rien ne bouge.
