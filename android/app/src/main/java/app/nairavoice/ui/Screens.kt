package app.nairavoice.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.nairavoice.R
import app.nairavoice.ui.theme.LocalPalette

/**
 * Top half: the last thing said, large, as a polite live region so TalkBack
 * users hear it too. Bottom half: one big hold to talk target. No small
 * buttons in the main flow.
 */
@Composable
fun TalkScreen(
    caption: String,
    recording: Boolean,
    busy: Boolean,
    onHoldStart: () -> Unit,
    onHoldEnd: () -> Unit,
    onToggle: () -> Unit,
    onTaps: (Int) -> Unit,
    onSwipeLeft: () -> Unit,
    onRepeat: () -> Unit,
    onNairaEye: () -> Unit,
) {
    val palette = LocalPalette.current
    val lastSpoken = stringResource(R.string.cd_last_spoken)
    val holdLabel = stringResource(R.string.cd_hold_to_talk)
    Column(
        Modifier
            .fillMaxSize()
            .background(palette.background)
            .nairaGestures(onSwipeLeft = onSwipeLeft, onTaps = onTaps),
    ) {
        Box(
            Modifier
                .weight(1f)
                .fillMaxWidth()
                .padding(20.dp),
        ) {
            Text(
                text = caption,
                style = MaterialTheme.typography.headlineMedium,
                modifier =
                    Modifier.semantics {
                        contentDescription = "$lastSpoken: $caption"
                        liveRegion = LiveRegionMode.Polite
                    },
            )
        }
        val status =
            when {
                recording -> stringResource(R.string.label_listening)
                busy -> stringResource(R.string.label_thinking)
                else -> stringResource(R.string.label_hold)
            }
        Box(
            contentAlignment = Alignment.Center,
            modifier =
                Modifier
                    .weight(1f)
                    .fillMaxWidth()
                    .padding(12.dp)
                    .clip(RoundedCornerShape(28.dp))
                    .background(if (recording) palette.accent else palette.background)
                    .border(6.dp, palette.accent, RoundedCornerShape(28.dp))
                    .nairaGestures(
                        onHoldStart = onHoldStart,
                        onHoldEnd = onHoldEnd,
                        onTaps = onTaps,
                        onSwipeLeft = onSwipeLeft,
                    ).semantics {
                        contentDescription = holdLabel
                        onClick(label = holdLabel) {
                            onToggle()
                            true
                        }
                        customActions =
                            listOf(
                                CustomAccessibilityAction("Repeat") {
                                    onRepeat()
                                    true
                                },
                                CustomAccessibilityAction("Naira Eye") {
                                    onNairaEye()
                                    true
                                },
                                CustomAccessibilityAction("Cancel") {
                                    onSwipeLeft()
                                    true
                                },
                            )
                    },
        ) {
            Text(
                text = status.uppercase(),
                fontSize = 34.sp,
                fontWeight = FontWeight.Black,
                color = if (recording) palette.background else palette.ink,
            )
        }
    }
}

@Composable
fun LanguageScreen(onChoose: (Int) -> Unit) {
    val palette = LocalPalette.current
    val names = listOf("English", "Pidgin", "Yorùbá", "Hausa", "Igbo")
    Column(
        Modifier
            .fillMaxSize()
            .background(palette.background)
            .nairaGestures(onTaps = { count -> onChoose(count - 1) })
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text(
            "NairaVoice",
            style = MaterialTheme.typography.displayLarge,
            modifier = Modifier.padding(8.dp).semantics { heading() },
        )
        names.forEachIndexed { index, name ->
            Box(
                contentAlignment = Alignment.CenterStart,
                modifier =
                    Modifier
                        .weight(1f)
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(18.dp))
                        .border(4.dp, palette.accent, RoundedCornerShape(18.dp))
                        .clickable { onChoose(index) }
                        .padding(horizontal = 20.dp),
            ) {
                Text(name, style = MaterialTheme.typography.headlineMedium)
            }
        }
    }
}

/** Phone number entry. Unlike the PIN, digits here are not secret and are shown and read. */
@Composable
fun PhoneScreen(onSubmit: (String) -> Unit) {
    val palette = LocalPalette.current
    var number by remember { mutableStateOf("") }
    val keys = listOf("1", "2", "3", "4", "5", "6", "7", "8", "9", "DEL", "0", "OK")
    Column(
        Modifier
            .fillMaxSize()
            .background(palette.background)
            .padding(12.dp),
    ) {
        Text(
            text = number.chunked(4).joinToString(" ").ifEmpty { "0..." },
            style = MaterialTheme.typography.displayLarge,
            modifier =
                Modifier.padding(8.dp).semantics {
                    contentDescription = number.toList().joinToString(" ")
                    liveRegion = LiveRegionMode.Polite
                },
        )
        Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            keys.chunked(3).forEach { row ->
                Row(Modifier.weight(1f).fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    row.forEach { key ->
                        Box(
                            contentAlignment = Alignment.Center,
                            modifier =
                                Modifier
                                    .weight(1f)
                                    .fillMaxHeight()
                                    .clip(RoundedCornerShape(14.dp))
                                    .border(3.dp, palette.accent, RoundedCornerShape(14.dp))
                                    .clickable {
                                        when (key) {
                                            "DEL" -> number = number.dropLast(1)
                                            "OK" -> if (number.length >= 11) onSubmit(number)
                                            else -> if (number.length < 14) number += key
                                        }
                                    },
                        ) {
                            Text(key, fontSize = if (key.length > 1) 26.sp else 40.sp, fontWeight = FontWeight.Black, color = palette.ink)
                        }
                    }
                }
            }
        }
    }
}
