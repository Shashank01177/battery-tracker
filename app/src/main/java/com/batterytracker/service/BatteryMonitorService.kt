package com.batterytracker.service

import android.app.*
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.media.RingtoneManager
import android.os.*
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import com.batterytracker.alarm.AlarmManagerHelper
import com.batterytracker.data.db.AppDatabase
import com.batterytracker.data.db.BatterySession
import com.batterytracker.data.repository.BatteryRepository
import com.batterytracker.ui.MainActivity
import kotlinx.coroutines.*

/**
 * Foreground service that listens to Android battery, power connection, and screen events.
 * Records charging, discharging, and active-usage sessions with zero missed events,
 * and sounds an alarm when the desired charge percentage is reached.
 */
class BatteryMonitorService : Service() {

    companion object {
        const val CHANNEL_ID = "battery_monitor_channel"
        const val ALARM_CHANNEL_ID = "battery_charge_alarm_channel"
        const val NOTIFICATION_ID = 1
        const val ALARM_NOTIFICATION_ID = 999
        const val SESSION_CHARGING = "CHARGING"
        const val SESSION_DISCHARGING = "DISCHARGING"
        const val SESSION_USAGE = "USAGE"
        const val SESSION_USAGE_CHARGING = "USAGE_CHARGING"

        @Volatile
        var isAlarmCurrentlyRinging = false
            private set
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private lateinit var repository: BatteryRepository

    // IDs of currently open sessions (null = none open)
    private var openChargingId: Long? = null
    private var openDischargingId: Long? = null
    private var openUsageId: Long? = null

    // Whether the charger is currently connected
    private var isCharging = false

    // Latest known battery % (updated on every ACTION_BATTERY_CHANGED)
    private var currentPercent: Int = 0

    // Alarm state
    private var alarmFiredForThisPlug = false
    private var mediaPlayer: MediaPlayer? = null
    private var vibrator: Vibrator? = null

    // ──────────────────────────────────────────────────
    // Receiver 1: battery status changes (charge level, plug state)
    // ──────────────────────────────────────────────────
    private val batteryReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            handleBatteryUpdate(intent)
        }
    }

    private fun handleBatteryUpdate(intent: Intent) {
        val level = intent.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        val scale = intent.getIntExtra(BatteryManager.EXTRA_SCALE, 100)
        val percent = if (level >= 0) (level * 100 / scale) else currentPercent
        val status = intent.getIntExtra(BatteryManager.EXTRA_STATUS, -1)

        val nowCharging = status == BatteryManager.BATTERY_STATUS_CHARGING ||
                status == BatteryManager.BATTERY_STATUS_FULL

        currentPercent = percent

        when {
            nowCharging && !isCharging -> onChargingStarted(percent)
            !nowCharging && isCharging -> onChargingStopped(percent)
            else -> updateOpenSessionsProgress(percent)
        }

        if (nowCharging && percent >= 100) {
            checkReached100()
        }

        // Check if charge target alarm should fire
        if (nowCharging) {
            val alarmEnabled = AlarmManagerHelper.isAlarmEnabled(this)
            val targetPercent = AlarmManagerHelper.getTargetPercent(this)
            if (alarmEnabled && percent >= targetPercent && !alarmFiredForThisPlug) {
                alarmFiredForThisPlug = true
                startAlarm(percent)
            }
        }

        isCharging = nowCharging
        updateNotification(percent, nowCharging)
    }

    // ──────────────────────────────────────────────────
    // Receiver 2: screen on/off (tracks active usage in both charging & discharging)
    // ──────────────────────────────────────────────────
    private val screenReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            when (intent.action) {
                Intent.ACTION_SCREEN_ON  -> onScreenOn()
                Intent.ACTION_SCREEN_OFF -> onScreenOff()
            }
        }
    }

    // ──────────────────────────────────────────────────
    // Lifecycle
    // ──────────────────────────────────────────────────
    override fun onCreate() {
        super.onCreate()
        repository = BatteryRepository(AppDatabase.getInstance(this).batterySessionDao())
        createNotificationChannel()

        // Android 14+ Foreground Service handling
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                ServiceCompat.startForeground(
                    this,
                    NOTIFICATION_ID,
                    buildNotification("Monitoring battery…"),
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
                )
            } else {
                startForeground(NOTIFICATION_ID, buildNotification("Monitoring battery…"))
            }
        } catch (e: Exception) {
            startForeground(NOTIFICATION_ID, buildNotification("Monitoring battery…"))
        }

        // Register for battery updates and immediately read current state from sticky intent
        val filter = IntentFilter(Intent.ACTION_BATTERY_CHANGED)
        val stickyIntent = registerReceiver(batteryReceiver, filter)
        stickyIntent?.let { handleBatteryUpdate(it) }

        // Register screen on/off receiver
        val screenFilter = IntentFilter().apply {
            addAction(Intent.ACTION_SCREEN_ON)
            addAction(Intent.ACTION_SCREEN_OFF)
        }
        registerReceiver(screenReceiver, screenFilter)

        // Check if screen is currently interactive on launch
        val pm = getSystemService(Context.POWER_SERVICE) as? PowerManager
        if (pm?.isInteractive == true && openUsageId == null) {
            onScreenOn()
        }

        // Re-link any sessions that were open before service restart
        scope.launch { recoverOpenSessions() }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == AlarmManagerHelper.ACTION_STOP_ALARM) {
            stopAlarm()
            return START_STICKY
        }

        // Handle immediate power connected/disconnected triggers from PowerConnectionReceiver
        when (intent?.action) {
            Intent.ACTION_POWER_CONNECTED -> {
                val sticky = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
                val level = sticky?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
                val scale = sticky?.getIntExtra(BatteryManager.EXTRA_SCALE, 100) ?: 100
                val pct = if (level >= 0) (level * 100 / scale) else currentPercent
                if (!isCharging) {
                    onChargingStarted(pct)
                    isCharging = true
                }
            }
            Intent.ACTION_POWER_DISCONNECTED -> {
                val sticky = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
                val level = sticky?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
                val scale = sticky?.getIntExtra(BatteryManager.EXTRA_SCALE, 100) ?: 100
                val pct = if (level >= 0) (level * 100 / scale) else currentPercent
                if (isCharging) {
                    onChargingStopped(pct)
                    isCharging = false
                }
            }
        }
        return START_STICKY
    }

    override fun onDestroy() {
        super.onDestroy()
        stopAlarm()
        try { unregisterReceiver(batteryReceiver) } catch (e: Exception) {}
        try { unregisterReceiver(screenReceiver) } catch (e: Exception) {}
        scope.cancel()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    // ──────────────────────────────────────────────────
    // Alarm playback and control
    // ──────────────────────────────────────────────────

    private fun startAlarm(percent: Int) {
        if (isAlarmCurrentlyRinging) return
        isAlarmCurrentlyRinging = true

        // Play alarm sound
        try {
            var alertUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
            if (alertUri == null) {
                alertUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
            }
            mediaPlayer?.release()
            mediaPlayer = MediaPlayer().apply {
                setDataSource(applicationContext, alertUri)
                setAudioAttributes(
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ALARM)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                )
                isLooping = true
                prepare()
                start()
            }
        } catch (e: Exception) {
            e.printStackTrace()
        }

        // Start vibration
        try {
            vibrator = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                val vm = getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as? VibratorManager
                vm?.defaultVibrator
            } else {
                @Suppress("DEPRECATION")
                getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator
            }
            val pattern = longArrayOf(0, 600, 400, 600, 400)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                vibrator?.vibrate(VibrationEffect.createWaveform(pattern, 1))
            } else {
                @Suppress("DEPRECATION")
                vibrator?.vibrate(pattern, 1)
            }
        } catch (e: Exception) {
            e.printStackTrace()
        }

        showAlarmNotification(percent)

        // Broadcast to UI that alarm is triggered
        sendBroadcast(Intent(AlarmManagerHelper.ACTION_ALARM_TRIGGERED).apply {
            setPackage(packageName)
            putExtra(AlarmManagerHelper.EXTRA_PERCENT, percent)
        })
    }

    private fun stopAlarm() {
        if (!isAlarmCurrentlyRinging) return
        isAlarmCurrentlyRinging = false

        try {
            mediaPlayer?.stop()
            mediaPlayer?.release()
            mediaPlayer = null
        } catch (e: Exception) {}

        try {
            vibrator?.cancel()
            vibrator = null
        } catch (e: Exception) {}

        val nm = getSystemService(NotificationManager::class.java)
        nm.cancel(ALARM_NOTIFICATION_ID)

        // Broadcast to UI that alarm was dismissed
        sendBroadcast(Intent(AlarmManagerHelper.ACTION_ALARM_DISMISSED).apply {
            setPackage(packageName)
        })
    }

    private fun showAlarmNotification(percent: Int) {
        val stopIntent = Intent(this, BatteryMonitorService::class.java).apply {
            action = AlarmManagerHelper.ACTION_STOP_ALARM
        }
        val stopPendingIntent = PendingIntent.getService(
            this,
            101,
            stopIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val openAppIntent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val openAppPendingIntent = PendingIntent.getActivity(
            this,
            102,
            openAppIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val builder = NotificationCompat.Builder(this, ALARM_CHANNEL_ID)
            .setContentTitle("🚨 Battery Target Reached: $percent%!")
            .setContentText("Desired charge level obtained. Unplug charger to preserve battery.")
            .setSmallIcon(android.R.drawable.ic_lock_idle_alarm)
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setAutoCancel(false)
            .setOngoing(true)
            .setContentIntent(openAppPendingIntent)
            .addAction(
                android.R.drawable.ic_menu_close_clear_cancel,
                "STOP ALARM",
                stopPendingIntent
            )

        val nm = getSystemService(NotificationManager::class.java)
        nm.notify(ALARM_NOTIFICATION_ID, builder.build())
    }

    // ──────────────────────────────────────────────────
    // Charging session management
    // ──────────────────────────────────────────────────

    /** Charger plugged in: close discharging sessions and open a new charging session. */
    private fun onChargingStarted(percent: Int) {
        openUsageId?.let { closeSession(it, SESSION_USAGE, percent) }
        openUsageId = null
        openDischargingId?.let { closeSession(it, SESSION_DISCHARGING, percent) }
        openDischargingId = null

        val targetPercent = AlarmManagerHelper.getTargetPercent(this)
        if (percent < targetPercent) {
            alarmFiredForThisPlug = false
        }

        val now = System.currentTimeMillis()
        val reached100 = if (percent >= 100) now else null

        scope.launch {
            openChargingId = repository.startSession(
                BatterySession(
                    sessionType = SESSION_CHARGING,
                    startPercent = percent,
                    endPercent = percent,
                    startTimeMs = now,
                    durationMs = 0L,
                    percentChange = 0,
                    reached100TimeMs = reached100
                )
            )
        }
    }

    /** Charger unplugged: close charging session, silence alarm, and open a discharging session. */
    private fun onChargingStopped(percent: Int) {
        stopAlarm()
        alarmFiredForThisPlug = false

        openUsageId?.let { closeSession(it, SESSION_USAGE_CHARGING, percent) }
        openUsageId = null
        openChargingId?.let { closeSession(it, SESSION_CHARGING, percent) }
        openChargingId = null

        val now = System.currentTimeMillis()
        scope.launch {
            openDischargingId = repository.startSession(
                BatterySession(
                    sessionType = SESSION_DISCHARGING,
                    startPercent = percent,
                    endPercent = percent,
                    startTimeMs = now,
                    durationMs = 0L,
                    percentChange = 0
                )
            )
        }
    }

    /** Update ongoing sessions live in the database as battery level changes. */
    private fun updateOpenSessionsProgress(percent: Int) {
        val now = System.currentTimeMillis()
        scope.launch {
            // Update open charging session
            openChargingId?.let { id ->
                val session = repository.getOpenSession(SESSION_CHARGING)
                if (session != null && session.id == id) {
                    session.endPercent = percent
                    session.durationMs = now - session.startTimeMs
                    session.percentChange = kotlin.math.abs(percent - session.startPercent)
                    if (percent >= 100 && session.reached100TimeMs != null) {
                        session.overchargeDurationMs = kotlin.math.max(0L, now - session.reached100TimeMs!!)
                    }
                    repository.updateSession(session)
                }
            }

            // Update open discharging session
            openDischargingId?.let { id ->
                val session = repository.getOpenSession(SESSION_DISCHARGING)
                if (session != null && session.id == id) {
                    session.endPercent = percent
                    session.durationMs = now - session.startTimeMs
                    session.percentChange = kotlin.math.abs(percent - session.startPercent)
                    repository.updateSession(session)
                }
            }

            // Update open usage session
            openUsageId?.let { id ->
                val type = if (isCharging) SESSION_USAGE_CHARGING else SESSION_USAGE
                val session = repository.getOpenSession(type)
                if (session != null && session.id == id) {
                    session.endPercent = percent
                    session.durationMs = now - session.startTimeMs
                    session.percentChange = kotlin.math.abs(percent - session.startPercent)
                    repository.updateSession(session)
                }
            }
        }
    }

    /** Mark when the phone hits 100% while on charge. */
    private fun checkReached100() {
        scope.launch {
            val open = repository.getOpenSession(SESSION_CHARGING) ?: return@launch
            if (open.reached100TimeMs == null) {
                open.reached100TimeMs = System.currentTimeMillis()
                repository.updateSession(open)
            }
        }
    }

    // ──────────────────────────────────────────────────
    // Usage segment management (screen on/off)
    // ──────────────────────────────────────────────────

    /**
     * Screen turned ON: start tracking active usage session.
     */
    private fun onScreenOn() {
        val usageType = if (isCharging) SESSION_USAGE_CHARGING else SESSION_USAGE
        val now = System.currentTimeMillis()

        scope.launch {
            openUsageId = repository.startSession(
                BatterySession(
                    sessionType = usageType,
                    startPercent = currentPercent,
                    endPercent = currentPercent,
                    startTimeMs = now,
                    durationMs = 0L,
                    percentChange = 0
                )
            )
        }
    }

    /**
     * Screen turned OFF: close the active usage session.
     */
    private fun onScreenOff() {
        val id = openUsageId ?: return
        val usageType = if (isCharging) SESSION_USAGE_CHARGING else SESSION_USAGE
        closeSession(id, usageType, currentPercent)
        openUsageId = null
    }

    // ──────────────────────────────────────────────────
    // Generic session closer
    // ──────────────────────────────────────────────────

    /** Fetches the open session by type, fills end values, and persists. */
    private fun closeSession(sessionId: Long, type: String, endPercent: Int) {
        scope.launch {
            val open = repository.getOpenSession(type) ?: return@launch
            if (open.id != sessionId) return@launch

            val now = System.currentTimeMillis()
            open.endPercent = endPercent
            open.endTimeMs = now
            open.durationMs = now - open.startTimeMs
            open.percentChange = kotlin.math.abs(endPercent - open.startPercent)

            if (type == SESSION_CHARGING) {
                if (endPercent >= 100 && open.reached100TimeMs == null) {
                    open.reached100TimeMs = now
                }
                open.reached100TimeMs?.let { hit100 ->
                    open.overchargeDurationMs = kotlin.math.max(0L, now - hit100)
                }
            }

            repository.closeSession(open)
        }
    }

    /** Re-link open sessions surviving a service restart and reconcile any interrupted sessions. */
    private suspend fun recoverOpenSessions() {
        val openCharging = repository.getOpenSession(SESSION_CHARGING)
        val openDischarging = repository.getOpenSession(SESSION_DISCHARGING)
        val openUsage = repository.getOpenSession(SESSION_USAGE)
        val openUsageCharging = repository.getOpenSession(SESSION_USAGE_CHARGING)

        if (isCharging) {
            openChargingId = openCharging?.id
            // If device crashed/restarted and was discharging before, close the unclosed discharging session
            openDischarging?.let {
                closeSession(it.id, SESSION_DISCHARGING, currentPercent)
            }
        } else {
            openDischargingId = openDischarging?.id
            // If device crashed/restarted and was charging before, close the unclosed charging session
            openCharging?.let {
                closeSession(it.id, SESSION_CHARGING, currentPercent)
            }
        }

        openUsageId = if (isCharging) openUsageCharging?.id else openUsage?.id
        repository.pruneOld()
    }

    // ──────────────────────────────────────────────────
    // Notification helpers
    // ──────────────────────────────────────────────────
    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = getSystemService(NotificationManager::class.java)

            val channel = NotificationChannel(
                CHANNEL_ID,
                "Battery Monitor",
                NotificationManager.IMPORTANCE_LOW
            ).apply { description = "Tracks charging & discharging sessions" }
            nm.createNotificationChannel(channel)

            val alarmChannel = NotificationChannel(
                ALARM_CHANNEL_ID,
                "Battery Charge Alarm",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Alerts with sound and vibration when target charge percentage is reached"
                enableVibration(true)
            }
            nm.createNotificationChannel(alarmChannel)
        }
    }

    private fun buildNotification(text: String): Notification {
        val pendingIntent = PendingIntent.getActivity(
            this, 0,
            Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE
        )
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("Battery Tracker")
            .setContentText(text)
            .setSmallIcon(android.R.drawable.ic_lock_idle_charging)
            .setContentIntent(pendingIntent)
            .setOngoing(true)
            .build()
    }

    private fun updateNotification(percent: Int, charging: Boolean) {
        val status = if (charging) "⚡ Charging" else "🔋 On battery"
        val notification = buildNotification("$status  •  $percent%")
        getSystemService(NotificationManager::class.java)
            .notify(NOTIFICATION_ID, notification)
    }
}
