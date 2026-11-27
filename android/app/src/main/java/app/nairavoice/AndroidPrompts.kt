package app.nairavoice

import android.content.Context
import app.nairavoice.assistant.LocalPrompts
import app.nairavoice.assistant.Prompt

/** Offline phrases from strings.xml, so they follow the device language resources. */
class AndroidPrompts(
    private val context: Context,
) : LocalPrompts {
    override fun text(
        prompt: Prompt,
        vararg args: Any,
    ): String {
        val id =
            when (prompt) {
                Prompt.NO_NETWORK -> R.string.say_no_network
                Prompt.GENERIC_ERROR -> R.string.say_generic_error
                Prompt.CANCELLED -> R.string.say_cancelled
                Prompt.ENTER_PIN -> R.string.say_enter_pin
                Prompt.SAY_YES_OR_NO -> R.string.say_yes_or_no
                Prompt.CHOOSE_AGAIN -> R.string.say_choose_again
                Prompt.EARPHONES_ASK -> R.string.say_earphones_ask
                Prompt.EARPHONES_DECLINED -> R.string.say_earphones_declined
                Prompt.MENU -> R.string.say_menu
                Prompt.MENU_SEND_HINT -> R.string.say_menu_send_hint
                Prompt.MENU_AIRTIME_HINT -> R.string.say_menu_airtime_hint
                Prompt.ALERT_NONE -> R.string.say_alert_none
                Prompt.ALERT_DEBIT -> R.string.say_alert_debit
                Prompt.ALERT_CREDIT -> R.string.say_alert_credit
                Prompt.ALERT_BALANCE -> R.string.say_alert_balance
                Prompt.ALERT_UNREADABLE -> R.string.say_alert_unreadable
                Prompt.MESSAGE_NONE -> R.string.say_message_none
                Prompt.HELPER_ASK_NAME -> R.string.say_helper_ask_name
                Prompt.HELPER_ASK_LIMIT -> R.string.say_helper_ask_limit
                Prompt.HELPER_NONE -> R.string.say_helper_none
                Prompt.NOTE_SAY -> R.string.say_note
                Prompt.NOTE_UNSURE -> R.string.say_note_unsure
                Prompt.NOTE_TOTAL -> R.string.say_note_total
            }
        return context.getString(id, *args)
    }
}
