package fr.capvae.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import fr.capvae.AppViewModel
import fr.capvae.BuildConfig
import fr.capvae.data.Etat
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ChampDate(libelle: String, valeur: String?, onChange: (String?) -> Unit) {
    var ouvert by remember { mutableStateOf(false) }
    OutlinedButton(onClick = { ouvert = true }, modifier = Modifier.fillMaxWidth()) {
        Text(valeur?.let { "$libelle : " + it.split("-").reversed().joinToString("/") } ?: "$libelle : à fixer")
    }
    if (ouvert) {
        val etatDate = rememberDatePickerState(
            initialSelectedDateMillis = valeur?.let { LocalDate.parse(it).atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli() },
        )
        DatePickerDialog(
            onDismissRequest = { ouvert = false },
            confirmButton = {
                TextButton(onClick = {
                    onChange(etatDate.selectedDateMillis?.let { Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate().toString() })
                    ouvert = false
                }) { Text("OK") }
            },
            dismissButton = { TextButton(onClick = { onChange(null); ouvert = false }) { Text("Effacer") } },
        ) { DatePicker(etatDate) }
    }
}

@Composable
fun EcranReglages(vm: AppViewModel, etat: Etat, snackbar: SnackbarHostState, onRetour: () -> Unit) {
    BackHandler(onBack = onRetour)
    var prenom by remember { mutableStateOf(etat.prenom) }
    Scaffold(snackbarHost = { SnackbarHost(snackbar) }, containerColor = Couleurs.fond) { padding ->
        Column(
            Modifier.fillMaxSize().padding(padding).verticalScroll(rememberScrollState()).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = { vm.reglages { it.copy(prenom = prenom.trim()) }; onRetour() }) {
                    Icon(Icons.AutoMirrored.Outlined.ArrowBack, "Retour")
                }
                Text("Réglages", style = MaterialTheme.typography.titleLarge)
            }
            OutlinedTextField(prenom, { prenom = it }, Modifier.fillMaxWidth(), label = { Text("Prénom") }, singleLine = true)
            ChampDate("Date de dépôt visée", etat.dateDepot) { d -> vm.reglages { it.copy(dateDepot = d) } }
            Text("Elle figure normalement dans ton courrier de recevabilité. L'appli s'en sert pour te proposer un rythme.",
                style = MaterialTheme.typography.labelSmall)

            HorizontalDivider()
            Text("Rappels", style = MaterialTheme.typography.titleMedium)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Rappels de la semaine", Modifier.weight(1f))
                Switch(etat.rappelsActifs, { v -> vm.reglages { it.copy(rappelsActifs = v) } })
            }
            Text("Lundi pour les objectifs, jeudi soir si tu as pris du retard, dimanche après-midi si ta semaine n'est pas validée.",
                style = MaterialTheme.typography.labelSmall)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Heure du rappel du jeudi : ${etat.rappelHeure} h", Modifier.weight(1f))
                IconButton(onClick = { vm.reglages { it.copy(rappelHeure = (it.rappelHeure - 1).coerceAtLeast(7)) } }) { Text("−", fontSize = 20.sp) }
                IconButton(onClick = { vm.reglages { it.copy(rappelHeure = (it.rappelHeure + 1).coerceAtMost(22)) } }) { Text("+", fontSize = 20.sp) }
            }

            HorizontalDivider()
            Text("Application", style = MaterialTheme.typography.titleMedium)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Icon(Icons.Outlined.Explore, null, tint = Couleurs.vert)
                Text("Cap VAE ${BuildConfig.VERSION_NAME}", Modifier.weight(1f), fontWeight = FontWeight.SemiBold)
                OutlinedButton(onClick = { vm.verifierMaj(silencieux = false) }, shape = RoundedCornerShape(999.dp)) { Text("Vérifier") }
            }
            Text("Les mises à jour viennent des versions publiées sur GitHub. Toutes tes données restent sur ce téléphone.",
                style = MaterialTheme.typography.labelSmall)
        }
    }
}

@Composable
fun EcranAccueil(vm: AppViewModel) {
    var prenom by remember { mutableStateOf("") }
    var date by remember { mutableStateOf<String?>(null) }
    Column(
        Modifier.fillMaxSize().systemBarsPadding().verticalScroll(rememberScrollState()).padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Spacer(Modifier.height(24.dp))
        Rond(Icons.Outlined.Explore, Couleurs.vert, androidx.compose.ui.graphics.Color.White, 72.dp)
        Text("Bienvenue dans Cap VAE", style = MaterialTheme.typography.headlineMedium)
        Text("Un coup de pouce pour écrire ton livret 2, semaine après semaine : des objectifs à ta mesure, des séances courtes, et ta progression sous les yeux.")
        OutlinedTextField(prenom, { prenom = it }, Modifier.fillMaxWidth(), label = { Text("Ton prénom") }, singleLine = true)
        ChampDate("Date de dépôt visée", date) { date = it }
        Text("Pas encore de date ? Laisse vide, tu pourras l'ajouter dans les réglages.", style = MaterialTheme.typography.labelSmall)
        Text("Ensuite, dans l'onglet Parcours, choisis ton livret Word : l'appli comptera les caractères de chaque exemple toute seule.",
            style = MaterialTheme.typography.labelSmall)
        Spacer(Modifier.weight(1f))
        Button(
            onClick = { vm.terminerAccueil(prenom, date) },
            modifier = Modifier.fillMaxWidth().height(52.dp),
            shape = RoundedCornerShape(999.dp),
        ) { Text("Commencer", fontWeight = FontWeight.Bold) }
    }
}
