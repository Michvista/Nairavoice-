package app.nairavoice

import android.Manifest
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.nairavoice.assistant.Mode
import app.nairavoice.ui.AppViewModel
import app.nairavoice.ui.LanguageScreen
import app.nairavoice.ui.NairaEyeScreen
import app.nairavoice.ui.PhoneScreen
import app.nairavoice.ui.PinPad
import app.nairavoice.ui.Stage
import app.nairavoice.ui.TalkScreen
import app.nairavoice.ui.theme.NairaVoiceTheme

class MainActivity : ComponentActivity() {
    private val model: AppViewModel by viewModels()

    private val permissions =
        registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        permissions.launch(arrayOf(Manifest.permission.RECORD_AUDIO, Manifest.permission.CAMERA, Manifest.permission.READ_SMS))
        handleShare(intent)
        setContent {
            NairaVoiceTheme(whiteOnBlack = model.whiteOnBlack) {
                val stage by model.stage.collectAsStateWithLifecycle()
                val caption by model.caption.collectAsStateWithLifecycle()
                val recording by model.recording.collectAsStateWithLifecycle()
                val nairaEye by model.nairaEye.collectAsStateWithLifecycle()
                val assistant by model.assistant.state.collectAsStateWithLifecycle()

                val eye = nairaEye
                val mode = assistant.mode
                when {
                    eye != null ->
                        NairaEyeScreen(
                            countMode = eye.countMode,
                            speak = model::speak,
                            haptic = model::haptic,
                            onClose = model::closeNairaEye,
                        )
                    stage == Stage.LANGUAGE -> LanguageScreen(onChoose = model::chooseLanguage)
                    stage == Stage.PHONE -> PhoneScreen(onSubmit = model::submitPhone)
                    stage == Stage.SET_PIN || stage == Stage.CONFIRM_PIN ->
                        PinPad(
                            title = stringResource(if (stage == Stage.SET_PIN) R.string.say_set_pin else R.string.say_set_pin_again),
                            onComplete = model::onboardingPin,
                            onCancel = {},
                            haptic = model::haptic,
                        )
                    mode is Mode.EnterPin ->
                        PinPad(
                            title = stringResource(R.string.label_enter_pin),
                            onComplete = model::paymentPin,
                            onCancel = model::swipeLeft,
                            haptic = model::haptic,
                        )
                    else ->
                        TalkScreen(
                            caption = caption,
                            recording = recording,
                            busy = assistant.busy,
                            onHoldStart = model::holdStart,
                            onHoldEnd = model::holdEnd,
                            onToggle = model::toggleTalk,
                            onTaps = model::taps,
                            onSwipeLeft = model::swipeLeft,
                            onRepeat = { model.taps(2) },
                            onNairaEye = { model.taps(3) },
                        )
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleShare(intent)
    }

    private fun handleShare(intent: Intent?) {
        if (intent?.action == Intent.ACTION_SEND) {
            intent.getStringExtra(Intent.EXTRA_TEXT)?.let(model::sharedText)
        }
    }
}
