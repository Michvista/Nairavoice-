package app.nairavoice.ui

import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import app.nairavoice.R
import app.nairavoice.nairaeye.FrameVoter
import app.nairavoice.nairaeye.MoneyCounter
import app.nairavoice.nairaeye.NoteClassifier
import app.nairavoice.nairaeye.VoteResult
import app.nairavoice.ui.theme.LocalPalette
import app.nairavoice.voice.Haptic
import app.nairavoice.voice.NairaWords
import java.util.concurrent.Executors

private const val DARK_LUMA = 60

/**
 * Point the camera at a note: the phone says the value and buzzes its
 * pattern. Works offline. In count mode it keeps a running total.
 */
@Composable
fun NairaEyeScreen(
    countMode: Boolean,
    speak: (String) -> Unit,
    haptic: (Haptic) -> Unit,
    onClose: () -> Unit,
) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val palette = LocalPalette.current
    val voter = remember { FrameVoter() }
    val counter = remember { MoneyCounter() }
    var total by remember { mutableLongStateOf(0L) }
    val hold = stringResource(R.string.say_note_hold)
    val unsure = stringResource(R.string.say_note_unsure)
    val missing = stringResource(R.string.say_note_model_missing)
    val description = stringResource(R.string.cd_naira_eye)
    val totalLabel = stringResource(R.string.cd_count_total)
    val preview = remember { PreviewView(context) }

    DisposableEffect(Unit) {
        val classifier = NoteClassifier.load(context)
        if (classifier == null) speak(missing) else speak(hold)
        val executor = Executors.newSingleThreadExecutor()
        val providerFuture = ProcessCameraProvider.getInstance(context)
        var camera: Camera? = null
        providerFuture.addListener({
            val provider = providerFuture.get()
            val previewUseCase = Preview.Builder().build().also { it.surfaceProvider = preview.surfaceProvider }
            val analysis =
                ImageAnalysis
                    .Builder()
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                    .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
                    .build()
            analysis.setAnalyzer(executor) { image ->
                image.use { frame ->
                    // Torch on in low light, as the doc asks.
                    camera?.cameraControl?.enableTorch(averageLuma(frame) < DARK_LUMA)
                    val model = classifier ?: return@use
                    val bitmap = frame.toBitmap()
                    when (val vote = voter.offer(model.classify(bitmap))) {
                        is VoteResult.Confident -> {
                            haptic(vote.denomination.haptic)
                            val note = context.getString(R.string.say_note, NairaWords.naira(vote.denomination.naira.toLong()))
                            if (countMode) {
                                total = counter.add(vote.denomination)
                                speak(note + " " + context.getString(R.string.say_note_total, NairaWords.naira(total) + " naira"))
                            } else {
                                speak(note)
                            }
                        }
                        VoteResult.Unsure -> speak(unsure)
                        VoteResult.Waiting -> Unit
                    }
                }
            }
            provider.unbindAll()
            camera = provider.bindToLifecycle(lifecycleOwner, CameraSelector.DEFAULT_BACK_CAMERA, previewUseCase, analysis)
        }, ContextCompat.getMainExecutor(context))
        onDispose {
            runCatching { providerFuture.get().unbindAll() }
            executor.shutdown()
            classifier?.close()
        }
    }

    Box(
        Modifier
            .fillMaxSize()
            .nairaGestures(onSwipeLeft = onClose, onTaps = { if (it == 2) voter.reset() }),
    ) {
        AndroidView(
            factory = { preview },
            modifier = Modifier.fillMaxSize().semantics { contentDescription = description },
        )
        Column(Modifier.align(Alignment.BottomStart).fillMaxWidth().padding(16.dp)) {
            if (countMode) {
                Text(
                    text = stringResource(R.string.label_count_mode) + ": ₦" + "%,d".format(total),
                    style = MaterialTheme.typography.displayLarge,
                    color = palette.ink,
                    modifier =
                        Modifier.semantics {
                            contentDescription = "$totalLabel ${NairaWords.naira(total)} naira"
                            liveRegion = LiveRegionMode.Polite
                        },
                )
            }
        }
    }
}

private fun averageLuma(image: ImageProxy): Int {
    val buffer = image.planes[0].buffer
    val step = 4 * 64 // sample every 64th RGBA pixel
    var sum = 0L
    var n = 0
    var i = 0
    while (i + 2 < buffer.limit()) {
        val r = buffer.get(i).toInt() and 0xFF
        val g = buffer.get(i + 1).toInt() and 0xFF
        val b = buffer.get(i + 2).toInt() and 0xFF
        sum += (r * 299 + g * 587 + b * 114) / 1000
        n++
        i += step
    }
    buffer.rewind()
    return if (n == 0) 255 else (sum / n).toInt()
}
