package declaude.app

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Outline
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.roundToInt

private val light = lightColorScheme(
    primary = Color(0xFF0A6B50), onPrimary = Color.White, primaryContainer = Color(0xFFCFE6DC), onPrimaryContainer = Color(0xFF0B3528),
    background = Color(0xFFEEF3F0), onBackground = Color(0xFF13201B), surface = Color(0xFFEEF3F0), onSurface = Color(0xFF13201B), onSurfaceVariant = Color(0xFF55655E),
    surfaceContainerLowest = Color.White, surfaceContainerLow = Color.White, surfaceContainer = Color(0xFFE3EBE7), surfaceContainerHigh = Color(0xFFDDE6E1), outlineVariant = Color(0xFFC9D5CF), outline = Color(0xFF7C8D85),
    tertiaryContainer = Color(0xFFFFE3A3), onTertiaryContainer = Color(0xFF3D2B00), error = Color(0xFFA3301F), errorContainer = Color(0xFFFBDDD6), onErrorContainer = Color(0xFF4A130A), secondaryContainer = Color(0xFFCFE6DC), onSecondaryContainer = Color(0xFF0B3528),
)
private val dark = darkColorScheme(
    primary = Color(0xFF6AD0AB), onPrimary = Color(0xFF05291D), primaryContainer = Color(0xFF1C4236), onPrimaryContainer = Color(0xFFD3F0E4),
    background = Color(0xFF0E1412), onBackground = Color(0xFFE4ECE8), surface = Color(0xFF0E1412), onSurface = Color(0xFFE4ECE8), onSurfaceVariant = Color(0xFF9DAEA6),
    surfaceContainerLowest = Color(0xFF18201D), surfaceContainerLow = Color(0xFF18201D), surfaceContainer = Color(0xFF1B2421), surfaceContainerHigh = Color(0xFF232E2A), outlineVariant = Color(0xFF2F3C37), outline = Color(0xFF73857D),
    tertiaryContainer = Color(0xFF4A3807), onTertiaryContainer = Color(0xFFFFE3A3), error = Color(0xFFFF9D8B), errorContainer = Color(0xFF4A1D15), onErrorContainer = Color(0xFFFFDAD3), secondaryContainer = Color(0xFF1C4236), onSecondaryContainer = Color(0xFFD3F0E4),
)

@OptIn(ExperimentalTextApi::class)
private fun bricolage(w: Int) = Font(R.font.bricolage, FontWeight(w), variationSettings = FontVariation.Settings(FontVariation.weight(w)))
val Headline = FontFamily(bricolage(600), bricolage(700))

private val type = Typography(
    headlineMedium = TextStyle(fontFamily = Headline, fontWeight = FontWeight.Bold, fontSize = 32.sp, lineHeight = 36.sp, letterSpacing = (-0.6).sp, fontFeatureSettings = "liga 0"),
    titleLarge = TextStyle(fontFamily = Headline, fontWeight = FontWeight.Bold, fontSize = 21.sp, lineHeight = 26.sp, letterSpacing = (-0.2).sp, fontFeatureSettings = "liga 0"),
    titleMedium = TextStyle(fontFamily = Headline, fontWeight = FontWeight.SemiBold, fontSize = 17.sp, lineHeight = 22.sp),
    bodyLarge = TextStyle(fontSize = 16.5.sp, lineHeight = 25.sp), bodyMedium = TextStyle(fontSize = 15.sp, lineHeight = 21.sp), bodySmall = TextStyle(fontSize = 13.sp, lineHeight = 18.sp),
    labelLarge = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 15.sp, lineHeight = 20.sp), labelMedium = TextStyle(fontWeight = FontWeight.Medium, fontSize = 13.sp, lineHeight = 17.sp), labelSmall = TextStyle(fontWeight = FontWeight.Medium, fontSize = 12.sp, lineHeight = 16.sp),
)

@Composable
fun Theme(night: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) = MaterialTheme(if (night) dark else light, typography = type, content = content)

/** A till receipt: torn along the bottom. */
object Torn : Shape {
    override fun createOutline(size: Size, layoutDirection: LayoutDirection, density: Density): Outline = with(density) {
        val r = 10.dp.toPx(); val tooth = 5.dp.toPx(); val n = (size.width / 10.dp.toPx()).roundToInt().coerceAtLeast(4); val w = size.width / n
        Outline.Generic(Path().apply {
            moveTo(0f, r); quadraticTo(0f, 0f, r, 0f); lineTo(size.width - r, 0f); quadraticTo(size.width, 0f, size.width, r); lineTo(size.width, size.height - tooth)
            for (i in n downTo 1) { lineTo(w * (i - .5f), size.height); lineTo(w * (i - 1), size.height - tooth) }
            close()
        })
    }
}
