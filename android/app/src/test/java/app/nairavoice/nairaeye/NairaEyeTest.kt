package app.nairavoice.nairaeye

import org.junit.Assert.assertEquals
import org.junit.Test

class NairaEyeTest {
    private fun p(
        d: Denomination,
        c: Float = 0.95f,
    ) = Prediction(d, c)

    @Test
    fun speaksOnlyAfterThreeAgreeingFrames() {
        val voter = FrameVoter()
        assertEquals(VoteResult.Waiting, voter.offer(p(Denomination.N500)))
        assertEquals(VoteResult.Waiting, voter.offer(p(Denomination.N500)))
        assertEquals(VoteResult.Confident(Denomination.N500), voter.offer(p(Denomination.N500)))
    }

    @Test
    fun disagreementRestartsTheCount() {
        val voter = FrameVoter()
        voter.offer(p(Denomination.N500))
        voter.offer(p(Denomination.N200))
        voter.offer(p(Denomination.N500))
        assertEquals(VoteResult.Waiting, voter.offer(p(Denomination.N500)))
        assertEquals(VoteResult.Confident(Denomination.N500), voter.offer(p(Denomination.N500)))
    }

    @Test
    fun lowConfidenceNeverSpeaksAValue() {
        val voter = FrameVoter(unsureAfterFrames = 5)
        val results = (1..5).map { voter.offer(p(Denomination.N1000, 0.6f)) }
        assertEquals(VoteResult.Unsure, results.last())
        assertEquals(4, results.count { it == VoteResult.Waiting })
    }

    @Test
    fun sameNoteIsNotRepeatedUntilItLeavesTheFrame() {
        val voter = FrameVoter()
        repeat(3) { voter.offer(p(Denomination.N100)) }
        repeat(5) { assertEquals(VoteResult.Waiting, voter.offer(p(Denomination.N100))) }
        voter.offer(p(Denomination.NOT_A_NOTE))
        voter.offer(p(Denomination.N100))
        voter.offer(p(Denomination.N100))
        assertEquals(VoteResult.Confident(Denomination.N100), voter.offer(p(Denomination.N100)))
    }

    @Test
    fun counterAddsNotes() {
        val counter = MoneyCounter()
        counter.add(Denomination.N500)
        counter.add(Denomination.N1000)
        assertEquals(1700L, counter.add(Denomination.N200))
        assertEquals(1500L, counter.undoLast())
        assertEquals(2, counter.count)
    }

    @Test
    fun labelsMapToClasses() {
        assertEquals(Denomination.N1000, Denomination.fromLabel("n1000"))
        assertEquals(Denomination.NOT_A_NOTE, Denomination.fromLabel("banana"))
    }

    @Test
    fun everyNoteHasADistinctHaptic() {
        val notes = Denomination.entries.filter { it.isNote }
        assertEquals(notes.size, notes.map { it.haptic }.toSet().size)
    }
}
