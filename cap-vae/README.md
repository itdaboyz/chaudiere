# Cap VAE

Appli Android pour se motiver à écrire le livret 2 (dossier de validation) de la VAE du
**diplôme d'État de préparateur en pharmacie hospitalière** (arrêté du 31 juillet 2024).
Gratuite, sans compte ni serveur : toutes les données restent sur le téléphone.

## Ce qu'elle fait

- **Objectifs de la semaine** proposés selon ce qui reste à écrire et la date de dépôt visée
  (avec 2 semaines gardées pour la relecture), ajustables : séances d'écriture, exemples à rédiger,
  idées de situations à noter, relecture, défi bonus.
- **Séances d'écriture** minutées (25 min, sprint de 10 min ou libre), avec une question pour démarrer
  propre à chaque compétence et le plan conseillé par le livret (objectifs, ressources et méthodes, contraintes, résultats…).
- **Lecture du livret Word** : l'appli relit le modèle officiel (.docx) rempli, repère le projet et les
  23 cadres « Exemple » des 13 compétences, et compte les caractères de chacun (limite de 1 500).
  Le fichier se choisit dans le téléphone (OneDrive, Drive, stockage) ou s'envoie par « Partager ».
- **Parcours** : 5 domaines, 13 compétences, compétences non exercées à exclure, étapes jusqu'au jury.
- **Gamification** : XP et niveaux, série de semaines validées, jokers (1 de plus toutes les 4 semaines validées),
  badges, bilan de la semaine passée et meilleur moment pour écrire.
- **Rappels** : au plus 3 par semaine (lundi, jeudi soir en cas de retard, dimanche si la semaine n'est pas validée).
- **Mises à jour** depuis les versions publiées sur GitHub (tags `cap-vae-vX.Y.Z`) : l'appli propose la
  nouvelle version et l'installe après confirmation d'Android.

## Installer

Télécharger l'APK de la dernière version « Cap VAE » dans les *Releases* du dépôt et l'ouvrir sur le téléphone
(autoriser l'installation depuis le navigateur ou le gestionnaire de fichiers). Les versions suivantes se
proposent dans l'appli.

## Publier une version

1. Augmenter le numéro dans `cap-vae/VERSION`.
2. Fusionner sur `main` : le workflow *Appli Cap VAE* lance les tests, construit l'APK signé et crée la version.

La signature utilise deux secrets du dépôt : `CAP_VAE_KEYSTORE_B64` (keystore PKCS12 en base64, alias `capvae`)
et `CAP_VAE_KEYSTORE_PASSWORD`. Toujours garder la même clé, sinon Android refuse la mise à jour.

## Développer

```
cd cap-vae
./gradlew testDebugUnitTest assembleDebug
# Aperçus des écrans (Robolectric) dans app/build/apercus :
./gradlew testDebugUnitTest -Papercus -Proborazzi.test.record=true --tests '*ApercuTest*'
```

Kotlin, Jetpack Compose (Material 3), kotlinx.serialization, WorkManager. Android 8 minimum.
