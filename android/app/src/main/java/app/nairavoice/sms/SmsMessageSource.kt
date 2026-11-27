package app.nairavoice.sms

import android.content.Context
import android.content.pm.PackageManager
import android.provider.Telephony
import androidx.core.content.ContextCompat
import app.nairavoice.assistant.MessageSource
import app.nairavoice.assistant.RawMessage

/**
 * Reads the SMS inbox on the device, only with the READ_SMS permission the
 * user granted, and only the newest messages. Nothing is uploaded except a
 * message the user explicitly asks Scam Guard to check.
 */
class SmsMessageSource(
    private val context: Context,
    private val parser: AlertParser = AlertParser(),
    private val scanLimit: Int = 30,
) : MessageSource {
    /** Text shared into the app (for example from WhatsApp) takes priority for Scam Guard. */
    @Volatile var sharedText: String? = null

    private fun allowed() =
        ContextCompat.checkSelfPermission(context, android.Manifest.permission.READ_SMS) ==
            PackageManager.PERMISSION_GRANTED

    private fun newest(): List<RawMessage> {
        if (!allowed()) return emptyList()
        val messages = mutableListOf<RawMessage>()
        context.contentResolver
            .query(
                Telephony.Sms.Inbox.CONTENT_URI,
                arrayOf(Telephony.Sms.ADDRESS, Telephony.Sms.BODY),
                null,
                null,
                "${Telephony.Sms.DATE} DESC",
            )?.use { cursor ->
                while (cursor.moveToNext() && messages.size < scanLimit) {
                    messages += RawMessage(cursor.getString(0).orEmpty(), cursor.getString(1).orEmpty())
                }
            }
        return messages
    }

    override fun latestAlert(): BankAlert? = newest().firstNotNullOfOrNull { parser.parse(it.sender, it.body) }

    override fun latestMessage(): RawMessage? = sharedText?.let { RawMessage("shared", it) } ?: newest().firstOrNull()
}
