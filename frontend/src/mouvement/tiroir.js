// Tiroir panier : feuille latérale (écran large) ou du bas (mobile), glissable pour fermer.
// Une seule valeur (décalage en px) pilote la feuille ET le voile : ils ne peuvent pas se désaccorder,
// même si on rattrape la feuille en pleine fermeture. <dialog> fournit le piège à focus et Échap.
import { animate, motionValue } from "motion";
import { RESSORT, RESSORT_LANCE, elastique, projeter, reduit } from "./commun.js";

const dialogue = document.getElementById("tiroir");
const feuille = dialogue?.querySelector(".tiroir__feuille");
const voile = dialogue?.querySelector(".tiroir__voile");
const contenu = dialogue?.querySelector("[data-tiroir-contenu]");
const titre = dialogue?.querySelector("#tiroir-titre");
const mobile = window.matchMedia("(max-width: 719px)");

const decalage = motionValue(0);
let axe = "x";
let course = 1;          // distance pour cacher la feuille
let jeton = 0;           // invalide une fermeture si on rouvre entre-temps
let charge = false;

const mesurer = () => {
  axe = mobile.matches ? "y" : "x";
  course = axe === "x" ? feuille.offsetWidth : feuille.offsetHeight;
};

// Écrit la position sur la feuille et le voile. Appelée à chaque changement, et directement
// quand on saute à une valeur identique (la valeur ne notifie alors pas, mais le style doit suivre).
const appliquer = (v) => {
  feuille.style.transform = axe === "x" ? `translate3d(${v}px,0,0)` : `translate3d(0,${v}px,0)`;
  voile.style.opacity = String(Math.min(1, Math.max(0, 1 - v / course)));
};
const sauter = (v) => { decalage.jump(v); appliquer(v); };

if (dialogue) decalage.on("change", appliquer);

export function remplirTiroir(html) {
  if (!contenu) return;
  contenu.innerHTML = html;
  charge = true;
}

export async function chargerTiroir() {
  const reponse = await fetch(dialogue.dataset.url, { credentials: "same-origin" });
  if (reponse.ok) remplirTiroir(await reponse.text());
}

export function ouvrirTiroir() {
  if (!dialogue) return;
  jeton += 1;
  const dejaOuvert = dialogue.open;
  if (!dejaOuvert) {
    dialogue.showModal();
    document.documentElement.classList.add("tiroir-ouvert");
    mesurer();
    titre.focus({ preventScroll: true });
  }
  if (reduit()) {
    sauter(0);
    if (!dejaOuvert) animate(dialogue, { opacity: [0, 1] }, { duration: 0.2 });
    return;
  }
  if (!dejaOuvert) sauter(course);   // part de dehors… sauf si on rattrape une fermeture
  animate(decalage, 0, RESSORT);
}

export function fermerTiroir(vitesse = 0) {
  if (!dialogue?.open) return;
  const moi = ++jeton;
  const finir = () => {
    if (moi !== jeton) return;               // rouvert pendant la fermeture
    dialogue.close();
    dialogue.style.opacity = "";
    document.documentElement.classList.remove("tiroir-ouvert");
  };
  if (reduit()) {
    animate(dialogue, { opacity: 0 }, { duration: 0.15 }).then(finir);
    return;
  }
  animate(decalage, course, { ...RESSORT, duration: 0.35, velocity: vitesse }).then(finir);
}

// Glisser pour fermer : suivi 1:1 sur l'en-tête, puis la physique prend le relais au lâcher.
function brancherGlisser() {
  const poignee = dialogue.querySelector("[data-poignee]");
  let geste = null;

  poignee.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || e.target.closest("button, a")) return;
    mesurer();
    decalage.stop();                         // on attrape la feuille là où elle est
    geste = { id: e.pointerId, depart: axe === "x" ? e.clientX : e.clientY, travers: axe === "x" ? e.clientY : e.clientX,
              origine: decalage.get(), engage: false, histoire: [] };
    poignee.setPointerCapture(e.pointerId);
  });

  poignee.addEventListener("pointermove", (e) => {
    if (!geste || e.pointerId !== geste.id) return;
    const delta = (axe === "x" ? e.clientX : e.clientY) - geste.depart;
    if (!geste.engage) {
      const travers = Math.abs((axe === "x" ? e.clientY : e.clientX) - geste.travers);
      if (Math.abs(delta) < 10) return;      // hystérésis : on attend une intention claire
      if (travers > Math.abs(delta)) { geste = null; return; }
      geste.engage = true;
      feuille.classList.add("tiroir__feuille--saisie");
    }
    let position = geste.origine + delta;
    if (position < 0) position = elastique(position, course);   // au-delà de « ouvert » : résistance
    decalage.set(position);
    geste.histoire.push({ t: e.timeStamp, p: position });
    if (geste.histoire.length > 6) geste.histoire.shift();
  });

  const relacher = (e) => {
    if (!geste || e.pointerId !== geste.id) return;
    const { engage, histoire } = geste;
    geste = null;
    feuille.classList.remove("tiroir__feuille--saisie");
    if (!engage) return;
    const premier = histoire.find((h) => e.timeStamp - h.t < 100) ?? histoire[0];
    const dernier = histoire.at(-1);
    const vitesse = dernier && premier && dernier.t > premier.t ? ((dernier.p - premier.p) / (dernier.t - premier.t)) * 1000 : 0;
    const arrivee = decalage.get() + projeter(vitesse);
    if (arrivee > course / 2) fermerTiroir(vitesse);
    else animate(decalage, 0, { ...(Math.abs(vitesse) > 300 && !reduit() ? RESSORT_LANCE : RESSORT), velocity: vitesse });
  };
  poignee.addEventListener("pointerup", relacher);
  poignee.addEventListener("pointercancel", relacher);
}

if (dialogue) {
  brancherGlisser();
  dialogue.addEventListener("cancel", (e) => { e.preventDefault(); fermerTiroir(); });   // Échap
  dialogue.addEventListener("click", (e) => { if (e.target.closest("[data-ferme-tiroir]")) fermerTiroir(); });
  mobile.addEventListener("change", () => { if (dialogue.open) { mesurer(); sauter(0); } });

  // Le lien « Panier » de l'en-tête ouvre le tiroir (sauf clic-molette, Ctrl-clic… et sur la page panier).
  const lien = document.querySelector("[data-ouvre-tiroir]");
  lien?.addEventListener("click", (e) => {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (new URL(lien.href).pathname === location.pathname) return;
    e.preventDefault();
    if (!charge) contenu.innerHTML = '<p class="tiroir__chargement">Un instant…</p>';
    ouvrirTiroir();
    chargerTiroir().catch(() => { location.href = lien.href; });
  });
}
