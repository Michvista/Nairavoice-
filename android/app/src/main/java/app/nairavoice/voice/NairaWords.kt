package app.nairavoice.voice

/**
 * Amounts in words for offline speech (alerts, note counting). Mirrors the
 * backend's read back so the user hears money the same way everywhere.
 */
object NairaWords {
    private val units =
        (
            "zero one two three four five six seven eight nine ten eleven twelve thirteen " +
                "fourteen fifteen sixteen seventeen eighteen nineteen"
        ).split(" ")
    private val tens = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split(" ")
    private val scales = listOf(1_000_000_000L to "billion", 1_000_000L to "million", 1_000L to "thousand")

    private fun belowThousand(value: Int): String {
        val parts = mutableListOf<String>()
        val hundreds = value / 100
        val rest = value % 100
        if (hundreds > 0) parts += "${units[hundreds]} hundred"
        if (rest > 0) {
            if (hundreds > 0) parts += "and"
            parts +=
                if (rest < 20) {
                    units[rest]
                } else if (rest % 10 == 0) {
                    tens[rest / 10]
                } else {
                    "${tens[rest / 10]} ${units[rest % 10]}"
                }
        }
        return parts.joinToString(" ")
    }

    fun naira(value: Long): String {
        require(value >= 0) { "amount cannot be negative" }
        if (value == 0L) return "zero"
        val chunks = mutableListOf<String>()
        var remaining = value
        for ((size, name) in scales) {
            val count = remaining / size
            remaining %= size
            if (count > 0) chunks += "${belowThousand(count.toInt())} $name"
        }
        if (remaining > 0) chunks += belowThousand(remaining.toInt())
        return chunks.joinToString(", ")
    }

    fun kobo(kobo: Long): String {
        val spoken = "${naira(kobo / 100)} naira"
        val rest = kobo % 100
        return if (rest == 0L) spoken else "$spoken and ${naira(rest)} kobo"
    }
}
