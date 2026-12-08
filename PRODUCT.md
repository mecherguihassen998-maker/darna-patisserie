# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Django + HTMX + Vite (chosen by the user in Phase 0). PostgreSQL. Hosted on Render (H1) with an external PostgreSQL database.

## Users

Urban Tunisians aged 25–40 (Grand Tunis, Sousse, Sfax), buying on their phone for a specific occasion: a visit to the in-laws, Aïd, an engagement, a birth or a work gift. They are not the everyday buyer looking for the lowest price per kilo. Secondary users are the shop's staff: confirmation calls, preparation, delivery notes and cash reconciliation, all in the back-office.

## Product Purpose

Darna Pâtisserie (حلويات دارنا) sells gift boxes of dry Tunisian pastries (baklawa, makroudh, kaak warka, ghraiba, samsa, bjawia) and delivers them to all 24 governorates, paid by card or cash on delivery. Success means the customer arrives somewhere with a gift that does them proud. The site is also a teaching project for the M1 Cybernétique course "Gestion d'un E-commerce", and must meet every rule of the teacher's grading sheets (see MASTER_PROMPT.md).

## Positioning

The customer compares us not with pastry sold by the kilo but with the gift they would otherwise bring (a supermarket box, imported chocolates, flowers). The promise is « Ne venez plus jamais les mains vides » (« ما تجيش بيدك فارغة »). The proof is that every box carries its baking date and the baker's initials, handwritten. Full details are in docs/POSITIONING.md.

## Operating Context

- The customer flow is catalogue → product → cart → checkout (card through the simulated gateway, or COD) → confirmation → order tracking.
- The staff flow is COD confirmation calls (at most 3) → bon de préparation → bon de livraison → delivered and cash collected → facture, plus a daily cash report.
- Amounts are in TND with 3 decimals. The group rules are in docs/REGLES_GROUPE.md.

## Capabilities and Constraints

- Card payment is level A: a simulated gateway (`passerelle` app). The banner « Site pédagogique — aucun paiement réel » appears on every page.
- COD is capped at 300 TND and available in 3 fee zones covering the 24 governorates.
- Copy is in French. Every section heading is bilingual French and Arabic (Arabic is RTL, mixed into an LTR page). The Arabic text still needs proofreading by a native speaker.
- Customers are addressed as « vous ».
- Not decided yet: TVA rates, zone fees (proposed: 7, 9 and 12 TND) and product prices.

## Brand Commitments

- Name: Darna Pâtisserie · حلويات دارنا.
- Story (fictional): cousins Salma and Karim digitised the recipe notebook of their grandmother, Mima Zohra, from Sfax.
- Voice: hospitable, precise, no showing off. Avoid « premium », « authentique », « le meilleur » and tourist clichés.
- Feel references named by the user: Bateel and Ladurée (intent only, never copied).

## Evidence on Hand

None. The brand is fictional. There are no real photos, reviews, customers, numbers or press. Product photos will be AI-generated from art-directed prompts. Any review shown must be labelled « Avis illustratifs — site pédagogique ». Never present invented proof as real.

## Product Principles

1. The gift moment comes first: every page should help someone arrive somewhere with something that does them proud.
2. The proof should be readable: concrete facts (date, initials, ingredient origins) instead of adjectives.
3. Mobile first, and usable without guidance, as the oral exam requires.
4. Money and stock rules are never bent for the sake of design.
5. Be honest about being fictional and pedagogical.

## Accessibility & Inclusion

WCAG 2.2 AA: text contrast of 4.5:1 (3:1 for large text and UI), full keyboard use, a visible focus ring, targets of at least 24 px, and `prefers-reduced-motion` and `prefers-reduced-transparency` support. Arabic headings carry `lang="ar" dir="rtl"`.
