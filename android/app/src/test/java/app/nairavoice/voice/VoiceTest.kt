package app.nairavoice.voice

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

class VoiceTest {
    @Test
    fun wordsMatchTheBackend() {
        assertEquals("two thousand, five hundred", NairaWords.naira(2500))
        assertEquals("one hundred and fifty thousand, two hundred and fifty", NairaWords.naira(150_250))
        assertEquals("fourteen thousand, five hundred naira", NairaWords.kobo(1_450_000))
        assertEquals("ten naira and fifty kobo", NairaWords.kobo(1_050))
    }

    @Test
    fun hapticWaveforms() {
        assertArrayEquals(longArrayOf(0, 60, 120, 60), HapticTimings.waveform(Haptic.Success))
        assertArrayEquals(longArrayOf(0, 350, 120, 350), HapticTimings.waveform(Haptic.Pattern(longPulses = 2)))
    }
}
