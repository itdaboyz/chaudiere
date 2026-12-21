package fr.capvae.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun Carte(
    modifier: Modifier = Modifier,
    fond: Color = Color.White,
    padding: Dp = 14.dp,
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier
            .clip(RoundedCornerShape(16.dp))
            .background(fond)
            .padding(padding),
        verticalArrangement = Arrangement.spacedBy(6.dp),
        content = content,
    )
}

@Composable
fun Barre(progression: Float, couleur: Color = Couleurs.vertMoyen, hauteur: Dp = 6.dp, modifier: Modifier = Modifier) {
    Box(
        modifier
            .fillMaxWidth()
            .height(hauteur)
            .clip(RoundedCornerShape(hauteur / 2))
            .background(Couleurs.trait)
    ) {
        Box(
            Modifier
                .fillMaxWidth(progression.coerceIn(0f, 1f))
                .height(hauteur)
                .clip(RoundedCornerShape(hauteur / 2))
                .background(couleur)
        )
    }
}

@Composable
fun Anneau(
    progression: Float,
    taille: Dp,
    epaisseur: Dp,
    couleur: Color,
    fondAnneau: Color,
    centre: @Composable () -> Unit,
) {
    Box(Modifier.size(taille), contentAlignment = Alignment.Center) {
        Canvas(Modifier.size(taille)) {
            val e = epaisseur.toPx()
            val s = Size(size.width - e, size.height - e)
            val o = Offset(e / 2, e / 2)
            drawArc(fondAnneau, 0f, 360f, false, o, s, style = Stroke(e))
            drawArc(couleur, -90f, 360f * progression.coerceIn(0f, 1f), false, o, s, style = Stroke(e, cap = StrokeCap.Round))
        }
        centre()
    }
}

@Composable
fun Pastille(texte: String, fond: Color, couleur: Color, icone: ImageVector? = null) {
    Row(
        Modifier
            .clip(RoundedCornerShape(999.dp))
            .background(fond)
            .padding(horizontal = 12.dp, vertical = 7.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (icone != null) Icon(icone, null, tint = couleur, modifier = Modifier.size(18.dp))
        Text(texte, color = couleur, fontWeight = FontWeight.Bold, fontSize = 14.sp)
    }
}

@Composable
fun Etiquette(texte: String, fond: Color = Couleurs.vertFond, couleur: Color = Couleurs.vert) {
    Text(
        texte,
        Modifier
            .clip(RoundedCornerShape(8.dp))
            .background(fond)
            .padding(horizontal = 10.dp, vertical = 5.dp),
        color = couleur,
        fontSize = 12.sp,
        fontWeight = FontWeight.SemiBold,
    )
}

@Composable
fun Rond(icone: ImageVector, fond: Color, couleur: Color, taille: Dp = 48.dp) {
    Box(Modifier.size(taille).clip(CircleShape).background(fond), contentAlignment = Alignment.Center) {
        Icon(icone, null, tint = couleur, modifier = Modifier.size(taille / 2))
    }
}

@Composable
fun TitreSection(texte: String, modifier: Modifier = Modifier) {
    Text(texte, style = MaterialTheme.typography.titleMedium, modifier = modifier.padding(top = 6.dp))
}

fun pluriel(n: Int, mot: String) = "$n $mot${if (n > 1) "s" else ""}"

fun formatMinutes(min: Int): String = when {
    min < 60 -> "$min min"
    min % 60 == 0 -> "${min / 60} h"
    else -> "${min / 60} h ${"%02d".format(min % 60)}"
}
