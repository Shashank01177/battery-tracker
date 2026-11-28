package com.earphonetracker

import android.bluetooth.BluetoothHeadset
import android.bluetooth.BluetoothProfile
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.media.AudioManager
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel

class AudioPlugin : FlutterPlugin, MethodChannel.MethodCallHandler, EventChannel.StreamHandler {

    private lateinit var context: Context
    private lateinit var audioManager: AudioManager
    private var methodChannel: MethodChannel? = null
    private var eventChannel: EventChannel? = null
    private var eventSink: EventChannel.EventSink? = null

    private var headsetReceiver: BroadcastReceiver? = null
    private var isHeadsetConnected = false
    private var lastVolume = -1

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        context = binding.applicationContext
        audioManager = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager

        methodChannel = MethodChannel(binding.binaryMessenger, "com.earphonetracker/audio")
        methodChannel?.setMethodCallHandler(this)

        eventChannel = EventChannel(binding.binaryMessenger, "com.earphonetracker/audio_stream")
        eventChannel?.setStreamHandler(this)
    }

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        methodChannel?.setMethodCallHandler(null)
        eventChannel?.setStreamHandler(null)
        unregisterReceiver()
    }

    // ── MethodChannel ────────────────────────────────────────────────────

    override fun onMethodCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "getVolume"     -> result.success(getCurrentVolumePct())
            "isConnected"   -> result.success(isHeadsetConnected)
            "getDeviceName" -> result.success(getDeviceName())
            else            -> result.notImplemented()
        }
    }

    // ── EventChannel ─────────────────────────────────────────────────────

    override fun onListen(arguments: Any?, sink: EventChannel.EventSink?) {
        eventSink = sink
        registerHeadsetReceiver()
        startVolumePolling()
    }

    override fun onCancel(arguments: Any?) {
        eventSink = null
        unregisterReceiver()
    }

    // ── Headset detection ─────────────────────────────────────────────────

    private fun registerHeadsetReceiver() {
        headsetReceiver = object : BroadcastReceiver() {
            override fun onReceive(ctx: Context, intent: Intent) {
                when (intent.action) {
                    Intent.ACTION_HEADSET_PLUG -> {
                        val state = intent.getIntExtra("state", -1)
                        val name = intent.getStringExtra("name") ?: "Wired Headset"
                        if (state == 1) {
                            isHeadsetConnected = true
                            sendEvent(mapOf("type" to "connected", "deviceName" to name))
                        } else if (state == 0) {
                            isHeadsetConnected = false
                            sendEvent(mapOf("type" to "disconnected"))
                        }
                    }
                    BluetoothHeadset.ACTION_CONNECTION_STATE_CHANGED -> {
                        val state = intent.getIntExtra(BluetoothProfile.EXTRA_STATE, -1)
                        val device = intent.getParcelableExtra<android.bluetooth.BluetoothDevice>(
                            android.bluetooth.BluetoothDevice.EXTRA_DEVICE
                        )
                        val name = device?.name ?: "Bluetooth Headset"
                        if (state == BluetoothProfile.STATE_CONNECTED) {
                            isHeadsetConnected = true
                            sendEvent(mapOf("type" to "connected", "deviceName" to name))
                        } else if (state == BluetoothProfile.STATE_DISCONNECTED) {
                            isHeadsetConnected = false
                            sendEvent(mapOf("type" to "disconnected"))
                        }
                    }
                }
            }
        }
        val filter = IntentFilter().apply {
            addAction(Intent.ACTION_HEADSET_PLUG)
            addAction(BluetoothHeadset.ACTION_CONNECTION_STATE_CHANGED)
        }
        context.registerReceiver(headsetReceiver, filter)
    }

    private fun unregisterReceiver() {
        try { headsetReceiver?.let { context.unregisterReceiver(it) } } catch (_: Exception) {}
        headsetReceiver = null
    }

    // ── Volume polling ────────────────────────────────────────────────────

    private val volumePollThread = Thread {
        while (!Thread.currentThread().isInterrupted) {
            val vol = getCurrentVolumePct()
            if (Math.abs(vol - lastVolume) >= 1) {
                lastVolume = vol
                sendEvent(mapOf("type" to "volume", "volume" to vol))
            }
            Thread.sleep(2000)
        }
    }

    private fun startVolumePolling() {
        if (!volumePollThread.isAlive) {
            volumePollThread.isDaemon = true
            volumePollThread.start()
        }
    }

    // ── Helpers ───────────────────────────────────────────────────────────

    private fun getCurrentVolumePct(): Int {
        val max = audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
        val cur = audioManager.getStreamVolume(AudioManager.STREAM_MUSIC)
        return if (max > 0) (cur * 100 / max) else 0
    }

    private fun getDeviceName(): String {
        if (audioManager.isBluetoothA2dpOn) return "Bluetooth Headset"
        if (audioManager.isWiredHeadsetOn)  return "Wired Headset"
        return "Speaker"
    }

    private fun sendEvent(data: Map<String, Any>) {
        eventSink?.success(data)
    }
}
