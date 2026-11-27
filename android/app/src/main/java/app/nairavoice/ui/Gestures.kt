package app.nairavoice.ui

import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.math.abs

/**
 * The fixed gesture set from the build doc, the same on every screen:
 * hold to talk, double tap to repeat, triple tap for Naira Eye, swipe left to
 * go back or cancel. Taps are counted over a short window so a double tap is
 * never mistaken for two single taps.
 */
fun Modifier.nairaGestures(
    onHoldStart: () -> Unit = {},
    onHoldEnd: () -> Unit = {},
    onTaps: (count: Int) -> Unit = {},
    onSwipeLeft: () -> Unit = {},
    holdMillis: Long = 250,
    tapWindowMillis: Long = 400,
): Modifier =
    composed {
        val scope = rememberCoroutineScope()
        val swipePx = with(LocalDensity.current) { 96.dp.toPx() }
        val slopPx = with(LocalDensity.current) { 16.dp.toPx() }
        val taps = remember { TapCounter() }
        pointerInput(Unit) {
            awaitEachGesture {
                val down = awaitFirstDown(requireUnconsumed = false)
                val start = down.position
                var holding = false
                var moved = false
                var dx = 0f
                while (true) {
                    val event =
                        if (holding || moved) {
                            awaitPointerEvent()
                        } else {
                            withTimeoutOrNull(holdMillis) { awaitPointerEvent() }
                        }
                    if (event == null) {
                        holding = true
                        onHoldStart()
                        continue
                    }
                    val change = event.changes.firstOrNull { it.id == down.id } ?: break
                    dx = change.position.x - start.x
                    if (!holding && abs(dx) > slopPx) moved = true
                    if (!change.pressed) break
                }
                when {
                    holding -> onHoldEnd()
                    dx < -swipePx -> onSwipeLeft()
                    !moved ->
                        taps.tap(scope, tapWindowMillis) { count -> onTaps(count) }
                }
            }
        }
    }

private class TapCounter {
    private var count = 0
    private var job: Job? = null

    fun tap(
        scope: kotlinx.coroutines.CoroutineScope,
        window: Long,
        onSettled: (Int) -> Unit,
    ) {
        count++
        job?.cancel()
        job =
            scope.launch {
                delay(window)
                val settled = count
                count = 0
                onSettled(settled)
            }
    }
}
