// Commande sur une seule page : Destinataire → Livraison → Paiement se déplient l'un après l'autre.
// Sans JavaScript (ou si le serveur renvoie des erreurs), les trois étapes restent ouvertes.
import { reduit } from "./commun.js";

const formulaire = document.querySelector("form[data-commande]");

function resumer(etape, i) {
  const valeur = (nom) => formulaire.elements[nom]?.value.trim() ?? "";
  if (i === 0) return [valeur("nom_destinataire"), valeur("telephone")].filter(Boolean).join(" · ");
  if (i === 1) {
    const choix = formulaire.elements.gouvernorat;
    const gouvernorat = choix?.selectedOptions[0]?.value ? choix.selectedOptions[0].textContent : "";
    const adresse = valeur("adresse").replace(/\s+/g, " ");
    return [gouvernorat, adresse.length > 60 ? `${adresse.slice(0, 57)}…` : adresse].filter(Boolean).join(" · ");
  }
  return "";
}

const champsDe = (etape) => [...etape.querySelectorAll("input, select, textarea")].filter((c) => c.type !== "hidden");

if (formulaire) {
  const etapes = [...formulaire.querySelectorAll("[data-etape]")];
  const parEtapes = formulaire.classList.contains("commande--etapes");   // retiré par le serveur s'il y a des erreurs

  const afficher = (courante) => {
    etapes.forEach((etape, i) => {
      const etat = i < courante ? "faite" : i === courante ? "ouverte" : "a-venir";
      etape.dataset.etat = etat;
      etape.querySelector("[data-etape-corps]").inert = etat !== "ouverte";
      const resume = etape.querySelector("[data-etape-resume]");
      if (resume) resume.textContent = etat === "faite" ? resumer(etape, i) : "";
    });
  };

  const valide = (etape) => {
    for (const champ of champsDe(etape)) {
      if (!champ.checkValidity()) { champ.reportValidity(); return false; }
    }
    return true;
  };

  const ouvrir = (i, { focus = true } = {}) => {
    afficher(i);
    if (!focus) return;
    const premier = champsDe(etapes[i]).find((c) => !c.disabled);
    premier?.focus({ preventScroll: true });
    etapes[i].scrollIntoView({ block: "nearest", behavior: reduit() ? "auto" : "smooth" });
  };

  if (parEtapes && etapes.length) {
    afficher(0);
    etapes.forEach((etape, i) => {
      etape.querySelector("[data-etape-suite]")?.addEventListener("click", () => { if (valide(etape)) ouvrir(i + 1); });
      etape.querySelector("[data-etape-modifier]")?.addEventListener("click", () => ouvrir(i));
      // Entrée dans un champ d'une étape : on passe à la suivante au lieu d'envoyer la commande.
      etape.addEventListener("keydown", (e) => {
        if (e.key !== "Enter" || e.target.tagName === "TEXTAREA" || i === etapes.length - 1) return;
        e.preventDefault();
        if (valide(etape)) ouvrir(i + 1);
      });
    });
  }

  // Envoi : on vérifie toutes les étapes, puis le bouton passe en « vérification en cours ».
  const bouton = formulaire.querySelector("[data-envoi]");
  const libelle = formulaire.querySelector("[data-envoi-libelle]");
  const annonce = formulaire.querySelector("[data-envoi-annonce]");
  let envoye = false;
  formulaire.addEventListener("submit", (e) => {
    if (envoye) { e.preventDefault(); return; }
    const fautive = etapes.findIndex((etape) => champsDe(etape).some((c) => !c.checkValidity()));
    if (fautive !== -1) {
      e.preventDefault();
      if (formulaire.classList.contains("commande--etapes")) ouvrir(fautive, { focus: false });
      champsDe(etapes[fautive]).find((c) => !c.checkValidity())?.reportValidity();
      return;
    }
    envoye = true;
    const carte = formulaire.elements.mode_paiement?.value === "carte";
    libelle.textContent = carte ? "Vérification en cours" : "Enregistrement en cours";
    annonce.textContent = `${libelle.textContent}, merci de patienter.`;
    bouton.dataset.etat = "attente";
    bouton.setAttribute("aria-disabled", "true");
  });
  // Retour arrière (cache du navigateur) : le bouton redevient utilisable.
  window.addEventListener("pageshow", () => {
    envoye = false;
    delete bouton?.dataset.etat;
    bouton?.removeAttribute("aria-disabled");
  });
}
