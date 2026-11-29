package com.batterytracker.alarm

import android.content.Context
import android.content.SharedPreferences

/**
 * Manages preferences and constants for the Battery Charge Target Alarm.
 */
object AlarmManagerHelper {
    private const val PREFS_NAME = "battery_alarm_prefs"
    const val KEY_ALARM_ENABLED = "alarm_enabled"
    const val KEY_TARGET_PERCENT = "alarm_target_percent"

    const val ACTION_STOP_ALARM = "com.batterytracker.action.STOP_ALARM"
    const val ACTION_ALARM_TRIGGERED = "com.batterytracker.action.ALARM_TRIGGERED"
    const val ACTION_ALARM_DISMISSED = "com.batterytracker.action.ALARM_DISMISSED"
    const val EXTRA_PERCENT = "extra_percent"

    private fun getPrefs(context: Context): SharedPreferences {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    }

    fun isAlarmEnabled(context: Context): Boolean {
        return getPrefs(context).getBoolean(KEY_ALARM_ENABLED, false)
    }

    fun setAlarmEnabled(context: Context, enabled: Boolean) {
        getPrefs(context).edit().putBoolean(KEY_ALARM_ENABLED, enabled).apply()
    }

    fun getTargetPercent(context: Context): Int {
        return getPrefs(context).getInt(KEY_TARGET_PERCENT, 80)
    }

    fun setTargetPercent(context: Context, percent: Int) {
        val clamped = percent.coerceIn(50, 100)
        getPrefs(context).edit().putInt(KEY_TARGET_PERCENT, clamped).apply()
    }
}
