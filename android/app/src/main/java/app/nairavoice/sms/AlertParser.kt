package app.nairavoice.sms

/**
 * Bank SMS alerts in, plain facts out. Parsing happens on the phone so alert
 * text never leaves it.
 *
 * Alerts differ by bank, so each known sender has a template. A template is
 * a set of field patterns rather than one rigid regex, because banks reorder
 * fields between alert versions. The patterns here were written from the
 * formats in the build doc and must be checked against donated alerts (with
 * personal details removed) from the eight most common banks and fintechs.
 * When nothing matches, the app reads the raw message instead of guessing.
 */
enum class AlertType { DEBIT, CREDIT }

data class BankAlert(
    val type: AlertType,
    val amountKobo: Long,
    val counterparty: String?,
    val balanceKobo: Long?,
    val sender: String,
    val raw: String,
)

// Currency mark optional: Zenith writes "Amt:1,200.00" with none.
private const val AMOUNT = """(?:NGN|N|₦)?\s?([0-9][0-9,]*(?:\.[0-9]{1,2})?|\.[0-9]{1,2})"""
private const val MONEY = """(?:NGN|N|₦)\s?([0-9][0-9,]*(?:\.[0-9]{1,2})?)"""

data class AlertTemplate(
    val bank: String,
    val senderIds: Set<String>,
    val debit: Regex,
    val credit: Regex,
    val amount: Regex,
    val balance: Regex,
    val counterparty: List<Regex>,
)

private fun rx(pattern: String) = Regex(pattern, setOf(RegexOption.IGNORE_CASE))

// Explicit markers decide direction first. Banks run them into other fields
// ("NGN500.00 DrDesc:", "9999DR", "GOOGLDR Amt:"), so they are matched there too.
private val DEBIT_MARK = rx("""\bdr\b|(?<=\d)dr\b|dr(?=desc)|dr(?=\s*amt)|\bdebited\b""")
private val CREDIT_MARK = rx("""\bcr\b|(?<=\d)cr\b|cr(?=desc)|cr(?=\s*amt)|\bcredited\b""")

// Words only decide when there is no marker: "TIME DEPOSIT INVESTMENT" on a Dr alert is a debit.
private val GENERIC_DEBIT = rx("""debit|withdrawal""")
private val GENERIC_CREDIT = rx("""credit|deposit|received""")
private val GENERIC_AMOUNT = rx("""(?:amt|amount|debited with|credited with)\s*:?\s*$AMOUNT""")
private val LOOSE_AMOUNT = rx(MONEY)

// Bare "bal" needs a colon so words like "global" never match; Zenith writes "OfficeBal:".
private val GENERIC_BALANCE = rx("""(?<!prev )(?:avail(?:able)?\s*bal(?:ance)?\s*[:=]?|bal(?:ance)?\s*:)[\s=]*$AMOUNT""")
private val FIELD_END = """(?=avail|\bbal|\s+on\s|\bref\b|\bdate\b|[.\n]|$)"""
private val GENERIC_PARTY =
    listOf(
        rx("""(?:desc|narration|remarks?)\s*:?\s*(.+?)\s*$FIELD_END"""),
        rx("""\b(?:by|to|from)\s*:?\s*(.+?)\s*$FIELD_END"""),
    )

private fun template(
    bank: String,
    vararg senderIds: String,
    amount: Regex = GENERIC_AMOUNT,
) = AlertTemplate(bank, senderIds.toSet(), GENERIC_DEBIT, GENERIC_CREDIT, amount, GENERIC_BALANCE, GENERIC_PARTY)

/**
 * The GTBank, First Bank and Zenith shapes were checked against real alerts
 * in a public Nigerian SMS corpus (ExAIS, FUNAAB). The others are still
 * unverified and must be checked against donated alerts.
 */
val DEFAULT_TEMPLATES: List<AlertTemplate> =
    listOf(
        template("GTBank", "GTBANK", "GTWORLD"),
        template("Access Bank", "ACCESSBANK", "ACCESS"),
        template("First Bank", "FIRSTBANK", "FBN"),
        template("UBA", "UBA"),
        template("Zenith", "ZENITHBANK", "ZENITH"),
        // Fintech alerts often put the amount first with no label.
        template("OPay", "OPAY", amount = LOOSE_AMOUNT),
        template("Kuda", "KUDA", "KUDABANK", amount = LOOSE_AMOUNT),
        template("Moniepoint", "MONIEPOINT", amount = LOOSE_AMOUNT),
    )

class AlertParser(
    private val templates: List<AlertTemplate> = DEFAULT_TEMPLATES,
) {
    fun isBankSender(sender: String): Boolean = templateFor(sender) != null

    private fun templateFor(sender: String): AlertTemplate? {
        val id = sender.uppercase().filter { it.isLetterOrDigit() }
        return templates.firstOrNull { t -> t.senderIds.any { id.startsWith(it) } }
    }

    /** Returns null when the message is not a recognisable alert. */
    fun parse(
        sender: String,
        body: String,
    ): BankAlert? {
        val template = templateFor(sender) ?: return null
        val balanceMatch = template.balance.find(body)
        // Blank out the balance, and a CR or DR stuck to it ("Bal: NGN9,000.00CR"
        // means the balance is in credit), before deciding debit or credit.
        val rest =
            balanceMatch?.let {
                var end = it.range.last + 1
                val suffix = Regex("^\\s?(?:CR|DR)\\b", RegexOption.IGNORE_CASE).find(body.substring(end))
                if (suffix != null) end += suffix.value.length
                body.replaceRange(it.range.first, end, " ".repeat(end - it.range.first))
            } ?: body
        val markedDebit = DEBIT_MARK.containsMatchIn(rest)
        val markedCredit = CREDIT_MARK.containsMatchIn(rest)
        val isDebit =
            when {
                markedDebit != markedCredit -> markedDebit
                markedDebit -> return null
                else -> {
                    val wordDebit = template.debit.containsMatchIn(rest)
                    if (wordDebit == template.credit.containsMatchIn(rest)) return null
                    wordDebit
                }
            }
        val amountMatch = template.amount.find(rest) ?: return null
        val amount = toKobo(amountMatch.groupValues[1]) ?: return null
        return BankAlert(
            type = if (isDebit) AlertType.DEBIT else AlertType.CREDIT,
            amountKobo = amount,
            counterparty = template.counterparty.firstNotNullOfOrNull { it.find(rest)?.groupValues?.get(1)?.let(::tidy) },
            balanceKobo = balanceMatch?.let { toKobo(it.groupValues[1]) },
            sender = template.bank,
            raw = body,
        )
    }

    /** "Airtime Purchase-USSD-123CT45678" becomes "Airtime Purchase": codes are not worth hearing. */
    private fun tidy(text: String): String? =
        text
            .substringBefore("-")
            .replace(Regex("\\d{5,}\\S*"), "")
            .trim()
            .takeIf { it.length >= 2 }

    private fun toKobo(text: String): Long? {
        val clean = text.replace(",", "")
        val parts = clean.split(".")
        val naira = parts[0].ifEmpty { "0" }.toLongOrNull() ?: return null
        val kobo = parts.getOrNull(1)?.padEnd(2, '0')?.take(2)?.toLongOrNull() ?: 0
        return naira * 100 + kobo
    }
}
