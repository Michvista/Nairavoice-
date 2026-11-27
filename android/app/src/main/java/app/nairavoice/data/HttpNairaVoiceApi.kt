package app.nairavoice.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.util.concurrent.TimeUnit

/** OkHttp implementation. Timeouts are set for 3G, not for office Wi Fi. */
class HttpNairaVoiceApi(
    baseUrl: String,
    private val session: SessionStore,
    client: OkHttpClient? = null,
) : NairaVoiceApi {
    private val base: HttpUrl = baseUrl.toHttpUrl()
    private val http =
        client ?: OkHttpClient
            .Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(20, TimeUnit.SECONDS)
            .writeTimeout(20, TimeUnit.SECONDS)
            .build()

    private val json =
        Json {
            ignoreUnknownKeys = true
            explicitNulls = false
        }
    private val jsonType = "application/json".toMediaType()

    private suspend inline fun <reified T> call(
        method: String,
        path: String,
        body: RequestBody? = null,
        query: Map<String, String> = emptyMap(),
    ): T = decode(execute(method, path, body, query))

    private inline fun <reified T> decode(text: String): T = json.decodeFromString(text)

    private suspend fun execute(
        method: String,
        path: String,
        body: RequestBody?,
        query: Map<String, String>,
    ): String =
        withContext(Dispatchers.IO) {
            val url =
                base
                    .newBuilder()
                    .addPathSegments(path.trimStart('/'))
                    .apply { query.forEach { (k, v) -> addQueryParameter(k, v) } }
                    .build()
            val builder = Request.Builder().url(url).method(method, body)
            session.token?.let { builder.header("Authorization", "Bearer $it") }
            try {
                http.newCall(builder.build()).execute().use { response ->
                    val text = response.body?.string().orEmpty()
                    if (!response.isSuccessful) {
                        val error = runCatching { json.decodeFromString<ApiErrorBody>(text) }.getOrNull()
                        throw ApiException(response.code, error?.code ?: "http_${response.code}", error?.speech)
                    }
                    text
                }
            } catch (e: IOException) {
                throw OfflineException(e)
            }
        }

    private fun JsonObject.body(): RequestBody = toString().toRequestBody(jsonType)

    override suspend fun requestOtp(phone: String): OtpResponse =
        call(
            "POST",
            "v1/auth/otp",
            buildJsonObject { put("phone", phone) }.body(),
        )

    override suspend fun verifyOtp(
        phone: String,
        code: String,
    ): SignedIn {
        val signedIn: SignedIn =
            call(
                "POST",
                "v1/auth/verify",
                buildJsonObject {
                    put("phone", phone)
                    put("code", code)
                }.body(),
            )
        session.token = signedIn.token
        return signedIn
    }

    override suspend fun me(): User = call("GET", "v1/users/me")

    override suspend fun updateLanguage(language: String): User =
        call("PATCH", "v1/users/me", buildJsonObject { put("language", language) }.body())

    override suspend fun setSpeakAloud(enabled: Boolean): User =
        call(
            "PATCH",
            "v1/users/me",
            buildJsonObject { put("speak_amounts_without_earphones", enabled) }.body(),
        )

    override suspend fun setPin(pin: String) {
        execute("PUT", "v1/users/me/pin", buildJsonObject { put("pin", pin) }.body(), emptyMap())
    }

    override suspend fun voiceCommand(
        audio: ByteArray,
        mediaType: String,
        language: String?,
    ): VoiceCommand {
        val form =
            MultipartBody
                .Builder()
                .setType(MultipartBody.FORM)
                .addFormDataPart("audio", "command", audio.toRequestBody(mediaType.toMediaType()))
                .apply { language?.let { addFormDataPart("language", it) } }
                .build()
        return call("POST", "v1/voice/command", form)
    }

    override suspend fun parse(
        text: String,
        language: String?,
    ): IntentResult =
        call(
            "POST",
            "v1/intent/parse",
            buildJsonObject {
                put("text", text)
                language?.let { put("language", it) }
            }.body(),
        )

    override suspend fun balance(): Balance = call("GET", "v1/accounts/me/balance")

    override suspend fun transactions(limit: Int): Transactions =
        call("GET", "v1/accounts/me/transactions", query = mapOf("limit" to limit.toString()))

    override suspend fun createTransfer(
        accountNumber: String,
        bankCode: String,
        amountKobo: Long,
    ): Payment =
        call(
            "POST",
            "v1/transfers",
            buildJsonObject {
                put("account_number", accountNumber)
                put("bank_code", bankCode)
                put("amount_kobo", amountKobo)
            }.body(),
        )

    override suspend fun createAirtime(
        amountKobo: Long,
        network: String,
    ): Payment =
        call(
            "POST",
            "v1/airtime",
            buildJsonObject {
                put("amount_kobo", amountKobo)
                put("network", network)
            }.body(),
        )

    override suspend fun confirm(
        paymentId: String,
        pin: String,
        secondConfirmation: Boolean,
    ): Payment =
        call(
            "POST",
            "v1/transfers/$paymentId/confirm",
            buildJsonObject {
                put("pin", pin)
                put("second_confirmation", secondConfirmation)
            }.body(),
        )

    override suspend fun cancel(paymentId: String): Payment = call("POST", "v1/transfers/$paymentId/cancel", "".toRequestBody(jsonType))

    override suspend fun pending(): List<Payment> = call("GET", "v1/transfers/pending")

    override suspend fun checkMessage(
        text: String,
        sender: String?,
    ): MessageCheck =
        call(
            "POST",
            "v1/messages/check",
            buildJsonObject {
                put("text", text)
                sender?.let { put("sender", it) }
            }.body(),
        )

    override suspend fun helpers(): List<Helper> = call("GET", "v1/helpers")

    override suspend fun addHelper(
        name: String,
        phone: String,
        dailyLimitKobo: Long,
        pin: String,
    ): Helper =
        call(
            "POST",
            "v1/helpers",
            JsonObject(
                mapOf(
                    "name" to JsonPrimitive(name),
                    "phone" to JsonPrimitive(phone),
                    "daily_limit_kobo" to JsonPrimitive(dailyLimitKobo),
                    "scopes" to
                        kotlinx.serialization.json.JsonArray(
                            listOf(JsonPrimitive("view_balance"), JsonPrimitive("request_transfer")),
                        ),
                    "pin" to JsonPrimitive(pin),
                ),
            ).body(),
        )

    override suspend fun removeHelper(helperId: String): Helper = call("DELETE", "v1/helpers/$helperId")
}
