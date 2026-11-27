package app.nairavoice

import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import app.nairavoice.ui.PinPad
import app.nairavoice.ui.TalkScreen
import app.nairavoice.ui.theme.NairaVoiceTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Runs on a device or emulator in CI. A missing label or a PIN digit exposed
 * to the screen reader fails the build.
 */
@RunWith(AndroidJUnit4::class)
class AccessibilityTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun talkAreaIsLabelledAndActionable() {
        compose.setContent {
            NairaVoiceTheme {
                TalkScreen(
                    caption = "Your balance is fourteen thousand naira.",
                    recording = false,
                    busy = false,
                    onHoldStart = {},
                    onHoldEnd = {},
                    onToggle = {},
                    onTaps = {},
                    onSwipeLeft = {},
                    onRepeat = {},
                    onNairaEye = {},
                )
            }
        }
        compose.onNodeWithContentDescription("Hold to talk. Let go when you finish.").assertHasClickAction()
        compose.onAllNodesWithContentDescription("Last thing NairaVoice said", substring = true).assertCountEquals(1)
        compose
            .onNodeWithContentDescription("Hold to talk. Let go when you finish.")
            .assert(SemanticsMatcher.keyIsDefined(SemanticsActions.CustomActions))
    }

    @Test
    fun pinPadNeverExposesDigitsEntered() {
        var pin = ""
        compose.setContent {
            NairaVoiceTheme {
                PinPad(title = "Enter your PIN", onComplete = { pin = it }, onCancel = {}, haptic = {})
            }
        }
        listOf("1", "3", "5").forEach { compose.onNodeWithContentDescription(it).performClick() }
        compose.onNodeWithContentDescription("3 of 4 entered").assertExists()
        compose.onNodeWithText("135").assertDoesNotExist()
        compose.onNodeWithContentDescription("7").performClick()
        assertEquals("1357", pin)
    }
}
