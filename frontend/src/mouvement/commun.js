// Réglages de mouvement partagés : ressorts (jamais d'interpolation linéaire pour ce qu'on touche),
// courbe d'entrée du site, et préférence « réduire les animations » lue à chaque fois (elle peut changer).
import { animate } from "motion";

export const RESSORT = { type: "spring", bounce: 0, duration: 0.4 };          // défaut : amorti critique
export const RESSORT_LANCE = { type: "spring", bounce: 0.2, duration: 0.35 };   // seulement après un geste lancé
export const RESSORT_CHIFFRE = { type: "spring", bounce: 0, duration: 0.3 };
export const SORTIE = [0.16, 1, 0.3, 1];                                         // = --ease-out

const prefReduit = window.matchMedia("(prefers-reduced-motion: reduce)");
export const reduit = () => prefReduit.matches;

// Projection d'Apple (Designing Fluid Interfaces) : où le geste s'arrêterait de lui-même.
export const projeter = (vitesse, deceleration = 0.998) => (vitesse / 1000) * deceleration / (1 - deceleration);

// Élastique au-delà d'une borne : plus on tire, moins ça suit.
export const elastique = (depassement, dimension, c = 0.55) =>
  (depassement * dimension * c) / (dimension + c * Math.abs(depassement));

// Fait défiler un chiffre (compteur, quantité) : l'ancien sort par le haut, le nouveau entre par le bas
// (l'inverse quand on descend). Le conteneur doit couper ce qui dépasse.
const fantomes = new WeakMap();
export function rouler(conteneur, cible, ancien, sens = 1) {
  fantomes.get(conteneur)?.remove();                                 // clic rapide : on repart de l'état affiché
  if (reduit()) {
    animate(cible, { opacity: [0.4, 1] }, { duration: 0.15 });
    return;
  }
  const fantome = document.createElement("span");
  fantome.className = "fantome-chiffre";
  fantome.setAttribute("aria-hidden", "true");
  fantome.textContent = ancien;
  conteneur.append(fantome);
  fantomes.set(conteneur, fantome);
  animate(fantome, { y: ["0%", `${-70 * sens}%`], opacity: [1, 0] }, RESSORT_CHIFFRE).then(() => fantome.remove());
  animate(cible, { y: [`${70 * sens}%`, "0%"], opacity: [0, 1] }, RESSORT_CHIFFRE);
}

// Compteur de l'en-tête « Panier · N ».
export function majCompteur(nombre, libelle) {
  const compteur = document.querySelector("[data-compteur]");
  if (!compteur) return;
  const ancien = Number(compteur.textContent);
  if (ancien === nombre) return;
  compteur.innerHTML = `<span class="compteur__valeur">${nombre}</span>`;
  rouler(compteur, compteur.firstElementChild, ancien, nombre > ancien ? 1 : -1);
  const texte = document.querySelector("[data-compteur-libelle]");
  if (texte && libelle) texte.textContent = ` ${libelle.replace(/^[\d\s ]+/, "")}`;
}

// POST d'un formulaire en demandant du JSON ; le jeton CSRF part avec les champs du formulaire.
export async function envoyer(formulaire, extra = {}) {
  const donnees = new FormData(formulaire);
  for (const [cle, valeur] of Object.entries(extra)) donnees.set(cle, valeur);
  const reponse = await fetch(formulaire.action, {
    method: "POST", body: donnees, credentials: "same-origin", headers: { Accept: "application/json" },
  });
  const json = await reponse.json().catch(() => null);
  if (!json) throw new Error(`Réponse inattendue (${reponse.status})`);
  return json;
}
