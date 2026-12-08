// Sélecteur de quantité − / + : le chiffre défile dans le sens du geste.
// Sur la page panier, la ligne se met à jour sans recharger (le bouton « Mettre à jour » reste le repli sans JS).
import { animate } from "motion";
import { RESSORT, envoyer, majCompteur, reduit, rouler } from "./commun.js";

function brancherPas(bloc) {
  const champ = bloc.querySelector("input");
  const moins = bloc.querySelector("[data-pas-moins]");
  const plus = bloc.querySelector("[data-pas-plus]");
  const fenetre = bloc.querySelector(".pas__fenetre");
  const min = () => Number(champ.min || 1);
  const max = () => Number(champ.max || 99);
  const bornes = () => {
    const v = Number(champ.value);
    moins.disabled = v <= min();
    plus.disabled = v >= max();
  };
  const changer = (sens) => {
    const ancien = Number(champ.value) || min();
    const nouveau = Math.min(max(), Math.max(min(), ancien + sens));
    if (nouveau === ancien) return;
    champ.value = nouveau;
    rouler(fenetre, champ, ancien, sens);
    bornes();
    champ.dispatchEvent(new Event("change", { bubbles: true }));
  };
  moins.hidden = plus.hidden = false;
  bloc.classList.add("pas--actif");
  moins.addEventListener("click", () => changer(-1));
  plus.addEventListener("click", () => changer(1));
  champ.addEventListener("input", bornes);
  bornes();
}
document.querySelectorAll("[data-pas]").forEach(brancherPas);

// --- Page panier ---------------------------------------------------------------------------------
function majRecap(reponse) {
  majCompteur(reponse.nombre, reponse.articles);
  const articles = document.querySelector("[data-recap-articles]");
  const produits = document.querySelector("[data-recap-produits]");
  if (articles) articles.textContent = reponse.articles;
  if (produits) produits.textContent = reponse.total_produits;
}

// Une ligne qui part libère sa place tout de suite ; les suivantes remontent pendant qu'elle s'efface.
function retirerLigne(ligne) {
  const liste = ligne.parentElement;
  const suivantes = [...liste.children].filter((l) => l !== ligne);
  const avant = new Map(suivantes.map((l) => [l, l.getBoundingClientRect().top]));
  const boite = ligne.getBoundingClientRect();
  const parent = liste.getBoundingClientRect();
  Object.assign(ligne.style, { position: "absolute", left: "0", right: "0", top: `${boite.top - parent.top}px`, pointerEvents: "none" });
  liste.style.position = "relative";
  if (reduit()) {
    animate(ligne, { opacity: 0 }, { duration: 0.15 }).then(() => ligne.remove());
    return;
  }
  for (const l of suivantes) {
    const ecart = avant.get(l) - l.getBoundingClientRect().top;
    if (ecart) animate(l, { y: [ecart, 0] }, RESSORT);
  }
  animate(ligne, { opacity: 0, x: -12 }, { duration: 0.18, ease: [0.16, 1, 0.3, 1] }).then(() => ligne.remove());
}

for (const ligne of document.querySelectorAll("[data-ligne]")) {
  const formulaire = ligne.querySelector("form[data-ligne-quantite]");
  const total = ligne.querySelector("[data-ligne-total]");
  const retrait = ligne.querySelector('button[name="retirer"]')?.form;
  formulaire.querySelector(".ligne__maj").hidden = true;
  let minuterie;

  const mettreAJour = async () => {
    try {
      const reponse = await envoyer(formulaire);
      if (!reponse.ligne) return location.reload();
      total.textContent = reponse.ligne.total;
      majRecap(reponse);
    } catch {
      formulaire.submit();
    }
  };
  formulaire.addEventListener("change", () => { clearTimeout(minuterie); minuterie = setTimeout(mettreAJour, 350); });
  formulaire.addEventListener("submit", (e) => { e.preventDefault(); clearTimeout(minuterie); mettreAJour(); });

  retrait?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const reponse = await envoyer(retrait, { retirer: "1" });
      if (reponse.vide) return location.reload();       // la page panier vide est rendue par le serveur
      majRecap(reponse);
      retirerLigne(ligne);
    } catch {
      retrait.submit();
    }
  });
}
