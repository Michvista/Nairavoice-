package app.nairavoice.data

import android.content.Context
import android.content.SharedPreferences

/**
 * Small per device settings. The session token lives in app private storage;
 * the PIN is never stored on the device in any form.
 */
interface SessionStore {
    var token: String?
    var language: String?
    var highContrastWhite: Boolean
}

class PreferencesSessionStore(
    context: Context,
) : SessionStore {
    private val prefs: SharedPreferences = context.getSharedPreferences("nairavoice", Context.MODE_PRIVATE)

    override var token: String?
        get() = prefs.getString("token", null)
        set(value) = prefs.edit().putString("token", value).apply()

    override var language: String?
        get() = prefs.getString("language", null)
        set(value) = prefs.edit().putString("language", value).apply()

    override var highContrastWhite: Boolean
        get() = prefs.getBoolean("high_contrast_white", false)
        set(value) = prefs.edit().putBoolean("high_contrast_white", value).apply()
}
