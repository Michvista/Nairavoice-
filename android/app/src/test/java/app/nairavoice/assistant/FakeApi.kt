package app.nairavoice.assistant

import app.nairavoice.data.ApiException
import app.nairavoice.data.Balance
import app.nairavoice.data.Beneficiary
import app.nairavoice.data.Helper
import app.nairavoice.data.IntentResult
import app.nairavoice.data.MessageCheck
import app.nairavoice.data.NairaVoiceApi
import app.nairavoice.data.OtpResponse
import app.nairavoice.data.Payment
import app.nairavoice.data.SignedIn
import app.nairavoice.data.Slots
import app.nairavoice.data.Speech
import app.nairavoice.data.Transactions
import app.nairavoice.data.User
import app.nairavoice.data.VoiceCommand

fun speech(
    text: String,
    key: String = "test",
) = Speech(key = key, text = text, language = "en")

val BISI_ADEYEMI = Beneficiary("b1", "Bisi", "0234567891", "058", "GTBank", "BISI ADEYEMI")
val BISI_OKAFOR = Beneficiary("b2", "Bisi", "8123456789", "999992", "OPay", "BISI OKAFOR")

fun intent(
    name: String,
    amount: Long? = null,
    candidates: List<Long> = listOfNotNull(amount),
    matches: List<Beneficiary> = emptyList(),
    speech: Speech? = null,
    phone: String? = null,
) = IntentResult(
    intent = name,
    confidence = 0.9,
    slots = Slots(amountKobo = amount, amountCandidatesKobo = candidates, phone = phone),
    recipientMatches = matches,
    speech = speech,
)

class FakeApi : NairaVoiceApi {
    val calls = mutableListOf<String>()
    var nextIntent: IntentResult = intent("unknown")
    var secondConfirm = false
    var correctPin = "1357"

    private fun payment(
        status: String,
        text: String,
    ) = Payment(
        id = "p1",
        kind = "transfer",
        status = status,
        amountKobo = 200_000,
        feeKobo = 1_000,
        destinationName = "BISI ADEYEMI",
        destinationBankCode = "058",
        destinationAccountNumber = "0234567891",
        isNewRecipient = false,
        requiresSecondConfirm = secondConfirm,
        requestedByHelper = false,
        expiresAt = "",
        speech = speech(text),
        secondConfirmSpeech = if (secondConfirm) speech("This is above your limit. Say yes to continue.") else null,
    )

    override suspend fun parse(
        text: String,
        language: String?,
    ): IntentResult {
        calls += "parse:$text"
        return nextIntent
    }

    override suspend fun createTransfer(
        accountNumber: String,
        bankCode: String,
        amountKobo: Long,
    ): Payment {
        calls += "transfer:$accountNumber:$amountKobo"
        return payment("pending", "Send two thousand naira to BISI ADEYEMI at GTBank. Fee ten naira. Enter your PIN.")
    }

    override suspend fun confirm(
        paymentId: String,
        pin: String,
        secondConfirmation: Boolean,
    ): Payment {
        calls += "confirm:$paymentId:$secondConfirmation"
        if (pin != correctPin) throw ApiException(401, "wrong_pin", speech("Wrong PIN. 2 tries left."))
        return payment("completed", "Done. Two thousand naira sent to BISI ADEYEMI.")
    }

    override suspend fun cancel(paymentId: String): Payment {
        calls += "cancel:$paymentId"
        return payment("cancelled", "Cancelled. No money moved.")
    }

    override suspend fun balance(): Balance {
        calls += "balance"
        return Balance(1_450_000, speech("Your balance is fourteen thousand, five hundred naira."))
    }

    override suspend fun checkMessage(
        text: String,
        sender: String?,
    ): MessageCheck {
        calls += "check:$text"
        return MessageCheck("high", emptyList(), speech("Careful. This message asks for your BVN."))
    }

    override suspend fun addHelper(
        name: String,
        phone: String,
        dailyLimitKobo: Long,
        pin: String,
    ): Helper {
        calls += "helper:$name:$phone:$dailyLimitKobo"
        return Helper("h1", name, phone, dailyLimitKobo, listOf("view_balance"), "", speech = speech("$name is now your helper."))
    }

    override suspend fun requestOtp(phone: String): OtpResponse = error("unused")

    override suspend fun verifyOtp(
        phone: String,
        code: String,
    ): SignedIn = error("unused")

    override suspend fun me(): User = error("unused")

    override suspend fun updateLanguage(language: String): User = error("unused")

    override suspend fun setSpeakAloud(enabled: Boolean): User = error("unused")

    override suspend fun setPin(pin: String) = Unit

    override suspend fun voiceCommand(
        audio: ByteArray,
        mediaType: String,
        language: String?,
    ): VoiceCommand = error("unused")

    override suspend fun transactions(limit: Int): Transactions = error("unused")

    override suspend fun createAirtime(
        amountKobo: Long,
        network: String,
    ): Payment = error("unused")

    override suspend fun pending(): List<Payment> = emptyList()

    override suspend fun helpers(): List<Helper> = emptyList()

    override suspend fun removeHelper(helperId: String): Helper = error("unused")
}
