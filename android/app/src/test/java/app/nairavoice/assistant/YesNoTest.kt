package app.nairavoice.assistant

import org.junit.Assert.assertEquals
import org.junit.Test

class YesNoTest {
    @Test
    fun readsAnswers() {
        assertEquals(true, YesNo.read("Yes please"))
        assertEquals(true, YesNo.read("Bẹẹni"))
        assertEquals(false, YesNo.read("No"))
        assertEquals(false, YesNo.read("Mba"))
        assertEquals(null, YesNo.read("yes no"))
        assertEquals(null, YesNo.read("banana"))
    }
}
