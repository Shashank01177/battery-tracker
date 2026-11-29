package com.batterytracker.ui

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.View
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import com.batterytracker.R
import com.batterytracker.alarm.AlarmManagerHelper
import com.batterytracker.data.DataImporter
import com.batterytracker.data.db.AppDatabase
import com.batterytracker.data.repository.BatteryRepository
import com.batterytracker.databinding.ActivityMainBinding
import com.batterytracker.service.BatteryMonitorService
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.text.SimpleDateFormat
import java.util.*

/**
 * Main screen:
 *  • Displays past and ongoing sessions in Month -> Day -> Session folder structure
 *  • Auto-seeds initial history from assets/initial_records.csv
 *  • Allows manual Import and Export of CSV records
 *  • Allows setting a custom Charge Target Alarm (with sound & vibration)
 */
class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private lateinit var viewModel: MainViewModel
    private lateinit var adapter: SessionAdapter
    private lateinit var repository: BatteryRepository

    // File picker for importing battery records CSV
    private val importFilePicker = registerForActivityResult(ActivityResultContracts.GetContent()) { uri: Uri? ->
        uri?.let { importFromUri(it) }
    }

    // Broadcast receiver to update active ringing banner in real time
    private val alarmReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            when (intent?.action) {
                AlarmManagerHelper.ACTION_ALARM_TRIGGERED -> {
                    val pct = intent.getIntExtra(AlarmManagerHelper.EXTRA_PERCENT, 0)
                    showActiveAlarmBanner(pct)
                }
                AlarmManagerHelper.ACTION_ALARM_DISMISSED -> {
                    hideActiveAlarmBanner()
                }
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        // Wire up repository and ViewModel
        repository = BatteryRepository(AppDatabase.getInstance(this).batterySessionDao())
        viewModel = ViewModelProvider(this, MainViewModelFactory(repository))
            .get(MainViewModel::class.java)

        // Setup Toolbar Menu (Import & Export)
        binding.toolbar.inflateMenu(R.menu.menu_main)
        binding.toolbar.setOnMenuItemClickListener { menuItem ->
            when (menuItem.itemId) {
                R.id.action_export -> {
                    exportRecords()
                    true
                }
                R.id.action_import -> {
                    importFilePicker.launch("*/*")
                    true
                }
                else -> false
            }
        }

        // Setup Charge Target Alarm controls
        setupAlarmControls()

        // Start the background monitor service
        val serviceIntent = Intent(this, BatteryMonitorService::class.java)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            startForegroundService(serviceIntent)
        } else {
            startService(serviceIntent)
        }

        // Set up RecyclerView
        adapter = SessionAdapter()
        binding.recyclerSessions.layoutManager = LinearLayoutManager(this)
        binding.recyclerSessions.adapter = adapter

        // Observe and display sessions in Month -> Day folders
        viewModel.sessions.observe(this) { sessions ->
            adapter.setSessions(sessions)
            binding.tvEmpty.visibility =
                if (sessions.isEmpty()) View.VISIBLE else View.GONE
        }

        // Automatically integrate user's previous history records if DB is fresh
        lifecycleScope.launch {
            DataImporter.autoSeedFromAssets(this@MainActivity, repository)
        }

        // Register alarm state receiver
        val filter = IntentFilter().apply {
            addAction(AlarmManagerHelper.ACTION_ALARM_TRIGGERED)
            addAction(AlarmManagerHelper.ACTION_ALARM_DISMISSED)
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            registerReceiver(alarmReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            registerReceiver(alarmReceiver, filter)
        }
    }

    override fun onResume() {
        super.onResume()
        if (BatteryMonitorService.isAlarmCurrentlyRinging) {
            showActiveAlarmBanner()
        } else {
            hideActiveAlarmBanner()
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        try {
            unregisterReceiver(alarmReceiver)
        } catch (e: Exception) {
            // Ignored
        }
    }

    private fun setupAlarmControls() {
        val isEnabled = AlarmManagerHelper.isAlarmEnabled(this)
        val target = AlarmManagerHelper.getTargetPercent(this)

        binding.switchAlarm.isChecked = isEnabled
        binding.layoutAlarmOptions.visibility = if (isEnabled) View.VISIBLE else View.GONE
        binding.tvTargetPercentValue.text = "$target%"
        binding.sliderTargetPercent.value = target.toFloat()

        binding.switchAlarm.setOnCheckedChangeListener { _, isChecked ->
            AlarmManagerHelper.setAlarmEnabled(this, isChecked)
            binding.layoutAlarmOptions.visibility = if (isChecked) View.VISIBLE else View.GONE
            val currentTarget = AlarmManagerHelper.getTargetPercent(this)
            val msg = if (isChecked) "Alarm active: Will ring when charged to $currentTarget%" else "Charge alarm turned off"
            Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
        }

        binding.sliderTargetPercent.addOnChangeListener { _, value, fromUser ->
            val targetVal = value.toInt()
            binding.tvTargetPercentValue.text = "$targetVal%"
            if (fromUser) {
                AlarmManagerHelper.setTargetPercent(this, targetVal)
            }
        }

        binding.btnPreset80.setOnClickListener { setTarget(80) }
        binding.btnPreset85.setOnClickListener { setTarget(85) }
        binding.btnPreset90.setOnClickListener { setTarget(90) }
        binding.btnPreset100.setOnClickListener { setTarget(100) }

        binding.btnStopAlarm.setOnClickListener {
            val stopIntent = Intent(this, BatteryMonitorService::class.java).apply {
                action = AlarmManagerHelper.ACTION_STOP_ALARM
            }
            startService(stopIntent)
            hideActiveAlarmBanner()
        }
    }

    private fun setTarget(pct: Int) {
        binding.sliderTargetPercent.value = pct.toFloat()
        binding.tvTargetPercentValue.text = "$pct%"
        AlarmManagerHelper.setTargetPercent(this, pct)
        Toast.makeText(this, "Target set to $pct%", Toast.LENGTH_SHORT).show()
    }

    private fun showActiveAlarmBanner(percent: Int = 0) {
        val title = if (percent > 0) "🚨 Battery Target Reached: $percent%!" else "🚨 Battery Target Reached!"
        binding.tvAlarmActiveTitle.text = title
        binding.cardAlarmActive.visibility = View.VISIBLE
    }

    private fun hideActiveAlarmBanner() {
        binding.cardAlarmActive.visibility = View.GONE
    }

    /** Imports records from a selected CSV file. */
    private fun importFromUri(uri: Uri) {
        lifecycleScope.launch(Dispatchers.IO) {
            try {
                contentResolver.openInputStream(uri)?.use { inputStream ->
                    val count = DataImporter.importFromInputStream(inputStream, repository)
                    withContext(Dispatchers.Main) {
                        Toast.makeText(
                            this@MainActivity,
                            if (count > 0) "Imported $count records successfully!" else "All records in file already exist.",
                            Toast.LENGTH_LONG
                        ).show()
                    }
                }
            } catch (e: Exception) {
                withContext(Dispatchers.Main) {
                    Toast.makeText(
                        this@MainActivity,
                        "Failed to import: ${e.message}",
                        Toast.LENGTH_SHORT
                    ).show()
                }
            }
        }
    }

    /** Exports all battery session records as a CSV file shared via Android Intent. */
    private fun exportRecords() {
        lifecycleScope.launch(Dispatchers.IO) {
            val list = viewModel.getAllSessionsForExport()
            if (list.isEmpty()) {
                withContext(Dispatchers.Main) {
                    Toast.makeText(
                        this@MainActivity,
                        "No battery records to export yet.",
                        Toast.LENGTH_SHORT
                    ).show()
                }
                return@launch
            }

            val dateFmt = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.getDefault())
            val csvContent = buildString {
                append("ID,Session Type,Start Time,End Time,Duration,Start %,End %,Change %,Kept at 100% Time\n")
                for (s in list) {
                    val startStr = dateFmt.format(Date(s.startTimeMs))
                    val endStr = s.endTimeMs?.let { dateFmt.format(Date(it)) } ?: "Ongoing (Live)"
                    val durMs = s.durationMs ?: (System.currentTimeMillis() - s.startTimeMs)
                    val durStr = formatDuration(durMs)
                    val overchargeStr = s.overchargeDurationMs?.let { formatDuration(it) } ?: "—"
                    val change = s.percentChange ?: kotlin.math.abs((s.endPercent ?: s.startPercent) - s.startPercent)
                    val isGaining = s.sessionType == BatteryMonitorService.SESSION_CHARGING ||
                            s.sessionType == BatteryMonitorService.SESSION_USAGE_CHARGING
                    val sign = if (isGaining) "+" else "-"

                    append("${s.id},${s.sessionType},\"$startStr\",\"$endStr\",\"$durStr\",")
                    append("${s.startPercent}%,${s.endPercent ?: s.startPercent}%,$sign$change%,\"$overchargeStr\"\n")
                }
            }

            val exportFile = File(cacheDir, "battery_records_${System.currentTimeMillis()}.csv")
            exportFile.writeText(csvContent)

            val uri = FileProvider.getUriForFile(
                this@MainActivity,
                "${applicationContext.packageName}.fileprovider",
                exportFile
            )

            withContext(Dispatchers.Main) {
                val shareIntent = Intent(Intent.ACTION_SEND).apply {
                    type = "text/csv"
                    putExtra(Intent.EXTRA_STREAM, uri)
                    putExtra(Intent.EXTRA_SUBJECT, "Battery Tracker Records Export")
                    putExtra(
                        Intent.EXTRA_TEXT,
                        "Exported battery records log from Battery Tracker (with exact seconds)."
                    )
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                startActivity(Intent.createChooser(shareIntent, "Export Battery Records"))
            }
        }
    }

    private fun formatDuration(ms: Long): String {
        val totalSecs = ms / 1000
        val hours = totalSecs / 3600
        val mins = (totalSecs % 3600) / 60
        val secs = totalSecs % 60
        return when {
            hours > 0 -> "${hours}h ${mins}m ${secs}s"
            mins > 0 -> "${mins}m ${secs}s"
            else -> "${secs}s"
        }
    }
}
