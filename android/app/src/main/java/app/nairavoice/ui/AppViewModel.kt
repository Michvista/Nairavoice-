package app.nairavoice.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import app.nairavoice.NairaVoiceApplication
import app.nairavoice.R
import app.nairavoice.assistant.Assistant
import app.nairavoice.assistant.AssistantOutput
import app.nairavoice.data.ApiException
import app.nairavoice.data.OfflineException
import app.nairavoice.data.User
import app.nairavoice.voice.Haptic
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.util.Locale

enum class Stage { LOADING, LANGUAGE, PHONE, SET_PIN, CONFIRM_PIN, TUTORIAL, READY }

data class NairaEyeRequest(
    val countMode: Boolean,
)

val LANGUAGES = listOf("en", "pcm", "yo", "ha", "ig")

class AppViewModel(
    application: Application,
) : AndroidViewModel(application),
    AssistantOutput {
    private val container = (application as NairaVoiceApplication).container
    private val app = application

    private val _stage = MutableStateFlow(Stage.LOADING)
    val stage: StateFlow<Stage> = _stage.asStateFlow()

    private val _recording = MutableStateFlow(false)
    val recording: StateFlow<Boolean> = _recording.asStateFlow()

    private val _nairaEye = MutableStateFlow<NairaEyeRequest?>(null)
    val nairaEye: StateFlow<NairaEyeRequest?> = _nairaEye.asStateFlow()

    private val _caption = MutableStateFlow("")
    val caption: StateFlow<String> = _caption.asStateFlow()

    val whiteOnBlack: Boolean get() = container.session.highContrastWhite

    private var user: User? = null
    private var firstPin: String? = null
    private var phone: String? = null

    val assistant =
        Assistant(
            api = container.api,
            output = this,
            prompts = container.prompts,
            earphones = container.earphones,
            messages = container.messages,
            speakAloudAllowed = { user?.speakAmountsWithoutEarphones == true },
        )

    init {
        container.speaker.locale = localeFor(container.session.language ?: "en")
        viewModelScope.launch { restore() }
    }

    private suspend fun restore() {
        if (container.session.token == null) return startOnboarding()
        try {
            val me = container.api.me()
            user = me
            _stage.value = if (me.pinSet) Stage.READY else Stage.SET_PIN
            if (me.pinSet) assistant.checkHelperRequests() else speak(app.getString(R.string.say_set_pin))
        } catch (e: ApiException) {
            container.session.token = null
            startOnboarding()
        } catch (e: OfflineException) {
            _stage.value = Stage.READY
            speak(app.getString(R.string.say_no_network))
        }
    }

    private fun startOnboarding() {
        _stage.value = Stage.LANGUAGE
        speak(app.getString(R.string.say_welcome))
    }

    // AssistantOutput

    override fun speak(text: String) {
        _caption.value = text
        container.speaker.speak(text)
    }

    override fun haptic(haptic: Haptic) = container.haptics.play(haptic)

    override fun openNairaEye(countMode: Boolean) {
        _nairaEye.value = NairaEyeRequest(countMode)
    }

    fun closeNairaEye() {
        _nairaEye.value = null
    }

    // Onboarding

    fun chooseLanguage(index: Int) {
        val code = LANGUAGES.getOrNull(index) ?: return
        container.session.language = code
        container.speaker.locale = localeFor(code)
        _stage.value = Stage.PHONE
        speak(app.getString(R.string.say_tutorial_done))
    }

    fun submitPhone(number: String) {
        phone = number
        viewModelScope.launch {
            try {
                val otp = container.api.requestOtp(number)
                // Sandbox: the code comes back in the response. On a real
                // device build this is where the SMS Retriever API fills it.
                val code = otp.sandboxOtp ?: return@launch speak(app.getString(R.string.say_generic_error))
                val signedIn = container.api.verifyOtp(number, code)
                user = signedIn.user
                container.session.language?.let { user = container.api.updateLanguage(it) }
                if (signedIn.user.pinSet) {
                    _stage.value = Stage.TUTORIAL
                    speak(app.getString(R.string.say_tutorial))
                } else {
                    _stage.value = Stage.SET_PIN
                    speak(app.getString(R.string.say_set_pin))
                }
            } catch (e: ApiException) {
                haptic(Haptic.Error)
                speak(e.speech?.text ?: app.getString(R.string.say_generic_error))
            } catch (e: OfflineException) {
                haptic(Haptic.Error)
                speak(app.getString(R.string.say_no_network))
            }
        }
    }

    fun onboardingPin(pin: String) {
        when (_stage.value) {
            Stage.SET_PIN -> {
                firstPin = pin
                _stage.value = Stage.CONFIRM_PIN
                speak(app.getString(R.string.say_set_pin_again))
            }
            Stage.CONFIRM_PIN -> {
                if (pin != firstPin) {
                    firstPin = null
                    _stage.value = Stage.SET_PIN
                    haptic(Haptic.Error)
                    return speak(app.getString(R.string.say_pin_mismatch))
                }
                firstPin = null
                viewModelScope.launch {
                    try {
                        container.api.setPin(pin)
                        haptic(Haptic.Success)
                        _stage.value = Stage.TUTORIAL
                        speak(app.getString(R.string.say_tutorial))
                    } catch (e: ApiException) {
                        _stage.value = Stage.SET_PIN
                        haptic(Haptic.Error)
                        speak(e.speech?.text ?: app.getString(R.string.say_generic_error))
                    } catch (e: OfflineException) {
                        speak(app.getString(R.string.say_no_network))
                    }
                }
            }
            else -> Unit
        }
    }

    // Talking

    fun holdStart() {
        container.speaker.stop() // barge in
        runCatching { container.recorder.start() }
            .onSuccess {
                _recording.value = true
                haptic(Haptic.Listening)
            }.onFailure { speak(app.getString(R.string.say_permissions)) }
    }

    fun holdEnd() {
        if (!_recording.value) return
        _recording.value = false
        val audio = container.recorder.stop() ?: return
        val language = container.session.language
        viewModelScope.launch {
            assistant.onAudio(audio, container.recorder.mediaType, language)
            if (_stage.value == Stage.TUTORIAL) {
                _stage.value = Stage.READY
                speak(app.getString(R.string.say_ready))
            }
        }
    }

    /** TalkBack users activate the talk area with a double tap: start, then stop. */
    fun toggleTalk() = if (_recording.value) holdEnd() else holdStart()

    fun taps(count: Int) {
        when (count) {
            2 -> assistant.repeat()
            3 -> openNairaEye(countMode = false)
        }
    }

    fun swipeLeft() {
        if (_nairaEye.value != null) return closeNairaEye()
        viewModelScope.launch { assistant.cancel() }
    }

    fun paymentPin(pin: String) {
        viewModelScope.launch { assistant.onPin(pin) }
    }

    fun sharedText(text: String) {
        container.messages.sharedText = text
    }

    override fun onCleared() {
        container.speaker.stop()
        super.onCleared()
    }

    private fun localeFor(code: String): Locale =
        when (code) {
            "yo" -> Locale("yo", "NG")
            "ha" -> Locale("ha", "NG")
            "ig" -> Locale("ig", "NG")
            else -> Locale("en", "NG")
        }
}
