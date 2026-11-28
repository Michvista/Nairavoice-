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

    // The next three use real bank layouts with every digit and name changed.

    @Test
    fun gtbankFieldsRunTogether() {
        val alert =
            parser.parse(
                "GTBank",
                "Acct: ******4821Amt: NGN1,500.00 DrDesc: Airtime Purchase-USSD-307CT2201946018345\u00bfUSSDAvail Bal: NGN12,340.50",
            )!!
        assertEquals(AlertType.DEBIT, alert.type)
        assertEquals(150_000L, alert.amountKobo)
        assertEquals(1_234_050L, alert.balanceKobo)
        assertEquals("Airtime Purchase", alert.counterparty)
    }

    @Test
    fun firstBankBalanceInCreditIsStillADebit() {
        val alert =
            parser.parse(
                "FIRSTBANK",
                "Your Acct 301XXXX784 Has Been Debited with NGN2,000.00 On 12-SEP-2026 10:41:07 " +
                    "By ATM WITHDRAWAL-Branch Ikeja/Lagos. Bal: NGN6,410.25CR",
            )!!
        assertEquals(AlertType.DEBIT, alert.type)
        assertEquals(200_000L, alert.amountKobo)
        assertEquals(641_025L, alert.balanceKobo)
        assertEquals("ATM WITHDRAWAL", alert.counterparty)
    }

    @Test
    fun zenithAmountWithoutCurrencyMark() {
        val alert =
            parser.parse(
                "ZENITHBANK",
                "AlertZAcct:203**417DT:3/14/2026:9:12 AMSMS Notification Charge Feb 2026DR Amt:52.50Br:Head OfficeBal:841.20REF:774102",
            )!!
        assertEquals(AlertType.DEBIT, alert.type)
        assertEquals(5_250L, alert.amountKobo)
        assertEquals(84_120L, alert.balanceKobo)
    }

    @Test
    fun explicitMarkerBeatsTheWordDeposit() {
        val alert = parser.parse("GTBank", "Acct: ******4821Amt: NGN250,000.00 DrDesc: TIME DEPOSIT INVESTMENT-Avail Bal: NGN31,200.00")!!
        assertEquals(AlertType.DEBIT, alert.type)
        assertEquals("TIME DEPOSIT INVESTMENT", alert.counterparty)
    }

    @Test
    fun markerStuckToAMerchantName() {
        val alert =
            parser.parse(
                "ZENITHBANK",
                "AlertZAcct:203**417DT:5/2/2026:4:10 PMPOS Intl- GOOGLE *WhatsApp - 41D7BDR Amt:310.00Br:Head OfficeBal:9,540.00REF:882104",
            )!!
        assertEquals(AlertType.DEBIT, alert.type)
        assertEquals(31_000L, alert.amountKobo)
    }

    @Test
    fun koboOnlyAmountAndSpacedCredit() {
        val interest =
            parser.parse(
                "FirstBank",
                "Your Acct 301XXXX784 Has Been Debited with NGN.45 On 01-AUG-2026 By 3011223344:Int.Pd. " +
                    "Bal: NGN6,000.00CR",
            )!!
        assertEquals(45L, interest.amountKobo)
        val atm =
            parser.parse(
                "FirstBank",
                "Your Acct 3011223344 Has Been Debited With N10,000.00 On 04-Oct-26 10:12 AM " +
                    "By ATM WITHDRAWAL-FBN/Ikeja. Bal:=N2,300.00 CR",
            )!!
        assertEquals(AlertType.DEBIT, atm.type)
        assertEquals(230_000L, atm.balanceKobo)
    }

    @Test
    fun accountOpeningNoticeIsNotAnAlert() {
        assertNull(
            parser.parse(
                "GTBANK",
                "Dear Customer, a Savings Account: 01XXXXXX44 has been opened. " +
                    "A charge of N1000 + VAT would be debited for your new debit card",
            ),
        )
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
