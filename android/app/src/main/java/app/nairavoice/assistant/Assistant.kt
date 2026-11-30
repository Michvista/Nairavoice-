package app.nairavoice.assistant

import app.nairavoice.data.ApiException
import app.nairavoice.data.Beneficiary
import app.nairavoice.data.IntentResult
import app.nairavoice.data.NairaVoiceApi
import app.nairavoice.data.OfflineException
import app.nairavoice.data.Payment
import app.nairavoice.data.Speech
import app.nairavoice.sms.AlertType
import app.nairavoice.voice.Haptic
import app.nairavoice.voice.NairaWords
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

/** What the assistant is waiting for. */
sealed interface Mode {
    data object Idle : Mode

    data class ChooseAmount(
        val result: IntentResult,
    ) : Mode

    data class ChooseRecipient(
        val amountKobo: Long,
        val matches: List<Beneficiary>,
    ) : Mode

    data class ConfirmIntent(
        val result: IntentResult,
    ) : Mode

    data class SpeakAloud(
        val action: AmountsAction,
    ) : Mode

    data class SecondConfirm(
        val payment: Payment,
    ) : Mode

    data class ApproveHelperRequest(
        val payment: Payment,
    ) : Mode

    data class EnterPin(
        val purpose: PinPurpose,
    ) : Mode

    data object HelperPhone : Mode

    data class HelperName(
        val phone: String,
    ) : Mode

    data class HelperLimit(
        val phone: String,
        val name: String,
    ) : Mode

    data object Menu : Mode
}

sealed interface PinPurpose {
    data class ConfirmPayment(
        val payment: Payment,
        val secondConfirmation: Boolean,
    ) : PinPurpose

    data class AddHelper(
        val name: String,
        val phone: String,
        val limitKobo: Long,
    ) : PinPurpose
}

sealed interface AmountsAction {
    data object Balance : AmountsAction

    data class Transactions(
        val count: Int,
    ) : AmountsAction
}

data class AssistantState(
    val mode: Mode = Mode.Idle,
    val lastSpoken: String = "",
    val busy: Boolean = false,
)

/**
 * The conversation. Pure Kotlin: no Android types, so every voice journey in
 * the build doc is covered by unit tests with a fake API.
 *
 * Rules it keeps:
 * * It never guesses an amount or a recipient; it asks one short question.
 * * No money moves without the PIN pad; voice alone can never approve.
 * * Amounts are not spoken out loud without earphones unless the user agreed.
 * * Every failure says what to do next, and two misunderstandings in a row
 *   fall back to a numbered menu read aloud.
 */
class Assistant(
    private val api: NairaVoiceApi,
    private val output: AssistantOutput,
    private val prompts: LocalPrompts,
    private val earphones: EarphoneDetector,
    private val messages: MessageSource,
    private val speakAloudAllowed: () -> Boolean,
) {
    private val _state = MutableStateFlow(AssistantState())
    val state: StateFlow<AssistantState> = _state.asStateFlow()

    private var misunderstandings = 0
    private var lastAlertRaw: String? = null

    val mode: Mode get() = _state.value.mode

    // Entry points

    suspend fun onAudio(
        audio: ByteArray,
        mediaType: String,
        language: String?,
    ) = guarded {
        val command = api.voiceCommand(audio, mediaType, language)
        handle(command.transcript.text, command.result)
    }

    /** Text typed or forwarded instead of spoken (also used by the mock speech provider). */
    suspend fun onText(
        text: String,
        language: String?,
    ) = guarded { handle(text, api.parse(text, language)) }

    suspend fun onPin(pin: String) =
        guarded {
            when (val current = mode) {
                is Mode.EnterPin -> submitPin(current.purpose, pin)
                else -> Unit
            }
        }

    /** Swipe left, or the user said cancel. Nothing ever moves after this. */
    suspend fun cancel() =
        guarded {
            pendingPayment()?.let { runCatching { api.cancel(it.id) } }
            setMode(Mode.Idle)
            say(prompts.text(Prompt.CANCELLED))
        }

    fun repeat() {
        val last = _state.value.lastSpoken
        if (last.isNotEmpty()) output.speak(last)
    }

    /** Called when the app opens or resumes: a helper may be waiting for approval. */
    suspend fun checkHelperRequests() =
        guarded {
            if (mode != Mode.Idle) return@guarded
            val request = api.pending().firstOrNull { it.requestedByHelper } ?: return@guarded
            setMode(Mode.ApproveHelperRequest(request))
            say(request.speech)
        }

    // Dispatch

    internal suspend fun handle(
        text: String,
        result: IntentResult,
    ) {
        when (result.intent) {
            "cancel" -> return cancelInline()
            "repeat" -> return repeat()
        }
        // A clear new request while a question is open wins over waiting:
        // drop the question (cancelling any staged payment) and do the new
        // thing. Yes, no, a chosen name or an offered amount still answer it.
        val open = mode
        if (open != Mode.Idle && open !is Mode.EnterPin && isNewRequest(open, text, result)) {
            pendingPayment()?.let { runCatching { api.cancel(it.id) } }
            setMode(Mode.Idle)
            return dispatch(result, confirmed = false)
        }
        when (val current = mode) {
            is Mode.ChooseAmount -> chooseAmount(current, text, result)
            is Mode.ChooseRecipient -> chooseRecipient(current, text)
            is Mode.ConfirmIntent -> yesNo(text) { if (it) dispatch(current.result, confirmed = true) else cancelInline() }
            is Mode.SpeakAloud -> yesNo(text) { allowed -> if (allowed) speakAmounts(current.action) else declineAloud() }
            is Mode.SecondConfirm -> yesNo(text) { if (it) askPin(current.payment, true) else cancelInline() }
            is Mode.ApproveHelperRequest ->
                yesNo(text) {
                    if (it) askPin(current.payment, current.payment.requiresSecondConfirm) else cancelInline()
                }
            is Mode.HelperPhone -> helperPhone(result)
            is Mode.HelperName -> helperName(current, text)
            is Mode.HelperLimit -> helperLimit(current, result)
            is Mode.Menu -> menu(text)
            is Mode.EnterPin -> say(prompts.text(Prompt.ENTER_PIN))
            Mode.Idle -> dispatch(result, confirmed = false)
        }
    }

    private fun isNewRequest(
        open: Mode,
        text: String,
        result: IntentResult,
    ): Boolean {
        if (result.intent in setOf("unknown", "cancel", "repeat") || result.confidence < 0.7) return false
        if (YesNo.read(text) != null) return false
        if (open is Mode.HelperPhone || open is Mode.HelperName || open is Mode.HelperLimit) return false
        val spoken = result.slots.amountKobo
        if (open is Mode.ChooseAmount && spoken != null && spoken in open.result.slots.amountCandidatesKobo) return false
        if (open is Mode.Menu && Regex("\\b(one|two|three|1|2|3)\\b", RegexOption.IGNORE_CASE).containsMatchIn(text)) return false
        return true
    }

    private suspend fun dispatch(
        result: IntentResult,
        confirmed: Boolean,
    ) {
        if (result.intent == "unknown") return misunderstood(result.speech)
        misunderstandings = 0
        if (!confirmed && result.speech?.key == "confirm_intent") {
            setMode(Mode.ConfirmIntent(result))
            return say(result.speech)
        }
        when (result.intent) {
            "send_money" -> sendMoney(result)
            "buy_airtime" -> buyAirtime(result)
            "check_balance" -> amounts(AmountsAction.Balance)
            "last_transactions" -> amounts(AmountsAction.Transactions(result.slots.count ?: 5))
            "read_alert" -> readAlert()
            "more_detail" -> say(lastAlertRaw ?: prompts.text(Prompt.ALERT_NONE))
            "check_message" -> checkMessage()
            "identify_note" -> output.openNairaEye(countMode = false)
            "count_money" -> output.openNairaEye(countMode = true)
            "add_helper" -> addHelper(result)
            "remove_helper" -> removeHelper()
            "help" -> showMenu()
            else -> result.speech?.let { say(it) } ?: misunderstood(null)
        }
    }

    // Send money

    private suspend fun sendMoney(result: IntentResult) {
        val speech = result.speech
        when (speech?.key) {
            "ask_amount_ambiguous", "ask_amount_several" -> {
                setMode(Mode.ChooseAmount(result))
                return say(speech)
            }
            "recipient_choice" -> {
                setMode(Mode.ChooseRecipient(result.slots.amountKobo ?: return say(speech), result.recipientMatches))
                return say(speech)
            }
            null -> Unit
            else -> {
                setMode(Mode.Idle)
                return say(speech)
            }
        }
        val amount = result.slots.amountKobo ?: return say(prompts.text(Prompt.MENU_SEND_HINT))
        val account = result.slots.accountNumber
        val bank = result.slots.bankCode
        when {
            account != null && bank != null -> startPayment(api.createTransfer(account, bank, amount))
            result.recipientMatches.size == 1 -> {
                val match = result.recipientMatches.single()
                startPayment(api.createTransfer(match.accountNumber, match.bankCode, amount))
            }
            else -> say(prompts.text(Prompt.MENU_SEND_HINT))
        }
    }

    private suspend fun chooseAmount(
        current: Mode.ChooseAmount,
        text: String,
        result: IntentResult,
    ) {
        val options = current.result.slots.amountCandidatesKobo
        val spoken = result.slots.amountKobo
        val lowered = text.lowercase()
        val chosen =
            when {
                spoken != null && spoken in options -> spoken
                "first" in lowered -> options.first()
                "second" in lowered || "last" in lowered -> options.last()
                "thousand" in lowered && options.size == 2 -> options.max()
                else -> null
            } ?: return say(prompts.text(Prompt.CHOOSE_AGAIN))
        val resolved =
            current.result.copy(
                slots = current.result.slots.copy(amountKobo = chosen, amountCandidatesKobo = listOf(chosen)),
                speech = null,
            )
        setMode(Mode.Idle)
        if (resolved.recipientMatches.size > 1) {
            setMode(Mode.ChooseRecipient(chosen, resolved.recipientMatches))
            return say(prompts.text(Prompt.CHOOSE_AGAIN))
        }
        sendMoney(resolved)
    }

    private suspend fun chooseRecipient(
        current: Mode.ChooseRecipient,
        text: String,
    ) {
        val words = text.lowercase().split(Regex("\\W+")).filter { it.length > 1 }.toSet()
        val picked =
            current.matches.filter { match ->
                val names = (match.accountName + " " + match.bankName).lowercase().split(Regex("\\W+")).toSet()
                words.any { it in names }
            }
        if (picked.size != 1) return say(prompts.text(Prompt.CHOOSE_AGAIN))
        val match = picked.single()
        setMode(Mode.Idle)
        startPayment(api.createTransfer(match.accountNumber, match.bankCode, current.amountKobo))
    }

    private fun startPayment(payment: Payment) {
        say(payment.speech)
        if (payment.requiresSecondConfirm) {
            setMode(Mode.SecondConfirm(payment))
            payment.secondConfirmSpeech?.let { say(it) }
        } else {
            setMode(Mode.EnterPin(PinPurpose.ConfirmPayment(payment, secondConfirmation = false)))
        }
    }

    private fun askPin(
        payment: Payment,
        second: Boolean,
    ) {
        setMode(Mode.EnterPin(PinPurpose.ConfirmPayment(payment, second)))
        say(prompts.text(Prompt.ENTER_PIN))
    }

    private suspend fun submitPin(
        purpose: PinPurpose,
        pin: String,
    ) {
        try {
            when (purpose) {
                is PinPurpose.ConfirmPayment -> {
                    val done = api.confirm(purpose.payment.id, pin, purpose.secondConfirmation)
                    setMode(Mode.Idle)
                    output.haptic(Haptic.Success)
                    say(done.speech)
                }
                is PinPurpose.AddHelper -> {
                    val helper = api.addHelper(purpose.name, purpose.phone, purpose.limitKobo, pin)
                    setMode(Mode.Idle)
                    output.haptic(Haptic.Success)
                    helper.speech?.let { say(it) }
                }
            }
        } catch (e: ApiException) {
            // A wrong PIN keeps the pad open; anything else ends the flow.
            if (e.code != "wrong_pin") setMode(Mode.Idle)
            throw e
        }
    }

    // Airtime

    private suspend fun buyAirtime(result: IntentResult) {
        result.speech?.let { if (result.slots.amountKobo == null) return say(it) }
        val amount = result.slots.amountKobo ?: return say(prompts.text(Prompt.MENU_AIRTIME_HINT))
        startPayment(api.createAirtime(amount, result.slots.network ?: "mtn"))
    }

    // Balance and transactions, with the earphone rule

    private suspend fun amounts(action: AmountsAction) {
        if (!earphones.connected() && !speakAloudAllowed()) {
            setMode(Mode.SpeakAloud(action))
            return say(prompts.text(Prompt.EARPHONES_ASK))
        }
        speakAmounts(action)
    }

    private suspend fun speakAmounts(action: AmountsAction) {
        setMode(Mode.Idle)
        when (action) {
            AmountsAction.Balance -> say(api.balance().speech)
            is AmountsAction.Transactions -> {
                val list = api.transactions(action.count)
                say((listOf(list.speech.text) + list.items.map { it.speech.text }).joinToString(" "))
            }
        }
    }

    private fun declineAloud() {
        setMode(Mode.Idle)
        say(prompts.text(Prompt.EARPHONES_DECLINED))
    }

    // Alerts and Scam Guard

    private fun readAlert() {
        val alert = messages.latestAlert() ?: return say(prompts.text(Prompt.ALERT_NONE))
        lastAlertRaw = alert.raw
        val type = if (alert.type == AlertType.DEBIT) Prompt.ALERT_DEBIT else Prompt.ALERT_CREDIT
        val parts =
            mutableListOf(
                prompts.text(type, NairaWords.kobo(alert.amountKobo), alert.counterparty ?: alert.sender),
            )
        alert.balanceKobo?.let { parts += prompts.text(Prompt.ALERT_BALANCE, NairaWords.kobo(it)) }
        say(parts.joinToString(" "))
    }

    private suspend fun checkMessage() {
        val message = messages.latestMessage() ?: return say(prompts.text(Prompt.MESSAGE_NONE))
        val verdict = api.checkMessage(message.body, message.sender)
        if (verdict.risk != "low") output.haptic(Haptic.Error)
        say(verdict.speech)
    }

    // Helper mode

    private suspend fun addHelper(result: IntentResult) {
        val phone = result.slots.phone
        if (phone == null) {
            setMode(Mode.HelperPhone)
            return result.speech?.let { say(it) } ?: Unit
        }
        setMode(Mode.HelperName(phone))
        say(prompts.text(Prompt.HELPER_ASK_NAME))
    }

    private fun helperPhone(result: IntentResult) {
        val phone = result.slots.phone ?: return say(prompts.text(Prompt.CHOOSE_AGAIN))
        setMode(Mode.HelperName(phone))
        say(prompts.text(Prompt.HELPER_ASK_NAME))
    }

    private fun helperName(
        current: Mode.HelperName,
        text: String,
    ) {
        val name =
            text
                .trim()
                .split(Regex("\\s+"))
                .take(3)
                .joinToString(" ") { w -> w.lowercase().replaceFirstChar { it.uppercase() } }
        if (name.isBlank()) return say(prompts.text(Prompt.HELPER_ASK_NAME))
        setMode(Mode.HelperLimit(current.phone, name))
        say(prompts.text(Prompt.HELPER_ASK_LIMIT))
    }

    private fun helperLimit(
        current: Mode.HelperLimit,
        result: IntentResult,
    ) {
        val limit = result.slots.amountKobo ?: return say(prompts.text(Prompt.HELPER_ASK_LIMIT))
        setMode(Mode.EnterPin(PinPurpose.AddHelper(current.name, current.phone, limit)))
        say(prompts.text(Prompt.ENTER_PIN))
    }

    private suspend fun removeHelper() {
        val helper = api.helpers().firstOrNull() ?: return say(prompts.text(Prompt.HELPER_NONE))
        api.removeHelper(helper.id).speech?.let { say(it) }
    }

    // Fallbacks

    private fun misunderstood(speech: Speech?) {
        misunderstandings++
        if (misunderstandings >= 2) return showMenu()
        speech?.let { say(it) } ?: say(prompts.text(Prompt.GENERIC_ERROR))
    }

    private fun showMenu() {
        misunderstandings = 0
        setMode(Mode.Menu)
        say(prompts.text(Prompt.MENU))
    }

    private suspend fun menu(text: String) {
        val words = text.lowercase().split(Regex("\\W+")).toSet()
        setMode(Mode.Idle)
        when {
            words.any { it in setOf("one", "1", "first") } -> amounts(AmountsAction.Balance)
            words.any { it in setOf("two", "2", "second") } -> say(prompts.text(Prompt.MENU_SEND_HINT))
            words.any { it in setOf("three", "3", "third") } -> say(prompts.text(Prompt.MENU_AIRTIME_HINT))
            else -> showMenu()
        }
    }

    private suspend fun yesNo(
        text: String,
        then: suspend (Boolean) -> Unit,
    ) {
        val answer = YesNo.read(text) ?: return say(prompts.text(Prompt.SAY_YES_OR_NO))
        then(answer)
    }

    private suspend fun cancelInline() {
        pendingPayment()?.let { runCatching { api.cancel(it.id) } }
        setMode(Mode.Idle)
        say(prompts.text(Prompt.CANCELLED))
    }

    private fun pendingPayment(): Payment? =
        when (val current = mode) {
            is Mode.SecondConfirm -> current.payment
            is Mode.ApproveHelperRequest -> current.payment
            is Mode.EnterPin -> (current.purpose as? PinPurpose.ConfirmPayment)?.payment
            else -> null
        }

    // Plumbing

    private suspend fun guarded(block: suspend () -> Unit) {
        _state.update { it.copy(busy = true) }
        try {
            block()
        } catch (e: ApiException) {
            output.haptic(Haptic.Error)
            say(e.speech?.text ?: prompts.text(Prompt.GENERIC_ERROR))
        } catch (e: OfflineException) {
            output.haptic(Haptic.Error)
            say(prompts.text(Prompt.NO_NETWORK))
        } finally {
            _state.update { it.copy(busy = false) }
        }
    }

    private fun setMode(mode: Mode) = _state.update { it.copy(mode = mode) }

    private fun say(speech: Speech) = say(speech.text)

    private fun say(text: String) {
        _state.update { it.copy(lastSpoken = text) }
        output.speak(text)
    }
}
