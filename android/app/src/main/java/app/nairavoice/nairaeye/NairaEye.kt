package app.nairavoice.nairaeye

import app.nairavoice.voice.Haptic

/**
 * Model output classes, in the same order as assets/naira_eye_labels.txt.
 * Both the redesigned 2022 notes and the older designs map to one class each.
 */
enum class Denomination(
    val naira: Int,
    val haptic: Haptic,
) {
    N5(5, Haptic.Pattern(shortPulses = 1)),
    N10(10, Haptic.Pattern(shortPulses = 2)),
    N20(20, Haptic.Pattern(shortPulses = 3)),
    N50(50, Haptic.Pattern(shortPulses = 4)),
    N100(100, Haptic.Pattern(longPulses = 1)),
    N200(200, Haptic.Pattern(longPulses = 2)),
    N500(500, Haptic.Pattern(longPulses = 3)),
    N1000(1000, Haptic.Pattern(longPulses = 4)),
    NOT_A_NOTE(0, Haptic.Error),
    ;

    val isNote: Boolean get() = this != NOT_A_NOTE

    companion object {
        fun fromLabel(label: String): Denomination = entries.firstOrNull { it.name.equals(label.trim(), ignoreCase = true) } ?: NOT_A_NOTE
    }
}

data class Prediction(
    val denomination: Denomination,
    val confidence: Float,
)

sealed interface VoteResult {
    /** Three frames in a row agree with high confidence: say it. */
    data class Confident(
        val denomination: Denomination,
    ) : VoteResult

    /** A note has been in view for a while but the model will not commit. */
    data object Unsure : VoteResult

    data object Waiting : VoteResult
}

/**
 * Speaks only when several frames in a row agree, and never repeats the same
 * note until it has left the frame. A wrong denomination is the worst error,
 * so anything short of agreement is "not sure", never a guess.
 */
class FrameVoter(
    private val framesToAgree: Int = 3,
    // Tuned on the validation split by ml/naira_eye/train.py (metrics in docs/evaluation.md).
    private val threshold: Float = 0.86f,
    private val unsureAfterFrames: Int = 20,
) {
    private var streakLabel: Denomination? = null
    private var streak = 0
    private var undecidedFrames = 0
    private var announced: Denomination? = null
    private var unsureAnnounced = false

    fun offer(prediction: Prediction): VoteResult {
        val confident = prediction.confidence >= threshold
        if (confident && !prediction.denomination.isNote) {
            reset()
            return VoteResult.Waiting
        }
        if (!confident) {
            streak = 0
            streakLabel = null
            undecidedFrames++
            if (undecidedFrames >= unsureAfterFrames && !unsureAnnounced && announced == null) {
                unsureAnnounced = true
                return VoteResult.Unsure
            }
            return VoteResult.Waiting
        }
        if (prediction.denomination == streakLabel) {
            streak++
        } else {
            streakLabel = prediction.denomination
            streak = 1
        }
        if (streak >= framesToAgree && announced != prediction.denomination) {
            announced = prediction.denomination
            undecidedFrames = 0
            return VoteResult.Confident(prediction.denomination)
        }
        return VoteResult.Waiting
    }

    /** The frame is empty: the next note may be the same value and is spoken again. */
    fun reset() {
        streakLabel = null
        streak = 0
        undecidedFrames = 0
        announced = null
        unsureAnnounced = false
    }
}

/** Count mode: a running total of every confidently identified note. */
class MoneyCounter {
    private val notes = mutableListOf<Denomination>()

    val totalNaira: Long get() = notes.sumOf { it.naira.toLong() }
    val count: Int get() = notes.size

    fun add(note: Denomination): Long {
        require(note.isNote) { "only notes can be counted" }
        notes += note
        return totalNaira
    }

    fun undoLast(): Long {
        notes.removeLastOrNull()
        return totalNaira
    }

    fun clear() = notes.clear()
}
