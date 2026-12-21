package fr.capvae.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import fr.capvae.AppViewModel
import fr.capvae.data.Etat
import fr.capvae.logic.Jeu
import fr.capvae.model.Referentiel
import java.time.Instant
import java.time.LocalDate
import java.time.YearMonth
import java.time.format.DateTimeFormatter
import java.time.format.TextStyle
import java.util.Locale

private val niveaux = listOf(Color(0xFFE8ECE8), Color(0xFFA7F3D0), Color(0xFF34D399), Color(0xFF047857))

@Composable
fun EcranHistorique(vm: AppViewModel, etat: Etat) {
    val aujourdHui = vm.aujourdHui()
    var mois by remember { mutableStateOf(YearMonth.from(aujourdHui)) }
    val minutesParJour = etat.seances.groupBy { Jeu.jour(it.debut) }.mapValues { e -> e.value.sumOf { it.minutes } }
    val notesParJour = etat.notes.groupBy { Jeu.jour(it.date) }.mapValues { it.value.size }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Text("Historique", style = MaterialTheme.typography.headlineMedium)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Stat(formatMinutes(etat.seances.sumOf { it.minutes }), "d'écriture", Modifier.weight(1f))
            Stat("${etat.seances.size}", "séances", Modifier.weight(1f))
            Stat("${Jeu.cadresRediges(etat).size}", "exemples", Modifier.weight(1f))
        }

        // Calendrier du mois
        Carte(Modifier.fillMaxWidth()) {
            val joursActifs = (1..mois.lengthOfMonth()).count { d ->
                val j = mois.atDay(d); (minutesParJour[j] ?: 0) > 0 || (notesParJour[j] ?: 0) > 0
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = { mois = mois.minusMonths(1) }) { Icon(Icons.Outlined.ChevronLeft, "Mois précédent") }
                Text(
                    mois.month.getDisplayName(TextStyle.FULL_STANDALONE, Locale.FRENCH).replaceFirstChar { it.uppercase() } + " ${mois.year}",
                    Modifier.weight(1f), fontWeight = FontWeight.Bold,
                )
                Text(pluriel(joursActifs, "jour actif").replace("jour actifs", "jours actifs"), style = MaterialTheme.typography.labelSmall)
                IconButton(onClick = { mois = mois.plusMonths(1) }, enabled = mois < YearMonth.from(aujourdHui)) {
                    Icon(Icons.Outlined.ChevronRight, "Mois suivant")
                }
            }
            Row(Modifier.fillMaxWidth()) {
                listOf("L", "M", "M", "J", "V", "S", "D").forEach {
                    Text(it, Modifier.weight(1f), textAlign = TextAlign.Center, style = MaterialTheme.typography.labelSmall)
                }
            }
            val decalage = mois.atDay(1).dayOfWeek.value - 1
            val cases = List(decalage) { null } + (1..mois.lengthOfMonth()).map { mois.atDay(it) }
            cases.chunked(7).forEach { semaine ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                    (0 until 7).forEach { i ->
                        val j = semaine.getOrNull(i)
                        Box(Modifier.weight(1f).height(32.dp), contentAlignment = Alignment.Center) {
                            if (j != null) {
                                val min = minutesParJour[j] ?: 0
                                val niv = when { min >= 45 -> 3; min >= 20 -> 2; min > 0 || (notesParJour[j] ?: 0) > 0 -> 1; else -> 0 }
                                val futur = j > aujourdHui
                                Box(
                                    Modifier.fillMaxSize().clip(RoundedCornerShape(8.dp))
                                        .background(if (futur) Color.Transparent else niveaux[niv])
                                        .then(if (j == aujourdHui) Modifier.border(2.dp, Couleurs.texte, RoundedCornerShape(8.dp)) else Modifier),
                                    contentAlignment = Alignment.Center,
                                ) {
                                    Text("${j.dayOfMonth}", fontSize = 11.sp, fontWeight = FontWeight.SemiBold,
                                        color = if (niv == 3) Color.White else if (futur) Color(0xFF8A948F) else Couleurs.texte)
                                }
                            }
                        }
                    }
                }
                Spacer(Modifier.height(5.dp))
            }
        }

        // Minutes par semaine (8 dernières)
        Carte(Modifier.fillMaxWidth()) {
            val lundis = (7 downTo 0).map { Jeu.lundi(aujourdHui).minusWeeks(it.toLong()) }
            val valeurs = lundis.map { l ->
                etat.seances.filter { Jeu.lundi(Jeu.jour(it.debut)) == l }.sumOf { it.minutes }
            }
            val max = (valeurs.maxOrNull() ?: 0).coerceAtLeast(30)
            val moyenne = valeurs.dropLast(1).filter { it > 0 }.takeIf { it.isNotEmpty() }?.average()?.toInt()
            Row {
                Text("Minutes par semaine", Modifier.weight(1f), fontWeight = FontWeight.Bold)
                if (moyenne != null) Text("moy. $moyenne min", style = MaterialTheme.typography.labelSmall)
            }
            Row(Modifier.fillMaxWidth().height(110.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.Bottom) {
                lundis.forEachIndexed { i, l ->
                    Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        if (valeurs[i] > 0) Text("${valeurs[i]}", fontSize = 9.sp, color = Couleurs.texte2)
                        Box(
                            Modifier.fillMaxWidth().height((70f * valeurs[i] / max).dp.coerceAtLeast(3.dp))
                                .clip(RoundedCornerShape(topStart = 6.dp, topEnd = 6.dp, bottomStart = 2.dp, bottomEnd = 2.dp))
                                .background(if (i == lundis.lastIndex) Couleurs.ambre else if (valeurs[i] > 0) Couleurs.vertMoyen else Couleurs.trait)
                        )
                        Text(l.format(DateTimeFormatter.ofPattern("d/M")), fontSize = 10.sp, color = Couleurs.texte2)
                    }
                }
            }
        }

        // Journal
        Carte(Modifier.fillMaxWidth()) {
            Text("Journal", fontWeight = FontWeight.Bold)
            data class Ligne(val date: Long, val titre: String, val sous: String, val ressenti: String?, val noteId: Long?)
            val lignes = (etat.seances.map { s ->
                Ligne(s.debut, formatMinutes(s.minutes) + " d'écriture",
                    s.cadreId?.let { Referentiel.cadre(it)?.libelle } ?: "Écriture libre", s.ressenti, null)
            } + etat.notes.map { n ->
                Ligne(n.date, "Idée notée" + (n.competence?.let { " · $it" } ?: ""), n.texte, null, n.id)
            }).sortedByDescending { it.date }.take(30)
            if (lignes.isEmpty()) Text("Rien pour l'instant. Ta première séance apparaîtra ici.", style = MaterialTheme.typography.labelSmall)
            val fmt = DateTimeFormatter.ofPattern("EEE d MMM, HH'h'mm", Locale.FRENCH)
            lignes.forEach { l ->
                HorizontalDivider(color = Color(0xFFEEF1EE))
                Row(Modifier.padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(Instant.ofEpochMilli(l.date).atZone(Jeu.zone).format(fmt), style = MaterialTheme.typography.labelSmall)
                        Text(l.titre, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                        Text(l.sous, fontSize = 12.sp, color = Couleurs.texte2, maxLines = 3)
                    }
                    when (l.ressenti) {
                        "Fluide" -> Etiquette("Fluide")
                        "Ok" -> Etiquette("Ok", Couleurs.indigoFond, Couleurs.indigo)
                        "Difficile" -> Etiquette("Difficile", Couleurs.rougeFond, Couleurs.rouge)
                    }
                    if (l.noteId != null) IconButton(onClick = { vm.supprimerNote(l.noteId) }) {
                        Icon(Icons.Outlined.Delete, "Supprimer l'idée", tint = Couleurs.texte2)
                    }
                }
            }
        }
    }
}

@Composable
private fun Stat(valeur: String, libelle: String, modifier: Modifier) {
    Carte(modifier, padding = 12.dp) {
        Text(valeur, fontSize = 20.sp, fontWeight = FontWeight.ExtraBold)
        Text(libelle, style = MaterialTheme.typography.labelSmall)
    }
}
