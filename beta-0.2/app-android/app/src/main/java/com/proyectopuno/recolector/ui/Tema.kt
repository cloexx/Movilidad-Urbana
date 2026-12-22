package com.proyectopuno.recolector.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

// Identidad visual compartida con el panel web.
object Paleta {
    val Fondo = Color(0xFF080D13)
    val Superficie = Color(0xFF0F161F)
    val Superficie2 = Color(0xFF141E2A)
    val Superficie3 = Color(0xFF1A2634)
    val Borde = Color(0xFF1E2B3A)
    val Borde2 = Color(0xFF2A3B4F)
    val Texto = Color(0xFFD8E2EC)
    val Texto2 = Color(0xFF9AABBD)
    val Tenue = Color(0xFF66788C)
    val Acento = Color(0xFF2DD4BF)
    val AcentoOscuro = Color(0xFF14B8A6)
    val Verde = Color(0xFF22C55E)
    val Naranja = Color(0xFFF59E0B)
    val Rojo = Color(0xFFEF4444)
    val Azul = Color(0xFF4F8CFF)
    val AzulProfundo = Color(0xFF0E1A26)
}

private val esquema = darkColorScheme(
    primary = Paleta.Acento,
    onPrimary = Color(0xFF04201C),
    primaryContainer = Color(0xFF0F3B37),
    onPrimaryContainer = Paleta.Acento,
    secondary = Paleta.Azul,
    onSecondary = Color.White,
    tertiary = Paleta.Verde,
    background = Paleta.Fondo,
    onBackground = Paleta.Texto,
    surface = Paleta.Superficie,
    onSurface = Paleta.Texto,
    surfaceVariant = Paleta.Superficie2,
    onSurfaceVariant = Paleta.Texto2,
    surfaceContainer = Paleta.Superficie,
    surfaceContainerHigh = Paleta.Superficie2,
    surfaceContainerHighest = Paleta.Superficie3,
    outline = Paleta.Borde2,
    outlineVariant = Paleta.Borde,
    error = Paleta.Rojo,
    onError = Color.White,
)

private val base = FontFamily.SansSerif
val Mono = FontFamily.Monospace

private val tipografia = Typography(
    displaySmall = TextStyle(fontFamily = base, fontWeight = FontWeight.SemiBold, fontSize = 34.sp, letterSpacing = (-0.5).sp),
    headlineMedium = TextStyle(fontFamily = base, fontWeight = FontWeight.SemiBold, fontSize = 26.sp, letterSpacing = (-0.3).sp),
    headlineSmall = TextStyle(fontFamily = base, fontWeight = FontWeight.SemiBold, fontSize = 22.sp),
    titleLarge = TextStyle(fontFamily = base, fontWeight = FontWeight.SemiBold, fontSize = 19.sp),
    titleMedium = TextStyle(fontFamily = base, fontWeight = FontWeight.Medium, fontSize = 16.sp),
    titleSmall = TextStyle(fontFamily = base, fontWeight = FontWeight.Medium, fontSize = 14.sp),
    bodyLarge = TextStyle(fontFamily = base, fontSize = 16.sp, lineHeight = 23.sp),
    bodyMedium = TextStyle(fontFamily = base, fontSize = 14.sp, lineHeight = 20.sp),
    bodySmall = TextStyle(fontFamily = base, fontSize = 12.5.sp, lineHeight = 17.sp),
    labelLarge = TextStyle(fontFamily = base, fontWeight = FontWeight.SemiBold, fontSize = 15.sp),
    labelMedium = TextStyle(fontFamily = base, fontWeight = FontWeight.Medium, fontSize = 11.5.sp, letterSpacing = 0.8.sp),
    labelSmall = TextStyle(fontFamily = base, fontSize = 11.sp, letterSpacing = 0.5.sp),
)

@Composable
fun TemaPuno(contenido: @Composable () -> Unit) {
    MaterialTheme(colorScheme = esquema, typography = tipografia, content = contenido)
}
