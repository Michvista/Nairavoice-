package app.nairavoice.voice

import android.content.Context
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.media.MediaRecorder
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.speech.tts.TextToSpeech
import app.nairavoice.assistant.EarphoneDetector
import java.io.File
import java.util.Locale

/**
 * Speaks through Android text to speech. Self voicing means users who do not
 * run TalkBack still hear everything; TalkBack users also get the same text
 * through a polite live region on screen.
 */
class Speaker(
    context: Context,
) : TextToSpeech.OnInitListener {
    private val tts = TextToSpeech(context.applicationContext, this)
    private var ready = false
    private val queue = ArrayDeque<String>()
    var locale: Locale = Locale("en", "NG")
        set(value) {
            field = value
            if (ready) tts.language = value
        }

    override fun onInit(status: Int) {
        ready = status == TextToSpeech.SUCCESS
        if (ready) {
            if (tts.setLanguage(locale) < TextToSpeech.LANG_AVAILABLE) tts.language = Locale.UK
            while (queue.isNotEmpty()) speak(queue.removeFirst(), flush = false)
        }
    }

    fun speak(
        text: String,
        flush: Boolean = true,
    ) {
        if (!ready) {
            queue.addLast(text)
            return
        }
        val mode = if (flush) TextToSpeech.QUEUE_FLUSH else TextToSpeech.QUEUE_ADD
        tts.speak(text, mode, null, text.hashCode().toString())
    }

    /** Barge in: the user can interrupt at any time by holding to talk. */
    fun stop() = tts.stop()

    fun shutdown() = tts.shutdown()
}

/** Records one command while the button is held: 16 kHz mono, Opus where available. */
class Recorder(
    private val context: Context,
) {
    private var recorder: MediaRecorder? = null
    private var file: File? = null

    val mediaType: String get() = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) "audio/ogg" else "audio/mp4"

    fun start() {
        stopQuietly()
        val target = File.createTempFile("command", ".audio", context.cacheDir)
        val media =
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                MediaRecorder(context)
            } else {
                @Suppress("DEPRECATION")
                MediaRecorder()
            }
        media.setAudioSource(MediaRecorder.AudioSource.VOICE_RECOGNITION)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            media.setOutputFormat(MediaRecorder.OutputFormat.OGG)
            media.setAudioEncoder(MediaRecorder.AudioEncoder.OPUS)
        } else {
            media.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
            media.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
        }
        media.setAudioChannels(1)
        media.setAudioSamplingRate(16_000)
        media.setAudioEncodingBitRate(16_000)
        media.setOutputFile(target.absolutePath)
        media.prepare()
        media.start()
        recorder = media
        file = target
    }

    /** Stops and returns the audio. The file is deleted at once: no audio is kept. */
    fun stop(): ByteArray? {
        val media = recorder ?: return null
        val target = file
        recorder = null
        file = null
        return try {
            media.stop()
            target?.readBytes()
        } catch (e: RuntimeException) {
            null // released too quickly: nothing was recorded
        } finally {
            media.release()
            target?.delete()
        }
    }

    private fun stopQuietly() {
        runCatching { stop() }
    }
}

class Haptics(
    context: Context,
) {
    private val vibrator: Vibrator =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            context.getSystemService(VibratorManager::class.java).defaultVibrator
        } else {
            @Suppress("DEPRECATION")
            context.getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
        }

    fun play(haptic: Haptic) {
        if (!vibrator.hasVibrator()) return
        vibrator.vibrate(VibrationEffect.createWaveform(HapticTimings.waveform(haptic), -1))
    }
}

class AudioRouteEarphones(
    context: Context,
) : EarphoneDetector {
    private val audio = context.getSystemService(AudioManager::class.java)
    private val privateOutputs =
        setOf(
            AudioDeviceInfo.TYPE_WIRED_HEADPHONES,
            AudioDeviceInfo.TYPE_WIRED_HEADSET,
            AudioDeviceInfo.TYPE_BLUETOOTH_A2DP,
            AudioDeviceInfo.TYPE_BLUETOOTH_SCO,
            AudioDeviceInfo.TYPE_USB_HEADSET,
        )

    override fun connected(): Boolean = audio.getDevices(AudioManager.GET_DEVICES_OUTPUTS).any { it.type in privateOutputs }
}
