package fr.capvae.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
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
import fr.capvae.data.TypeObjectif
import fr.capvae.logic.Jeu
import fr.capvae.model.Referentiel
import kotlinx.coroutines.delay

private val durees = listOf(25 to "25 min", 10 to "Sprint 10 min", null to "Libre")

@Composable
fun EcranPreparerSeance(vm: AppViewModel, etat: Etat, onFermer: () -> Unit) {
    BackHandler(onBack = onFermer)
    val semaine = Jeu.semaineCourante(etat, vm.aujourdHui())
    // Par défaut : le premier exemple à rédiger des objectifs de la semaine.
    val parDefaut = semaine?.objectifs?.firstOrNull { o ->
        o.type == TypeObjectif.REDIGER && !Jeu.progression(etat, semaine, o).fait
    }?.cadreId ?: Jeu.cadresRestants(etat).firstOrNull()?.id
    var duree by remember { mutableStateOf<Int?>(25) }
    var cadre by remember { mutableStateOf(parDefaut) }
    var choix by remember { mutableStateOf(false) }

    Column(
        Modifier.fillMaxSize().background(Couleurs.fond).systemBarsPadding().padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(18.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onFermer) { Icon(Icons.Outlined.Close, "Fermer") }
            Text("Nouvelle séance", style = MaterialTheme.typography.titleLarge)
        }
        Text("Durée", style = MaterialTheme.typography.titleMedium)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            durees.forEach { (d, l) -> FilterChip(selected = duree == d, onClick = { duree = d }, label = { Text(l) }) }
        }
        Text("Sur quoi tu écris ?", style = MaterialTheme.typography.titleMedium)
        Carte(Modifier.fillMaxWidth().clickable { choix = true }) {
            Text(cadre?.let { Referentiel.cadre(it)?.libelle } ?: "Rien de précis", fontWeight = FontWeight.Bold)
            Text(cadre?.let { Referentiel.cadre(it)?.competence?.titre } ?: "Relecture, pièces justificatives…", style = MaterialTheme.typography.labelSmall)
            Text("Changer", color = Couleurs.vert, fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
        }
        Text("Écris dans ton livret Word, comme d'habitude. À la fin, l'appli relit le fichier et compte tes caractères.",
            style = MaterialTheme.typography.labelSmall)
        Spacer(Modifier.weight(1f))
        Button(
            onClick = { vm.demarrerSeance(duree, cadre); onFermer() },
            modifier = Modifier.fillMaxWidth().height(52.dp),
            shape = RoundedCornerShape(999.dp),
        ) { Text("C'est parti", fontWeight = FontWeight.Bold, fontSize = 16.sp) }
    }
    if (choix) DialogueCadre(etat, onChoisir = { cadre = it; choix = false }, onFermer = { choix = false })
}

@Composable
fun DialogueCadre(etat: Etat, onChoisir: (String?) -> Unit, onFermer: () -> Unit) {
    AlertDialog(
        onDismissRequest = onFermer,
        confirmButton = { TextButton(onClick = onFermer) { Text("Annuler") } },
        title = { Text("Choisir un cadre") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                TextButton(onClick = { onChoisir(null) }) { Text("Rien de précis") }
                Jeu.cadresApplicables(etat).forEach { c ->
                    val e = Jeu.etatCadre(etat, c.id)
                    TextButton(onClick = { onChoisir(c.id) }) {
                        Text(
                            "${c.libelle} · ${if (Jeu.estRedige(e)) "rédigé" else "${e.caracteres}/1500"}",
                            Modifier.fillMaxWidth(),
                        )
                    }
                }
            }
        },
    )
}

@Composable
fun EcranSeance(vm: AppViewModel, etat: Etat, snackbar: SnackbarHostState) {
    val s = etat.enCours ?: return
    var maintenant by remember { mutableLongStateOf(System.currentTimeMillis()) }
    var fin by remember { mutableStateOf(false) }
    var quitter by remember { mutableStateOf(false) }
    var choix by remember { mutableStateOf(false) }
    LaunchedEffect(s) {
        while (true) {
            maintenant = System.currentTimeMillis()
            delay(500)
        }
    }
    BackHandler { quitter = true }

    val ecoule = vm.ecouleMs(s, maintenant)
    val totalMs = s.dureeMin?.let { it * 60_000L }
    val affiche = if (totalMs != null) (totalMs - ecoule).coerceAtLeast(0) else ecoule
    val secondes = affiche / 1000
    val termine = totalMs != null && ecoule >= totalMs
    LaunchedEffect(termine) { if (termine) fin = true }

    val cadre = s.cadreId?.let { Referentiel.cadre(it) }
    val questions = cadre?.competence?.questions ?: if (cadre?.id == "projet") listOf(
        "Pourquoi veux-tu ce diplôme ? Qu'est-ce qu'il change pour toi et pour ton travail ?",
        "Raconte ton parcours en quelques lignes : d'où tu viens, ce qui t'a amenée à la pharmacie hospitalière.",
    ) else listOf("Choisis une situation vécue et raconte-la simplement, comme à une collègue.")
    val question = questions[s.question % questions.size]

    Scaffold(snackbarHost = { SnackbarHost(snackbar) }, containerColor = Couleurs.fond) { padding ->
        Column(
            Modifier.fillMaxSize().padding(padding).verticalScroll(rememberScrollState()).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(18.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = { quitter = true }, Modifier.clip(CircleShape).background(Color.White)) {
                    Icon(Icons.Outlined.Close, "Arrêter la séance")
                }
                Column(Modifier.weight(1f).clickable { choix = true }, horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("Séance en cours", style = MaterialTheme.typography.labelSmall)
                    Text(cadre?.let { (it.competence?.let { c -> "Domaine ${c.domaine} · " } ?: "") + it.libelle } ?: "Écriture libre",
                        fontWeight = FontWeight.Bold, fontSize = 15.sp)
                }
                Spacer(Modifier.width(48.dp))
            }

            Anneau(
                progression = if (totalMs != null) ecoule.toFloat() / totalMs else ((ecoule / 1000) % 3600) / 3600f,
                taille = 220.dp, epaisseur = 12.dp, couleur = Couleurs.vertMoyen, fondAnneau = Couleurs.trait,
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("%d:%02d".format(secondes / 60, secondes % 60), fontSize = 46.sp, fontWeight = FontWeight.ExtraBold)
                    Text(
                        when {
                            s.pauseDepuis != null -> "en pause"
                            totalMs != null -> "restantes"
                            else -> "écoulées"
                        },
                        style = MaterialTheme.typography.labelSmall,
                    )
                }
            }

            Carte(Modifier.fillMaxWidth(), padding = 16.dp) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(Icons.Outlined.Lightbulb, null, tint = Couleurs.ambre, modifier = Modifier.size(16.dp))
                    Text("QUESTION POUR T'AIDER", color = Couleurs.ambreFonce, fontWeight = FontWeight.Bold, fontSize = 12.sp)
                }
                Text(question, fontWeight = FontWeight.SemiBold, fontSize = 16.sp, lineHeight = 22.sp)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Referentiel.planConseille.forEach { Etiquette(it) }
                }
                if (questions.size > 1) TextButton(onClick = { vm.autreQuestion() }, contentPadding = PaddingValues(0.dp)) { Text("Une autre question") }
            }

            Text("Écris dans ton livret Word. À la fin, l'appli le relit et compte tes caractères.",
                style = MaterialTheme.typography.labelSmall, textAlign = TextAlign.Center)

            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedButton(onClick = { vm.pause() }, Modifier.weight(1f).height(52.dp), shape = RoundedCornerShape(999.dp)) {
                    Text(if (s.pauseDepuis != null) "Reprendre" else "Pause", fontWeight = FontWeight.Bold)
                }
                Button(onClick = { fin = true }, Modifier.weight(1f).height(52.dp), shape = RoundedCornerShape(999.dp)) {
                    Text("J'ai fini", fontWeight = FontWeight.Bold)
                }
            }
        }
    }

    if (fin) {
        var ressenti by remember { mutableStateOf<String?>(null) }
        val minutes = ((if (totalMs != null) minOf(ecoule, totalMs) else ecoule) / 60_000L).toInt()
        AlertDialog(
            onDismissRequest = {},
            confirmButton = { Button(onClick = { vm.terminerSeance(ressenti); fin = false }) { Text("Enregistrer") } },
            dismissButton = { if (!termine) TextButton(onClick = { fin = false }) { Text("Continuer") } },
            title = { Text(if (minutes >= 1) "Bravo, ${formatMinutes(minutes)} d'écriture !" else "Séance très courte") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Comment ça s'est passé ?")
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf("Difficile", "Ok", "Fluide").forEach { r ->
                            FilterChip(selected = ressenti == r, onClick = { ressenti = r }, label = { Text(r) })
                        }
                    }
                    Text("Pense à enregistrer ton Word : l'appli va le relire.", style = MaterialTheme.typography.labelSmall)
                }
            },
        )
    }
    if (quitter) AlertDialog(
        onDismissRequest = { quitter = false },
        confirmButton = { TextButton(onClick = { quitter = false; fin = true }) { Text("Terminer et enregistrer") } },
        dismissButton = { TextButton(onClick = { quitter = false; vm.annulerSeance() }) { Text("Abandonner") } },
        title = { Text("Arrêter la séance ?") },
        text = { Text("Tu peux enregistrer le temps déjà passé, ou abandonner cette séance.") },
    )
    if (choix) DialogueCadre(etat, onChoisir = { vm.changerCadre(it); choix = false }, onFermer = { choix = false })
}
