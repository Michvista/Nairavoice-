package app.nairavoice

import android.content.Context
import app.nairavoice.data.HttpNairaVoiceApi
import app.nairavoice.data.NairaVoiceApi
import app.nairavoice.data.PreferencesSessionStore
import app.nairavoice.data.SessionStore
import app.nairavoice.sms.SmsMessageSource
import app.nairavoice.voice.AudioRouteEarphones
import app.nairavoice.voice.Haptics
import app.nairavoice.voice.Recorder
import app.nairavoice.voice.Speaker

/** Manual dependency wiring. Small enough that a DI framework would only add weight. */
class AppContainer(
    context: Context,
) {
    val session: SessionStore = PreferencesSessionStore(context)
    val api: NairaVoiceApi = HttpNairaVoiceApi(BuildConfig.API_BASE_URL, session)
    val speaker = Speaker(context)
    val haptics = Haptics(context)
    val recorder = Recorder(context)
    val earphones = AudioRouteEarphones(context)
    val messages = SmsMessageSource(context)
    val prompts = AndroidPrompts(context)
}
