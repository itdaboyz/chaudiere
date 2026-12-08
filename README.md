# Chaudière

Webapp perso pour piloter une chaudière Atlantic Naema 2 Duo via l'API cloud Cozytouch (Overkiz), à la place de l'appli Cozytouch.

- Plusieurs consignes nommées et un planning par jour, sans dérogation : le thermostat reste en mode programme.
  Le serveur cale le programme horaire n°1 de la chaudière (3 plages confort par jour au maximum) et réécrit les températures confort et éco à chaque créneau.
- « Je pars » : absence gérée par la chaudière elle-même, relance du chauffage avant le retour.
- Adaptation au froid (météo Open-Meteo), changements faits au thermostat détectés et respectés.
- Consommation de gaz et coût, diagnostic, journal de toutes les commandes, notifications push.

Un seul conteneur : FastAPI + pyoverkiz + SQLite, interface PWA sans étape de build.

## Installation

L'image est construite par GitHub Actions à chaque push sur main et publiée sur `ghcr.io/itdaboyz/chaudiere` (amd64 et arm64).

1. Le dépôt est privé, donc l'image aussi : se connecter une fois au registre avec un jeton GitHub (classic) ayant le droit `read:packages` :
   ```sh
   echo <jeton> | docker login ghcr.io -u itdaboyz --password-stdin
   ```
   (Ou rendre le paquet public dans GitHub > Packages > chaudiere > Package settings : l'image ne contient aucun secret.)
2. Ajouter le bloc de `docker-compose.example.yml` dans la section `services:`.
3. Ajouter au `.env` du compose :
   ```sh
   COZY_USER=adresse@exemple.fr
   COZY_PASS=motdepasse
   CHAUDIERE_VAPID_SUBJECT=mailto:vous@exemple.fr
   ```
4. Lancer :
   ```sh
   docker compose pull chaudiere && docker compose up -d chaudiere
   docker logs -f chaudiere
   ```
5. Ouvrir `https://chaudiere.<domaine>` (derrière Authelia), puis « Installer l'application » dans le menu de Chrome.

Le routeur `chaudiere-pwa-rtr` du compose laisse passer sans Authelia le manifeste et les icônes (rien d'autre) :
le serveur de Google qui fabrique l'appli Android doit pouvoir les télécharger. Sans lui, Chrome installe un simple
raccourci (icône dans un carré, floue au lancement).

Les données (base SQLite, clé des notifications) sont dans `$USERDIR/chaudiere`.

Au premier démarrage, le planning et la référence de la carte « Économies » sont repris du programme horaire n°1
de la chaudière (réglages `week` et `baseline_week` en base). Le code ne contient qu'un planning générique de secours.

## Simulation d'abord

Par défaut (`DRY_RUN=true`) rien n'est envoyé à la chaudière : chaque commande est seulement notée dans le journal avec la mention « Simulation ».
Laisser tourner un jour ou deux et vérifier dans Diagnostic > Journal que les commandes prévues sont les bonnes.

Pour passer en envoi réel : Réglages > « Envoi réel à la chaudière ».
L'interrupteur l'emporte sur `DRY_RUN` et se recoupe à tout moment.

## Mise à jour

```sh
docker compose pull chaudiere && docker compose up -d chaudiere
```

## Développement

```sh
python -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
FAKE_BOILER=1 DATA_DIR=./data .venv/bin/uvicorn app.main:app --reload
.venv/bin/python -m pytest
```

`FAKE_BOILER=1` rejoue un inventaire réel (`app/fixtures/inventaire.json`) sans compte Cozytouch.

## Variables

| Variable | Défaut | Rôle |
|---|---|---|
| `COZY_USER`, `COZY_PASS` | | compte Cozytouch |
| `DRY_RUN` | `true` | simulation tant que l'envoi réel n'est pas activé dans Réglages |
| `DATA_DIR` | `/data` | base et clés |
| `USER_HEADER` | `Remote-User` | en-tête de l'utilisateur posé par Authelia |
| `VAPID_SUBJECT` | `mailto:chaudiere@example.org` | contact exigé par les services de push |
| `TZ` | | fuseau horaire du planning |

## Points à vérifier en réel

Ces formats ne sont pas documentés par Atlantic : ils sont déduits des états lus et protégés par la simulation.

- `setTimeProgramById` (programme horaire de la chaudière).
- Dates de début et de fin de l'absence.

Si la chaudière refuse une commande, le journal affiche l'erreur et une notification est envoyée.
