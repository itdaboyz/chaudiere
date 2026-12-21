package fr.capvae.ui

import android.text.format.DateUtils
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import fr.capvae.AppViewModel
import fr.capvae.data.Etat
import fr.capvae.logic.Jeu
import fr.capvae.model.Cadre
import fr.capvae.model.MAX_CARACTERES
import fr.capvae.model.Referentiel

const val MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

@Composable
fun EcranParcours(vm: AppViewModel, etat: Etat) {
    val aujourdHui = vm.aujourdHui()
    val choisir = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) vm.choisirDocument(uri, persistant = true)
    }
    var ouvert by remember { mutableStateOf<Int?>(null) }
    val applicables = Jeu.cadresApplicables(etat).size
    val rediges = Jeu.cadresRediges(etat).size
    val semainesRestantes = Jeu.semainesRestantes(etat, aujourdHui)

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("Mon parcours VAE", style = MaterialTheme.typography.headlineMedium)
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Carte(Modifier.weight(1f)) {
                Text("Exemples rédigés", style = MaterialTheme.typography.labelSmall)
                Text("${Jeu.pourcentage(etat)} %", fontSize = 26.sp, fontWeight = FontWeight.ExtraBold, color = Couleurs.vert)
                Text("$rediges sur $applicables", style = MaterialTheme.typography.labelSmall)
            }
            Carte(Modifier.weight(1f), fond = Couleurs.ambreFond) {
                Text("Dépôt visé", fontSize = 12.sp, color = Couleurs.ambreFonce)
                Text(
                    when {
                        semainesRestantes == null -> "À fixer"
                        semainesRestantes <= 0 -> "Cette sem."
                        else -> "$semainesRestantes sem."
                    },
                    fontSize = 26.sp, fontWeight = FontWeight.ExtraBold, color = Color(0xFF9A3412),
                )
                Text(
                    if (semainesRestantes == null) "dans les réglages" else "${pluriel(Jeu.rythmeConseille(etat, aujourdHui), "exemple")}/sem.",
                    fontSize = 12.sp, color = Couleurs.ambreFonce,
                )
            }
        }

        // Le livret Word
        Carte(Modifier.fillMaxWidth()) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Icon(Icons.Outlined.Description, null, tint = Couleurs.vert)
                Column(Modifier.weight(1f)) {
                    Text(etat.docNom ?: "Aucun livret choisi", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                    val derniere = etat.lectures.lastOrNull()
                    Text(
                        if (derniere == null) "Choisis ton livret 2 (modèle Word officiel)"
                        else "relu ${DateUtils.getRelativeTimeSpanString(derniere.date)} · ${derniere.reperes} cadres repérés",
                        style = MaterialTheme.typography.labelSmall,
                    )
                }
                if (etat.docNom != null) TextButton(onClick = { vm.relireDocument() }) { Text("Relire") }
            }
            TextButton(onClick = { choisir.launch(arrayOf(MIME_DOCX)) }, contentPadding = PaddingValues(0.dp)) {
                Text(if (etat.docNom == null) "Choisir le fichier" else "Choisir un autre fichier")
            }
            if (etat.docNom != null && etat.docUri == null) Text(
                "Fichier reçu par « Partager » : renvoie-le après tes modifications, ou choisis-le ici dans OneDrive ou Drive pour qu'il soit relu tout seul.",
                style = MaterialTheme.typography.labelSmall,
            )
        }

        Jeu.tropLong(etat).takeIf { it.isNotEmpty() }?.let { l ->
            Carte(Modifier.fillMaxWidth(), fond = Couleurs.rougeFond) {
                Text("Trop long (plus de $MAX_CARACTERES caractères)", fontWeight = FontWeight.Bold, color = Couleurs.rouge, fontSize = 14.sp)
                Text(l.joinToString { "${it.libelle} (${Jeu.etatCadre(etat, it.id).caracteres})" }, fontSize = 13.sp, color = Couleurs.rouge)
            }
        }

        Etape(fait = true, titre = "Recevabilité (livret 1)", sous = "Acceptée", ligne = true)
        LigneCadre(vm, etat, Referentiel.projet, ligne = true)

        Referentiel.domaines.forEach { d ->
            val cadres = Referentiel.cadresDuDomaine(d.numero)
            val appl = cadres.filter { !Jeu.etatCadre(etat, it.id).nonConcerne }
            val faits = appl.count { Jeu.estRedige(Jeu.etatCadre(etat, it.id)) }
            val fini = appl.isNotEmpty() && faits == appl.size
            val enCours = !fini && appl.any { Jeu.etatCadre(etat, it.id).caracteres > 0 }
            Etape(
                fait = fini, enCours = enCours, ligne = true,
                titre = "Domaine ${d.numero} · ${d.court}",
                sous = "$faits ${if (faits > 1) "exemples" else "exemple"} sur ${appl.size}",
                progression = if (enCours) faits.toFloat() / appl.size.coerceAtLeast(1) else null,
                onClick = { ouvert = if (ouvert == d.numero) null else d.numero },
            ) {
                if (ouvert == d.numero) {
                    Spacer(Modifier.height(8.dp))
                    Referentiel.competences.filter { it.domaine == d.numero }.forEach { c ->
                        val nc = Referentiel.cadres.filter { it.competence == c }.all { Jeu.etatCadre(etat, it.id).nonConcerne }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("${c.code} · ${c.titre}", Modifier.weight(1f), fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = nc, onCheckedChange = { vm.basculerNonConcerne(c.code) })
                            Text("Non exercée (« Non » dans le livret)", fontSize = 12.sp, color = Couleurs.texte2)
                        }
                        if (!nc) Referentiel.cadres.filter { it.competence == c }.forEach { cadre -> LigneCadre(vm, etat, cadre, ligne = false) }
                        Spacer(Modifier.height(6.dp))
                    }
                }
            }
        }

        Etape(fait = "pieces" in etat.jalons, titre = "Pièces justificatives numérotées", ligne = true, onClick = { vm.basculerJalon("pieces") })
        Etape(fait = "relu" in etat.jalons, titre = "Relecture avec l'accompagnateur", ligne = true, onClick = { vm.basculerJalon("relu") })
        Etape(
            fait = "depose" in etat.jalons, drapeau = true, ligne = true,
            titre = "Dépôt du livret 2", sous = etat.dateDepot?.let { "Objectif : ${it.split("-").reversed().joinToString("/")}" } ?: "Date dans le courrier de recevabilité",
            onClick = { vm.basculerJalon("depose") },
        )
        Etape(fait = "jury" in etat.jalons, titre = "Entretien avec le jury", sous = "45 min max · AFGSU 2 valide ce jour-là", ligne = true, onClick = { vm.basculerJalon("jury") })
        Etape(fait = "diplomee" in etat.jalons, drapeau = "diplomee" !in etat.jalons, titre = "Diplôme obtenu", ligne = false, onClick = { vm.basculerJalon("diplomee") })
        Text("Touche une étape pour la cocher.", style = MaterialTheme.typography.labelSmall)
    }
}

@Composable
private fun LigneCadre(vm: AppViewModel, etat: Etat, cadre: Cadre, ligne: Boolean) {
    val e = Jeu.etatCadre(etat, cadre.id)
    val redige = Jeu.estRedige(e)
    if (cadre.competence == null) {
        Etape(
            fait = redige, enCours = !redige && e.caracteres > 0, ligne = ligne,
            titre = "Projet professionnel",
            sous = "${e.caracteres} / $MAX_CARACTERES caractères" + if (e.redigeManuel) " · marqué rédigé" else "",
            progression = if (!redige && e.caracteres > 0) Jeu.progressionCadre(etat, cadre.id) else null,
            onClick = { vm.basculerRedige(cadre.id) },
        )
        return
    }
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).clickable { vm.basculerRedige(cadre.id) }.padding(vertical = 6.dp, horizontal = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        if (redige) Icon(Icons.Filled.CheckCircle, "Rédigé", tint = Couleurs.vert, modifier = Modifier.size(20.dp))
        else Icon(Icons.Outlined.Circle, null, tint = Couleurs.texte2, modifier = Modifier.size(20.dp))
        Column(Modifier.weight(1f)) {
            Text(if (cadre.competence.nbExemples == 1) "Exemple" else "Exemple ${cadre.numero}", fontSize = 13.sp)
            Barre(Jeu.progressionCadre(etat, cadre.id), hauteur = 4.dp)
        }
        Text(
            "${e.caracteres}/$MAX_CARACTERES",
            fontSize = 12.sp,
            color = if (e.caracteres > MAX_CARACTERES) Couleurs.rouge else Couleurs.texte2,
        )
    }
}

@Composable
fun Etape(
    fait: Boolean,
    titre: String,
    sous: String? = null,
    enCours: Boolean = false,
    drapeau: Boolean = false,
    ligne: Boolean,
    progression: Float? = null,
    onClick: (() -> Unit)? = null,
    contenu: @Composable ColumnScope.() -> Unit = {},
) {
    Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxHeight()) {
            when {
                fait -> Icon(Icons.Filled.CheckCircle, "Fait", tint = Couleurs.vert, modifier = Modifier.size(28.dp))
                drapeau -> Box(Modifier.size(28.dp).clip(CircleShape).background(Couleurs.ambreFond).border(2.dp, Couleurs.ambre, CircleShape), contentAlignment = Alignment.Center) {
                    Icon(Icons.Outlined.Flag, null, tint = Couleurs.ambre, modifier = Modifier.size(16.dp))
                }
                enCours -> Box(Modifier.size(28.dp).clip(CircleShape).background(Color.White).border(2.dp, Couleurs.vertMoyen, CircleShape), contentAlignment = Alignment.Center) {
                    Box(Modifier.size(10.dp).clip(CircleShape).background(Couleurs.vertMoyen))
                }
                else -> Box(Modifier.size(28.dp).clip(CircleShape).background(Color.White).border(2.dp, Color(0xFFAEB8B2), CircleShape))
            }
            if (ligne) Box(Modifier.width(2.dp).weight(1f).background(if (fait) Couleurs.vert else Color(0xFFD5DBD7)))
        }
        val m = Modifier.weight(1f).padding(bottom = 10.dp)
        Column(
            if (enCours) m.clip(RoundedCornerShape(14.dp)).background(Color.White).border(2.dp, Couleurs.vertClair, RoundedCornerShape(14.dp))
                .then(if (onClick != null) Modifier.clickable { onClick() } else Modifier).padding(horizontal = 12.dp, vertical = 10.dp)
            else m.then(if (onClick != null) Modifier.clickable { onClick() } else Modifier).padding(top = 3.dp),
        ) {
            Text(titre, fontWeight = FontWeight.Bold, fontSize = 14.sp, color = if (fait || enCours) Couleurs.texte else Couleurs.texte2)
            if (sous != null) Text(sous, style = MaterialTheme.typography.labelSmall)
            if (progression != null) {
                Spacer(Modifier.height(6.dp))
                Barre(progression)
            }
            contenu()
        }
    }
}
