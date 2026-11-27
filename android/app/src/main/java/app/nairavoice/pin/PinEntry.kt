package app.nairavoice.pin

/**
 * State of the tactile PIN pad. Digits are held only in memory until submit
 * and are never spoken: accessibility announcements say "2 of 4", not the
 * digit.
 */
class PinEntry(
    val length: Int = 4,
) {
    private val digits = StringBuilder()

    val entered: Int get() = digits.length
    val isComplete: Boolean get() = digits.length == length

    /** Returns the full PIN when this digit completes it, otherwise null. */
    fun press(digit: Int): String? {
        require(digit in 0..9) { "not a digit" }
        if (isComplete) return null
        digits.append(digit)
        return if (isComplete) take() else null
    }

    fun delete() {
        if (digits.isNotEmpty()) digits.deleteCharAt(digits.length - 1)
    }

    fun clear() {
        digits.setLength(0)
    }

    private fun take(): String {
        val pin = digits.toString()
        clear()
        return pin
    }
}
