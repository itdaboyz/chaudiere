# Chaudière

Webapp perso pour piloter une chaudière Atlantic Naema 2 Duo via l'API cloud Cozytouch (Overkiz), à la place de l'appli Cozytouch.

- Plusieurs consignes nommées et un planning par jour, sans dérogation : le thermostat reste en mode programme.
  Le serveur cale le programme horaire n°1 de la chaudière (3 plages confort par jour au maximum) et réécrit les températures confort et éco à chaque créneau.
- « Je pars » : absence gérée par la chaudière elle-même, relance du chauffage avant le retour.
- Adaptation au froid (météo Open-Meteo), changements faits au thermostat détectés et respectés.
- Consommation de gaz et coût, diagnostic, journal de toutes les commandes, notifications push.

Un seul conteneur : FastAPI + pyoverkiz + SQLite, interface PWA sans étape de build.

## Installation

1. Cloner le dépôt à côté du `docker-compose.yml` :
   ```sh
   git clone https://github.com/itdaboyz/chaudiere.git
   ```
2. Ajouter le bloc de `docker-compose.example.yml` dans la section `services:`.
3. Ajouter au `.env` du compose :
   ```sh
   COZY_USER=adresse@exemple.fr
   COZY_PASS=motdepasse
   CHAUDIERE_VAPID_SUBJECT=mailto:vous@exemple.fr
   ```
4. Lancer :
   ```sh
   docker compose up -d --build chaudiere
   docker logs -f chaudiere
   ```
5. Ouvrir `https://chaudiere.<domaine>` (derrière Authelia), puis « Ajouter à l'écran d'accueil » pour l'installer comme une appli.

Les données (base SQLite, clé des notifications) sont dans `$USERDIR/chaudiere`.

## Simulation d'abord

Par défaut (`DRY_RUN=true`) rien n'est envoyé à la chaudière : chaque commande est seulement notée dans le journal avec la mention « Simulation ».
Laisser tourner un jour ou deux et vérifier dans Diagnostic > Journal que les commandes prévues sont les bonnes.

Pour passer en envoi réel : Réglages > « Envoi réel à la chaudière ».
L'interrupteur l'emporte sur `DRY_RUN` et se recoupe à tout moment.

## Mise à jour

```sh
cd chaudiere && git pull && cd .. && docker compose up -d --build chaudiere
```

## Développement

```sh
python -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
FAKE_BOILER=1 DATA_DIR=./data .venv/bin/uvicorn app.main:app --reload
.venv/bin/pytest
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
