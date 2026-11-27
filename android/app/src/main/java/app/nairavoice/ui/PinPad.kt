package app.nairavoice.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.nairavoice.R
import app.nairavoice.pin.PinEntry
import app.nairavoice.ui.theme.LocalPalette
import app.nairavoice.voice.Haptic

/**
 * Fixed 3 by 4 pad that fills the screen. Positions never move, each press
 * gives a haptic tick, and no digit is ever spoken: the screen reader hears
 * "2 of 4 entered". Swipe left on the pad cancels.
 */
@Composable
fun PinPad(
    title: String,
    onComplete: (String) -> Unit,
    onCancel: () -> Unit,
    haptic: (Haptic) -> Unit,
    modifier: Modifier = Modifier,
) {
    val palette = LocalPalette.current
    val entry = remember { PinEntry() }
    var entered by remember { mutableIntStateOf(0) }
    val progress = stringResource(R.string.cd_pin_progress, entered)
    val keys = listOf("1", "2", "3", "4", "5", "6", "7", "8", "9", "", "0", "DEL")

    Column(
        modifier =
            modifier
                .fillMaxSize()
                .nairaGestures(onSwipeLeft = {
                    entry.clear()
                    entered = 0
                    onCancel()
                })
                .padding(12.dp),
    ) {
        Text(title, style = MaterialTheme.typography.headlineMedium, modifier = Modifier.padding(8.dp))
        Row(
            horizontalArrangement = Arrangement.spacedBy(16.dp),
            modifier =
                Modifier
                    .padding(8.dp)
                    .semantics {
                        contentDescription = progress
                        liveRegion = LiveRegionMode.Polite
                    },
        ) {
            repeat(entry.length) { index ->
                Box(
                    Modifier
                        .size(22.dp)
                        .clip(CircleShape)
                        .border(3.dp, palette.accent, CircleShape)
                        .background(if (index < entered) palette.accent else palette.background),
                )
            }
        }
        Spacer(Modifier.height(8.dp))
        val pinPadLabel = stringResource(R.string.cd_pin_pad)
        val deleteLabel = stringResource(R.string.cd_pin_delete)
        Column(
            Modifier
                .fillMaxSize()
                .semantics { contentDescription = pinPadLabel },
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            keys.chunked(3).forEach { row ->
                Row(Modifier.weight(1f).fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    row.forEach { key ->
                        val label = if (key == "DEL") deleteLabel else key
                        Box(
                            contentAlignment = Alignment.Center,
                            modifier =
                                Modifier
                                    .weight(1f)
                                    .fillMaxHeight()
                                    .clip(RoundedCornerShape(14.dp))
                                    .then(
                                        if (key.isEmpty()) {
                                            Modifier
                                        } else {
                                            Modifier
                                                .border(3.dp, palette.accent, RoundedCornerShape(14.dp))
                                                .semantics { contentDescription = label }
                                                .clickable {
                                                    haptic(Haptic.Tick)
                                                    if (key == "DEL") {
                                                        entry.delete()
                                                    } else {
                                                        entry.press(key.toInt())?.let { pin ->
                                                            entered = 0
                                                            onComplete(pin)
                                                            return@clickable
                                                        }
                                                    }
                                                    entered = entry.entered
                                                }
                                        },
                                    ),
                        ) {
                            if (key.isNotEmpty()) {
                                Text(
                                    text = key,
                                    fontSize = if (key == "DEL") 26.sp else 40.sp,
                                    fontWeight = FontWeight.Black,
                                    color = palette.ink,
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
