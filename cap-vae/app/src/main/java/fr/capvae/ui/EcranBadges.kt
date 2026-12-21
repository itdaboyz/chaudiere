package fr.capvae.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import fr.capvae.AppViewModel
import fr.capvae.data.Etat
import fr.capvae.logic.Jeu

private fun iconeBadge(id: String): ImageVector = when (id) {
    "premier_pas" -> Icons.Outlined.DirectionsWalk
    "reguliere" -> Icons.Outlined.EventRepeat
    "projet" -> Icons.Outlined.Flag
    "serie3", "serie5", "serie10" -> Icons.Outlined.LocalFireDepartment
    "domaine" -> Icons.Outlined.MenuBook
    "dix_heures" -> Icons.Outlined.Schedule
    "leve_tot" -> Icons.Outlined.WbSunny
    "mi_parcours" -> Icons.Outlined.Contrast
    "complet" -> Icons.Outlined.TaskAlt
    "depose" -> Icons.Outlined.Send
    "diplomee" -> Icons.Outlined.School
    else -> Icons.Outlined.Star
}

@Composable
fun EcranBadges(vm: AppViewModel, etat: Etat) {
    val aujourdHui = vm.aujourdHui()
    val bilan = Jeu.bilanSemaineDerniere(etat, aujourdHui)
    val moment = Jeu.meilleurMoment(etat, aujourdHui)
    val badges = Jeu.badges(etat)
    var detail by remember { mutableStateOf<Jeu.Badge?>(null) }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Text("Badges et bilans", style = MaterialTheme.typography.headlineMedium)

        Column(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(Couleurs.vert).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text("BILAN DE LA SEMAINE DERNIÈRE", color = Couleurs.vertClair, fontWeight = FontWeight.Bold, fontSize = 12.sp)
            if (bilan == null) {
                Text("Ton premier bilan arrivera lundi prochain.", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 17.sp)
            } else {
                Text(
                    if (bilan.validee) "Semaine validée, ${bilan.faits} sur ${bilan.total}" else "${bilan.faits} objectifs sur ${bilan.total}",
                    color = Color.White, fontWeight = FontWeight.ExtraBold, fontSize = 19.sp,
                )
                Row(horizontalArrangement = Arrangement.spacedBy(20.dp)) {
                    Chiffre(formatMinutes(bilan.minutes), "écrites")
                    Chiffre("+${bilan.cadres}", if (bilan.cadres > 1) "exemples" else "exemple")
                    Chiffre("${Jeu.serie(etat, aujourdHui.minusWeeks(1))}", "sem. de série")
                }
                if (!bilan.validee) Text("Pas grave : chaque semaine est une nouvelle chance. Tu peux réduire tes objectifs si c'était trop.",
                    color = Color(0xFFD1FAE5), fontSize = 13.sp)
            }
            if (moment != null) Text("Ton meilleur moment pour écrire : $moment.", color = Color(0xFFD1FAE5), fontSize = 13.sp)
        }

        val jokers = Jeu.jokersDisponibles(etat)
        Row(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Couleurs.ambreFond).padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Icon(Icons.Outlined.Shield, null, tint = Couleurs.ambre, modifier = Modifier.size(30.dp))
            Column(Modifier.weight(1f)) {
                Text(if (jokers == 0) "Aucun joker en réserve" else pluriel(jokers, "joker") + if (jokers > 1) " disponibles" else " disponible",
                    fontWeight = FontWeight.Bold, color = Color(0xFF7C2D12), fontSize = 14.sp)
                Text("Une semaine de pause (garde, fêtes, fatigue) sans casser ta série. +1 joker toutes les 4 semaines validées.",
                    color = Couleurs.ambreFonce, fontSize = 12.sp)
            }
        }

        Row(verticalAlignment = Alignment.Bottom) {
            TitreSection("Badges", Modifier.weight(1f))
            Text("${badges.count { it.obtenu }} sur ${badges.size}", style = MaterialTheme.typography.labelSmall)
        }
        badges.chunked(3).forEach { ligne ->
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                ligne.forEach { b ->
                    Card(
                        onClick = { detail = b },
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(14.dp),
                        colors = CardDefaults.cardColors(containerColor = Color.White),
                    ) {
                        Column(Modifier.fillMaxWidth().padding(vertical = 12.dp, horizontal = 6.dp), horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Rond(iconeBadge(b.id), if (b.obtenu) Couleurs.vertFond else Color(0xFFEEF1EE), if (b.obtenu) Couleurs.vert else Color(0xFF8A948F))
                            Text(b.nom, fontSize = 12.sp, fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center,
                                color = if (b.obtenu) Couleurs.texte else Couleurs.texte2)
                        }
                    }
                }
                repeat(3 - ligne.size) { Spacer(Modifier.weight(1f)) }
            }
        }
    }
    detail?.let { b ->
        AlertDialog(
            onDismissRequest = { detail = null },
            confirmButton = { TextButton(onClick = { detail = null }) { Text("OK") } },
            icon = { Icon(iconeBadge(b.id), null) },
            title = { Text(b.nom) },
            text = { Text(b.description + if (b.obtenu) " : obtenu !" else ".") },
        )
    }
}

@Composable
private fun Chiffre(valeur: String, libelle: String) {
    Column {
        Text(valeur, color = Color.White, fontWeight = FontWeight.Bold, fontSize = 16.sp)
        Text(libelle, color = Color(0xFFD1FAE5), fontSize = 13.sp)
    }
}
