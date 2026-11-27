package app.nairavoice.data

/**
 * Everything the app asks of the backend. The assistant depends on this
 * interface only, so it is tested with a fake and never with a network.
 */
interface NairaVoiceApi {
    suspend fun requestOtp(phone: String): OtpResponse

    suspend fun verifyOtp(
        phone: String,
        code: String,
    ): SignedIn

    suspend fun me(): User

    suspend fun updateLanguage(language: String): User

    suspend fun setSpeakAloud(enabled: Boolean): User

    suspend fun setPin(pin: String)

    suspend fun voiceCommand(
        audio: ByteArray,
        mediaType: String,
        language: String?,
    ): VoiceCommand

    suspend fun parse(
        text: String,
        language: String?,
    ): IntentResult

    suspend fun balance(): Balance

    suspend fun transactions(limit: Int): Transactions

    suspend fun createTransfer(
        accountNumber: String,
        bankCode: String,
        amountKobo: Long,
    ): Payment

    suspend fun createAirtime(
        amountKobo: Long,
        network: String,
    ): Payment

    suspend fun confirm(
        paymentId: String,
        pin: String,
        secondConfirmation: Boolean,
    ): Payment

    suspend fun cancel(paymentId: String): Payment

    suspend fun pending(): List<Payment>

    suspend fun checkMessage(
        text: String,
        sender: String?,
    ): MessageCheck

    suspend fun helpers(): List<Helper>

    suspend fun addHelper(
        name: String,
        phone: String,
        dailyLimitKobo: Long,
        pin: String,
    ): Helper

    suspend fun removeHelper(helperId: String): Helper
}

/** The server refused the request and told us what to say. */
class ApiException(
    val status: Int,
    val code: String,
    val speech: Speech?,
) : Exception("$status $code")

/** No connection, or the server could not be reached. */
class OfflineException(
    cause: Throwable,
) : Exception(cause)
