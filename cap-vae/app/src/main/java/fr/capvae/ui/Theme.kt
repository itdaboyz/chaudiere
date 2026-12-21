package fr.capvae.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

object Couleurs {
    val vert = Color(0xFF065F46)
    val vertMoyen = Color(0xFF10B981)
    val vertClair = Color(0xFFA7F3D0)
    val vertFond = Color(0xFFECFDF5)
    val ambre = Color(0xFFB45309)
    val ambreFonce = Color(0xFF92400E)
    val ambreFond = Color(0xFFFFF4E5)
    val fond = Color(0xFFF5F6F2)
    val texte = Color(0xFF1C2421)
    val texte2 = Color(0xFF56605B)
    val trait = Color(0xFFE5E9E4)
    val rouge = Color(0xFF991B1B)
    val rougeFond = Color(0xFFFEF2F2)
    val indigo = Color(0xFF3730A3)
    val indigoFond = Color(0xFFEEF2FF)
}

private val schema = lightColorScheme(
    primary = Couleurs.vert,
    onPrimary = Color.White,
    primaryContainer = Couleurs.vertFond,
    onPrimaryContainer = Couleurs.vert,
    secondary = Couleurs.ambre,
    secondaryContainer = Couleurs.ambreFond,
    onSecondaryContainer = Couleurs.ambreFonce,
    background = Couleurs.fond,
    surface = Couleurs.fond,
    surfaceContainer = Color.White,
    surfaceContainerLow = Color.White,
    onBackground = Couleurs.texte,
    onSurface = Couleurs.texte,
    onSurfaceVariant = Couleurs.texte2,
    outline = Couleurs.trait,
)

private val typo = Typography().let { t ->
    t.copy(
        headlineMedium = t.headlineMedium.copy(fontWeight = FontWeight.ExtraBold, fontSize = 26.sp),
        titleLarge = t.titleLarge.copy(fontWeight = FontWeight.Bold, fontSize = 20.sp),
        titleMedium = t.titleMedium.copy(fontWeight = FontWeight.Bold, fontSize = 17.sp),
        bodyLarge = t.bodyLarge.copy(fontSize = 16.sp),
        labelSmall = TextStyle(fontSize = 12.sp, color = Couleurs.texte2),
    )
}

@Composable
fun CapTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = schema, typography = typo, content = content)
}
