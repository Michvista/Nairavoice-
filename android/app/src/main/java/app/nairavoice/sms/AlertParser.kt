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

private const val MONEY = """(?:NGN|N|₦)\s?([0-9][0-9,]*(?:\.[0-9]{1,2})?)"""

data class AlertTemplate(
    val bank: String,
    val senderIds: Set<String>,
    val debit: Regex,
    val credit: Regex,
    val amount: Regex,
    val balance: Regex,
    val counterparty: Regex,
)

private fun rx(pattern: String) = Regex(pattern, setOf(RegexOption.IGNORE_CASE))

private val GENERIC_DEBIT = rx("""\b(debit|dr|debited|withdrawal)\b""")
private val GENERIC_CREDIT = rx("""\b(credit|cr|credited|deposit|received)\b""")
private val GENERIC_AMOUNT = rx("""(?:amt|amount)\s*:?\s*$MONEY""")
private val GENERIC_BALANCE = rx("""(?:avail(?:able)?\s*bal(?:ance)?|bal(?:ance)?)\s*:?\s*$MONEY""")
private val GENERIC_PARTY =
    rx("""(?:desc|narration|remarks?|to|from)\s*:?\s*([^\n:]+?)(?=\s+(?:avail|bal|date|time|ref)\b|[.\n]|$)""")

private val LOOSE_AMOUNT = rx(MONEY)

private fun template(
    bank: String,
    vararg senderIds: String,
    amount: Regex = GENERIC_AMOUNT,
) = AlertTemplate(bank, senderIds.toSet(), GENERIC_DEBIT, GENERIC_CREDIT, amount, GENERIC_BALANCE, GENERIC_PARTY)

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
        val isDebit = template.debit.containsMatchIn(body)
        val isCredit = template.credit.containsMatchIn(body)
        if (isDebit == isCredit) return null
        val balanceMatch = template.balance.find(body)
        // Take the first amount that is not the balance.
        val amountMatch =
            template.amount.findAll(body).firstOrNull { match ->
                balanceMatch == null || match.range.first != balanceMatch.range.first &&
                    !balanceMatch.range.contains(match.groups[1]!!.range.first)
            } ?: return null
        val amount = toKobo(amountMatch.groupValues[1]) ?: return null
        return BankAlert(
            type = if (isDebit) AlertType.DEBIT else AlertType.CREDIT,
            amountKobo = amount,
            counterparty =
                template.counterparty
                    .find(body)
                    ?.groupValues
                    ?.get(1)
                    ?.trim()
                    ?.takeIf { it.isNotEmpty() },
            balanceKobo = balanceMatch?.let { toKobo(it.groupValues[1]) },
            sender = template.bank,
            raw = body,
        )
    }

    private fun toKobo(text: String): Long? {
        val clean = text.replace(",", "")
        val parts = clean.split(".")
        val naira = parts[0].toLongOrNull() ?: return null
        val kobo = parts.getOrNull(1)?.padEnd(2, '0')?.take(2)?.toLongOrNull() ?: 0
        return naira * 100 + kobo
    }
}
