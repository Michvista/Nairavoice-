package app.nairavoice.voice

/** Haptics carry meaning (build doc 3.2): the same buzz always means the same thing. */
sealed interface Haptic {
    /** One short buzz: listening. */
    data object Listening : Haptic

    /** Two short buzzes: success. */
    data object Success : Haptic

    /** One long buzz: error or warning. */
    data object Error : Haptic

    /** One very short tick: a PIN digit was entered. */
    data object Tick : Haptic

    /** Per note patterns for Naira Eye. */
    data class Pattern(
        val shortPulses: Int = 0,
        val longPulses: Int = 0,
    ) : Haptic
}

object HapticTimings {
    const val SHORT_MS = 60L
    const val LONG_MS = 350L
    const val GAP_MS = 120L
    const val TICK_MS = 20L

    /** Alternating off and on durations for Vibrator.createWaveform. */
    fun waveform(haptic: Haptic): LongArray =
        when (haptic) {
            Haptic.Listening -> longArrayOf(0, SHORT_MS)
            Haptic.Success -> longArrayOf(0, SHORT_MS, GAP_MS, SHORT_MS)
            Haptic.Error -> longArrayOf(0, LONG_MS * 2)
            Haptic.Tick -> longArrayOf(0, TICK_MS)
            is Haptic.Pattern -> {
                val pulses = List(haptic.longPulses) { LONG_MS } + List(haptic.shortPulses) { SHORT_MS }
                buildList {
                    pulses.forEach {
                        add(GAP_MS)
                        add(it)
                    }
                }.toMutableList().also { it[0] = 0 }.toLongArray()
            }
        }
}
