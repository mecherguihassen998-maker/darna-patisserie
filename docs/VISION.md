# VISION — Darna Pâtisserie

> Phase 0 · J1 Cadrage · J2 Choix de l'outil — décisions validées le 08/12/2026.

## 1. La boutique

**Darna Pâtisserie** : une maison de pâtisseries tunisiennes traditionnelles **sèches**, vendue en ligne sous forme de coffrets et d'assortiments à offrir.

- **Gamme** : baklawa, makroudh, kaak warka, ghraiba, samsa, bjawia, assidat zgougou en version sèche, et coffrets assortis.
- **Pourquoi des pâtisseries sèches** : elles se conservent 2 à 3 semaines. On peut donc livrer dans les 24 gouvernorats, accepter le paiement à la livraison et retenter une livraison sans que le produit s'abîme. Il n'y a pas de chaîne du froid à gérer.
- **Retours** : un coffret n'est remis en stock que s'il revient **scellé et intact** (règle du stock, voir `REGLES_GROUPE.md`).

## 2. Ressenti visé

**Luxe artisanal chaleureux** : beaucoup d'espace, des neutres chauds (miel, amande, pâte feuilletée dorée), une typographie de titre à empattements, des photos macro en lumière naturelle rasante. Premium sans froideur.

**Références de ressenti** (pas de copie : seulement l'intention) :
- **Bateel** : le coffret comme objet principal, l'or et les tons chauds, une culture du cadeau proche de notre public.
- **Ladurée** : une maison patrimoniale et le rituel du coffret, sans reprendre l'ornement chargé.

## 3. Public

**Jeunes urbains tunisiens, 25 à 40 ans, qui achètent des cadeaux** : Aïd, mariages, fiançailles, visites familiales, cadeaux d'entreprise.
- Ils achètent **sur mobile d'abord**.
- Ils paient par carte ou à la livraison, et le paiement à la livraison reste majoritaire en Tunisie.
- Ils sont sensibles à la présentation du coffret autant qu'au goût.

## 4. Choix techniques

| Sujet | Choix | Raison courte |
|---|---|---|
| Outil | **Django + HTMX + Vite** | Admin, authentification, CSRF et migrations intégrés, avec une liberté de design totale sans SPA. |
| Paiement carte | **Niveau A, passerelle simulée** (app `passerelle`) | Toutes les règles (HMAC, rejeu, idempotence, expiration) sont démontrables sans dépendre d'un tiers. |
| Paiement à la livraison | Obligatoire, ouvert aux 24 gouvernorats, frais par zone | Les pâtisseries sèches voyagent bien. |
| Hébergement | **H1 sur Render + PostgreSQL externe** (Neon ou Supabase, offre gratuite) | Adresse publique, HTTPS, URL de webhook publique et base persistante. |
| Photos | **Visuels générés par IA** à partir de prompts directionnels communs | Catalogue cohérent (même lumière, même support, même angle), fictif et libre de droits. |
| Animation | **Sobre et précise** | Ressorts sur les éléments touchés, entrée du hero, envol vers le panier, avec repli `prefers-reduced-motion`. |

## 5. Mention obligatoire

Toutes les pages affichent un bandeau : **« Site pédagogique — aucun paiement réel »** (niveau A).
