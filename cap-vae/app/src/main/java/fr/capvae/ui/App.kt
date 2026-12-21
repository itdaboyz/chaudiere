package fr.capvae.ui

import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import fr.capvae.AppViewModel

enum class Onglet(val titre: String, val icone: ImageVector) {
    Semaine("Semaine", Icons.Outlined.Home),
    Parcours("Parcours", Icons.Outlined.Route),
    Historique("Historique", Icons.Outlined.CalendarMonth),
    Badges("Badges", Icons.Outlined.MilitaryTech),
}

@Composable
fun App(vm: AppViewModel) {
    val etat by vm.etat.collectAsStateWithLifecycle()
    val message by vm.message.collectAsStateWithLifecycle()
    var onglet by rememberSaveable { mutableStateOf(Onglet.Semaine) }
    var reglages by rememberSaveable { mutableStateOf(false) }
    var preparerSeance by rememberSaveable { mutableStateOf(false) }
    val snackbar = remember { SnackbarHostState() }

    LaunchedEffect(message) {
        message?.let {
            snackbar.showSnackbar(it)
            vm.message.value = null
        }
    }

    when {
        !etat.accueilFait -> EcranAccueil(vm)
        etat.enCours != null -> EcranSeance(vm, etat, snackbar)
        preparerSeance -> EcranPreparerSeance(vm, etat, onFermer = { preparerSeance = false })
        reglages -> EcranReglages(vm, etat, snackbar, onRetour = { reglages = false })
        else -> Scaffold(
            snackbarHost = { SnackbarHost(snackbar) },
            containerColor = Couleurs.fond,
            bottomBar = {
                NavigationBar(containerColor = androidx.compose.ui.graphics.Color.White) {
                    Onglet.entries.forEach { o ->
                        NavigationBarItem(
                            selected = onglet == o,
                            onClick = { onglet = o },
                            icon = { Icon(o.icone, null) },
                            label = { Text(o.titre) },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = Couleurs.vert,
                                selectedTextColor = Couleurs.vert,
                                indicatorColor = Couleurs.vertFond,
                            ),
                        )
                    }
                }
            },
        ) { padding ->
            Box(Modifier.padding(padding).consumeWindowInsets(padding)) {
                when (onglet) {
                    Onglet.Semaine -> EcranSemaine(vm, etat, onSeance = { preparerSeance = true }, onReglages = { reglages = true })
                    Onglet.Parcours -> EcranParcours(vm, etat)
                    Onglet.Historique -> EcranHistorique(vm, etat)
                    Onglet.Badges -> EcranBadges(vm, etat)
                }
            }
        }
    }
}
