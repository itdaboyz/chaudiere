/* Webapp chaudière — JavaScript sans dépendance ni étape de build. */
"use strict";

const $app = document.getElementById("app");
const $nav = document.getElementById("tabs");
const S = { status: null, planning: null, settings: null, journal: null, conso: null, consoY: null, tips: null, day: null, consoMode: "month", jfilter: "", pending: null };

// ------------------------------------------------------------------ outils
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v, d = 1) => (v === null || v === undefined || v === "" ? "—" : Number(v).toFixed(d).replace(".", ","));
const deg = (v) => (v === null || v === undefined ? "—" : `${num(v)}°`);
const hm = (d) => new Date(d).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
const dayName = (d, opt = { weekday: "short", day: "numeric", month: "short" }) => new Date(d).toLocaleDateString("fr-FR", opt);
const DAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"];
const todayIdx = () => (new Date().getDay() + 6) % 7;
const ago = (sec) => {
  if (sec === null || sec === undefined) return "jamais";
  if (sec < 60) return `${Math.round(sec)} s`;
  if (sec < 3600) return `${Math.round(sec / 60)} min`;
  if (sec < 86400) return `${Math.round(sec / 3600)} h`;
  return `${Math.round(sec / 86400)} j`;
};
const COLORS = ["#0F766E", "#14B8A6", "#64748B", "#6366F1", "#A8A29E", "#B45309"];
const I = {
  home: '<path d="M3 11 12 4l9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
  cal: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  chart: '<path d="M4 20V11M10 20V5M16 20v-7M22 20H2"/>',
  pulse: '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
  gear: '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
  palm: '<path d="M3 21h18M12 21V9M12 9c-4 0-7 2-8 5 3-1 5-1 8 0 3-1 5-1 8 0-1-3-4-5-8-5z"/>',
  moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9z"/>',
  cloudsun: '<path d="M12 2v2M4.9 4.9l1.4 1.4M20 12h2M19.1 4.9l-1.4 1.4M15.9 13.1a4 4 0 0 0-5.8-5.6"/><path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6z"/>',
  cloudy: '<path d="M17.5 19H9a7 7 0 1 1 6.7-9h1.8a4.5 4.5 0 1 1 0 9z"/>',
  fog: '<path d="M4 14.9A7 7 0 1 1 15.7 8h1.8a4.5 4.5 0 0 1 2.5 8.2M16 17H7M17 21H9"/>',
  rain: '<path d="M4 14.9A7 7 0 1 1 15.7 8h1.8a4.5 4.5 0 0 1 2.5 8.2M16 14v6M8 14v6M12 16v6"/>',
  snowc: '<path d="M4 14.9A7 7 0 1 1 15.7 8h1.8a4.5 4.5 0 0 1 2.5 8.2M8 15h.01M8 19h.01M12 17h.01M12 21h.01M16 15h.01M16 19h.01"/>',
  storm: '<path d="M6 16.3A7 7 0 1 1 15.7 8h1.8a4.5 4.5 0 0 1 .5 9M13 11l-4 6h6l-4 6"/>',
  up: '<path d="M7 17 17 7M8 7h9v9"/>',
  down: '<path d="M7 7l10 10M17 8v9H8"/>',
  flame: '<path d="M12 3c2 3 5 5 5 9a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-8z"/>',
  spin: '<path d="M21 12a9 9 0 1 1-3-6.7L21 8M21 3v5h-5"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  ski: '<path d="m8 3 4 8 5-5 5 15H2L8 3z"/><path d="M4.14 15.08c2.62-1.57 5.24-1.43 7.86.42 2.74 1.94 5.49 2 8.23.19"/>',
  snow: '<path d="M12 2v20M4 7l16 10M20 7 4 17"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>',
  cloud: '<path d="M7 18a5 5 0 1 1 1-9.9A6 6 0 0 1 19 10a4 4 0 0 1-1 8z"/>',
  server: '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 8h.01M7 17h.01"/>',
  euro: '<path d="M17 6a7 7 0 1 0 0 12M4 10h9M4 14h9"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  alert: '<path d="M12 3 2 21h20L12 3zM12 10v5M12 18v.5"/>',
  wifi: '<path d="M2 9a15 15 0 0 1 20 0M5 13a10 10 0 0 1 14 0M8.5 16.5a5 5 0 0 1 7 0M12 20h.01"/>',
  bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/>',
  temp: '<path d="M14 14.8V5a2 2 0 0 0-4 0v9.8a4 4 0 1 0 4 0z"/>',
  thermo: '<rect x="5" y="3" width="14" height="18" rx="3"/><circle cx="12" cy="11" r="3"/>',
  pin: '<path d="M12 21s-7-6-7-12a7 7 0 0 1 14 0c0 6-7 12-7 12z"/><circle cx="12" cy="9" r="2.5"/>',
  back: '<path d="M15 5l-7 7 7 7"/>',
  close: '<path d="M6 6l12 12M18 6 6 18"/>',
  chev: '<path d="m6 9 6 6 6-6"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  check: '<path d="M5 12l5 5 9-10"/>',
  plug: '<path d="M9 2v6M15 2v6M6 8h12v4a6 6 0 0 1-12 0zM12 18v4"/>',
};
// Plage en été, ski en hiver : suit la saison de l'appli (Auto/Été), sinon le mois.
const tripIcon = () => {
  const se = S.status?.season;
  if (se && se.mode !== "winter") return se.summer ? "palm" : "ski";
  const m = new Date().getMonth();
  return m >= 3 && m <= 9 ? "palm" : "ski";
};
const svg = (k, size = 18) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[k]}</svg>`;

function toast(msg, err = false) {
  const t = document.createElement("div");
  t.className = "toast" + (err ? " err" : "");
  t.textContent = msg;
  t.setAttribute("role", "status");
  document.body.appendChild(t);
  setTimeout(() => t.remove(), err ? 5000 : 2500);
}

async function api(path, opts = {}) {
  const init = { credentials: "same-origin", headers: { Accept: "application/json" }, ...opts };
  if (opts.body !== undefined) {
    init.body = JSON.stringify(opts.body);
    init.headers["Content-Type"] = "application/json";
  }
  let r;
  try {
    r = await fetch(path, init);
  } catch (e) {
    throw new Error("Serveur injoignable");
  }
  const type = r.headers.get("content-type") || "";
  if (!type.includes("json")) {
    // Authelia renvoie sa page de connexion quand la session a expiré.
    throw new Error("Session expirée : recharge la page pour te reconnecter");
  }
  const data = await r.json();
  if (!r.ok) throw new Error(data.detail || `Erreur ${r.status}`);
  return data;
}

async function act(fn, ok) {
  try {
    const res = await fn();
    if (ok) toast(typeof ok === "function" ? ok(res) : ok);
    await refresh();
    return res;
  } catch (e) {
    toast(e.message, true);
  }
}

// --------------------------------------------------------------- données
async function refresh() {
  try {
    S.status = await api("/api/status");
    S.fetchN = (S.fetchN || 0) + 1;
    S.error = null;
  } catch (e) {
    S.error = e.message;
  }
  const route = currentRoute();
  try {
    if (route === "planning" || !S.planning) S.planning = await api("/api/planning");
    if (route === "reglages" || !S.settings) S.settings = await api("/api/settings");
    if (route === "journal") S.journal = await api("/api/journal?limit=300" + (S.jfilter ? `&${S.jfilter}` : ""));
    if (route === "conso") {
      if (S.consoMode === "year") S.consoY = await api("/api/consumption/months");
      else [S.conso, S.tips] = await Promise.all([api("/api/consumption?days=45"), api("/api/tips")]);
    }
  } catch (e) {
    S.error = S.error || e.message;
  }
  render();
}

// --------------------------------------------------------------- routage
const ROUTES = { "": "accueil", planning: "planning", conso: "conso", diagnostic: "diagnostic", journal: "journal", reglages: "reglages" };
const currentRoute = () => ROUTES[location.hash.replace(/^#\/?/, "")] || "accueil";
window.addEventListener("hashchange", () => { document.getElementById("sheet")?.remove(); window.scrollTo(0, 0); refresh(); });

function renderNav() {
  const r = currentRoute();
  const alerts = S.status?.health !== "ok" && S.status ? 1 : 0;
  const tab = (href, key, icon, label, count) =>
    `<a href="#/${href}" ${r === key || (key === "diagnostic" && r === "journal") ? 'aria-current="page"' : ""}>${count ? `<span class="count">${count}</span>` : ""}${svg(icon, 22)}${label}</a>`;
  $nav.innerHTML = tab("", "accueil", "home", "Accueil") + tab("planning", "planning", "cal", "Planning") +
    tab("conso", "conso", "chart", "Conso") + tab("diagnostic", "diagnostic", "pulse", "Diagnostic", alerts ? "!" : "") +
    tab("reglages", "reglages", "gear", "Réglages");
}

function render() {
  renderNav();
  if (!S.status) {
    $app.innerHTML = S.error ? `<div class="banner err"><b>${esc(S.error)}</b></div>` : `<div class="empty">Chargement…</div>`;
    return;
  }
  const r = currentRoute();
  const html = { accueil: viewHome, planning: viewPlanning, conso: viewConso, diagnostic: viewDiag, journal: viewJournal, reglages: viewSettings }[r]();
  $app.innerHTML = (S.error ? `<div class="banner err">${esc(S.error)}</div>` : "") + html;
  playTransitions();
}

// --------------------------------------------------------------- éléments
// Code météo WMO (Open-Meteo) → icône et libellé.
function weatherIcon(code, day) {
  if (code == null) return ["cloudsun", "Météo"];
  if (code === 0) return [day ? "sun" : "moon", "Ciel dégagé"];
  if (code <= 2) return [day ? "cloudsun" : "moon", "Peu nuageux"];
  if (code === 3) return ["cloudy", "Couvert"];
  if (code <= 48) return ["fog", "Brouillard"];
  if (code <= 67 || (code >= 80 && code <= 82)) return ["rain", "Pluie"];
  if (code <= 77 || code === 85 || code === 86) return ["snowc", "Neige"];
  return ["storm", "Orage"];
}
function weatherChip(st) {
  const o = st.outside;
  if (!o || o.temp == null || !o.fresh) return "";
  const [ic, label] = weatherIcon(o.code, o.is_day);
  return `<span class="wx" title="${label}, dehors" aria-label="Dehors : ${label}, ${deg(o.temp)}">${svg(ic, 18)}${deg(o.temp)}</span>`;
}

function healthBadge(st, fresh = false) {
  if (st.health === "offline") {
    const what = !st.connection.cloud ? "Cloud injoignable" : "Box hors ligne";
    return `<a href="#/diagnostic" class="badge b-err"><span class="dot"></span>${what}</a>`;
  }
  const age = Math.min(...["zone", "sensor"].map((k) => st.ages[k] ?? 1e9));
  if (st.health === "stale") return `<a href="#/diagnostic" class="badge b-warn"><span class="dot"></span>Données de ${ago(age)}</a>`;
  return `<a href="#/diagnostic" class="badge b-ok"><span class="dot${fresh ? " ripple" : ""}"></span>À jour</a>`;
}

function dryRunBanner(st) {
  return st.dry_run
    ? `<a href="#/reglages" class="banner warn" style="padding:10px 14px;font-size:13px"><span><b>Mode simulation</b> : rien n'est envoyé à la chaudière. Les commandes sont seulement notées dans le journal.</span></a>`
    : "";
}

// ------------------------------------------------------------------ animations
// L'accueil est reconstruit à chaque relecture : on garde les valeurs du rendu précédent pour
// animer le passage de l'ancienne à la nouvelle (chiffres qui roulent, écart, onde, halo).
const A = { room: null, target: null, fetch: 0, halo: false };
const reduceMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
// Après insertion : applique les styles « data-to » une image plus tard pour lancer les transitions.
function playTransitions() {
  const els = $app.querySelectorAll("[data-to]");
  if (!els.length) return;
  void $app.offsetWidth;
  els.forEach((e) => { e.style.cssText += ";" + e.dataset.to; e.removeAttribute("data-to"); });
}
// Nombre affiché en colonnes de chiffres qui roulent de l'ancienne valeur vers la nouvelle.
function odometer(text, prev) {
  const same = prev && prev.length === text.length;
  return [...text].map((c, i) => {
    if (!/\d/.test(c)) return `<span>${c}</span>`;
    const from = same && /\d/.test(prev[i]) ? +prev[i] : +c;
    return `<span class="odo"><span style="transform:translateY(-${from}em)"${from !== +c ? ` data-to="transform:translateY(-${c}em)"` : ""}>${"0123456789".split("").map((d) => `<span>${d}</span>`).join("")}</span></span>`;
  }).join("");
}
// Petite flamme dont le contour ondule en montant, sans aller-retour : le bruit SVG défile vers le haut.
// Deux copies décalées d'une demi-période ; celle du dessus s'efface au moment où la sienne reboucle,
// et couvre celle du dessous quand c'est son tour : le mouvement paraît continu.
function flame(size = 34) {
  const still = reduceMotion();
  return `<svg class="flame" width="${size}" height="${size}" viewBox="-2 -2 28 28" aria-hidden="true" style="overflow:visible"><defs><linearGradient id="flg" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#F97316"/><stop offset="1" stop-color="#FBBF24"/></linearGradient><filter id="flw1" filterUnits="userSpaceOnUse" x="-6" y="-6" width="36" height="96"><feTurbulence type="fractalNoise" baseFrequency="0.09 0.16" numOctaves="2" seed="3" result="n"/><feOffset in="n" dy="0" result="m">${still ? "" : `<animate attributeName="dy" from="0" to="-60" dur="6s" begin="0s" repeatCount="indefinite"/>`}</feOffset><feDisplacementMap in="SourceGraphic" in2="m" scale="1.6" xChannelSelector="R" yChannelSelector="G"/></filter><filter id="flw2" filterUnits="userSpaceOnUse" x="-6" y="-6" width="36" height="96"><feTurbulence type="fractalNoise" baseFrequency="0.09 0.16" numOctaves="2" seed="3" result="n"/><feOffset in="n" dy="0" result="m">${still ? "" : `<animate attributeName="dy" from="0" to="-60" dur="6s" begin="-3.0s" repeatCount="indefinite"/>`}</feOffset><feDisplacementMap in="SourceGraphic" in2="m" scale="1.6" xChannelSelector="R" yChannelSelector="G"/></filter></defs><g filter="url(#flw1)"><path fill="url(#flg)" d="M12 2.5c.6 3 2.4 4.6 3.9 6.3C17.3 10.4 18.5 12.3 18.5 15a6.5 6.5 0 0 1-13 0c0-2.2 1-3.8 2.2-5 .2 1.4.9 2.4 1.9 2.9C9.3 9.3 10.3 5.5 12 2.5z"/><path fill="#FEF3C7" opacity=".85" d="M12 11c.4 1.6 1.3 2.4 2 3.3.6.8 1 1.6 1 2.5a3 3 0 0 1-6 0c0-1.2.6-2 1.3-2.7.2.7.6 1.1 1.1 1.3-.1-1.6.1-3 .6-4.4z"/></g><g filter="url(#flw2)">${still ? "" : `<animate attributeName="opacity" values="1;0;1" dur="6s" repeatCount="indefinite"/>`}<path fill="url(#flg)" d="M12 2.5c.6 3 2.4 4.6 3.9 6.3C17.3 10.4 18.5 12.3 18.5 15a6.5 6.5 0 0 1-13 0c0-2.2 1-3.8 2.2-5 .2 1.4.9 2.4 1.9 2.9C9.3 9.3 10.3 5.5 12 2.5z"/><path fill="#FEF3C7" opacity=".85" d="M12 11c.4 1.6 1.3 2.4 2 3.3.6.8 1 1.6 1 2.5a3 3 0 0 1-6 0c0-1.2.6-2 1.3-2.7.2.7.6 1.1 1.1 1.3-.1-1.6.1-3 .6-4.4z"/></g></svg>`;
}

// ------------------------------------------------------------------ accueil
function viewHome() {
  const st = S.status;
  const offline = st.health === "offline";
  const p = st.plan || {};
  const ov = st.thermostat_override;
  const ab = st.absence && st.absence.start_ts * 1000 <= Date.now() ? st.absence : null;
  const summer = st.season?.summer && !ab;
  let target = S.pending ?? (ov ? (ov.source === "app" ? ov.temp : st.zone.derogated_target) : p.target);
  if (ab) target = ab.temp;
  // Confirmé = la chaudière a bien la température du niveau en cours (confort ou éco).
  // La consigne effective n'est pas comparée : elle peut différer de quelques dixièmes.
  const written = p.level === "eco" ? st.zone.eco : st.zone.comfort;
  const confirmed = !ov && !ab && p.target != null && written != null && Math.abs(written - p.target) < 0.05;
  let note = p.slot ? `« ${esc(p.slot.name)} »` : "";
  if (ov) note = `<button class="derog" data-act="derog" aria-label="Choisir la fin de la dérogation">dérogation${ov.until ? ` jusqu'à ${hm(ov.until * 1000)}` : ""}${svg("chev", 14)}</button>`;
  else if (ab) note = "absence";
  else if (p.manual) note = `manuelle jusqu'à ${p.next ? hm(p.next.at) : "—"}`;
  // Rien à dire quand tout va bien : on ne signale que l'attente ou la panne.
  const status = offline ? `<span class="small" style="color:var(--amber-text);font-weight:600">un changement attendra la connexion</span>`
    : ov || ab || confirmed || st.dry_run ? "" : `<span class="small" style="color:var(--amber-text)">en attente de la chaudière</span>`;
  // État de chauffe déduit de l'écart pièce / consigne (la chaudière n'expose pas l'état du brûleur).
  const room = st.room.temp;
  const goal = ab ? ab.temp : ov ? st.zone.derogated_target : p.target;
  const diff = room != null && goal != null ? room - goal : null;
  const trend = st.room.trend;
  const tempColor = diff == null || offline ? "var(--text)" : diff < -1.5 ? "var(--cold-2)" : diff < -0.3 ? "var(--cold)" : diff > 0.5 ? "var(--text)" : "var(--accent)";
  // Fond du thermostat : pastel froid sous la consigne, sarcelle à la consigne, rien au-dessus (été, chauffage coupé).
  const mood = diff == null || offline || st.boiler?.fault ? "" : diff < -0.3 ? "cold" : diff <= 0.5 ? "ok" : "";
  // Une flamme à côté de la température quand ça chauffe. Rien quand ça redescend ou que c'est à température.
  const stopped = !summer && !ab && !offline && st.zone && st.zone.mode === "stop";
  const heatOff = stopped || (!summer && !ab && !offline && st.zone && st.zone.heating_on === false);
  const arrow = st.boiler?.fault && !offline ? `<span class="trend" style="color:var(--red)" title="Défaut chaudière" aria-label="Défaut chaudière">${svg("alert", 40)}</span>`
    : summer || heatOff || diff == null || offline ? ""
    : diff < -0.2 ? `<span class="trend up" role="img" title="En chauffe${trend != null && trend > 0.05 ? `, +${num(trend)}°/h` : ""}" aria-label="En chauffe">${flame()}</span>` : "";

  // Animations : écart depuis la relecture précédente, onde « À jour », consigne qui glisse, halo de confirmation.
  const roomTxt = num(room);
  const prevRoom = A.room;
  const delta = room != null && prevRoom != null && Math.abs(room - prevRoom) >= 0.05 ? room - prevRoom : null;
  const fresh = S.fetchN !== A.fetch && A.fetch !== 0;
  const spMove = target != null && A.target != null && target !== A.target ? (target > A.target ? "sp-up" : "sp-dn") : "";
  const halo = A.halo;
  A.room = room; A.target = target; A.fetch = S.fetchN; A.halo = false;
  const prevMood = A.mood ?? mood; A.mood = mood;
  const layer = (k) => `<div class="bgl ${k}" aria-hidden="true" style="opacity:${prevMood === k ? 1 : 0};animation-delay:-${(Date.now() / 1000) % 14}s"${(prevMood === k) !== (mood === k) ? ` data-to="opacity:${mood === k ? 1 : 0}"` : ""}></div>`;

  const profile = { comfort: "Confort", eco: "Éco", derogation: "Thermostat", absence: "Absence", frostprotection: "Hors-gel", manu: "Manuel", stop: "Arrêt" }[st.zone.profile] || st.zone.profile || "—";
  const nextLine = ab ? `reprise du planning ${dayName(ab.end_ts * 1000)} à ${hm(ab.end_ts * 1000)}`
    : p.next ? `${esc(p.next.preset.name)} ${deg(p.next.temp)} à ${hm(p.next.at)}` : "—";

  // Un défaut peut tout arrêter : il passe avant tout le reste, en rouge, dès qu'il apparaît.
  const F = st.boiler?.fault;
  let banners = "";
  if (F) {
    banners += `<div class="banner err fault" role="alert">
      <div class="row" style="justify-content:flex-start;gap:10px">${svg("alert", 22)}<b style="font-size:16px">Défaut chaudière · code ${esc(F.code)}</b></div>
      <div>${F.label ? esc(F.label) : "Défaut non décrit par Atlantic"}${F.since ? ` · depuis ${hm(F.since * 1000)}` : ""}</div>
      <div class="actions"><a href="#/diagnostic" class="pill" style="border-color:var(--red);color:var(--red-text)">Diagnostic</a><a href="#/journal" class="pill" style="border-color:var(--red);color:var(--red-text)">Journal</a></div></div>`;
  }
  banners += dryRunBanner(st);
  if (offline) {
    banners += `<div class="banner err" role="alert"><div><b>${!st.connection.cloud ? "Le cloud Cozytouch ne répond plus." : "La box Cozytouch ne répond plus."}</b> La chaudière garde la dernière consigne reçue.</div>
      <div class="actions"><a href="#/diagnostic" class="pill" style="border-color:var(--red);color:var(--red-text)">Diagnostic</a><button class="pill danger" data-act="refresh">Réessayer</button></div></div>`;
  }
  if (!F && (stopped || (heatOff && diff != null && diff < -0.1))) {
    banners += `<div class="banner err" role="alert"><div><b>Chauffage ${stopped ? "à l'arrêt" : "coupé"}</b>${stopped ? " (mode stop)" : " alors que la pièce est sous la consigne"}. L'appli le rallume d'elle-même${stopped ? "" : " au bout de 5 min"}.</div>
      <div class="actions"><button class="pill danger" data-act="heating-on">Rallumer</button></div></div>`;
  }
  if (st.absence) {
    const a = st.absence;
    const started = a.start_ts * 1000 <= Date.now();
    banners += `<div class="banner acc"><div><b>${started ? "Absent" : "Départ prévu le " + dayName(a.start_ts * 1000) + " · retour"} jusqu'au ${dayName(a.return_ts * 1000, { weekday: "short", day: "numeric", month: "short" })}, ${hm(a.return_ts * 1000)}</b><br>Relance du chauffage à ${hm(a.end_ts * 1000)}${a.dhw_off ? " · eau chaude coupée" : ""}</div>
      <div class="actions"><button class="pill" style="border-color:var(--accent);color:var(--accent-text)" data-act="absence">Modifier</button><button class="pill primary" data-act="absence-stop">Je suis rentré</button></div></div>`;
  }
  return `
  <div class="head"><h1>Maison</h1>${weatherChip(st)}${healthBadge(st, fresh)}</div>
  ${banners}
  <div class="card big thermo">${layer("cold")}${layer("ok")}
    <div class="row" style="align-items:flex-end">
      <div><div class="small muted">Thermostat</div>
        <div class="big-temp ${offline ? "stale" : ""}" style="color:${tempColor}">${room == null ? "—" : odometer(roomTxt, prevRoom == null ? null : num(prevRoom))}<small>°</small>${arrow}${delta != null ? `<span class="delta" aria-hidden="true">${delta > 0 ? "+" : "−"}${num(Math.abs(delta))}</span>` : ""}</div>
        ${offline ? `<div class="small" style="color:var(--red-text);font-weight:600">il y a ${ago(st.ages.sensor)}</div>` : ""}</div>
      ${summer ? `<span class="badge b-warn">${svg("sun", 16)}Chauffage coupé</span>`
        : heatOff ? `<span class="badge b-warn">Chauffage coupé</span>` : ""}
    </div>
${summer ? `
    <div style="border-top:1px solid var(--line);padding-top:14px;display:flex;flex-direction:column;gap:4px;align-items:center;text-align:center">
      <b style="font-size:17px">Chauffage coupé</b>
      <span class="small muted">Eau chaude conservée.${st.season.mode === "auto" && st.season.mean3 != null ? ` Passage automatique : ${num(st.season.mean3)}° de moyenne prévue sur 3 jours.` : ""}</span>
    </div>
    ${st.season.mode === "auto" ? `<div class="row" style="font-size:14px"><span class="muted">Reprise auto</span><span>sous ${num(st.season.winter_below, 0)}° de moyenne</span></div>` : ""}
    <button class="pill sm" style="align-self:center;border-color:var(--accent);color:var(--accent-text);font-weight:600" data-act="winter">Rallumer le chauffage</button>
` : `
    <div class="row" style="border-top:1px solid var(--line);padding-top:14px">
      <button class="round" aria-label="Baisser la consigne" data-act="sp" data-d="-0.5" ${ab ? "disabled" : ""}>−</button>
      <div class="setpoint ${halo ? "halo" : ""}"><div class="small muted">Consigne</div>
        <div class="v ${spMove}" style="color:${S.pending != null ? "var(--muted)" : ov ? "var(--violet)" : "var(--text)"}">${deg(target)}</div>
        <div class="small muted">${S.pending != null ? "envoi à la chaudière…" : note}</div><div>${S.pending != null ? "" : status}</div></div>
      <button class="round" aria-label="Monter la consigne" data-act="sp" data-d="0.5" ${ab ? "disabled" : ""}>+</button>
    </div>
    <div class="small muted" style="text-align:center">Ensuite : <span style="color:var(--text)">${nextLine}</span></div>
    ${ov || p.manual ? `<button class="pill violet sm" style="align-self:center" data-act="back">Revenir au planning</button>` : ""}
`}
  </div>
  <div class="grid2">
    <button class="card" style="border:none;text-align:left;gap:2px" data-act="dhw" aria-label="Eau chaude : réglages et boost">
      <span class="small muted">Eau chaude ›</span>
      <b style="font-size:20px">${st.dhw.on ? `${num(st.dhw.target, 0)}°` : "coupée"}</b>
      <span class="small ${st.dhw.boost ? "" : "muted"}" style="${st.dhw.boost ? "color:var(--accent);font-weight:600" : ""}">${st.dhw.boost ? "Boost en cours" : dhwLine(st)}</span>
    </button>
    <a href="#/conso" class="card" style="gap:2px">
      <span class="small muted">Aujourd'hui</span>
      <b style="font-size:20px">${num(st.today.kwh)} kWh</b>
      <span class="small muted">≈ ${num(st.today.eur, 2)} € · gaz</span>
    </a>
  </div>
  ${st.absence ? "" : `<div style="display:flex;justify-content:flex-end"><button class="pill primary" style="min-height:48px;padding:0 22px" data-act="absence">${svg(tripIcon())}Je pars</button></div>`}`;
}

function dhwLine(st) {
  const d = st.dhw_plan;
  if (!d || d.night === "comfort") return "confort jour et nuit";
  if (d.night_now) return d.night === "off" ? `coupée jusqu'à ${d.to}` : `éco jusqu'à ${d.to}`;
  return `${d.night === "off" ? "coupée" : "éco"} à ${d.from}`;
}

let spTimer = null;
function changeSetpoint(d) {
  const st = S.status;
  const ov = st.thermostat_override;
  const base = S.pending ?? (ov ? (ov.source === "app" ? ov.temp : st.zone.derogated_target) : st.plan?.target) ?? 19;
  S.pending = Math.min(28, Math.max(7, Math.round((base + d) * 2) / 2));
  render();
  clearTimeout(spTimer);
  spTimer = setTimeout(async () => {
    const temp = S.pending;
    const ok = await act(() => api("/api/setpoint", { method: "POST", body: { temp } }), (r) => `Dérogation ${num(temp)}° jusqu'à ${hm(r.until * 1000)}`);
    S.pending = null;
    A.halo = !!ok;
    render();
  }, 1200);
}

// ------------------------------------------------------------------ planning
function presetById(id) {
  return S.planning.presets.find((p) => p.id === id) || { name: id, temp: 0, color: "#A8A29E" };
}

function viewPlanning() {
  const P = S.planning;
  if (!P) return `<div class="empty">Chargement…</div>`;
  const today = todayIdx();
  const day = S.day ?? today;
  const slots = P.week[String(day)] || [];
  const now = new Date();
  const nowMin = now.getHours() * 60 + now.getMinutes();
  const mins = (s) => +s.slice(0, 2) * 60 + +s.slice(3);
  let currentIdx = -1;
  if (day === today) slots.forEach((s, i) => { if (mins(s.start) <= nowMin) currentIdx = i; });
  const levels = (P.levels || {})[String(day)] || [];
  const coldTxt = P.cold.enabled ? (P.cold_active ? `En cours · ${num(P.outside.temp)} °C dehors` : `Activé · ${P.outside.temp != null ? num(P.outside.temp) + " °C dehors" : "météo en attente"}`) : "Désactivé";
  const ab = S.status.absence;
  const endOf = (i) => (i + 1 < slots.length ? slots[i + 1].start : "24:00");
  const segs = slots.map((s, i) => {
    const end = i + 1 < slots.length ? mins(slots[i + 1].start) : 1440;
    return `<div style="flex:${end - mins(s.start)};background:${presetById(s.preset).color || "#A8A29E"}"></div>`;
  }).join("");
  return `
  <div class="head"><h1>Planning</h1><div class="row" style="gap:6px">
    <button class="pill sm tool ${ab ? "on" : ""}" data-act="absence" aria-label="Absence${ab ? ", en cours" : ""}">${svg(tripIcon(), 16)}${ab ? `Jusqu'au ${dayName(ab.return_ts * 1000, { day: "numeric", month: "short" })}` : "Absence"}</button>
    <button class="pill sm tool ${P.cold.enabled ? "on cold" : ""}" data-act="cold" aria-label="Adapter au froid : ${coldTxt}">${svg("snow", 16)}Froid${P.cold_active ? " · actif" : ""}</button>
  </div></div>
  <div class="days" role="tablist" aria-label="Jour">
    ${DAYS.map((d, i) => `<button role="tab" aria-selected="${i === day}" aria-label="${d}${i === today ? ", aujourd'hui" : ""}" data-act="day" data-i="${i}">${d[0]}${i === today ? '<span class="today-dot"></span>' : ""}</button>`).join("")}
  </div>
  <div class="card" style="gap:10px">
    <div class="row"><b style="font-size:16px">${DAYS[day]}${day === today ? ` <span class="small muted" style="font-weight:400">· aujourd'hui, ${hm(now)}</span>` : ""}</b><button class="pill sm" data-act="copy-day">Copier vers…</button></div>
    <div class="bar"><div class="track">${segs}</div>${day === today ? `<div class="now" style="left:${(nowMin / 1440) * 100}%"></div>` : ""}</div>
    <div class="ticks"><span>0 h</span><span>6</span><span>12</span><span>18</span><span>24 h</span></div>
    ${P.error ? `<div class="banner err">${esc(P.error)}</div>` : ""}
    <div class="slots">
    ${slots.map((s, i) => {
      const pr = presetById(s.preset);
      return `<button class="slot ${i === currentIdx ? "current" : ""}" data-act="slot" data-i="${i}" ${i === currentIdx ? 'aria-current="time"' : ""}>
        <b class="time">${s.start}</b><span class="sw" style="background:${pr.color}"></span>
        <span style="flex:1;font-size:15px">${esc(pr.name)}${i === currentIdx ? '<span class="tag">EN COURS</span>' : ""} <span class="small muted">${levels[i] === "comfort" ? "confort" : "éco"}</span></span>
        <b>${deg(pr.temp)}</b><span aria-hidden="true" class="muted">›</span></button>`;
    }).join("")}
      <button class="slot add" data-act="slot" data-i="-1"><span style="color:var(--accent);font-weight:600">+ Ajouter un créneau</span></button>
    </div>
    ${P.comfort_ranges ? `<div class="small muted">Plages confort envoyées à la chaudière : ${P.comfort_ranges[day].map((r) => `${r[0]}–${r[1]}`).join(", ") || "aucune"}</div>` : ""}
  </div>
  <h2 class="sec">Mes consignes</h2>
  <div class="chips">
    ${P.presets.map((p) => `<button class="chip" data-act="preset" data-id="${esc(p.id)}"><span class="sw" style="background:${p.color}"></span>${esc(p.name)} ${deg(p.temp)}</button>`).join("")}
    <button class="chip" data-act="preset" data-id="">+ Consigne</button>
  </div>
  <div class="banner info">Le thermostat reste en mode programme : le serveur cale le programme confort/éco de la chaudière sur ce planning et réécrit la température du niveau à chaque créneau. 3 plages confort au maximum par jour.</div>`;
}

async function savePlanning(presets, week, msg = "Planning enregistré") {
  try {
    S.planning = await api("/api/planning", { method: "PUT", body: { presets, week } });
    toast(msg);
    closeSheet();
    refresh();
  } catch (e) {
    toast(e.message, true);
  }
}

// ------------------------------------------------------------------ conso
const dOf = (d) => new Date(d + "T12:00:00");
const eur = (kwh, price, d = 2) => `${num(kwh * price, d)} €`;
// Graduations « rondes » de l'axe vertical (1, 2, 5 × 10ⁿ), 3 à 5 traits.
function niceTicks(max) {
  const raw = max / 4;
  const p = 10 ** Math.floor(Math.log10(raw || 1));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw) || p * 10;
  const top = Math.max(step, Math.ceil(max / step) * step);
  const ticks = [];
  for (let v = 0; v <= top + 1e-9; v += step) ticks.push(v);
  return { top, ticks };
}
// Barres empilées chauffage + eau chaude en SVG, axe en kWh, courbe de température extérieure en option.
// items : [{ a, b, label, sub, faded, hatch, act, d, title }]
function stackChart(items, { height = 170, line = null } = {}) {
  const W = 340, L = 30, R = line ? 26 : 6, T = 8, B = items.some((i) => i.sub) ? 30 : 18;
  const H = height, ih = H - T - B, iw = W - L - R;
  const { top, ticks } = niceTicks(Math.max(0.1, ...items.map((i) => i.a + i.b)));
  const tickDigits = ticks[1] < 1 ? 1 : 0;
  const y = (v) => T + ih - (v / top) * ih;
  const slot = iw / Math.max(items.length, 1);
  const bw = Math.min(28, slot * 0.72);
  const every = items.length > 20 ? 3 : items.length > 12 ? 2 : 1;
  let s = `<svg class="schart" viewBox="0 0 ${W} ${H}" role="img">`;
  s += `<defs><pattern id="hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" fill="var(--accent-bg)"/><line x1="0" y1="0" x2="0" y2="5" stroke="var(--accent)" stroke-width="2"/></pattern></defs>`;
  ticks.forEach((t) => {
    s += `<line x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}" stroke="var(--line)"/>`;
    s += `<text x="${L - 5}" y="${y(t) + 3.5}" text-anchor="end" class="ax">${num(t, tickDigits)}</text>`;
  });
  items.forEach((it, i) => {
    const x = L + slot * i + (slot - bw) / 2;
    const ya = y(it.a), yb = y(it.a + it.b);
    s += `<g${it.act ? ` data-act="${it.act}" data-d="${it.d}" class="tap"` : ""}><title>${esc(it.title || "")}</title>`;
    s += `<rect x="${L + slot * i}" y="${T}" width="${slot}" height="${ih + B}" fill="transparent"/>`;
    s += `<rect x="${x}" y="${ya}" width="${bw}" height="${Math.max(0, y(0) - ya)}" fill="${it.hatch ? "url(#hatch)" : "var(--accent)"}" opacity="${it.faded ? 0.45 : 1}"/>`;
    if (it.b > 0) s += `<rect x="${x}" y="${yb}" width="${bw}" height="${Math.max(0, ya - yb)}" fill="var(--blue)" opacity="${it.faded || it.hatch ? 0.45 : 1}"/>`;
    if (i % every === 0 || i === items.length - 1 && every === 1) {
      const cx = x + bw / 2;
      s += `<text x="${cx}" y="${H - B + 13}" text-anchor="middle" class="ax${it.hatch ? " em" : ""}">${esc(it.label)}</text>`;
      if (it.sub) s += `<text x="${cx}" y="${H - B + 25}" text-anchor="middle" class="ax lt">${esc(it.sub)}</text>`;
    }
    s += `</g>`;
  });
  if (line) {
    const vals = line.filter((v) => v !== null && v !== undefined);
    if (vals.length) {
      const lo = Math.floor(Math.min(...vals) - 1), hi = Math.ceil(Math.max(...vals) + 1);
      const ty = (v) => T + ih - ((v - lo) / (hi - lo)) * ih;
      let path = "", pen = false;
      line.forEach((v, i) => {
        const cx = L + slot * i + slot / 2;
        if (v === null || v === undefined) { pen = false; return; }
        path += `${pen ? "L" : "M"}${cx.toFixed(1)} ${ty(v).toFixed(1)}`;
        pen = true;
      });
      s += `<path d="${path}" fill="none" stroke="var(--violet)" stroke-width="1.6" stroke-linejoin="round" pointer-events="none"/>`;
      if (items.length <= 31) line.forEach((v, i) => { if (v !== null && v !== undefined) s += `<circle cx="${L + slot * i + slot / 2}" cy="${ty(v)}" r="2.2" fill="var(--violet)" pointer-events="none"/>`; });
      [hi, lo].forEach((v) => { s += `<text x="${W - R + 4}" y="${ty(v) + 3.5}" class="ax vio">${v}°</text>`; });
    }
  }
  return s + `</svg>`;
}
const legend = (temp = true) => `<div class="legend"><span><i style="background:var(--accent)"></i>Chauffage</span><span><i style="background:var(--blue)"></i>Eau chaude</span>${temp ? `<span><i style="background:var(--violet);height:3px;border-radius:2px"></i>Temp. extérieure</span>` : ""}</div>`;
const pct = (a, b) => (b ? ((a - b) / b) * 100 : null);
const delta = (p, goodIfDown = true) => {
  if (p === null || !isFinite(p)) return "";
  const good = goodIfDown ? p < 0 : p > 0;
  const c = Math.abs(p) < 3 ? "var(--muted)" : good ? "var(--green)" : "var(--red-text)";
  return `<b style="color:${c}">${Math.abs(p) < 0.5 ? "" : p > 0 ? "+" : "−"}${num(Math.abs(p), 0)} %</b>`;
};

function viewConso() {
  const year = S.consoMode === "year";
  const seg = `<div class="seg" role="radiogroup" aria-label="Période"><button role="radio" aria-checked="${!year}" data-act="conso-mode" data-m="month">Jours</button><button role="radio" aria-checked="${year}" data-act="conso-mode" data-m="year">Mois</button></div>`;
  const head = `<div class="head"><h1>Consommation</h1>${seg}</div>`;
  const C = year ? S.consoY : S.conso;
  if (!C) return `${head}<div class="empty">Chargement…</div>`;
  const rows = year ? C.months : C.days;
  if (!rows.length) return `${head}<div class="card"><div class="empty">Les relevés des compteurs viennent de commencer.<br>Les premiers chiffres apparaîtront d'ici quelques heures.</div></div>`;
  return head + (year ? consoMonths(C) : consoDays(C)) +
    `<div class="banner info">Chiffres des compteurs de gaz de la chaudière (son estimation, pas la facture). Le serveur les relève toutes les 15 min et répartit chaque écart entre deux relevés heure par heure. Le fournisseur compte ses journées de 6 h à 6 h : de petits écarts jour par jour sont normaux.</div>`;
}

function consoDays(C) {
  const price = C.price;
  const days = C.days.slice(-31);
  const now = new Date();
  const ym = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  const month = C.days.filter((d) => d.date.startsWith(ym));
  const full = month.filter((d) => d.complete);
  const today = C.days.find((d) => d.today);
  const sumK = (arr, k) => arr.reduce((a, d) => a + (d[k] || 0), 0);
  const tot = sumK(month, "total");
  const last7 = C.days.filter((d) => d.complete).slice(-7);
  const avg7 = last7.length ? sumK(last7, "total") / last7.length : null;
  const dim = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
  const est = avg7 !== null && full.length ? sumK(full, "total") + avg7 * (dim - full.length) : null;
  const firstDay = C.first ? new Date(C.first * 1000) : null;
  const startedThisMonth = firstDay && firstDay.getFullYear() === now.getFullYear() && firstDay.getMonth() === now.getMonth() && firstDay.getDate() > 1;
  const avgFull = full.length ? sumK(full, "total") / full.length : null;

  const summary = `<div class="card">
    <div class="row"><b style="font-size:15px;text-transform:capitalize">${now.toLocaleDateString("fr-FR", { month: "long", year: "numeric" })}</b><span class="small muted">${full.length} jour${full.length > 1 ? "s" : ""} complet${full.length > 1 ? "s" : ""}${today ? " + aujourd'hui" : ""}</span></div>
    <div class="row" style="justify-content:flex-start;align-items:baseline;gap:14px">
      <div style="font-size:40px;font-weight:700;letter-spacing:-1px">${num(tot, 0)} <span class="muted" style="font-size:16px;font-weight:500">kWh</span></div>
      <div style="font-size:24px;font-weight:700;color:var(--accent)">${eur(tot, price, 0)}</div>
    </div>
    <div class="legend"><span><i style="background:var(--accent)"></i>Chauffage ${num(sumK(month, "heating"), 0)} kWh</span><span><i style="background:var(--blue)"></i>Eau chaude ${num(sumK(month, "dhw"), 0)} kWh</span></div>
    <div>
      ${today ? `<div class="kv"><span>Aujourd'hui, en cours</span><span>${num(today.total, 1)} kWh · ${eur(today.total, price)}</span></div>` : ""}
      ${avgFull !== null ? `<div class="kv"><span>Moyenne par jour complet</span><span>${num(avgFull, 0)} kWh · ${eur(avgFull, price)}</span></div>` : ""}
      ${est !== null ? `<div class="kv"><span>Fin de mois estimée${startedThisMonth ? "*" : ""}</span><span>~${num(est, 0)} kWh · ~${eur(est, price, 0)}</span></div>` : ""}
      <div class="kv"><span>Prix du kWh</span><span>${num(price, 3)} €</span></div>
    </div>
    ${startedThisMonth ? `<div class="small muted">Relevés depuis le ${dayName(firstDay, { day: "numeric", month: "long" })} : le total du mois ne compte pas les jours d'avant. *L'estimation les complète au rythme des 7 derniers jours.</div>` : est !== null ? `<div class="small muted">Estimation : jours déjà passés + rythme des 7 derniers jours complets.</div>` : ""}
  </div>`;

  const items = days.map((d) => ({
    a: d.heating, b: d.dhw, d: d.date, act: "conso-day",
    label: d.today ? "auj." : String(dOf(d.date).getDate()),
    sub: d.today ? "" : dayName(dOf(d.date), { weekday: "narrow" }),
    hatch: d.today, faded: !d.complete && !d.today,
    title: `${dayName(dOf(d.date))} : ${num(d.total, 1)} kWh${d.today ? " (en cours)" : !d.complete ? " (incomplet)" : ""}`,
  }));
  const chart = `<div class="card">
    <div class="row" style="font-size:14px"><b>Par jour</b><span class="muted">kWh · depuis le ${dayName(dOf(days[0].date), { day: "numeric", month: "short" })}</span></div>
    ${stackChart(items, { height: 190, line: days.map((d) => d.temp) })}
    ${legend()}
  </div>`;

  let cmp = "";
  const W = C.compare;
  if (W) {
    const a = W.current, b = W.previous;
    const p = a.kwh_dju && b.kwh_dju ? pct(a.kwh_dju, b.kwh_dju) : null;
    const span = (w) => `${dOf(w.from).getDate()}–${dayName(dOf(w.to), { day: "numeric", month: "short" })}`;
    const verdict = p === null ? "Il manque la météo de certains jours pour comparer à froid égal."
      : Math.abs(p) < 3 ? "À froid égal, la consommation de chauffage est stable."
      : `À froid égal, le chauffage a consommé ${num(Math.abs(p), 0)} % de ${p < 0 ? "moins" : "plus"} que la semaine d'avant.`;
    cmp = `<div class="card">
      <div class="row" style="font-size:14px"><b>Semaine contre semaine</b><span class="muted small">jours complets</span></div>
      <div class="cmp">
        <div></div><div class="small muted">${span(a)}</div><div class="small muted">${span(b)}${b.days < 7 ? ` (${b.days} j)` : ""}</div><div></div>
        <div>Chauffage/jour</div><b>${num(a.heating_per_day, 0)} kWh</b><span>${num(b.heating_per_day, 0)} kWh</span>${delta(pct(a.heating_per_day, b.heating_per_day))}
        <div>Temp. ext.</div><b>${deg(a.temp)}</b><span>${deg(b.temp)}</span><span></span>
        <div>Degrés-jours/jour</div><b>${a.dju !== null ? num(a.dju / a.days, 1) : "—"}</b><span>${b.dju !== null ? num(b.dju / b.days, 1) : "—"}</span>${a.dju !== null && b.dju !== null ? delta(pct(a.dju / a.days, b.dju / b.days), false).replace(/var\(--(green|red-text)\)/, "var(--muted)") : "<span></span>"}
        <div>kWh/degré-jour</div><b>${num(a.kwh_dju, 1)}</b><span>${num(b.kwh_dju, 1)}</span>${delta(p)}
        <div>Eau chaude/jour</div><b>${num(a.dhw_per_day, 1)} kWh</b><span>${num(b.dhw_per_day, 1)} kWh</span>${delta(pct(a.dhw_per_day, b.dhw_per_day))}
      </div>
      <div class="small" style="font-weight:600">${verdict}</div>
      <div class="small muted">Degrés-jours : 18° moins la température extérieure moyenne du jour. Plus il fait froid, plus il y en a ; diviser le chauffage par ce chiffre permet de comparer des semaines de froid différent.</div>
    </div>`;
  } else {
    const n = C.days.filter((d) => d.complete).length;
    cmp = `<div class="card"><b style="font-size:14px">Semaine contre semaine</b><div class="small muted">Disponible à partir de 10 jours complets relevés (${n} pour l'instant).</div></div>`;
  }

  const list = `<div class="card" style="gap:0">
    <div class="row" style="font-size:14px;padding-bottom:6px"><b>Détail des jours</b><span class="muted small">ext. · kWh · €</span></div>
    <div class="legend small" style="padding-bottom:6px"><span><i style="background:var(--accent)"></i>Chauffage</span><span><i style="background:var(--blue)"></i>Eau chaude (kWh)</span></div>
    ${days.slice().reverse().map((d) => `<button class="dayrow" data-act="conso-day" data-d="${d.date}">
      <span class="dn">${d.today ? "Aujourd'hui" : dayName(dOf(d.date))}${d.today ? ` <span class="tag">en cours</span>` : !d.complete ? ` <span class="tag" style="background:var(--muted)">incomplet</span>` : ""}
        <span class="split"><span><i style="background:var(--accent)"></i>${num(d.heating, 0)}</span><span><i style="background:var(--blue)"></i>${num(d.dhw, 1)}</span></span></span>
      <span class="muted">${deg(d.temp)}</span><b>${num(d.total, 0)}</b><span class="muted">${num(d.total * price, 2)}</span>
    </button>`).join("")}
  </div>`;
  return summary + chart + cmp + list + tipsCard();
}

function consoMonths(C) {
  const price = C.price;
  const months = C.months.slice(-12);
  const y = String(new Date().getFullYear());
  const thisYear = months.filter((m) => m.month.startsWith(y));
  const tot = thisYear.reduce((a, m) => a + m.total, 0);
  const mName = (m, o = { month: "short" }) => new Date(m + "-15T12:00:00").toLocaleDateString("fr-FR", o);
  const items = months.map((m) => ({ a: m.heating, b: m.dhw, label: mName(m.month).replace(".", ""), title: `${mName(m.month, { month: "long", year: "numeric" })} : ${num(m.total, 0)} kWh` }));
  return `<div class="card">
    <div class="row"><b style="font-size:15px">${y}</b><span class="small muted">${thisYear.reduce((a, m) => a + m.complete_days, 0)} jours complets relevés</span></div>
    <div class="row" style="justify-content:flex-start;align-items:baseline;gap:14px">
      <div style="font-size:40px;font-weight:700;letter-spacing:-1px">${num(tot, 0)} <span class="muted" style="font-size:16px;font-weight:500">kWh</span></div>
      <div style="font-size:24px;font-weight:700;color:var(--accent)">${eur(tot, price, 0)}</div>
    </div>
  </div>
  <div class="card">
    <div class="row" style="font-size:14px"><b>Par mois</b><span class="muted">kWh</span></div>
    ${stackChart(items, { height: 180 })}
    ${legend(false)}
  </div>
  <div class="card" style="gap:0">
    <div class="row" style="font-size:14px;padding-bottom:6px"><b>Détail des mois</b><span class="muted small">jours · kWh/j · kWh · €</span></div>
    ${months.slice().reverse().map((m) => `<div class="dayrow mrow">
      <span class="dn" style="text-transform:capitalize">${mName(m.month, { month: "long", year: "numeric" })}</span>
      <span class="muted">${m.complete_days} j</span><span class="muted">${num(m.per_day, 0)}</span><b>${num(m.total, 0)}</b><span class="muted">${num(m.total * price, 0)}</span>
    </div>`).join("")}
    <div class="small muted" style="padding-top:8px">kWh/j : moyenne des jours complets du mois. Le premier mois relevé et le mois en cours ne sont que partiels.</div>
  </div>`;
}

// Barres groupées (deux séries côte à côte) par heure, pour comparer deux profils.
function pairChart(a, b) {
  const W = 340, H = 150, L = 24, R = 4, T = 6, B = 18, ih = H - T - B, iw = W - L - R;
  const { top, ticks } = niceTicks(Math.max(0.1, ...a, ...b));
  const y = (v) => T + ih - (v / top) * ih, slot = iw / a.length, bw = slot * 0.36;
  let s = `<svg class="schart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Consommation moyenne par heure">`;
  ticks.forEach((t) => { s += `<line x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}" stroke="var(--line)"/><text x="${L - 4}" y="${y(t) + 3.5}" text-anchor="end" class="ax">${num(t, ticks[1] < 1 ? 1 : 0)}</text>`; });
  a.forEach((v, i) => {
    const x = L + slot * i;
    s += `<rect x="${x + slot * 0.12}" y="${y(v)}" width="${bw}" height="${y(0) - y(v)}" fill="#9CA3A0"/>`;
    s += `<rect x="${x + slot * 0.5}" y="${y(b[i])}" width="${bw}" height="${y(0) - y(b[i])}" fill="var(--accent)"/>`;
    if (i % 3 === 0) s += `<text x="${x + slot / 2}" y="${H - 5}" text-anchor="middle" class="ax">${i}h</text>`;
  });
  return s + `</svg>`;
}

function tipsCard() {
  const T = S.tips;
  if (!T) return "";
  const head = `<div class="row" style="font-size:14px"><b>Pistes d'économie</b><span class="muted small">${T.days >= T.needed ? `sur ${T.days} jours` : ""}</span></div>`;
  if (T.days < T.needed) return `<div class="card">${head}<div class="small muted">Disponible après ${T.needed} jours complets relevés (${T.days} pour l'instant).</div></div>`;
  const tip = (t) => `<button class="tip" data-act="tip" data-id="${esc(t.id)}">
      <span class="ico">${svg(t.icon)}</span>
      <span class="tb"><span class="tt"><b>${esc(t.title)}</b>${t.gain ? `<b class="g">~${num(t.gain, 0)} €/mois</b>` : ""}</span><span class="small muted">${esc(t.text)}</span></span>
    </button>`;
  const E = T.effect;
  const eff = !E ? "" : E.pct === undefined
    ? `<div class="small muted">${esc(E.label)} le ${dayName(dOf(E.date), { day: "numeric", month: "short" })} : effet mesuré après 3 jours complets (${E.days_after} pour l'instant).</div>`
    : `<div class="effect"><span class="small muted">${esc(E.label)} le ${dayName(dOf(E.date), { day: "numeric", month: "short" })}</span>
        <span>Chauffage à froid égal : ${delta(E.pct)} <span class="muted">(${E.eur_month > 0 ? "+" : "−"}${num(Math.abs(E.eur_month), 0)} €/mois)</span></span>
        <span class="small muted">${E.days_before} jours avant contre ${E.days_after} après${E.provisional ? ", provisoire jusqu'à 7 jours" : ""}.</span></div>`;
  return `<div class="card" style="gap:10px">${head}${eff}
    ${T.tips.length ? `${T.total_gain ? `<div class="tipsum"><b>~${num(T.total_gain, 0)} €</b><span>par mois en appliquant ${T.tips.filter((t) => t.gain).length > 1 ? "ces pistes" : "cette piste"}, à froid égal</span></div>` : ""}<div>${T.tips.map(tip).join("")}</div>`
      : `<div class="small muted">Aucune piste à plus de 2 € par mois pour l'instant.</div>`}
    ${T.ok.length ? `<div class="tip ok"><span class="ico">${svg("check")}</span><span class="tb"><b>Déjà bien réglé</b><span class="small muted">${T.ok.map(esc).join(" ")}</span></span></div>` : ""}
    <div class="small muted">Estimations sur tes relevés, au prix de ${num(T.price, 3)} €/kWh. Repère : 1 °C de consigne en moins ≈ 7 % du chauffage des heures concernées.${T.hidden.length ? ` ${T.hidden.length} piste(s) masquée(s) pour 30 jours.` : ""}</div>
  </div>`;
}

function sheetTip(id) {
  const t = S.tips?.tips.find((x) => x.id === id);
  if (!t) return;
  const body = `
    <div class="tiles">${t.stats.map(([k, v], i) => `<div class="${i === 1 ? "acc" : ""}"><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join("")}</div>
    ${t.chart ? `<div><div style="font-size:13px;font-weight:600;margin-bottom:6px">Conso moyenne par heure (kWh), à froid égal</div>${pairChart(t.chart.a, t.chart.b)}
      <div class="legend small"><span><i style="background:#9CA3A0"></i>${esc(t.chart.la)}</span><span><i style="background:var(--accent)"></i>${esc(t.chart.lb)}</span></div></div>` : ""}
    <div style="font-size:14px;line-height:1.45">${esc(t.text)}${t.gain ? ` Gain estimé : <b>~${num(t.gain, 0)} € par mois</b> au froid actuel.` : ""}</div>
    ${t.note ? `<div class="small muted">${esc(t.note)}</div>` : ""}`;
  const footer = `<div class="small muted">${t.action === "planning" ? "Quand tu modifies le planning, l'appli mesure l'effet sur ta conso." : "Appliqué ? Dis-le, l'appli mesurera l'effet sur ta conso."}</div>
    <div class="row" style="justify-content:flex-end;gap:10px"><button class="pill" data-act="tip-hide" data-id="${esc(t.id)}">Masquer</button>${t.action === "planning" ? `<a class="pill primary" href="#/planning">Ouvrir le planning</a>` : `<button class="pill primary" data-act="tip-done" data-id="${esc(t.id)}">C'est fait</button>`}</div>`;
  openSheet(t.title, body, footer);
}

async function sheetConsoDay(date) {
  let D;
  try {
    D = await api(`/api/consumption/day?date=${encodeURIComponent(date)}`);
  } catch (e) {
    return toast(e.message, true);
  }
  const price = D.price, s = D.summary || {};
  const H = D.hours;
  const heat = H.reduce((a, h) => a + h.heating, 0), dhw = H.reduce((a, h) => a + h.dhw, 0);
  const tot = heat + dhw;
  const nowH = Date.now() / 1000;
  const shown = H.filter((h) => h.ts <= nowH);
  const peak = shown.reduce((m, h) => (h.heating + h.dhw > (m ? m.heating + m.dhw : -1) ? h : m), null);
  const heatH = shown.filter((h) => h.heating > 0.05).length;
  const temps = shown.map((h) => h.temp).filter((t) => t !== null && t !== undefined);
  const items = H.map((h) => ({ a: h.heating, b: h.dhw, label: h.hour % 3 === 0 ? `${h.hour}h` : "", faded: h.ts > nowH, title: `${h.hour}h : chauffage ${num(h.heating, 2)} kWh, eau chaude ${num(h.dhw, 2)} kWh${h.temp !== null && h.temp !== undefined ? `, ${num(h.temp)}° dehors` : ""}` }));
  const body = `
    <div class="row" style="justify-content:flex-start;align-items:baseline;gap:14px">
      <div style="font-size:34px;font-weight:700;letter-spacing:-1px">${num(tot, 1)} <span class="muted" style="font-size:15px;font-weight:500">kWh</span></div>
      <div style="font-size:20px;font-weight:700;color:var(--accent)">${eur(tot, price)}</div>
      ${s.today ? `<span class="tag">en cours</span>` : s.complete === false ? `<span class="tag" style="background:var(--muted)">incomplet</span>` : ""}
    </div>
    ${stackChart(items, { height: 170, line: H.map((h) => h.temp) })}
    ${legend()}
    <div>
      <div class="kv"><span>Chauffage</span><span>${num(heat, 1)} kWh · ${heatH} h avec chauffe</span></div>
      <div class="kv"><span>Eau chaude</span><span>${num(dhw, 1)} kWh</span></div>
      ${peak && peak.heating + peak.dhw > 0 ? `<div class="kv"><span>Heure la plus gourmande</span><span>${peak.hour}h – ${peak.hour + 1}h · ${num(peak.heating + peak.dhw, 1)} kWh</span></div>` : ""}
      <div class="kv"><span>Temp. extérieure</span><span>${temps.length ? `${deg(Math.min(...temps))} à ${deg(Math.max(...temps))}, moy. ${deg(s.temp ?? temps.reduce((a, t) => a + t, 0) / temps.length)}` : "—"}</span></div>
      ${s.dju !== null && s.dju !== undefined ? `<div class="kv"><span>Degrés-jours</span><span>${num(s.dju, 1)}${s.kwh_dju ? ` · ${num(s.kwh_dju, 1)} kWh par degré-jour` : ""}</span></div>` : ""}
    </div>
    <details class="hours"><summary>Heure par heure</summary>
      <div class="htab"><span>Heure</span><span>Chauf.</span><span>ECS</span><span>Ext.</span><span>Consigne</span><span>Départ</span>
      ${shown.map((h) => `<span>${h.hour}h</span><span>${num(h.heating, 2)}</span><span>${num(h.dhw, 2)}</span><span>${deg(h.temp)}</span><span>${deg(h.target)}</span><span>${deg(h.flow)}</span>`).join("")}</div>
      <div class="small muted">kWh. Consigne : moyenne de l'heure. Départ : eau de chauffage la plus chaude relevée dans l'heure (si disponible).</div>
    </details>
    <div class="small muted">Les compteurs avancent par paliers : chaque écart entre deux relevés est réparti sur les heures qu'il couvre, le détail horaire est donc lissé.</div>`;
  const title = dOf(date).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" });
  openSheet(title.charAt(0).toUpperCase() + title.slice(1), body);
}

// ------------------------------------------------------------ diagnostic
function deviceCard(title, role, rows) {
  const a = S.status.ages[role];
  const stale = S.settings ? S.settings.stale_minutes * 60 : 900;
  // L'âge global est déjà dans la pastille en haut : on ne l'affiche ici que si cet appareil est en retard,
  // ou pendant une relecture forcée (état de chaque appareil).
  const late = a == null || a > stale;
  const rf = S.status.refresh?.roles?.[role];
  const tag = rf === "pending" ? `<span class="small" style="font-weight:600;color:var(--amber-text)">${svg("spin", 12)} en attente</span>`
    : rf === "done" ? `<span class="small" style="font-weight:600;color:var(--green)">✓ relue</span>`
    : rf === "timeout" || rf === "error" ? `<span class="small" style="font-weight:600;color:var(--red-text)">pas de réponse</span>`
    : late ? `<span class="small" style="font-weight:600;color:var(--amber-text)">● ${a == null ? "jamais reçu" : "il y a " + ago(a)}</span>` : "";
  return `<div class="card" style="gap:0;padding:10px 16px">
    <div class="row" style="padding-bottom:4px"><b style="font-size:15px">${title}</b>${tag}</div>
    ${rows.map(([k, v]) => `<div class="kv"><span>${k}</span><b>${v}</b></div>`).join("")}</div>`;
}

// Lecture Magellan : eau de chauffage et brûleur (mise à jour par Atlantic environ toutes les 30 min).
function waterCard(w) {
  if (!w) return "";
  if (!w.available) return `<div class="card" style="gap:4px"><b style="font-size:15px">Eau de chauffage</b><span class="small muted">${w.error ? "Lecture impossible : " + esc(w.error) : "Première lecture en cours…"}</span></div>`;
  const age = w.water_ts ? Date.now() / 1000 - w.water_ts : null;
  const limit = S.settings?.short_cycle_per_hour ?? 6;
  const r = w.rate_heating;
  const rateTxt = r ? `<span style="color:${r.per_hour > limit ? "var(--red)" : "inherit"}">${num(r.per_hour)} /h · ~${num(r.per_day, 0)} /jour</span>` : `<span class="muted" style="font-weight:400">en attente de relevés</span>`;
  const rows = [
    ["Départ · retour", `${deg(w.flow)} · ${deg(w.return)}`],
    ["Écart départ / retour", w.delta != null ? `${num(w.delta)}°` : "—"],
    ["Corps de chauffe", deg(w.flow2)],
    ["Consigne de départ demandée", deg(w.flow_request)],
    ["Consigne d'ambiance appliquée", deg(w.control_setpoint)],
    ["Démarrages brûleur (chauffage)", rateTxt],
    ["Démarrages cumulés (chauff. · ECS)", `${num(w.starts_heating, 0)} · ${num(w.starts_dhw, 0)}`],
    ["Signaux de flamme trop faible", w.flame_too_low === 0 ? "0 (aucun)" : `<span style="color:var(--amber-text)">${num(w.flame_too_low, 0)}</span>`],
  ];
  if (w.pressure != null) rows.push(["Pression", `${num(w.pressure)} bar`]);
  return `<div class="card" style="gap:0;padding:10px 16px">
    <div class="row" style="padding-bottom:4px"><b style="font-size:15px">Eau de chauffage</b><span class="small muted">${age != null ? "relevé il y a " + ago(age) : ""}</span></div>
    ${rows.map(([k, v]) => `<div class="kv"><span>${k}</span><b>${v}</b></div>`).join("")}
    <span class="small muted" style="padding-top:6px">Atlantic ne met ces valeurs à jour qu'environ toutes les 30 min.</span></div>`;
}

function viewDiag() {
  const st = S.status;
  const c = st.connection;
  const ok = (b, t) => `<b style="font-size:13px;color:${b ? "var(--green)" : "var(--red)"}">● ${t}</b>`;
  const z = st.zone;
  const modeFr = { internalScheduling: "programme", manu: "manuel", absence: "absence", eco: "éco", comfort: "confort", stop: "arrêt", auto: "auto", externalScheduling: "externe" };
  const lc = st.last_command;
  return `
  <div class="head"><h1>Diagnostic</h1>${healthBadge(st)}</div>
  ${dryRunBanner(st)}
  <div class="card" style="flex-direction:row;justify-content:space-between;font-size:12px;color:var(--muted)">
    <div style="display:flex;flex-direction:column;align-items:center;gap:2px;flex:1"><span>Serveur</span>${ok(true, "OK")}</div>
    <div style="display:flex;flex-direction:column;align-items:center;gap:2px;flex:1"><span>Cloud</span>${ok(c.cloud, c.cloud ? `il y a ${ago(Date.now() / 1000 - (c.last_ok || 0))}` : "erreur")}</div>
    <div style="display:flex;flex-direction:column;align-items:center;gap:2px;flex:1"><span>Box</span>${ok(c.gateway, c.gateway ? "en ligne" : "hors ligne")}</div>
  </div>
  ${c.error && !c.cloud ? `<div class="banner err" style="font-size:13px">${esc(c.error)}</div>` : ""}
  ${(() => {
    const rf = st.refresh;
    const run = rf && rf.running;
    return `<div class="grid2"><button class="pill" data-act="resend">Renvoyer ${deg(st.plan?.target)}</button><button class="pill primary" data-act="refresh" ${run ? "disabled" : ""}>${run ? `${svg("spin", 14)} Relecture ${rf.done}/${rf.total}` : "Relire la chaudière"}</button></div>
    ${run ? `<span class="small muted" style="text-align:center;margin-top:-4px">La chaudière renvoie ses valeurs, en général en 5 à 30 s.</span>` : ""}`;
  })()}
  ${deviceCard("Zone 1 · thermostat", "zone", [
    ["Température", deg(st.room.temp)],
    ["Consigne effective", deg(z.effective_target)],
    ["Confort / éco", `${deg(z.comfort)} / ${deg(z.eco)}`],
    ["Mode · profil", `${modeFr[z.mode] || z.mode || "—"} · ${z.profile || "—"}`],
    ["Dérogation", st.thermostat_override ? `<span style="color:var(--violet)">${deg(z.derogated_target)} · ${st.thermostat_override.source === "app" ? "depuis l'appli" : "au thermostat"}${st.thermostat_override.until ? ` · jusqu'à ${hm(st.thermostat_override.until * 1000)}` : ""}</span>` : z.derogation ? `<span style="color:var(--violet)">${deg(z.derogated_target)}</span>` : "aucune"],
  ])}
  ${deviceCard("Chaudière", "boiler", [
    ["Code erreur", !st.boiler.fault ? "0 (aucun)" : `<span style="color:var(--red)">${esc(st.boiler.fault.code)}${st.boiler.fault.label ? " · " + esc(st.boiler.fault.label) : ""}${st.boiler.error_code == 0 || st.boiler.error_code == null ? " (vu par Magellan)" : ""}</span>`],
    ["Fonctionnement", { heating: "chauffage", stop: "arrêt", dhw: "eau chaude seule" }[st.boiler.operating_mode] || esc(st.boiler.operating_mode)],
    ["Demande de chauffe", z.heating_on ? "oui" : st.season?.summer ? "non (mode été)" : "non"],
    ["Signal radio", `${esc(st.boiler.rssi_level)} (${num(st.boiler.rssi, 0)})`],
  ])}
  ${waterCard(st.water)}
  ${deviceCard("Eau chaude", "dhw", [
    ["Cible", `${num(st.dhw.target, 0)}° · ${esc(st.dhw.mode)}`],
    ["Confort / éco", `${num(st.dhw.comfort, 0)}° / ${num(st.dhw.eco, 0)}°`],
    ["Marche · boost", `${st.dhw.on ? "oui" : "non"} · ${st.dhw.boost ? "oui" : "non"}`],
  ])}
  ${lc ? `<div class="card" style="gap:4px"><b style="font-size:13px">Dernière commande · ${hm(lc.ts * 1000)}</b><span class="small">${esc(lc.reason)}</span><span class="small" style="color:${lc.status === "completed" ? "var(--green)" : lc.status === "failed" || lc.status === "error" ? "var(--red)" : "var(--muted)"}">${{ completed: "confirmée", sent: "envoyée, en attente", simulated: "simulée", failed: "refusée", error: "échec d'envoi", sending: "envoi…" }[lc.status] || lc.status}${lc.done_ts ? ` en ${Math.round(lc.done_ts - lc.ts)} s` : ""}</span></div>` : ""}
  ${(() => {
    const bi = st.boiler_info || {};
    return `<details class="card" style="gap:0;padding:12px 16px"><summary style="font-size:15px;font-weight:600;cursor:pointer;list-style:none;display:flex;justify-content:space-between;min-height:28px">Fiche chaudière<span class="muted">⌄</span></summary>
      ${[["Référence", esc(bi.model || "—")], ["Type", esc(bi.type || "—")], ["Firmware", esc(bi.version || "—")],
         ["Programme horaire actif", bi.program ? `n° ${esc(bi.program)}${String(bi.program) === "1" ? " · calé par l'appli" : ""}` : "—"],
         ["Zones", esc(bi.zones ?? "—")]].map(([k, v]) => `<div class="kv"><span>${k}</span><b>${v}</b></div>`).join("")}</details>`;
  })()}
  <a href="#/journal" class="card" style="flex-direction:row;align-items:center;gap:12px">
    <div class="grow" style="flex:1;display:flex;flex-direction:column;gap:2px"><b style="font-size:15px">Journal</b><span class="small muted">${st.alerts_24h ? `${st.alerts_24h} alerte(s) ces dernières 24 h` : "Aucune alerte ces dernières 24 h"}</span></div>
    ${st.alerts_24h ? `<span class="badge b-err" style="padding:2px 8px">${st.alerts_24h}</span>` : ""}<span class="muted" style="font-size:20px">›</span></a>
  <a href="/api/raw" target="_blank" class="small" style="color:var(--accent);text-align:center;text-decoration:underline;padding:8px">Voir le JSON brut de tous les états</a>`;
}

function viewJournal() {
  const J = S.journal || [];
  const f = (label, q) => `<button class="pill sm" style="${S.jfilter === q ? "background:var(--text);color:#fff;border-color:var(--text)" : ""}" data-act="jfilter" data-q="${q}">${label}</button>`;
  const groups = {};
  J.forEach((e) => { const d = new Date(e.ts * 1000).toDateString(); (groups[d] = groups[d] || []).push(e); });
  const today = new Date().toDateString();
  const yest = new Date(Date.now() - 86400000).toDateString();
  return `
  <div class="head" style="justify-content:flex-start"><a href="#/diagnostic" class="round sm" aria-label="Retour au diagnostic">${svg("back", 20)}</a><h1 style="flex:1">Journal</h1><button class="pill sm" data-act="export">Exporter</button></div>
  <div class="chips">${f("Tout", "")}${f("Alertes", "level=error")}${f("Commandes", "kind=command")}${f("Thermostat", "kind=thermostat")}${f("Connexion", "kind=connection")}</div>
  ${J.length ? Object.entries(groups).map(([d, items]) => `
    <h2 class="sec">${d === today ? "AUJOURD'HUI" : d === yest ? "HIER" : new Date(d).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" }).toUpperCase()}</h2>
    <div class="list" style="padding:0 14px">${items.map((e) => `<details class="log ${e.level}" style="display:block"><summary style="display:flex;gap:10px;list-style:none;cursor:pointer"><span class="t">${hm(e.ts * 1000)}</span><span style="flex:1">${esc(e.message)}</span></summary>${e.details ? `<pre class="json">${esc(JSON.stringify(e.details, null, 2))}</pre>` : ""}</details>`).join("")}</div>`).join("") : `<div class="empty">Rien dans le journal pour ce filtre.</div>`}`;
}

// ------------------------------------------------------------ réglages
function sw(key, on, label) {
  return `<label class="switch"><input type="checkbox" role="switch" aria-label="${esc(label)}" data-set="${key}" ${on ? "checked" : ""}><span></span></label>`;
}
function item(icon, cls, title, sub, right) {
  return `<div class="item"><span class="ico ${cls}">${svg(icon)}</span><div class="grow"><span style="font-size:15px">${title}</span>${sub ? `<span class="small muted">${sub}</span>` : ""}</div>${right}</div>`;
}

function viewSettings() {
  const st = S.status;
  const s = S.settings || {};
  const pushOn = S.pushState === "on";
  const pol = s.override_policy === "2h" ? "2h" : "until_slot";
  const seg = (v, label) => `<button role="radio" aria-checked="${pol === v}" data-act="policy" data-v="${v}">${label}</button>`;
  const cold = S.planning?.cold || {};
  // Position météo lue dans le compte Cozytouch : rien à régler ; sinon (pas trouvée), choix à la main.
  const manualPos = !s.weather_position || s.weather_position.source === "manual";
  return `
  <h1>Réglages</h1>
  <h2 class="sec">Compte et serveur</h2>
  <div class="list">
    ${item("user", "", esc(st.user || "inconnu"), "connecté via Authelia", "")}
    ${item("cloud", "", "Compte Cozytouch", st.connection.cloud ? "connecté" : "déconnecté", `<button class="pill sm" data-act="reconnect">Reconnecter</button>`)}
    ${item("plug", st.dry_run ? "red" : "", "Envoi réel à la chaudière", st.dry_run ? "désactivé : mode simulation" : "activé", sw("live_mode", !st.dry_run, "Envoi réel à la chaudière"))}
  </div>
  <h2 class="sec">Été / hiver</h2>
  ${(() => {
    const se = st.season || { mode: "winter", summer_above: 18, winter_below: 15 };
    const b = (v, l) => `<button role="radio" aria-checked="${se.mode === v}" data-act="season" data-v="${v}">${l}</button>`;
    return `<div class="card">
      <div class="row" style="justify-content:flex-start;gap:12px"><span class="ico amber">${svg("sun")}</span><div class="grow" style="flex:1;display:flex;flex-direction:column"><span style="font-size:15px">Chauffage des radiateurs</span><span class="small muted">${se.mode === "summer" ? "coupé tout le temps, même s'il fait froid" : se.mode === "auto" ? "coupé ou allumé selon la météo des 3 prochains jours" : "allumé, suit le planning"}. L'eau chaude n'est pas concernée.</span></div></div>
      <div class="seg" role="radiogroup" aria-label="Saison" style="display:grid;grid-template-columns:repeat(3,1fr)">${b("winter", "Allumé")}${b("summer", "Coupé (été)")}${b("auto", "Auto")}</div>
      ${se.mode === "auto" ? `
      <div class="row"><span class="small muted" style="flex:1">Couper au-dessus de <span class="small">(moyenne sur 3 jours)</span></span><label class="numwrap"><input style="width:2.1ch" inputmode="decimal" aria-label="Seuil été" data-season="summer_above" value="${num(se.summer_above, 0)}"><span class="deg">°</span></label></div>
      <div class="row"><span class="small muted" style="flex:1">Rallumer en dessous de</span><label class="numwrap"><input style="width:2.1ch" inputmode="decimal" aria-label="Seuil hiver" data-season="winter_below" value="${num(se.winter_below, 0)}"><span class="deg">°</span></label></div>
      ${!s.weather_position ? `<span class="small" style="color:var(--red-text)">Renseigne la position pour la météo (en bas de page).</span>` : se.mean3 != null ? `<span class="small muted">Prévu : ${num(se.mean3)}° de moyenne sur les 3 prochains jours.</span>` : ""}` : ""}
    </div>`;
  })()}
  <h2 class="sec">Tarif</h2>
  <div class="list">
    ${item("euro", "", "Prix du gaz", "pour la page Conso", `<label class="numwrap"><input style="width:5.2ch" inputmode="decimal" aria-label="Prix du gaz en euros par kWh" data-num="gas_price" value="${num(s.gas_price, 3)}"><span>€/kWh</span></label>`)}
  </div>
  <h2 class="sec">Notifications</h2>
  <div class="list">
    ${item("alert", "red", "Défaut chaudière", "s'il dure 5 min, puis quand il disparaît", sw("notify_boiler_error", s.notify_boiler_error, "Défaut chaudière"))}
    ${item("wifi", "red", "Box ou cloud hors ligne", "", sw("notify_gateway", s.notify_gateway, "Box ou cloud hors ligne"))}
    ${item("bell", "red", "Commande refusée", "", sw("notify_command", s.notify_command, "Commande refusée"))}
    ${item("temp", "red", "Pièce trop froide", "sous 16 °C", sw("notify_cold_room", s.notify_cold_room, "Pièce trop froide"))}
    ${item("flame", "red", "Cycles courts du brûleur", `au-delà de <label class="numwrap" style="min-height:28px;padding:0 8px"><input style="width:2.2ch" inputmode="numeric" aria-label="Démarrages par heure" data-num="short_cycle_per_hour" value="${s.short_cycle_per_hour}"><span>/h</span></label>`, sw("notify_short_cycle", s.notify_short_cycle, "Cycles courts du brûleur"))}
  </div>
  <div class="row" style="padding:0 4px"><span class="small muted">${pushOn ? "Notifications activées sur cet appareil" : S.pushState === "denied" ? "Notifications bloquées par le navigateur" : "Notifications non activées sur cet appareil"}</span>
    ${pushOn ? `<button class="pill sm" data-act="push-test">Tester</button>` : `<button class="pill sm primary" data-act="push-on">Activer</button>`}</div>
  <h2 class="sec">Dérogation</h2>
  <div class="card">
    <div class="row" style="justify-content:flex-start;gap:12px"><span class="ico vio">${svg("thermo")}</span><span style="font-size:15px;flex:1">Durée d'une dérogation</span></div>
    <div class="seg" role="radiogroup" aria-label="Durée">${seg("until_slot", "Jusqu'au créneau")}${seg("2h", "2 h")}</div>
    <div class="row"><span style="font-size:14px">Me prévenir</span>${sw("notify_thermostat", s.notify_thermostat, "Me prévenir d'un changement au thermostat")}</div>
  </div>
  <h2 class="sec">${manualPos ? "Absence et météo" : "Absence"}</h2>
  <div class="list">
    ${item(tripIcon(), "", "Relancer le chauffage avant le retour", "", `<label class="numwrap"><input style="width:2.4ch" inputmode="numeric" aria-label="Heures" data-num="absence_preheat_h" value="${s.absence_preheat_h}"><span>h</span></label>`)}
    ${manualPos ? item("pin", "", "Position pour la météo", cold.lat != null ? `${num(cold.lat, 2)}, ${num(cold.lon, 2)}` : "non trouvée dans le compte Cozytouch", `<div class="row" style="gap:6px"><button class="pill sm" data-act="city">Ville</button><button class="pill sm" data-act="geo">Ma position</button></div>`) : ""}
  </div>
  <p class="small muted" style="text-align:center">Chaudière · v0.14.0</p>`;
}

// -------------------------------------------------------------- fenêtres
function openSheet(title, body, footer = "", tools = "") {
  closeSheet();
  const o = document.createElement("div");
  o.className = "overlay";
  o.id = "sheet";
  o.innerHTML = `<div class="sheet" role="dialog" aria-modal="true" aria-label="${esc(title)}"><div class="grip"></div>
    <div class="row"><h2 style="flex:1">${esc(title)}</h2>${tools}<button class="round sm" style="background:var(--soft);border:none" aria-label="Fermer" data-act="close">${svg("close")}</button></div>
    ${body}${footer}</div>`;
  o.addEventListener("click", (e) => { if (e.target === o) closeSheet(); });
  document.body.appendChild(o);
  document.body.style.overflow = "hidden";
}
function closeSheet() {
  document.getElementById("sheet")?.remove();
  document.body.style.overflow = "";
}
const stepper = (id, value, unit, label, step = 0.5) =>
  `<div class="row"><span style="font-size:14px;flex:1">${label}</span><div class="row" style="gap:8px"><button class="round sm" aria-label="Moins" data-step="${id}" data-d="-${step}">−</button><label class="numwrap"><input id="${id}" inputmode="decimal" value="${value}" style="width:${String(value).length + 0.1}ch" aria-label="${esc(label)}"><span${unit === "°" ? ' class="deg"' : ""}>${unit}</span></label><button class="round sm" aria-label="Plus" data-step="${id}" data-d="${step}">+</button></div></div>`;
const val = (id) => parseFloat(String(document.getElementById(id).value).replace(",", "."));

// Fin de la dérogation : un seul champ heure, les boutons ne sont que des raccourcis qui le remplissent.
function sheetDerog() {
  const st = S.status;
  const ov = st.thermostat_override;
  if (!ov) return;
  const temp = ov.source === "app" ? ov.temp : st.zone.derogated_target;
  const nextAt = st.plan?.next?.at;
  const end = ov.until ? ov.until * 1000 : nextAt || Date.now() + 7200e3;
  const hhmm = (ms) => hm(ms).replace(/\s/g, "");
  const quick = [[nextAt, "Créneau"], [Date.now() + 3600e3, "+1 h"], [Date.now() + 7200e3, "+2 h"], [Date.now() + 4 * 3600e3, "+4 h"]].filter(([t]) => t);
  openSheet("Jusqu'à quand ?", `
    <div class="row" style="justify-content:center;gap:12px"><label for="dg-time" style="font-size:16px" class="muted">${deg(temp)} jusqu'à</label>
      <input class="field big-time" type="time" id="dg-time" value="${hhmm(end)}"></div>
    <div class="grid4">${quick.map(([t, l]) => `<button class="pill sm" data-act="dg-quick" data-t="${hhmm(t)}">${l}</button>`).join("")}</div>`,
    `<div class="actions"><button class="pill" data-act="close">Annuler</button><button class="pill primary" data-act="dg-save" data-temp="${temp}">Valider</button></div>`);
}

function sheetAbsence() {
  const a = S.status.absence;
  const days = a ? Math.max(1, Math.round((a.return_ts - Date.now() / 1000) / 86400)) : 7;
  const ret = a ? hm(a.return_ts * 1000) : "18:00";
  openSheet("Je pars", `
    <div class="small muted">Départ : <b style="color:var(--text)">maintenant</b> (${dayName(Date.now())}, ${hm(Date.now())})</div>
    ${stepper("ab-days", days, "jours", "<b>Absent pendant</b>", 1)}
    <div class="row"><span style="font-size:14px">Retour le <b id="ab-date"></b> à</span><input class="field" type="time" id="ab-time" value="${ret}" aria-label="Heure de retour"></div>
    ${stepper("ab-temp", num(a?.temp ?? 12), "°", "Consigne pendant l'absence")}
    <div class="row"><span style="font-size:14px">Eau chaude</span><div class="seg" role="radiogroup" aria-label="Eau chaude pendant l'absence"><button role="radio" aria-checked="${a ? a.dhw_off : true}" data-act="dhw-choice" data-v="1">Coupée</button><button role="radio" aria-checked="${a ? !a.dhw_off : false}" data-act="dhw-choice" data-v="0">Normale</button></div></div>
    <div class="small muted" id="ab-sum"></div>`,
    `<div class="actions"><button class="pill" data-act="close">Annuler</button><button class="pill primary" data-act="absence-go">Partir</button></div>`);
  updateAbsenceSummary();
}
function updateAbsenceSummary() {
  const d = val("ab-days");
  const t = document.getElementById("ab-time").value || "18:00";
  const ret = new Date();
  ret.setDate(ret.getDate() + (isNaN(d) ? 0 : d));
  ret.setHours(+t.slice(0, 2), +t.slice(3), 0, 0);
  document.getElementById("ab-date").textContent = dayName(ret);
  const pre = S.settings?.absence_preheat_h ?? 3;
  const relance = new Date(ret.getTime() - pre * 3600000);
  document.getElementById("ab-sum").innerHTML = `Chauffage relancé à <b>${hm(relance)}</b> pour être au chaud à ${hm(ret)}. L'absence est gérée par la chaudière elle-même : elle s'applique même si le serveur s'arrête.`;
}

function sheetCold() {
  const c = S.planning.cold;
  openSheet("Adapter au froid", `
    <div class="row"><span style="font-size:14px">Activer l'adaptation au froid</span><label class="switch"><input type="checkbox" role="switch" id="cold-on" ${c.enabled ? "checked" : ""} aria-label="Activer"><span></span></label></div>
    ${stepper("cold-th", num(c.threshold), "°C", "Seuil de froid dehors")}
    ${stepper("cold-min", num(c.min_temp), "°", "Ne pas descendre sous")}
    ${stepper("cold-adv", c.advance_min, "min", "Avancer la chauffe du matin", 15)}
    <div class="small muted">${!S.planning.position ? "<b style='color:var(--red-text)'>Position non définie</b> : renseigne-la dans Réglages pour lire la météo." : `Dehors : <b style="color:var(--text)">${S.planning.outside.temp != null ? num(S.planning.outside.temp) + " °C" : "en attente"}</b>${S.planning.cold_active ? " · <b style='color:#1D4ED8'>en train de s'appliquer</b>" : ""}.`}<br>Si la météo est indisponible plus de 3 h, le planning normal reprend.</div>`,
    `<div class="actions"><button class="pill" data-act="close">Annuler</button><button class="pill primary" data-act="cold-save">Enregistrer</button></div>`);
}

// Un créneau dure jusqu'au début du suivant : on l'affiche pour que ce soit clair.
function slotEndText(day, i, start) {
  const slots = (S.planning.week[String(day)] || []).filter((_, k) => k !== i);
  const next = slots.map((x) => x.start).filter((t) => t > start).sort()[0];
  return next ? `<b style="color:var(--text)">${next}</b>, début du créneau suivant` : `<b style="color:var(--text)">minuit</b>, fin de la journée`;
}

// Suppression en icône corbeille près de la croix, loin d'« Enregistrer », avec confirmation.
const delButton = (act, attrs, label) => `<button class="round sm trashbtn" aria-label="${esc(label)}" title="${esc(label)}" data-act="${act}" ${attrs}>${svg("trash", 20)}</button>`;

function sheetSlot(i) {
  const P = S.planning;
  const day = S.day ?? todayIdx();
  const s = i >= 0 ? P.week[String(day)][i] : { start: "12:00", preset: P.presets[0].id };
  openSheet(i >= 0 ? `Créneau de ${s.start}` : "Nouveau créneau", `
    <div class="row"><span style="font-size:14px">Début</span><input class="field" type="time" id="slot-time" value="${s.start}" ${s.start === "00:00" && i === 0 ? "disabled" : ""} aria-label="Heure de début"></div>
    <div class="row"><span style="font-size:14px">Fin</span><span class="small muted" id="slot-end" style="text-align:right">${slotEndText(day, i, s.start)}</span></div>
    <div class="chips" role="radiogroup" aria-label="Consigne">${P.presets.map((p) => `<button class="chip" role="radio" aria-checked="${p.id === s.preset}" style="${p.id === s.preset ? "border:2px solid var(--accent);background:var(--accent-bg);font-weight:600" : ""}" data-act="slot-preset" data-id="${esc(p.id)}"><span class="sw" style="background:${p.color}"></span>${esc(p.name)} ${deg(p.temp)}</button>`).join("")}</div>
    <input type="hidden" id="slot-preset" value="${esc(s.preset)}">`,
    `<div class="actions"><button class="pill" data-act="close">Annuler</button><button class="pill primary" data-act="slot-save" data-i="${i}">Enregistrer</button></div>`,
    i > 0 ? delButton("slot-del", `data-i="${i}" data-start="${esc(s.start)}"`, "Supprimer ce créneau") : "");
}

function sheetPreset(id) {
  const p = S.planning.presets.find((x) => x.id === id) || { id: "", name: "", temp: 19, color: COLORS[S.planning.presets.length % COLORS.length] };
  openSheet(id ? `Consigne « ${p.name} »` : "Nouvelle consigne", `
    <div class="row"><span style="font-size:14px">Nom</span><input class="field" id="pr-name" value="${esc(p.name)}" maxlength="20" aria-label="Nom" style="width:160px"></div>
    ${stepper("pr-temp", num(p.temp), "°", "Température")}
    <div class="row"><span style="font-size:14px">Couleur</span><div class="chips" role="radiogroup" aria-label="Couleur">${COLORS.map((c) => `<button role="radio" aria-checked="${c === p.color}" aria-label="${c}" data-act="pr-color" data-c="${c}" style="width:32px;height:32px;border-radius:50%;background:${c};border:${c === p.color ? "3px solid var(--text)" : "none"}"></button>`).join("")}</div></div>
    <input type="hidden" id="pr-color" value="${p.color}">`,
    `<div class="actions"><button class="pill" data-act="close">Annuler</button><button class="pill primary" data-act="pr-save" data-id="${esc(id)}">Enregistrer</button></div>`,
    id ? delButton("pr-del", `data-id="${esc(id)}" data-name="${esc(p.name)}"`, "Supprimer cette consigne") : "");
}

function sheetDhw() {
  const st = S.status;
  const d = st.dhw_plan;
  const seg = (v, l) => `<button role="radio" aria-checked="${d.night === v}" data-act="dhw-night" data-v="${v}">${l}</button>`;
  openSheet("Eau chaude", `
    <div class="row" style="background:var(--accent-bg);border-radius:16px;padding:12px 14px">
      <div style="display:flex;flex-direction:column;gap:2px"><b style="font-size:15px">${st.dhw.on ? `${num(st.dhw.target, 0)}° · ${d.night_now && d.night === "eco" ? "nuit (éco)" : "confort"}` : "Coupée"}</b><span class="small muted">${dhwLine(st)}</span></div>
      <button class="pill sm" style="border-color:var(--accent);color:var(--accent-text);font-weight:600" data-act="boost">${st.dhw.boost ? "Arrêter le boost" : "Boost"}</button>
    </div>
    ${stepper("dhw-comfort", d.comfort, "°", "Confort", 1)}
    ${stepper("dhw-eco", d.eco, "°", "Éco", 1)}
    <div class="row"><span style="font-size:14px;font-weight:600">La nuit</span><div class="seg" role="radiogroup" aria-label="Eau chaude la nuit" id="dhw-night">${seg("comfort", "Confort")}${seg("eco", "Éco")}${seg("off", "Coupée")}</div></div>
    <div class="row"><span style="font-size:14px">De</span><div class="row" style="gap:8px"><input type="time" class="field" id="dhw-from" value="${d.from}" aria-label="Début de la nuit"><span style="font-size:14px">à</span><input type="time" class="field" id="dhw-to" value="${d.to}" aria-label="Fin de la nuit"></div></div>
    <p class="small muted" style="margin:0;line-height:1.5">Comme pour le chauffage, l'appli change seulement les températures : la chaudière reste en mode programme. La coupure pendant une absence se règle dans « Je pars ».</p>`,
    `<div class="actions"><button class="pill" data-act="close">Annuler</button><button class="pill primary" data-act="dhw-save">Enregistrer</button></div>`);
}

function sheetCity() {
  openSheet("Ma ville", `<div class="row" style="gap:8px"><input class="field" id="city-q" placeholder="Ville ou code postal" style="flex:1" autocomplete="address-level2"><button class="pill primary sm" data-act="city-search">Chercher</button></div>
    <div class="list" id="city-res" style="padding:0 14px"></div>
    <p class="small muted" style="margin:0">Sert uniquement à lire la météo (Open-Meteo).</p>`);
  setTimeout(() => document.getElementById("city-q")?.focus(), 50);
}

function sheetCopy() {
  const day = S.day ?? todayIdx();
  openSheet(`Copier ${DAYS[day].toLowerCase()} vers…`, `<div class="list">${DAYS.map((d, i) => i === day ? "" : `<label class="item"><span style="flex:1">${d}</span><input type="checkbox" class="copy-day" value="${i}" style="width:22px;height:22px;accent-color:var(--accent)"></label>`).join("")}</div>`,
    `<div class="actions"><button class="pill" data-act="close">Annuler</button><button class="pill primary" data-act="copy-go">Copier</button></div>`);
}

// -------------------------------------------------------------- actions
document.addEventListener("click", async (e) => {
  const el = e.target.closest("[data-act],[data-step]");
  if (!el) return;
  if (el.dataset.step) {
    const inp = document.getElementById(el.dataset.step);
    const v = parseFloat(String(inp.value).replace(",", ".")) || 0;
    const step = parseFloat(el.dataset.d);
    inp.value = (Math.round((v + step) * 10) / 10).toFixed(1).replace(".", ",");
    if (el.dataset.step === "ab-days") { inp.value = Math.max(1, Math.min(60, Math.round(v + step))); updateAbsenceSummary(); }
    if (el.dataset.step.startsWith("dhw-")) inp.value = Math.max(30, Math.min(65, Math.round(v + step)));
    inp.style.width = `${inp.value.length + 0.1}ch`;
    return;
  }
  const a = el.dataset.act;
  const P = S.planning;
  const day = S.day ?? todayIdx();
  switch (a) {
    case "close": return closeSheet();
    case "refresh":
      await act(() => api("/api/refresh", { method: "POST" }), "Relecture demandée");
      return pollRefresh();
    case "dhw": return sheetDhw();
    case "dhw-night":
      el.parentElement.querySelectorAll("button").forEach((b) => b.setAttribute("aria-checked", b === el));
      return;
    case "dhw-save": {
      const body = { comfort: Math.round(val("dhw-comfort")), eco: Math.round(val("dhw-eco")),
        night: document.querySelector('#dhw-night [aria-checked="true"]')?.dataset.v || "comfort",
        from: document.getElementById("dhw-from").value || "23:00", to: document.getElementById("dhw-to").value || "06:00" };
      try {
        await api("/api/dhw", { method: "PUT", body });
        closeSheet();
        toast("Eau chaude enregistrée");
        return refresh();
      } catch (err) { return toast(err.message, true); }
    }
    case "season": return act(() => api("/api/season", { method: "PUT", body: { mode: el.dataset.v } }), "Saison enregistrée");
    case "winter":
      if (!confirm("Rallumer le chauffage ? Le réglage Été / hiver passe sur « Allumé ».")) return;
      return act(() => api("/api/season", { method: "PUT", body: { mode: "winter" } }), "Chauffage rallumé");
    case "resend": return act(() => api("/api/resend", { method: "POST" }), "Consigne renvoyée");
    case "reconnect": return act(() => api("/api/reconnect", { method: "POST" }), "Reconnexion en cours");
    case "back": S.pending = null; return act(() => api("/api/back-to-planning", { method: "POST" }), "Retour au planning");
    case "sp": return changeSetpoint(parseFloat(el.dataset.d));
    case "derog": return sheetDerog();
    case "dg-quick": document.getElementById("dg-time").value = el.dataset.t; return;
    case "dg-save": {
      const [h, m] = (document.getElementById("dg-time").value || "00:00").split(":").map(Number);
      const d = new Date(); d.setHours(h, m, 0, 0);
      if (d.getTime() <= Date.now() + 60e3) d.setDate(d.getDate() + 1);
      const until = Math.round(d.getTime() / 1000);
      closeSheet();
      return act(() => api("/api/setpoint", { method: "POST", body: { temp: parseFloat(el.dataset.temp), until } }), `Dérogation jusqu'à ${hm(until * 1000)}`);
    }
    case "boost":
      if (!confirm(S.status.dhw.boost ? "Arrêter le boost d'eau chaude ?" : "Lancer un boost d'eau chaude ?")) return;
      closeSheet();
      return act(() => api("/api/dhw/boost", { method: "POST", body: { on: !S.status.dhw.boost } }), "Demande envoyée");
    case "absence": return sheetAbsence();
    case "heating-on":
      return act(() => api("/api/heating/on", { method: "POST" }), "Demande envoyée");
    case "absence-stop":
      if (!confirm("Mettre fin à l'absence maintenant ?")) return;
      return act(() => api("/api/absence", { method: "DELETE" }), "Bon retour !");
    case "dhw-choice":
      el.parentElement.querySelectorAll("button").forEach((b) => b.setAttribute("aria-checked", b === el));
      return;
    case "absence-go": {
      const dhwOff = document.querySelector('[data-act="dhw-choice"][aria-checked="true"]')?.dataset.v === "1";
      const body = { days: Math.round(val("ab-days")), return_time: document.getElementById("ab-time").value, temp: val("ab-temp"), dhw_off: dhwOff };
      closeSheet();
      return act(() => api("/api/absence", { method: "POST", body }), "Bonnes vacances !");
    }
    case "cold": return sheetCold();
    case "cold-save": {
      const body = { enabled: document.getElementById("cold-on").checked, threshold: val("cold-th"), min_temp: val("cold-min"), advance_min: Math.round(val("cold-adv")) };
      closeSheet();
      await act(() => api("/api/cold", { method: "PUT", body }), "Enregistré");
      S.planning = await api("/api/planning");
      return render();
    }
    case "day": S.day = +el.dataset.i; return render();
    case "slot": return sheetSlot(+el.dataset.i);
    case "slot-preset":
      el.parentElement.querySelectorAll("button").forEach((b) => { const on = b === el; b.setAttribute("aria-checked", on); b.style.cssText = on ? "border:2px solid var(--accent);background:var(--accent-bg);font-weight:600" : ""; });
      document.getElementById("slot-preset").value = el.dataset.id;
      return;
    case "slot-save": {
      const i = +el.dataset.i;
      const week = structuredClone(P.week);
      const slots = week[String(day)];
      const slot = { start: document.getElementById("slot-time").value || "00:00", preset: document.getElementById("slot-preset").value };
      if (i >= 0) slots[i] = slot; else slots.push(slot);
      return savePlanning(P.presets, week);
    }
    case "slot-del": {
      if (!confirm(`Supprimer le créneau de ${el.dataset.start} ?`)) return;
      const week = structuredClone(P.week);
      week[String(day)].splice(+el.dataset.i, 1);
      return savePlanning(P.presets, week, "Créneau supprimé");
    }
    case "preset": return sheetPreset(el.dataset.id);
    case "pr-color":
      el.parentElement.querySelectorAll("button").forEach((b) => { b.style.border = b === el ? "3px solid var(--text)" : "none"; b.setAttribute("aria-checked", b === el); });
      document.getElementById("pr-color").value = el.dataset.c;
      return;
    case "pr-save": {
      const presets = structuredClone(P.presets);
      const name = document.getElementById("pr-name").value.trim() || "Consigne";
      const data = { name, temp: val("pr-temp"), color: document.getElementById("pr-color").value };
      if (el.dataset.id) Object.assign(presets.find((p) => p.id === el.dataset.id), data);
      else presets.push({ id: name.toLowerCase().normalize("NFD").replace(/[^a-z0-9]/g, "") + "-" + Date.now().toString(36).slice(-4), ...data });
      return savePlanning(presets, P.week, "Consigne enregistrée");
    }
    case "pr-del": {
      const used = Object.values(P.week).some((d) => d.some((s) => s.preset === el.dataset.id));
      if (used) return toast("Cette consigne est utilisée dans le planning", true);
      if (!confirm(`Supprimer la consigne « ${el.dataset.name} » ?`)) return;
      return savePlanning(P.presets.filter((p) => p.id !== el.dataset.id), P.week, "Consigne supprimée");
    }
    case "copy-day": return sheetCopy();
    case "copy-go": {
      const week = structuredClone(P.week);
      document.querySelectorAll(".copy-day:checked").forEach((c) => { week[c.value] = structuredClone(week[String(day)]); });
      return savePlanning(P.presets, week, "Journée copiée");
    }
    case "conso-mode": S.consoMode = el.dataset.m; return refresh();
    case "conso-day": return sheetConsoDay(el.dataset.d);
    case "tip": return sheetTip(el.dataset.id);
    case "tip-done": {
      const t = S.tips?.tips.find((x) => x.id === el.dataset.id);
      closeSheet();
      return act(() => api(`/api/tips/${encodeURIComponent(el.dataset.id)}/done`, { method: "POST", body: { title: t?.title } }), "Noté : l'effet sera mesuré dans quelques jours");
    }
    case "tip-hide": closeSheet(); return act(() => api(`/api/tips/${encodeURIComponent(el.dataset.id)}/hide`, { method: "POST" }), "Conseil masqué pour 30 jours");
    case "jfilter": S.jfilter = el.dataset.q; return refresh();
    case "export": {
      const blob = new Blob([JSON.stringify(await api("/api/journal?limit=1000"), null, 2)], { type: "application/json" });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `journal-chaudiere-${new Date().toISOString().slice(0, 10)}.json`;
      link.click();
      return;
    }
    case "policy": return saveSetting({ override_policy: el.dataset.v });
    case "geo":
      if (!navigator.geolocation) return toast("Géolocalisation indisponible", true);
      return navigator.geolocation.getCurrentPosition(
        async (pos) => {
          await act(() => api("/api/cold", { method: "PUT", body: { lat: +pos.coords.latitude.toFixed(3), lon: +pos.coords.longitude.toFixed(3) } }), "Position enregistrée");
          S.planning = await api("/api/planning");
          render();
        },
        (err) => {
          // Souvent bloquée par un en-tête Permissions-Policy du proxy : on propose la ville.
          toast(err.code === 1 ? "Position bloquée par le navigateur ou le proxy : choisis ta ville" : "Position indisponible : choisis ta ville", true);
          sheetCity();
        },
        { timeout: 10000 },
      );
    case "city": return sheetCity();
    case "city-search": {
      const q = document.getElementById("city-q").value.trim();
      if (q.length < 2) return;
      const box = document.getElementById("city-res");
      box.innerHTML = `<div class="small muted">Recherche…</div>`;
      try {
        const res = await api(`/api/geocode?q=${encodeURIComponent(q)}`);
        box.innerHTML = res.length ? res.map((g) => `<button class="item" style="width:100%;border:none;background:none;text-align:left" data-act="city-pick" data-lat="${g.lat}" data-lon="${g.lon}"><span style="flex:1">${esc(g.name)}</span><span class="small muted">${esc([g.admin, g.country].filter(Boolean).join(", "))}</span></button>`).join("") : `<div class="small muted">Aucune ville trouvée.</div>`;
      } catch (e2) { box.innerHTML = `<div class="small" style="color:var(--red-text)">${esc(e2.message)}</div>`; }
      return;
    }
    case "city-pick":
      closeSheet();
      await act(() => api("/api/cold", { method: "PUT", body: { lat: +el.dataset.lat, lon: +el.dataset.lon } }), "Position enregistrée");
      S.planning = await api("/api/planning");
      return render();
    case "push-on": return enablePush();
    case "push-test": return act(() => api("/api/push/test", { method: "POST" }), (r) => (r.sent ? "Notification envoyée" : "Aucun appareil abonné"));
  }
});

document.addEventListener("change", async (e) => {
  const el = e.target;
  if (el.dataset.set) {
    if (el.dataset.set === "live_mode" && el.checked && !confirm("Activer l'envoi réel ? Le serveur va écrire le programme et les consignes dans ta chaudière.")) {
      el.checked = false;
      return;
    }
    return saveSetting({ [el.dataset.set]: el.checked });
  }
  if (el.dataset.season) {
    const v = parseFloat(el.value.replace(",", "."));
    if (isNaN(v)) return toast("Valeur invalide", true);
    return act(() => api("/api/season", { method: "PUT", body: { [el.dataset.season]: v } }), "Enregistré");
  }
  if (el.dataset.num) {
    const v = parseFloat(el.value.replace(",", "."));
    if (isNaN(v)) return toast("Valeur invalide", true);
    return saveSetting({ [el.dataset.num]: v });
  }
  if (el.id === "ab-time" || el.id === "ab-days") updateAbsenceSummary();
  if (el.id === "slot-time") {
    const i = +document.querySelector('[data-act="slot-save"]').dataset.i;
    document.getElementById("slot-end").innerHTML = slotEndText(S.day ?? todayIdx(), i, el.value);
  }
});
document.addEventListener("input", (e) => {
  if (e.target.closest(".numwrap") && e.target.id) e.target.style.width = `${Math.max(1, e.target.value.length) + 0.1}ch`;
  if (e.target.id === "ab-days") updateAbsenceSummary();
});

async function pollRefresh() {
  for (let i = 0; i < 50; i++) {
    await new Promise((r) => setTimeout(r, 2000));
    await refresh();
    if (!S.status?.refresh?.running) return;
  }
}

async function saveSetting(body) {
  try {
    S.settings = await api("/api/settings", { method: "PUT", body });
    toast("Enregistré");
    refresh();
  } catch (err) {
    toast(err.message, true);
  }
}

// ------------------------------------------------------------ notifications
async function pushState() {
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) return (S.pushState = "unsupported");
  if (Notification.permission === "denied") return (S.pushState = "denied");
  const reg = await navigator.serviceWorker.ready;
  S.pushState = (await reg.pushManager.getSubscription()) ? "on" : "off";
}
async function enablePush() {
  try {
    if (!("PushManager" in window)) throw new Error("Notifications non supportées. Sur iPhone, installe d'abord l'appli sur l'écran d'accueil.");
    const perm = await Notification.requestPermission();
    if (perm !== "granted") throw new Error("Notifications refusées");
    const { key } = await api("/api/push/key");
    if (!key) throw new Error("Clés de notification absentes côté serveur");
    const reg = await navigator.serviceWorker.ready;
    const raw = atob(key.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (key.length % 4)) % 4));
    const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: Uint8Array.from(raw, (c) => c.charCodeAt(0)) });
    await api("/api/push/subscribe", { method: "POST", body: sub.toJSON() });
    S.pushState = "on";
    toast("Notifications activées");
    render();
  } catch (e) {
    toast(e.message, true);
  }
}

// ------------------------------------------------------------------ démarrage
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js", { scope: "/" }).then(() => pushState().then(render)).catch(() => {});
}
refresh();
setInterval(() => { if (document.visibilityState === "visible" && !document.getElementById("sheet")) refresh(); }, 15000);
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") refresh(); });
document.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.id === "city-q") document.querySelector('[data-act="city-search"]')?.click();
});
