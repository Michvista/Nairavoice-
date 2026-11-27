package app.nairavoice.assistant

import app.nairavoice.sms.BankAlert
import app.nairavoice.voice.Haptic

/** Things the assistant needs from the device, as interfaces so it runs in unit tests. */
interface AssistantOutput {
    fun speak(text: String)

    fun haptic(haptic: Haptic)

    fun openNairaEye(countMode: Boolean)
}

interface EarphoneDetector {
    fun connected(): Boolean
}

data class RawMessage(
    val sender: String,
    val body: String,
)

interface MessageSource {
    /** The newest alert from a known bank sender, parsed on the device. */
    fun latestAlert(): BankAlert?

    /** The newest SMS of any kind, for Scam Guard. */
    fun latestMessage(): RawMessage?
}

/** Phrases the app must be able to say with no network. */
enum class Prompt {
    NO_NETWORK,
    GENERIC_ERROR,
    CANCELLED,
    ENTER_PIN,
    SAY_YES_OR_NO,
    CHOOSE_AGAIN,
    EARPHONES_ASK,
    EARPHONES_DECLINED,
    MENU,
    MENU_SEND_HINT,
    MENU_AIRTIME_HINT,
    ALERT_NONE,
    ALERT_DEBIT,
    ALERT_CREDIT,
    ALERT_BALANCE,
    ALERT_UNREADABLE,
    MESSAGE_NONE,
    HELPER_ASK_NAME,
    HELPER_ASK_LIMIT,
    HELPER_NONE,
    NOTE_SAY,
    NOTE_UNSURE,
    NOTE_TOTAL,
}

interface LocalPrompts {
    fun text(
        prompt: Prompt,
        vararg args: Any,
    ): String
}

/** Words that mean yes or no, across the supported languages. Reviewed by native speakers in week 1. */
object YesNo {
    private val yes =
        setOf("yes", "yeah", "yep", "ok", "okay", "sure", "correct", "approve", "continue", "beeni", "bẹẹni", "ee", "eh", "i")
    private val no = setOf("no", "nope", "dont", "don't", "cancel", "rara", "mba", "a'a", "aa", "leave")

    fun read(text: String): Boolean? {
        val words = text.lowercase().split(Regex("[^\\p{L}']+")).filter { it.isNotBlank() }.toSet()
        val saysNo = words.any { it in no }
        val saysYes = words.any { it in yes }
        return when {
            saysNo && !saysYes -> false
            saysYes && !saysNo -> true
            else -> null
        }
    }
}
