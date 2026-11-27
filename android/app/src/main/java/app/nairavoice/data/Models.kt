package app.nairavoice.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Wire models for the NairaVoice API. Money is always whole kobo. */

@Serializable
data class Speech(
    val key: String,
    val text: String,
    val language: String,
    val fallback: Boolean = false,
)

@Serializable
data class ApiErrorBody(
    val code: String,
    val speech: Speech,
)

@Serializable
data class OtpResponse(
    val phone: String,
    @SerialName("expires_in_seconds") val expiresInSeconds: Int,
    @SerialName("sandbox_otp") val sandboxOtp: String? = null,
)

@Serializable
data class User(
    val id: String,
    val phone: String,
    @SerialName("bank_code") val bankCode: String,
    @SerialName("account_number") val accountNumber: String,
    val language: String,
    @SerialName("speak_amounts_without_earphones") val speakAmountsWithoutEarphones: Boolean,
    @SerialName("pin_set") val pinSet: Boolean,
    @SerialName("second_confirm_limit_kobo") val secondConfirmLimitKobo: Long,
    @SerialName("daily_limit_kobo") val dailyLimitKobo: Long,
)

@Serializable
data class SignedIn(
    val token: String,
    @SerialName("is_new_user") val isNewUser: Boolean,
    val user: User,
)

@Serializable
data class Slots(
    @SerialName("amount_kobo") val amountKobo: Long? = null,
    @SerialName("amount_candidates_kobo") val amountCandidatesKobo: List<Long> = emptyList(),
    val recipient: String? = null,
    @SerialName("account_number") val accountNumber: String? = null,
    @SerialName("bank_code") val bankCode: String? = null,
    val network: String? = null,
    val phone: String? = null,
    val count: Int? = null,
)

@Serializable
data class Beneficiary(
    val id: String,
    val nickname: String,
    @SerialName("account_number") val accountNumber: String,
    @SerialName("bank_code") val bankCode: String,
    @SerialName("bank_name") val bankName: String,
    @SerialName("account_name") val accountName: String,
)

@Serializable
data class IntentResult(
    val intent: String,
    val confidence: Double,
    val slots: Slots,
    @SerialName("missing_slots") val missingSlots: List<String> = emptyList(),
    @SerialName("needs_pin") val needsPin: Boolean = false,
    @SerialName("recipient_matches") val recipientMatches: List<Beneficiary> = emptyList(),
    val speech: Speech? = null,
)

@Serializable
data class Transcript(
    val text: String,
    val language: String,
    val confidence: Double,
    val provider: String,
)

@Serializable
data class VoiceCommand(
    val transcript: Transcript,
    val result: IntentResult,
    @SerialName("timings_ms") val timingsMs: Map<String, Double> = emptyMap(),
)

@Serializable
data class Balance(
    @SerialName("balance_kobo") val balanceKobo: Long,
    val speech: Speech,
)

@Serializable
data class Transaction(
    val reference: String,
    val direction: String,
    @SerialName("amount_kobo") val amountKobo: Long,
    val counterparty: String,
    @SerialName("balance_after_kobo") val balanceAfterKobo: Long,
    @SerialName("posted_at") val postedAt: String,
    val speech: Speech,
)

@Serializable
data class Transactions(
    val items: List<Transaction>,
    val speech: Speech,
)

@Serializable
data class Payment(
    val id: String,
    val kind: String,
    val status: String,
    @SerialName("amount_kobo") val amountKobo: Long,
    @SerialName("fee_kobo") val feeKobo: Long,
    @SerialName("destination_name") val destinationName: String,
    @SerialName("destination_bank_code") val destinationBankCode: String,
    @SerialName("destination_account_number") val destinationAccountNumber: String,
    @SerialName("is_new_recipient") val isNewRecipient: Boolean,
    @SerialName("requires_second_confirm") val requiresSecondConfirm: Boolean,
    @SerialName("requested_by_helper") val requestedByHelper: Boolean,
    @SerialName("balance_after_kobo") val balanceAfterKobo: Long? = null,
    @SerialName("expires_at") val expiresAt: String,
    val speech: Speech,
    @SerialName("second_confirm_speech") val secondConfirmSpeech: Speech? = null,
)

@Serializable
data class ScamReason(
    val code: String,
    val speech: Speech,
)

@Serializable
data class MessageCheck(
    val risk: String,
    val reasons: List<ScamReason>,
    val speech: Speech,
)

@Serializable
data class Helper(
    val id: String,
    val name: String,
    val phone: String,
    @SerialName("daily_limit_kobo") val dailyLimitKobo: Long,
    val scopes: List<String>,
    @SerialName("created_at") val createdAt: String,
    @SerialName("revoked_at") val revokedAt: String? = null,
    val speech: Speech? = null,
)
