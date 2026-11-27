package app.nairavoice.sms

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AlertParserTest {
    private val parser = AlertParser()

    @Test
    fun readsDebitWithBalanceAndDescription() {
        val alert =
            parser.parse(
                "GTBank",
                "Acct: 012****789 Amt: NGN1,200.00 DR Desc: MTN airtime Avail Bal: NGN8,000.00 Date: 2026-12-10",
            )!!
        assertEquals(AlertType.DEBIT, alert.type)
        assertEquals(120_000L, alert.amountKobo)
        assertEquals(800_000L, alert.balanceKobo)
        assertEquals("MTN airtime", alert.counterparty)
    }

    @Test
    fun readsCredit() {
        val alert = parser.parse("ACCESSBANK", "Credit Alert! Amt: NGN5,000.00 From: BISI ADEYEMI Bal: NGN13,000.50")!!
        assertEquals(AlertType.CREDIT, alert.type)
        assertEquals(500_000L, alert.amountKobo)
        assertEquals(1_300_050L, alert.balanceKobo)
        assertEquals("BISI ADEYEMI", alert.counterparty)
    }

    @Test
    fun fintechFormatWithoutAmountLabel() {
        val alert = parser.parse("OPay", "You have received ₦2,500.00 from Tunde Bakare. Balance: ₦4,000.00")!!
        assertEquals(AlertType.CREDIT, alert.type)
        assertEquals(250_000L, alert.amountKobo)
        assertEquals(400_000L, alert.balanceKobo)
    }

    @Test
    fun unknownSenderIsIgnored() {
        assertNull(parser.parse("08031234567", "Debit Amt: NGN1,000.00"))
    }

    @Test
    fun otpMessageIsNotAnAlert() {
        assertNull(parser.parse("GTBank", "Your OTP is 482913. Do not share it."))
    }
}
