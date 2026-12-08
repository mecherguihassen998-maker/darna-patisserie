// « Ajouter au panier » : la photo s'envole vers le bouton Panier, le compteur tourne à l'impact,
// puis le tiroir s'ouvre. Sans JavaScript, le formulaire reste un POST classique.
import { animate } from "motion";
import { envoyer, majCompteur, reduit } from "./commun.js";
import { ouvrirTiroir, remplirTiroir } from "./tiroir.js";

const VOL = 0.55;          // s — le vol est l'élément principal
const IMPACT = 0.47;       // le compteur tourne quand la photo touche le bouton
const TIROIR = 0.58;       // le tiroir part juste après l'impact, sans attendre la fin du fondu

function envoler(photo) {
  const cible = document.querySelector("[data-ouvre-tiroir]");
  if (!photo || !cible) return;
  const depart = photo.getBoundingClientRect();
  if (depart.bottom < 0 || depart.top > innerHeight) return;            // photo hors écran : pas de vol
  let arrivee = cible.getBoundingClientRect();
  if (arrivee.bottom < 0) arrivee = { left: innerWidth - 64, top: 8, width: 48, height: 48 };  // en-tête défilé
  const dx = arrivee.left + arrivee.width / 2 - (depart.left + depart.width / 2);
  const dy = arrivee.top + arrivee.height / 2 - (depart.top + depart.height / 2);

  const clone = photo.cloneNode(true);
  clone.removeAttribute("srcset");
  clone.removeAttribute("loading");
  clone.className = "vol-photo";
  clone.setAttribute("aria-hidden", "true");
  Object.assign(clone.style, { left: `${depart.left}px`, top: `${depart.top}px`, width: `${depart.width}px`, height: `${depart.height}px` });
  document.body.append(clone);
  // X et Y ont des courbes différentes : la photo monte vite puis file vers le bouton (un arc, pas une ligne).
  animate(clone, { x: dx, y: dy, scale: 44 / depart.width, opacity: [1, 1, 0], rotate: [0, -4] }, {
    duration: VOL,
    x: { duration: VOL, ease: [0.45, 0, 0.2, 1] },
    y: { duration: VOL, ease: [0.16, 1, 0.3, 1] },
    scale: { duration: VOL, ease: [0.3, 0, 0.2, 1] },
    opacity: { duration: VOL, times: [0, 0.8, 1] },
  }).then(() => clone.remove());
  // Le bouton « reçoit » la photo : une petite pression, synchronisée sur l'impact.
  animate(cible, { scale: [1, 0.94, 1] }, { duration: 0.32, delay: IMPACT - 0.04, ease: [0.16, 1, 0.3, 1] });
}

for (const formulaire of document.querySelectorAll("form[data-ajout]")) {
  const bouton = formulaire.querySelector('button[type="submit"]');
  const erreur = formulaire.querySelector("[data-ajout-erreur]");
  const photo = document.querySelector("[data-ajout-photo] img");

  formulaire.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (bouton.getAttribute("aria-busy") === "true") return;           // pas de double envoi
    bouton.setAttribute("aria-busy", "true");
    erreur.hidden = true;
    let reponse;
    try {
      reponse = await envoyer(formulaire);
    } catch {
      formulaire.submit();                                               // repli : POST classique
      return;
    } finally {
      bouton.removeAttribute("aria-busy");
    }
    if (!reponse.ok) {
      erreur.textContent = reponse.message;
      erreur.hidden = false;
      return;
    }
    remplirTiroir(reponse.tiroir);
    if (reduit()) {
      majCompteur(reponse.nombre, reponse.articles);
      ouvrirTiroir();
      return;
    }
    envoler(photo);
    setTimeout(() => majCompteur(reponse.nombre, reponse.articles), IMPACT * 1000);
    setTimeout(ouvrirTiroir, TIROIR * 1000);
  });
}
