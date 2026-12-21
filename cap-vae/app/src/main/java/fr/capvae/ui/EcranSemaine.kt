package fr.capvae.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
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
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import fr.capvae.AppViewModel
import fr.capvae.data.Etat
import fr.capvae.data.Objectif
import fr.capvae.data.TypeObjectif
import fr.capvae.logic.Jeu
import fr.capvae.model.Referentiel
import java.time.format.DateTimeFormatter
import java.time.LocalTime
import java.util.Locale

@Composable
fun EcranSemaine(vm: AppViewModel, etat: Etat, onSeance: () -> Unit, onReglages: () -> Unit) {
    val aujourdHui = vm.aujourdHui()
    val semaine = Jeu.semaineCourante(etat, aujourdHui)
    val nouvelleVersion by vm.nouvelleVersion.collectAsStateWithLifecycle()
    val telechargement by vm.telechargement.collectAsStateWithLifecycle()
    var modifier by remember { mutableStateOf(false) }
    var noteOuverte by remember { mutableStateOf(false) }

    val lundi = Jeu.lundi(aujourdHui)
    val fmt = DateTimeFormatter.ofPattern("d MMM", Locale.FRENCH)
    val salut = when (LocalTime.now().hour) { in 5..11 -> "Bonjour"; in 12..17 -> "Bon après-midi"; else -> "Bonsoir" }
    val serie = Jeu.serie(etat, aujourdHui)
    val obligatoires = semaine?.objectifs?.filter { !it.bonus }.orEmpty()
    val faits = if (semaine == null) 0 else obligatoires.count { Jeu.progression(etat, semaine, it).fait }
    val validee = semaine != null && (Jeu.estValidee(etat, semaine) || semaine.joker)
    val joursRestants = 7 - aujourdHui.dayOfWeek.value
    val xp = Jeu.xp(etat)
    val niveau = Jeu.niveau(xp)

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("Semaine du ${lundi.format(fmt)} au ${lundi.plusDays(6).format(fmt)}", style = MaterialTheme.typography.labelSmall)
                Text(if (etat.prenom.isBlank()) salut else "$salut ${etat.prenom}", style = MaterialTheme.typography.headlineMedium)
            }
            Pastille(pluriel(serie, "sem."), Couleurs.ambreFond, Color(0xFF9A3412), Icons.Outlined.LocalFireDepartment)
            IconButton(onClick = onReglages) { Icon(Icons.Outlined.Settings, "Réglages", tint = Couleurs.texte2) }
        }

        if (nouvelleVersion != null) {
            Carte(fond = Couleurs.vertFond) {
                Text("Nouvelle version ${nouvelleVersion!!.nom} disponible", fontWeight = FontWeight.Bold, color = Couleurs.vert)
                val t = telechargement
                if (t != null) {
                    Text("Téléchargement…", style = MaterialTheme.typography.labelSmall)
                    Barre(t)
                } else Button(onClick = { vm.installerMaj() }) { Text("Mettre à jour") }
            }
        }

        // Anneau de la semaine
        Row(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(Couleurs.vert).padding(18.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(18.dp),
        ) {
            Anneau(
                progression = if (obligatoires.isEmpty()) 0f else faits.toFloat() / obligatoires.size,
                taille = 92.dp, epaisseur = 10.dp, couleur = Couleurs.vertClair, fondAnneau = Color(0xFF0E7A5C),
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("$faits/${obligatoires.size}", color = Color.White, fontSize = 24.sp, fontWeight = FontWeight.ExtraBold)
                    Text("objectifs", color = Color(0xFFD1FAE5), fontSize = 11.sp)
                }
            }
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                val reste = obligatoires.size - faits
                Text(
                    when {
                        semaine?.joker == true -> "Joker utilisé cette semaine"
                        validee -> "Semaine validée, bravo !"
                        else -> "Encore ${pluriel(reste, "objectif")} pour valider ta semaine"
                    },
                    color = Color.White, fontWeight = FontWeight.Bold, fontSize = 17.sp,
                )
                Text(
                    if (validee) "Ta série passe à ${pluriel(serie, "semaine")}. Les défis restants rapportent encore des XP."
                    else "Il reste ${pluriel(joursRestants + 1, "jour")}. Semaine validée = série à ${serie + 1}.",
                    color = Color(0xFFD1FAE5), fontSize = 13.sp,
                )
            }
        }

        Row(verticalAlignment = Alignment.CenterVertically) {
            TitreSection("Objectifs de la semaine", Modifier.weight(1f))
            TextButton(onClick = { modifier = true }) { Text("Modifier") }
        }

        semaine?.objectifs?.forEach { o -> LigneObjectif(etat, semaine, o, onBasculer = { vm.basculerObjectif(o.id) }) }

        if (!validee && Jeu.jokersDisponibles(etat) > 0 && aujourdHui.dayOfWeek.value >= 5) {
            OutlinedButton(onClick = { vm.utiliserJoker() }, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Outlined.Shield, null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text("Semaine difficile ? Utiliser un joker (${Jeu.jokersDisponibles(etat)})")
            }
        }

        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Niv. ${niveau.niveau}", fontWeight = FontWeight.Bold, fontSize = 13.sp)
            Barre(niveau.xpDansNiveau.toFloat() / niveau.xpPourSuivant, Couleurs.ambre, 8.dp, Modifier.weight(1f))
            Text("${niveau.xpDansNiveau} / ${niveau.xpPourSuivant} XP", style = MaterialTheme.typography.labelSmall)
        }

        Button(
            onClick = onSeance,
            modifier = Modifier.fillMaxWidth().height(52.dp),
            shape = RoundedCornerShape(999.dp),
        ) {
            Icon(Icons.Outlined.Edit, null)
            Spacer(Modifier.width(8.dp))
            Text("Lancer une séance d'écriture", fontWeight = FontWeight.Bold, fontSize = 16.sp)
        }
        OutlinedButton(
            onClick = { noteOuverte = true },
            modifier = Modifier.fillMaxWidth().height(48.dp),
            shape = RoundedCornerShape(999.dp),
        ) {
            Icon(Icons.Outlined.Lightbulb, null)
            Spacer(Modifier.width(8.dp))
            Text("Noter une idée de situation")
        }
    }

    if (modifier && semaine != null) DialogueObjectifs(vm, etat, semaine.objectifs, onFermer = { modifier = false })
    if (noteOuverte) DialogueNote(onFermer = { noteOuverte = false }, onValider = { t, c -> vm.ajouterNote(t, c); noteOuverte = false })
}

@Composable
fun LigneObjectif(etat: Etat, semaine: fr.capvae.data.Semaine, o: Objectif, onBasculer: () -> Unit) {
    val p = Jeu.progression(etat, semaine, o)
    val manuel = o.type == TypeObjectif.RELIRE || o.type == TypeObjectif.LIBRE || o.type == TypeObjectif.REDIGER
    val enCours = !p.fait && o.type == TypeObjectif.REDIGER
    Row(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(Color.White)
            .then(if (enCours) Modifier.border(BorderStroke(2.dp, Couleurs.vertClair), RoundedCornerShape(14.dp)) else Modifier)
            .clickable(enabled = manuel) { onBasculer() }
            .padding(horizontal = 14.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        when {
            p.fait -> Icon(Icons.Filled.CheckCircle, "Fait", tint = Couleurs.vert, modifier = Modifier.size(26.dp))
            o.bonus -> Icon(Icons.Outlined.StarOutline, null, tint = Couleurs.ambre, modifier = Modifier.size(26.dp))
            else -> Icon(Icons.Outlined.Circle, null, tint = Couleurs.vert, modifier = Modifier.size(26.dp))
        }
        Column(Modifier.weight(1f)) {
            Text(
                Jeu.libelle(o),
                fontWeight = FontWeight.SemiBold, fontSize = 14.sp,
                color = if (p.fait) Couleurs.texte2 else Couleurs.texte,
                textDecoration = if (p.fait) TextDecoration.LineThrough else null,
            )
            val sous = buildString {
                when (o.type) {
                    TypeObjectif.SEANCES, TypeObjectif.NOTES, TypeObjectif.CARACTERES -> append(p.detail)
                    TypeObjectif.REDIGER -> append(if (p.fait) "rédigé" else "${p.detail} caractères")
                    else -> append(if (p.fait) "fait" else if (o.bonus) "facultatif" else "touche quand c'est fait")
                }
                append(" · +${Jeu.xpObjectif(o)} XP")
            }
            Text(sous, fontSize = 12.sp, color = if (o.bonus && !p.fait) Couleurs.ambreFonce else Couleurs.texte2)
            if (enCours) {
                Spacer(Modifier.height(6.dp))
                Barre(p.actuel.toFloat() / fr.capvae.model.SEUIL_REDIGE)
            }
        }
    }
}

@Composable
fun DialogueObjectifs(vm: AppViewModel, etat: Etat, objectifs: List<Objectif>, onFermer: () -> Unit) {
    val restants = Jeu.cadresRestants(etat)
    AlertDialog(
        onDismissRequest = onFermer,
        confirmButton = { TextButton(onClick = onFermer) { Text("Fermer") } },
        dismissButton = { TextButton(onClick = { vm.reproposerObjectifs() }) { Text("Reproposer") } },
        title = { Text("Objectifs de la semaine") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("Rythme conseillé : ${pluriel(Jeu.rythmeConseille(etat, vm.aujourdHui()), "exemple")} par semaine.", style = MaterialTheme.typography.labelSmall)
                objectifs.forEach { o ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(Jeu.libelle(o), Modifier.weight(1f), fontSize = 14.sp)
                        IconButton(onClick = { vm.supprimerObjectif(o.id) }) { Icon(Icons.Outlined.Close, "Retirer") }
                    }
                }
                HorizontalDivider()
                Text("Ajouter", fontWeight = FontWeight.Bold)
                val seances = objectifs.firstOrNull { it.type == TypeObjectif.SEANCES }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Séances : ${seances?.cible ?: 0}", Modifier.weight(1f))
                    IconButton(onClick = {
                        val n = ((seances?.cible ?: 0) - 1).coerceAtLeast(0)
                        vm.supprimerObjectif("seances"); if (n > 0) vm.ajouterObjectif(Objectif("seances", TypeObjectif.SEANCES, n))
                    }) { Icon(Icons.Outlined.Remove, "Moins") }
                    IconButton(onClick = {
                        val n = ((seances?.cible ?: 0) + 1).coerceAtMost(7)
                        vm.supprimerObjectif("seances"); vm.ajouterObjectif(Objectif("seances", TypeObjectif.SEANCES, n))
                    }) { Icon(Icons.Outlined.Add, "Plus") }
                }
                restants.filter { c -> objectifs.none { it.cadreId == c.id } }.take(4).forEach { c ->
                    TextButton(onClick = { vm.ajouterObjectif(Objectif("rediger-${c.id}", TypeObjectif.REDIGER, cadreId = c.id)) }) {
                        Text("+ Rédiger ${c.libelle}")
                    }
                }
                if (objectifs.none { it.type == TypeObjectif.CARACTERES }) {
                    TextButton(onClick = { vm.ajouterObjectif(Objectif("caracteres", TypeObjectif.CARACTERES, 1500)) }) { Text("+ Écrire 1500 caractères") }
                }
                if (objectifs.none { it.type == TypeObjectif.NOTES }) {
                    TextButton(onClick = { vm.ajouterObjectif(Objectif("notes", TypeObjectif.NOTES, 2)) }) { Text("+ Noter 2 idées de situations") }
                }
            }
        },
    )
}

@Composable
fun DialogueNote(onFermer: () -> Unit, onValider: (String, String?) -> Unit) {
    var texte by remember { mutableStateOf("") }
    var competence by remember { mutableStateOf<String?>(null) }
    AlertDialog(
        onDismissRequest = onFermer,
        confirmButton = { TextButton(onClick = { onValider(texte, competence) }, enabled = texte.isNotBlank()) { Text("Noter") } },
        dismissButton = { TextButton(onClick = onFermer) { Text("Annuler") } },
        title = { Text("Une idée de situation") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Une situation vécue au travail qui pourrait servir d'exemple. Quelques mots suffisent, sans nom de patient ni de collègue.", style = MaterialTheme.typography.labelSmall)
                OutlinedTextField(texte, { texte = it }, Modifier.fillMaxWidth(), minLines = 3, placeholder = { Text("Ex. : erreur de dosage repérée sur une prescription d'anticoagulant") })
                Text("Compétence (facultatif)", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    Referentiel.competences.forEach { c ->
                        FilterChip(selected = competence == c.code, onClick = { competence = if (competence == c.code) null else c.code }, label = { Text(c.code) })
                    }
                }
            }
        },
    )
}
