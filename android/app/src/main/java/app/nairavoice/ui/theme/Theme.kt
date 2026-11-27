package app.nairavoice.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

/**
 * Two high contrast schemes from the build doc: yellow on black (default) and
 * white on black. Contrast is above 15:1 in both. All text uses sp, so the
 * system font size setting (up to 200%) is respected.
 */
@Immutable
data class Palette(
    val background: Color,
    val ink: Color,
    val accent: Color,
    val muted: Color,
    val danger: Color,
)

val YellowOnBlack =
    Palette(
        background = Color(0xFF000000),
        ink = Color(0xFFFFD400),
        accent = Color(0xFFFFD400),
        muted = Color(0xFFB39500),
        danger = Color(0xFFFF6B5A),
    )

val WhiteOnBlack =
    Palette(
        background = Color(0xFF000000),
        ink = Color(0xFFFFFFFF),
        accent = Color(0xFFFFFFFF),
        muted = Color(0xFFBDBDBD),
        danger = Color(0xFFFF6B5A),
    )

val LocalPalette = staticCompositionLocalOf { YellowOnBlack }

private val display = FontFamily.SansSerif

private fun typography(ink: Color) =
    Typography(
        displayLarge = TextStyle(fontFamily = display, fontWeight = FontWeight.Black, fontSize = 44.sp, lineHeight = 50.sp, color = ink),
        headlineMedium = TextStyle(fontFamily = display, fontWeight = FontWeight.Bold, fontSize = 30.sp, lineHeight = 38.sp, color = ink),
        bodyLarge = TextStyle(fontFamily = display, fontWeight = FontWeight.Medium, fontSize = 24.sp, lineHeight = 32.sp, color = ink),
        labelLarge = TextStyle(fontFamily = display, fontWeight = FontWeight.Bold, fontSize = 20.sp, letterSpacing = 1.sp, color = ink),
    )

@Composable
fun NairaVoiceTheme(
    whiteOnBlack: Boolean = false,
    content: @Composable () -> Unit,
) {
    val palette = if (whiteOnBlack) WhiteOnBlack else YellowOnBlack
    val scheme =
        darkColorScheme(
            primary = palette.accent,
            onPrimary = palette.background,
            background = palette.background,
            onBackground = palette.ink,
            surface = palette.background,
            onSurface = palette.ink,
            error = palette.danger,
        )
    androidx.compose.runtime.CompositionLocalProvider(LocalPalette provides palette) {
        MaterialTheme(colorScheme = scheme, typography = typography(palette.ink), content = content)
    }
}
