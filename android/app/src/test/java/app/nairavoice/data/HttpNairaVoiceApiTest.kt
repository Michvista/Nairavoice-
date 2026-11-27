package app.nairavoice.data

import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test

class HttpNairaVoiceApiTest {
    private val server = MockWebServer()
    private val session =
        object : SessionStore {
            override var token: String? = "secret"
            override var language: String? = "en"
            override var highContrastWhite: Boolean = false
        }
    private lateinit var api: HttpNairaVoiceApi

    @Before
    fun start() {
        server.start()
        api = HttpNairaVoiceApi(server.url("/").toString(), session)
    }

    @After
    fun stop() = server.shutdown()

    @Test
    fun sendsBearerTokenAndParsesBalance() =
        runTest {
            server.enqueue(
                MockResponse().setBody(
                    """{"balance_kobo": 1450000, "speech": {"key": "balance", "text": "Hi", "language": "en", "fallback": false}}""",
                ),
            )
            val balance = api.balance()
            assertEquals(1_450_000L, balance.balanceKobo)
            val request = server.takeRequest()
            assertEquals("/v1/accounts/me/balance", request.path)
            assertEquals("Bearer secret", request.getHeader("Authorization"))
        }

    @Test
    fun errorsCarryTheSpokenReason() =
        runTest {
            val error = """{"code": "wrong_pin", "speech": {"key": "pin_wrong", "text": "Wrong PIN. 2 tries left.", "language": "en"}}"""
            server.enqueue(MockResponse().setResponseCode(401).setBody(error))
            try {
                api.confirm("p1", "0000", false)
                fail("expected ApiException")
            } catch (e: ApiException) {
                assertEquals("wrong_pin", e.code)
                assertEquals("Wrong PIN. 2 tries left.", e.speech?.text)
            }
            val body = server.takeRequest().body.readUtf8()
            assertTrue(body.contains("\"pin\":\"0000\""))
        }

    @Test
    fun unreachableServerIsOffline() =
        runTest {
            server.shutdown()
            try {
                api.balance()
                fail("expected OfflineException")
            } catch (e: OfflineException) {
                // expected
            }
        }
}
