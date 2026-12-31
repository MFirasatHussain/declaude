package declaude.app

import android.Manifest
import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.ZoneId

/** What a "remind me to…" says, or null for a task that needs the laptop to work something out. */
fun Job.plain() = Regex("(?is)\\s*(?:please )?remind (?:me|the user)(?: to| that| about|:) (.+)").matchEntire(prompt)?.groupValues?.get(1)?.trim()

/** The next time this goes off after [now], or null if it never will again. */
fun Job.next(now: LocalDateTime): LocalDateTime? = try {
    val at = LocalTime.parse(time)
    if (repeat == "once") LocalDate.parse(on).atTime(at).takeIf { it > now }
    else (0L..7L).map { now.toLocalDate().plusDays(it).atTime(at) }.first {
        it > now && when (repeat) { "weekdays" -> it.dayOfWeek < DayOfWeek.SATURDAY; "weekly" -> it.dayOfWeek.name.equals(on, true); else -> true }
    }
} catch (e: Exception) { null }

/** Copies the laptop's reminders into this phone's own alarms, so they go off even if the laptop is asleep. */
object Reminders {
    private const val CHANNEL = "reminders"
    private fun saved(c: Context) = c.getSharedPreferences("reminders", Context.MODE_PRIVATE)

    fun allowed(c: Context) = Build.VERSION.SDK_INT < 33 || c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

    fun load(c: Context): List<Job> = JSONArray(saved(c).getString("jobs", "[]")).let { a -> (0 until a.length()).map { a.getJSONObject(it).run { Job(getString("name"), getString("prompt"), getString("time"), getString("repeat"), getString("on")) } } }

    fun sync(c: Context, jobs: List<Job>) {
        val mine = jobs.filter { it.plain() != null }
        val old = load(c)
        if (mine == old) return
        old.indices.forEach { alarms(c).cancel(intent(c, it)) }
        saved(c).edit().putString("jobs", JSONArray(mine.map { JSONObject(mapOf("name" to it.name, "prompt" to it.prompt, "time" to it.time, "repeat" to it.repeat, "on" to it.on)) }).toString()).apply()
        set(c)
    }

    fun set(c: Context, now: LocalDateTime = LocalDateTime.now()) = load(c).forEachIndexed { i, job ->
        val at = job.next(now)?.atZone(ZoneId.systemDefault())?.toInstant()?.toEpochMilli() ?: return@forEachIndexed
        val exact = Build.VERSION.SDK_INT < 31 || alarms(c).canScheduleExactAlarms()
        if (exact) alarms(c).setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, intent(c, i)) else alarms(c).setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, intent(c, i))
    }

    private fun alarms(c: Context) = c.getSystemService(AlarmManager::class.java)
    private fun intent(c: Context, i: Int) = PendingIntent.getBroadcast(c, i, Intent(c, Alarm::class.java).setAction("ring").putExtra("i", i), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

    fun ring(c: Context, i: Int) {
        val text = load(c).getOrNull(i)?.plain() ?: return
        val n = c.getSystemService(NotificationManager::class.java)
        n.createNotificationChannel(NotificationChannel(CHANNEL, "Reminders", NotificationManager.IMPORTANCE_HIGH))
        if (allowed(c)) n.notify(i, android.app.Notification.Builder(c, CHANNEL).setSmallIcon(R.drawable.note).setColor(c.getColor(R.color.green)).setContentTitle(text.replaceFirstChar { it.uppercase() })
            .setContentText("Reminder from DeClaude").setAutoCancel(true).setContentIntent(PendingIntent.getActivity(c, 0, Intent(c, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)).build())
    }
}

class Alarm : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        if (i.action == "ring") Reminders.ring(c, i.getIntExtra("i", -1))
        Reminders.set(c)
    }
}
