package app.nairavoice.assistant

import app.nairavoice.sms.AlertType
import app.nairavoice.sms.BankAlert
import app.nairavoice.voice.Haptic
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AssistantTest {
    private val api = FakeApi()
    private val spoken = mutableListOf<String>()
    private val haptics = mutableListOf<Haptic>()
    private var eyeOpened: Boolean? = null
    private var earphonesIn = true
    private var alert: BankAlert? = null

    private val assistant =
        Assistant(
            api = api,
            output =
                object : AssistantOutput {
                    override fun speak(text: String) {
                        spoken += text
                    }

                    override fun haptic(haptic: Haptic) {
                        haptics += haptic
                    }

                    override fun openNairaEye(countMode: Boolean) {
                        eyeOpened = countMode
                    }
                },
            prompts =
                object : LocalPrompts {
                    override fun text(
                        prompt: Prompt,
                        vararg args: Any,
                    ) = listOf(prompt.name, *args).joinToString(":")
                },
            earphones =
                object : EarphoneDetector {
                    override fun connected() = earphonesIn
                },
            messages =
                object : MessageSource {
                    override fun latestAlert() = alert

                    override fun latestMessage() = RawMessage("08012345678", "Send your BVN")
                },
            speakAloudAllowed = { false },
        )

    private suspend fun say(
        text: String,
        result: app.nairavoice.data.IntentResult,
    ) {
        api.nextIntent = result
        assistant.onText(text, "en")
    }

    @Test
    fun demoJourneyTwoBisisThenPin() =
        runTest {
            say(
                "Send two thousand to Bisi",
                intent(
                    "send_money",
                    amount = 200_000,
                    matches = listOf(BISI_ADEYEMI, BISI_OKAFOR),
                    speech = speech("I found 2 people called Bisi. Which one?", "recipient_choice"),
                ),
            )
            assertTrue(assistant.mode is Mode.ChooseRecipient)

            say("Adeyemi", intent("unknown"))
            assertEquals("transfer:0234567891:200000", api.calls.last())
            assertTrue(assistant.mode is Mode.EnterPin)
            assertTrue(spoken.last().startsWith("Send two thousand naira to BISI ADEYEMI"))

            assistant.onPin("1357")
            assertEquals("confirm:p1:false", api.calls.last())
            assertEquals(Mode.Idle, assistant.mode)
            assertEquals(Haptic.Success, haptics.last())
        }

    @Test
    fun wrongPinKeepsThePadOpen() =
        runTest {
            say("Send 2k to Bisi", intent("send_money", amount = 200_000, matches = listOf(BISI_ADEYEMI)))
            assistant.onPin("0000")
            assertTrue(assistant.mode is Mode.EnterPin)
            assertEquals("Wrong PIN. 2 tries left.", spoken.last())
            assertEquals(Haptic.Error, haptics.last())
        }

    @Test
    fun ambiguousAmountIsAskedNeverGuessed() =
        runTest {
            say(
                "Send one fifty to Bisi",
                intent(
                    "send_money",
                    candidates = listOf(15_000, 15_000_000),
                    matches = listOf(BISI_ADEYEMI),
                    speech =
                        speech(
                            "Did you mean one hundred and fifty naira, or one hundred and fifty thousand naira?",
                            "ask_amount_ambiguous",
                        ),
                ),
            )
            assertTrue(assistant.mode is Mode.ChooseAmount)
            assertTrue(api.calls.none { it.startsWith("transfer") })
            say("one hundred and fifty thousand", intent("unknown", amount = 15_000_000))
            assertEquals("transfer:0234567891:15000000", api.calls.last())
        }

    @Test
    fun secondConfirmAboveLimit() =
        runTest {
            api.secondConfirm = true
            say("Send 50k to Bisi", intent("send_money", amount = 5_000_000, matches = listOf(BISI_ADEYEMI)))
            assertTrue(assistant.mode is Mode.SecondConfirm)
            say("yes", intent("unknown"))
            assistant.onPin("1357")
            assertEquals("confirm:p1:true", api.calls.last())
        }

    @Test
    fun noAtReadBackCancelsAndMovesNothing() =
        runTest {
            api.secondConfirm = true
            say("Send 50k to Bisi", intent("send_money", amount = 5_000_000, matches = listOf(BISI_ADEYEMI)))
            say("no", intent("unknown"))
            assertEquals("cancel:p1", api.calls.last())
            assertEquals("CANCELLED", spoken.last())
            assertTrue(api.calls.none { it.startsWith("confirm") })
        }

    @Test
    fun swipeLeftCancelsAtPinPad() =
        runTest {
            say("Send 2k to Bisi", intent("send_money", amount = 200_000, matches = listOf(BISI_ADEYEMI)))
            assistant.cancel()
            assertEquals("cancel:p1", api.calls.last())
            assertEquals(Mode.Idle, assistant.mode)
        }

    @Test
    fun balanceWithoutEarphonesAsksFirst() =
        runTest {
            earphonesIn = false
            say("What's my balance", intent("check_balance"))
            assertEquals("EARPHONES_ASK", spoken.last())
            assertTrue(api.calls.none { it == "balance" })
            say("yes", intent("unknown"))
            assertEquals("Your balance is fourteen thousand, five hundred naira.", spoken.last())
        }

    @Test
    fun balanceWithEarphonesIsSpokenDirectly() =
        runTest {
            say("What's my balance", intent("check_balance"))
            assertEquals("balance", api.calls.last())
        }

    @Test
    fun twoMisunderstandingsFallBackToMenu() =
        runTest {
            say("blah", intent("unknown", speech = speech("Sorry, I did not get that.")))
            say("blah", intent("unknown", speech = speech("Sorry, I did not get that.")))
            assertEquals(Mode.Menu, assistant.mode)
            assertEquals("MENU", spoken.last())
            say("one", intent("unknown"))
            assertEquals("balance", api.calls.last())
        }

    @Test
    fun readsTheLastAlertOnDevice() =
        runTest {
            alert = BankAlert(AlertType.DEBIT, 120_000, "MTN airtime", 800_000, "GTBank", "raw text")
            say("Read my last alert", intent("read_alert"))
            assertEquals(
                "ALERT_DEBIT:one thousand, two hundred naira:MTN airtime ALERT_BALANCE:eight thousand naira",
                spoken.last(),
            )
            say("More detail", intent("more_detail"))
            assertEquals("raw text", spoken.last())
        }

    @Test
    fun scamCheckWarnsWithHaptic() =
        runTest {
            say("Is this message real?", intent("check_message"))
            assertEquals("Careful. This message asks for your BVN.", spoken.last())
            assertEquals(Haptic.Error, haptics.last())
        }

    @Test
    fun noteIntentsOpenNairaEye() =
        runTest {
            say("Count my money", intent("count_money"))
            assertEquals(true, eyeOpened)
        }

    @Test
    fun addHelperByVoice() =
        runTest {
            say("Add a helper 08030000002", intent("add_helper", phone = "08030000002"))
            say("tunde bakare", intent("unknown"))
            say("five thousand", intent("unknown", amount = 500_000))
            assertTrue(assistant.mode is Mode.EnterPin)
            assistant.onPin("1357")
            assertEquals("helper:Tunde Bakare:08030000002:500000", api.calls.last())
        }

    @Test
    fun aNewCommandOverridesThePendingQuestion() =
        runTest {
            earphonesIn = false
            say("What's my balance", intent("check_balance"))
            assertTrue(assistant.mode is Mode.SpeakAloud)
            say("Send 2k to Bisi", intent("send_money", amount = 200_000, matches = listOf(BISI_ADEYEMI)))
            assertEquals("transfer:0234567891:200000", api.calls.last())
            assertTrue(assistant.mode is Mode.EnterPin)
        }

    @Test
    fun aNewCommandCancelsAStagedPayment() =
        runTest {
            api.secondConfirm = true
            say("Send 50k to Bisi", intent("send_money", amount = 5_000_000, matches = listOf(BISI_ADEYEMI)))
            say("Is this message real?", intent("check_message"))
            assertTrue(api.calls.contains("cancel:p1"))
            assertEquals("check:Send your BVN", api.calls.last())
        }

    @Test
    fun severalAmountsAreAsked() =
        runTest {
            say(
                "I have 5 friends, send 500 to Bisi",
                intent(
                    "send_money",
                    candidates = listOf(500, 50_000),
                    matches = listOf(BISI_ADEYEMI),
                    speech = speech("Which one?", "ask_amount_several"),
                ),
            )
            assertTrue(assistant.mode is Mode.ChooseAmount)
            say("five hundred naira", intent("unknown", amount = 50_000))
            assertEquals("transfer:0234567891:50000", api.calls.last())
        }

    @Test
    fun repeatSaysTheLastThingAgain() =
        runTest {
            say("What's my balance", intent("check_balance"))
            val before = spoken.size
            say("say that again", intent("repeat"))
            assertEquals(before + 1, spoken.size)
            assertEquals(spoken[before - 1], spoken.last())
        }
}
