import "@fontsource/kalam/400.css";
import "@fontsource/kalam/700.css";
import "@fontsource-variable/literata/opsz.css";
import "@fontsource/aref-ruqaa/400.css";
import "@fontsource/aref-ruqaa/700.css";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/mouvement.css";
import "./mouvement/tiroir.js";
import "./mouvement/ajout.js";
import "./mouvement/pas.js";
import "./mouvement/commande.js";

// Sur grand écran, le menu est toujours déplié (Firefox ne connaît pas encore ::details-content).
const menu = document.querySelector(".menu");
if (menu) {
  const large = window.matchMedia("(min-width: 960px)");
  const ajuster = () => { menu.open = large.matches; };
  ajuster();
  large.addEventListener("change", ajuster);
  // Sur téléphone : refermer après un choix, un toucher ailleurs ou Échap.
  const fermer = () => { if (!large.matches) menu.open = false; };
  menu.querySelectorAll(".menu__liste a").forEach((lien) => lien.addEventListener("click", fermer));
  document.addEventListener("click", (e) => { if (menu.open && !menu.contains(e.target)) fermer(); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && menu.open && !large.matches) { fermer(); menu.querySelector("summary").focus(); }
  });
}

// Commande : recalcul des frais de livraison dès qu'on choisit le gouvernorat.
// Le serveur recalcule tout à la validation ; ceci n'est qu'un aperçu.
const tarifs = document.getElementById("tarifs-livraison");
if (tarifs) {
  const donnees = JSON.parse(tarifs.textContent);
  const choix = document.getElementById("id_gouvernorat");
  const champFrais = document.querySelector("[data-frais]");
  const champTotal = document.querySelector("[data-total]");
  const champZone = document.querySelector("[data-zone]");
  const cod = document.querySelector('input[name="mode_paiement"][value="cod"]');
  const sousTotal = Number(champTotal.dataset.produits) + Number(champTotal.dataset.timbre);
  const plafond = Number(champTotal.dataset.plafondCod);
  const format = (millimes) => {
    const dinars = String(Math.floor(millimes / 1000)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
    return `${dinars},${String(millimes % 1000).padStart(3, "0")} TND`;
  };
  const mettreAJour = () => {
    const tarif = donnees[choix.value];
    champFrais.textContent = tarif ? format(tarif.frais) : "selon le gouvernorat";
    champZone.textContent = tarif ? `Zone ${tarif.zone}` : "";
    champTotal.textContent = format(sousTotal + (tarif ? tarif.frais : 0));
    if (cod) {
      const permis = !tarif || (tarif.cod && sousTotal + tarif.frais <= plafond);
      cod.disabled = !permis;
      if (!permis && cod.checked) document.querySelector('input[name="mode_paiement"][value="carte"]').checked = true;
    }
  };
  choix.addEventListener("change", mettreAJour);
  mettreAJour();
}
