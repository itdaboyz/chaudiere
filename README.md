# Chaudière

Webapp auto-hébergée pour piloter une chaudière Atlantic Naema 2 Duo via l'API cloud Cozytouch (Overkiz), à la place de l'appli Cozytouch.
Un serveur FastAPI tourne en continu (planning, relectures, alertes) et sert une interface PWA installable sur le téléphone.

## Fonctionnalités

**Chauffage**
- Plusieurs consignes nommées et un planning par jour, sans dérogation : le thermostat reste en mode programme.
  Le serveur cale le programme horaire n°1 de la chaudière (3 plages confort par jour au maximum) et réécrit les températures confort et éco à chaque créneau.
- Boutons + et − de l'accueil : dérogation de la chaudière (visible au thermostat), par défaut jusqu'au prochain créneau ou pendant 2 h (réglage « Dérogation »). La pastille « dérogation jusqu'à … » ouvre « Jusqu'à quand ? » : heure de fin au choix (raccourcis créneau, +1 h, +2 h, +4 h ; 24 h au plus) ; une dérogation faite au thermostat ou dans Cozytouch est repérée (interrupteur ou profil « derogation ») et affichée en violet.
  Les formats non documentés (`setTimeProgramById`, dates d'absence) sont détectés automatiquement puis mémorisés : le cloud refuse un mauvais format avant tout effet sur la chaudière.
- Changements faits au thermostat détectés et respectés selon le même réglage, avec bouton « Revenir au planning ».
- Adaptation au froid selon la météo en ligne (Open-Meteo), sans sonde extérieure ; position prise dans l'adresse de l'installation du compte Cozytouch (choix d'une ville à la main seulement si elle est introuvable).
- Saison Hiver / Été / Auto : en été le chauffage est coupé et l'eau chaude conservée ; en auto, bascule sur la moyenne des températures extérieures des 3 derniers jours.
- Filet de sécurité en hiver : si la zone passe en mode « stop » (« chauffage coupé » dans Cozytouch) ou reste éteinte alors que la pièce est sous la consigne, le serveur la remet sur le programme, avec une limite de fréquence.

**Absence et eau chaude**
- « Je pars » : absence gérée par la chaudière elle-même (départ immédiat ou programmé, durée en jours), relance du chauffage avant le retour, eau chaude coupée en option.
- Eau chaude : cibles confort et éco, éco ou coupée la nuit, boost.

**Suivi**
- Accueil : température de la pièce colorée selon l'écart à la consigne (ardoise en dessous, sarcelle à la consigne) sur un fond pastel qui suit le même écart, petite flamme animée quand ça chauffe. À chaque relecture les chiffres roulent vers la nouvelle valeur et l'écart s'affiche un instant ; la consigne glisse au +/− et un halo confirme l'envoi. Animations coupées si le téléphone demande moins d'animations.
- Couleurs : sarcelle = chauffage et appli, bleu = eau chaude, ardoise = éco et froid, violet = thermostat, rouge = défaut, ambre = avertissement.
- Consommation de gaz (chauffage, eau chaude) et coût selon le prix du kWh : jour par jour avec la température extérieure, détail heure par heure de chaque journée, semaine contre semaine ramenée au froid (degrés-jours), vue par mois.
- Pistes d'économie calculées sur les relevés, à froid égal : demi-degré de confort en moins, surcoût du week-end (profil horaire comparé à la semaine), cycles courts du brûleur, éco plus tôt le soir et relance du matin (d'après la sonde d'ambiance) ; chacune chiffrée en €/mois et masquable 30 jours. Après un changement de planning ou un conseil appliqué, l'effet réel est mesuré (chauffage par degré-jour avant/après).
- Eau de chauffage (lecture seule de l'API Atlantic « Magellan », celle de l'appli Cozytouch actuelle) : températures de départ, de retour et du corps de chauffe, consigne de départ demandée, consigne d'ambiance appliquée, démarrages du brûleur, signaux de flamme trop faible, libellé Atlantic des codes défaut. Atlantic ne rafraîchit ces valeurs qu'environ toutes les 30 min.
- Alerte cycles courts : démarrages du brûleur en chauffage par heure, en moyenne sur 24 h, au-delà d'un seuil réglable.
- Diagnostic : fiche chaudière, connexion de la box, relecture forcée des états, journal de toutes les commandes et de chaque passage on/off de la zone.
- Défaut chaudière affiché en rouge en tête de l'accueil dès qu'il apparaît (code Overkiz, ou code Magellan si Overkiz dit 0), avec le libellé Atlantic et quoi faire.
- Notifications push (Web Push) : défaut chaudière (seulement s'il dure 5 min, notification « résolu » quand il disparaît, alerte « intermittent » s'il va et vient), box déconnectée, commande refusée, pièce trop froide, changement au thermostat, cycles courts du brûleur. Chaque alerte se coupe dans Réglages.

## Architecture

Un seul conteneur : FastAPI + [pyoverkiz](https://github.com/iMicknl/python-overkiz-api) + SQLite, interface PWA en JavaScript sans étape de build.

```
app/
  main.py        API HTTP, en-têtes de sécurité, anti-CSRF
  controller.py  boucles de fond : planning, saison, eau chaude, absence, météo, relevés
  planner.py     planning, consignes, conversion vers le programme horaire de la chaudière
  magellan.py    lecture seule de l'API Magellan (eau de chauffage, brûleur, libellés des défauts)
  boiler.py      état de la chaudière, envoi des commandes, mode simulation
  backend.py     accès au cloud Overkiz, réel ou faux client rejouant un inventaire
  notify.py      Web Push (clés VAPID générées au premier démarrage)
  db.py          SQLite : réglages, journal, relevés
  static/        PWA (index.html, app.js, sw.js, manifeste, icônes)
```

## Installation

L'image est construite et testée par GitHub Actions à chaque push sur `main`, puis publiée sur `ghcr.io/itdaboyz/chaudiere:latest` (amd64 et arm64). Elle est publique et ne contient aucun secret.

L'exemple suppose un docker compose derrière Traefik v2 avec Authelia ; l'appli n'a pas d'authentification propre et ne doit pas être exposée sans un proxy qui en pose une.

1. Ajouter le bloc de [`docker-compose.example.yml`](docker-compose.example.yml) dans la section `services:` et adapter le réseau, le middleware Authelia et le nom d'hôte.
2. Ajouter au `.env` du compose (voir [`.env.example`](.env.example)) :
   ```sh
   COZY_USER=adresse@exemple.fr
   COZY_PASS=motdepasse
   CHAUDIERE_VAPID_SUBJECT=mailto:vous@exemple.fr
   ```
3. Lancer :
   ```sh
   docker compose pull chaudiere && docker compose up -d chaudiere
   docker logs -f chaudiere
   ```
4. Ouvrir `https://chaudiere.<domaine>`, puis « Installer l'application » dans le menu de Chrome.

Le routeur `chaudiere-pwa-rtr` du compose laisse passer sans Authelia le manifeste et les icônes, rien d'autre :
le serveur de Google qui fabrique l'appli Android (WebAPK) doit pouvoir les télécharger. Sans lui, Chrome installe un simple
raccourci (icône dans un carré, floue au lancement).

Les données (base SQLite, clés des notifications) sont dans le volume monté sur `/data`.

Au premier démarrage, le planning est repris du programme horaire n°1 de la chaudière (réglage `week` en base). Le code ne contient qu'un planning générique de secours.

## Simulation d'abord

Par défaut (`DRY_RUN=true`) rien n'est envoyé à la chaudière : chaque commande est seulement notée dans le journal avec la mention « Simulation ».
Laisser tourner un jour ou deux et vérifier dans Diagnostic > Journal que les commandes prévues sont les bonnes.

Pour passer en envoi réel : Réglages > « Envoi réel à la chaudière ».
L'interrupteur l'emporte sur `DRY_RUN` et se recoupe à tout moment.

## Mise à jour

```sh
docker compose pull chaudiere && docker compose up -d chaudiere
```

Dependabot propose chaque semaine les mises à jour des dépendances Python, de l'image de base et des actions GitHub.

## Sécurité

- Authentification déléguée au proxy (Authelia) ; l'utilisateur est lu dans l'en-tête `Remote-User`.
- Toute écriture (POST, PUT, PATCH, DELETE) venant d'un autre site est refusée (`Sec-Fetch-Site`, ou `Origin` comparé à `Host`) et journalisée.
- En-têtes : Content-Security-Policy (`script-src 'self'`), `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`.
- Entrées validées : couleur des consignes au format `#RRGGBB`, noms et identifiants bornés, consigne d'absence entre 5 et 20 °C, abonnements push en `https://` uniquement.
- Le conteneur tourne sous un utilisateur non root, avec `no-new-privileges`.

## Développement

```sh
python -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
FAKE_BOILER=1 DATA_DIR=./data .venv/bin/uvicorn app.main:app --reload
.venv/bin/python -m pytest
```

`FAKE_BOILER=1` rejoue un inventaire d'exemple (`app/fixtures/inventaire.json`) sans compte Cozytouch.

## Variables

| Variable | Défaut | Rôle |
|---|---|---|
| `COZY_USER`, `COZY_PASS` | | compte Cozytouch |
| `DRY_RUN` | `true` | simulation tant que l'envoi réel n'est pas activé dans Réglages |
| `DATA_DIR` | `/data` | base et clés |
| `USER_HEADER` | `Remote-User` | en-tête de l'utilisateur posé par le proxy d'authentification |
| `VAPID_SUBJECT` | `mailto:chaudiere@example.org` | contact exigé par les services de push |
| `EVENT_POLL_SECONDS` | `5` | intervalle de lecture des événements Overkiz |
| `MAGELLAN` | `true` | lecture de l'API Magellan avec le même compte (`false` pour la couper) |
| `FAKE_BOILER` | `false` | faux client pour le développement |
| `TZ` | | fuseau horaire du planning |

## Points à vérifier en réel

Le format des dates de début et de fin d'absence n'est pas documenté par Atlantic : il est détecté au premier envoi réel et n'a pas encore été confirmé sur une vraie absence.

Si la chaudière refuse une commande, le journal affiche l'erreur et une notification est envoyée.
