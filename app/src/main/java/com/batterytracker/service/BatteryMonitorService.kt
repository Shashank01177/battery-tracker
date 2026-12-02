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
import java.util.concurrent.Executors

/**
 * Foreground service that listens to Android battery, power connection, and screen events.
 * Uses a single-threaded sequential dispatcher so session recovery, updates, and transitions
 * never race, and runs a periodic BatteryManager sync loop so overnight charging never stalls.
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

        private const val SYNC_INTERVAL_MS = 60_000L

        @Volatile
        var isAlarmCurrentlyRinging = false
            private set
    }

    // Single-threaded executor ensures all DB reads/writes and state transitions execute strictly in order.
    private val dbExecutor = Executors.newSingleThreadExecutor()
    private val scope = CoroutineScope(SupervisorJob() + dbExecutor.asCoroutineDispatcher())
    private lateinit var repository: BatteryRepository

    // IDs of currently open sessions (null = none open)
    private var openChargingId: Long? = null
    private var openDischargingId: Long? = null
    private var openUsageId: Long? = null

    // Whether the charger is currently connected
    private var isCharging = false

    // Latest known battery % (updated on every battery event or periodic sync)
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
            val (percent, nowCharging) = extractBatteryState(intent)
            scope.launch {
                processBatteryState(percent, nowCharging)
            }
        }
    }

    // ──────────────────────────────────────────────────
    // Receiver 2: screen on/off (tracks active usage in both charging & discharging)
    // ──────────────────────────────────────────────────
    private val screenReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            when (intent.action) {
                Intent.ACTION_SCREEN_ON -> scope.launch { onScreenOn() }
                Intent.ACTION_SCREEN_OFF -> scope.launch { onScreenOff() }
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

        // Read initial sticky battery state & screen state synchronously before queuing recovery
        val stickyIntent = registerReceiver(batteryReceiver, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val (initialPercent, initialCharging) = if (stickyIntent != null) {
            extractBatteryState(stickyIntent)
        } else {
            Pair(readFallbackBatteryPercent(), false)
        }

        val pm = getSystemService(Context.POWER_SERVICE) as? PowerManager
        val isScreenOn = pm?.isInteractive == true

        // Register screen on/off receiver
        val screenFilter = IntentFilter().apply {
            addAction(Intent.ACTION_SCREEN_ON)
            addAction(Intent.ACTION_SCREEN_OFF)
        }
        registerReceiver(screenReceiver, screenFilter)

        // Queue recovery FIRST on the single-threaded scope so all subsequent updates wait for it
        scope.launch {
            initializeAndRecoverState(initialPercent, initialCharging, isScreenOn)
        }

        // Start periodic BatteryManager sync loop so overnight Doze/throttling never stalls % updates
        startPeriodicSyncLoop()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == AlarmManagerHelper.ACTION_STOP_ALARM) {
            stopAlarm()
            return START_STICKY
        }

        when (intent?.action) {
            Intent.ACTION_POWER_CONNECTED, Intent.ACTION_POWER_DISCONNECTED -> {
                val action = intent.action
                scope.launch {
                    val sticky = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
                    val (pct, stickyCharging) = if (sticky != null) {
                        extractBatteryState(sticky)
                    } else {
                        Pair(readFallbackBatteryPercent(), action == Intent.ACTION_POWER_CONNECTED)
                    }
                    // Trust the explicit hardware broadcast if sticky hasn't flipped yet
                    val nowCharging = if (action == Intent.ACTION_POWER_CONNECTED) true else stickyCharging
                    processBatteryState(pct, nowCharging)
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
        dbExecutor.shutdown()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    // ──────────────────────────────────────────────────
    // Battery state extraction & sequential processing
    // ──────────────────────────────────────────────────

    private fun extractBatteryState(intent: Intent): Pair<Int, Boolean> {
        val level = intent.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        val scale = intent.getIntExtra(BatteryManager.EXTRA_SCALE, 100)
        val percent = if (level >= 0 && scale > 0) (level * 100 / scale) else readFallbackBatteryPercent()
        val status = intent.getIntExtra(BatteryManager.EXTRA_STATUS, -1)
        val plugged = intent.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0)

        // Checking plugged != 0 prevents false disconnects when OEMs pause charging at 90-100%
        // and temporarily report BATTERY_STATUS_NOT_CHARGING while the cable is still connected.
        val nowCharging = plugged != 0 ||
                status == BatteryManager.BATTERY_STATUS_CHARGING ||
                status == BatteryManager.BATTERY_STATUS_FULL

        return Pair(percent, nowCharging)
    }

    private fun readFallbackBatteryPercent(): Int {
        val bm = getSystemService(Context.BATTERY_SERVICE) as? BatteryManager
        val cap = bm?.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY) ?: -1
        return if (cap in 0..100) cap else currentPercent
    }

    /**
     * Runs once on service startup before any broadcast updates.
     * Re-links existing open sessions instead of creating duplicates, and reconciles any
     * session that finished while the service was killed by the OS.
     */
    private suspend fun initializeAndRecoverState(
        percent: Int,
        nowCharging: Boolean,
        isScreenOn: Boolean
    ) {
        currentPercent = percent
        isCharging = nowCharging
        repository.pruneOld()

        val now = System.currentTimeMillis()

        if (nowCharging) {
            // Close any stray discharging / battery-usage sessions
            closeAllOpenOfType(SESSION_DISCHARGING, percent, now)
            closeAllOpenOfType(SESSION_USAGE, percent, now)
            openDischargingId = null

            // Re-link existing open CHARGING session or start a fresh one
            val openChargingList = repository.getOpenSessionsByType(SESSION_CHARGING)
            if (openChargingList.isNotEmpty()) {
                val primary = openChargingList.first()
                openChargingId = primary.id
                // Close any older duplicate open charging sessions
                for (extra in openChargingList.drop(1)) {
                    finalizeSession(extra, SESSION_CHARGING, percent, now)
                }
                updateChargingSessionFields(primary, percent, now)
                repository.updateSession(primary)
            } else {
                openChargingId = startNewChargingSession(percent, now)
            }

            // Handle active usage while charging
            val openUsageList = repository.getOpenSessionsByType(SESSION_USAGE_CHARGING)
            if (isScreenOn) {
                if (openUsageList.isNotEmpty()) {
                    val primary = openUsageList.first()
                    openUsageId = primary.id
                    for (extra in openUsageList.drop(1)) {
                        finalizeSession(extra, SESSION_USAGE_CHARGING, percent, now)
                    }
                    updateGenericSessionFields(primary, percent, now)
                    repository.updateSession(primary)
                } else {
                    openUsageId = startNewUsageSession(SESSION_USAGE_CHARGING, percent, now)
                }
            } else {
                closeAllOpenOfType(SESSION_USAGE_CHARGING, percent, now)
                openUsageId = null
            }

            checkAndTriggerAlarm(percent)
        } else {
            // Close any stray charging / charging-usage sessions (e.g., unplugged while service was dead)
            closeAllOpenOfType(SESSION_CHARGING, percent, now)
            closeAllOpenOfType(SESSION_USAGE_CHARGING, percent, now)
            openChargingId = null

            // Re-link existing open DISCHARGING session or start a fresh one
            val openDischargingList = repository.getOpenSessionsByType(SESSION_DISCHARGING)
            if (openDischargingList.isNotEmpty()) {
                val primary = openDischargingList.first()
                openDischargingId = primary.id
                for (extra in openDischargingList.drop(1)) {
                    finalizeSession(extra, SESSION_DISCHARGING, percent, now)
                }
                updateGenericSessionFields(primary, percent, now)
                repository.updateSession(primary)
            } else {
                openDischargingId = startNewDischargingSession(percent, now)
            }

            // Handle active usage while discharging
            val openUsageList = repository.getOpenSessionsByType(SESSION_USAGE)
            if (isScreenOn) {
                if (openUsageList.isNotEmpty()) {
                    val primary = openUsageList.first()
                    openUsageId = primary.id
                    for (extra in openUsageList.drop(1)) {
                        finalizeSession(extra, SESSION_USAGE, percent, now)
                    }
                    updateGenericSessionFields(primary, percent, now)
                    repository.updateSession(primary)
                } else {
                    openUsageId = startNewUsageSession(SESSION_USAGE, percent, now)
                }
            } else {
                closeAllOpenOfType(SESSION_USAGE, percent, now)
                openUsageId = null
            }
        }

        updateNotification(percent, nowCharging)
    }

    private suspend fun processBatteryState(percent: Int, nowCharging: Boolean) {
        currentPercent = percent

        when {
            nowCharging && !isCharging -> onChargingStarted(percent)
            !nowCharging && isCharging -> onChargingStopped(percent)
            else -> updateOpenSessionsProgress(percent)
        }

        if (nowCharging && percent >= 100) {
            checkReached100()
        }

        if (nowCharging) {
            checkAndTriggerAlarm(percent)
        }

        isCharging = nowCharging
        updateNotification(percent, nowCharging)
    }

    private fun startPeriodicSyncLoop() {
        scope.launch {
            while (isActive) {
                delay(SYNC_INTERVAL_MS)
                try {
                    val sticky = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
                    if (sticky != null) {
                        val (percent, nowCharging) = extractBatteryState(sticky)
                        processBatteryState(percent, nowCharging)
                    } else {
                        val pct = readFallbackBatteryPercent()
                        updateOpenSessionsProgress(pct)
                        updateNotification(pct, isCharging)
                    }
                } catch (e: Exception) {
                    // Ignore transient errors and continue loop
                }
            }
        }
    }

    private fun checkAndTriggerAlarm(percent: Int) {
        val alarmEnabled = AlarmManagerHelper.isAlarmEnabled(this)
        val targetPercent = AlarmManagerHelper.getTargetPercent(this)
        if (alarmEnabled && percent >= targetPercent && !alarmFiredForThisPlug) {
            alarmFiredForThisPlug = true
            startAlarm(percent)
        }
    }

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
    private suspend fun onChargingStarted(percent: Int) {
        val now = System.currentTimeMillis()
        closeAllOpenOfType(SESSION_USAGE, percent, now)
        openUsageId = null
        closeAllOpenOfType(SESSION_DISCHARGING, percent, now)
        openDischargingId = null

        val targetPercent = AlarmManagerHelper.getTargetPercent(this)
        if (percent < targetPercent) {
            alarmFiredForThisPlug = false
        }

        // Only open a new charging session if none is currently open
        val existingOpen = repository.getOpenSessionsByType(SESSION_CHARGING)
        if (existingOpen.isEmpty()) {
            openChargingId = startNewChargingSession(percent, now)
        } else {
            val primary = existingOpen.first()
            openChargingId = primary.id
            updateChargingSessionFields(primary, percent, now)
            repository.updateSession(primary)
        }
    }

    /** Charger unplugged: close charging session, silence alarm, and open a discharging session. */
    private suspend fun onChargingStopped(percent: Int) {
        stopAlarm()
        alarmFiredForThisPlug = false

        val now = System.currentTimeMillis()
        closeAllOpenOfType(SESSION_USAGE_CHARGING, percent, now)
        openUsageId = null
        closeAllOpenOfType(SESSION_CHARGING, percent, now)
        openChargingId = null

        val existingOpen = repository.getOpenSessionsByType(SESSION_DISCHARGING)
        if (existingOpen.isEmpty()) {
            openDischargingId = startNewDischargingSession(percent, now)
        } else {
            val primary = existingOpen.first()
            openDischargingId = primary.id
            updateGenericSessionFields(primary, percent, now)
            repository.updateSession(primary)
        }
    }

    /** Update ongoing sessions live in the database as battery level changes or periodic sync runs. */
    private suspend fun updateOpenSessionsProgress(percent: Int) {
        val now = System.currentTimeMillis()

        // Update open charging session
        openChargingId?.let { id ->
            val session = repository.getOpenSession(SESSION_CHARGING)
            if (session != null && session.id == id) {
                updateChargingSessionFields(session, percent, now)
                repository.updateSession(session)
            }
        }

        // Update open discharging session
        openDischargingId?.let { id ->
            val session = repository.getOpenSession(SESSION_DISCHARGING)
            if (session != null && session.id == id) {
                updateGenericSessionFields(session, percent, now)
                repository.updateSession(session)
            }
        }

        // Update open usage session
        openUsageId?.let { id ->
            val type = if (isCharging) SESSION_USAGE_CHARGING else SESSION_USAGE
            val session = repository.getOpenSession(type)
            if (session != null && session.id == id) {
                updateGenericSessionFields(session, percent, now)
                repository.updateSession(session)
            }
        }
    }

    /** Mark when the phone hits 100% while on charge. */
    private suspend fun checkReached100() {
        val open = repository.getOpenSession(SESSION_CHARGING) ?: return
        if (open.reached100TimeMs == null) {
            open.reached100TimeMs = System.currentTimeMillis()
            repository.updateSession(open)
        }
    }

    // ──────────────────────────────────────────────────
    // Usage segment management (screen on/off)
    // ──────────────────────────────────────────────────

    /** Screen turned ON: start tracking active usage session. */
    private suspend fun onScreenOn() {
        if (openUsageId != null) return
        val usageType = if (isCharging) SESSION_USAGE_CHARGING else SESSION_USAGE
        val now = System.currentTimeMillis()
        val existingOpen = repository.getOpenSessionsByType(usageType)
        openUsageId = if (existingOpen.isNotEmpty()) {
            existingOpen.first().id
        } else {
            startNewUsageSession(usageType, currentPercent, now)
        }
    }

    /** Screen turned OFF: close the active usage session. */
    private suspend fun onScreenOff() {
        val now = System.currentTimeMillis()
        val usageType = if (isCharging) SESSION_USAGE_CHARGING else SESSION_USAGE
        closeAllOpenOfType(usageType, currentPercent, now)
        openUsageId = null
    }

    // ──────────────────────────────────────────────────
    // Session helpers
    // ──────────────────────────────────────────────────

    private suspend fun startNewChargingSession(percent: Int, now: Long): Long {
        val reached100 = if (percent >= 100) now else null
        return repository.startSession(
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

    private suspend fun startNewDischargingSession(percent: Int, now: Long): Long {
        return repository.startSession(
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

    private suspend fun startNewUsageSession(usageType: String, percent: Int, now: Long): Long {
        return repository.startSession(
            BatterySession(
                sessionType = usageType,
                startPercent = percent,
                endPercent = percent,
                startTimeMs = now,
                durationMs = 0L,
                percentChange = 0
            )
        )
    }

    private fun updateChargingSessionFields(session: BatterySession, percent: Int, now: Long) {
        session.endPercent = percent
        session.durationMs = kotlin.math.max(0L, now - session.startTimeMs)
        session.percentChange = kotlin.math.abs(percent - session.startPercent)
        if (percent >= 100) {
            if (session.reached100TimeMs == null) {
                session.reached100TimeMs = now
            }
            session.overchargeDurationMs = kotlin.math.max(0L, now - session.reached100TimeMs!!)
        }
    }

    private fun updateGenericSessionFields(session: BatterySession, percent: Int, now: Long) {
        session.endPercent = percent
        session.durationMs = kotlin.math.max(0L, now - session.startTimeMs)
        session.percentChange = kotlin.math.abs(percent - session.startPercent)
    }

    private suspend fun closeAllOpenOfType(type: String, endPercent: Int, now: Long) {
        val openList = repository.getOpenSessionsByType(type)
        for (session in openList) {
            finalizeSession(session, type, endPercent, now)
        }
    }

    private suspend fun finalizeSession(session: BatterySession, type: String, endPercent: Int, now: Long) {
        session.endPercent = endPercent
        session.endTimeMs = now
        session.durationMs = kotlin.math.max(0L, now - session.startTimeMs)
        session.percentChange = kotlin.math.abs(endPercent - session.startPercent)

        if (type == SESSION_CHARGING) {
            if (endPercent >= 100 && session.reached100TimeMs == null) {
                session.reached100TimeMs = now
            }
            session.reached100TimeMs?.let { hit100 ->
                session.overchargeDurationMs = kotlin.math.max(0L, now - hit100)
            }
        }

        repository.closeSession(session)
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
