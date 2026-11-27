package app.nairavoice.pin

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PinEntryTest {
    @Test
    fun returnsPinOnFourthDigitAndClears() {
        val entry = PinEntry()
        assertNull(entry.press(1))
        assertNull(entry.press(3))
        assertNull(entry.press(5))
        assertEquals("1357", entry.press(7))
        assertEquals(0, entry.entered)
    }

    @Test
    fun deleteRemovesLastDigit() {
        val entry = PinEntry()
        entry.press(1)
        entry.press(2)
        entry.delete()
        assertEquals(1, entry.entered)
        entry.press(9)
        entry.press(9)
        assertEquals("1999", entry.press(9))
    }
}
