package declaude.app

import android.app.NotificationManager
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.net.ServerSocket
import java.time.LocalDateTime

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h891dp-xhdpi", application = android.app.Application::class)
class AppTest {
    @get:Rule val rule = createComposeRule()

    private val read = Step("Read an email", true, "id: m1\n\nFrom: Ball Shop")
    private val found = Step("Searched your stuff for “order”", true, "query: order\n\n[email id m1 from Ball Shop, 2026-12-30] Order 7781 shipped")
    private fun you(t: String, letter: Boolean = false) = Message(true, t, letter, false, emptyList(), emptyList(), emptyList(), emptyList(), 0.0, "")
    private fun qwen(t: String, changed: List<String> = emptyList(), steps: List<Step> = emptyList(), letter: Boolean = false, doubts: List<String> = emptyList()) = Message(false, t, letter, false, emptyList(), doubts, changed, steps, 12.4, "")
    private val full = Look(
        listOf(you("Find my latest order. When does it arrive?"), qwen("Your latest order is **7781** from Ball Shop: 2 packs of tennis balls and a bat grip, \$31.40. It arrives Monday, January 4.", steps = listOf(found, read)),
            you("Remind me on Monday at 5 pm to check the mailbox, and note that I ordered bat grips"), qwen("Done. I set the reminder for Monday at 5 pm and saved the note.", listOf("New reminder: check-mailbox, on Mon 4 Jan at 5:00 pm", "New note: Ordered bat grips"), listOf(Step("Set a reminder", true, ""), Step("Saved a note", true, "")))),
        gmail = "on", today = "2026-12-31", events = listOf(Event("Net session", "2027-01-02", "17:00", "19:00")), notes = listOf("Ordered bat grips" to "2026-12-31"), memory = listOf("Bats left-handed"),
        jobs = listOf(Job("m", "Remind me to check the mailbox", "17:00", "once", "2027-01-04"), Job("s", "Summarize my newest emails", "08:00", "daily", "")), drafts = listOf(Draft("leo@example.com", "Saturday nets", "Hi Leo, yes, I'll bring the spare bat.")),
        files = mapOf("todo.md" to "# To do\n- [ ] Renew passport\n- [x] Book dentist\n- [ ] Buy tennis balls\n"))

    /** Draws a whole screen and checks that these words are on it. */
    private fun shows(look: Look?, vararg words: String, night: Boolean = false, trouble: Trouble? = null, tab: Int = 0, host: String = "x.ts.net") {
        rule.mainClock.autoAdvance = false  // the beating dot never settles
        rule.setContent { Theme(night) { Screen(look, trouble, host, null, { _, _, _ -> }, { _, _ -> }, {}, {}, tab) } }
        rule.mainClock.advanceTimeBy(500)
        words.forEach { rule.onAllNodesWithText(it, substring = true).onFirst().assertExists() }
    }

    @Test fun empty() = shows(Look(gmail = "on"), "need done?", "newest emails", "Laptop on")
    @Test fun chat() = shows(full, "What really changed", "check-mailbox, on Mon 4 Jan", "2 steps · 12 s")
    @Test fun permission() = shows(full.copy(chat = listOf(you("Read the email from deals")), busy = true, question = Question("q", "delete “Net session” from your calendar", "id: e1", true)), "It wants to delete “Net session”", "If in doubt, say no", "Don't allow")
    @Test fun working() = shows(full.copy(chat = listOf(you("When did I last travel?")), busy = true, steps = listOf(found)), "Working on it", "Searched your stuff")
    @Test fun previews() = shows(Look(listOf(you("When was my last trip?"), qwen("Probably in November.", steps = listOf(found)))), "It didn't open an email")
    @Test fun letter() = shows(Look(listOf(you("tell Kim the export works again", true), qwen("Hi Kim! The export works again. I pushed a fix.", letter = true, doubts = listOf("I pushed a fix.")))), "Did you say this?", "Copy", "Share")
    @Test fun offline() = shows(full, "Tailscale is off on this phone", "Try again", "Offline", trouble = Trouble.PHONE)
    @Test fun stuff() = shows(full, "Check the mailbox", "Mon, Jan 4, 2027 at 5:00 pm", "Runs on the laptop", "Renew passport", night = true, tab = 1)
    @Test fun setup() = shows(null, "Connect to", "Tailscale name", host = "")
    @Test @Config(fontScale = 1.6f) fun bigText() = shows(full, "What really changed", "Your stuff")

    @Test fun answersAndTicks() {
        val asked = mutableListOf<String>(); val posted = mutableListOf<Any>()
        rule.setContent { Theme { Screen(full.copy(question = Question("q", "save a note", "", false), busy = true), null, "x", null, { t, _, d -> asked += t; d(true) }, { p, a -> posted += p to a }, {}, {}) } }
        rule.onNodeWithText("Don't allow").performClick()
        assertEquals(listOf<Any>("answer" to mapOf("id" to "q", "yes" to false)), posted)
    }

    @Test fun keepsTheWordsIfNotSent() {
        var works = false
        rule.setContent { Theme { Screen(full, null, "x", null, { _, _, d -> d(works) }, { _, _ -> }, {}, {}) } }
        rule.onNode(hasSetTextAction()).performTextInput("hello"); rule.onNodeWithContentDescription("Send").performClick()
        rule.onNode(hasSetTextAction()).assertTextContains("hello")
        works = true; rule.onNodeWithContentDescription("Send").performClick()
        rule.onNodeWithText("Ask for something", useUnmergedTree = true).assertExists()
    }

    @Test fun nextTimes() {
        val thu = LocalDateTime.of(2026, 12, 31, 9, 0)
        fun next(r: String, on: String = "", t: String = "08:00") = Job("", "", t, r, on).next(thu).toString()
        assertEquals(listOf("2027-01-01T08:00", "2026-12-31T10:00", "2027-01-01T08:00", "2027-01-03T08:00", "null", "2027-01-04T17:00", "2027-01-07T08:00"),
            listOf(next("daily"), next("daily", t = "10:00"), next("weekdays"), next("weekly", "sunday"), next("once", "2026-12-31"), next("once", "2027-01-04", "17:00"), next("weekly", "thursday")))
        assertEquals("2027-01-04T08:00", Job("", "", "08:00", "weekdays", "").next(LocalDateTime.of(2027, 1, 1, 9, 0)).toString())  // Friday, so Monday
    }

    @Test fun reminderRings() {
        val c = RuntimeEnvironment.getApplication()
        shadowOf(c).grantPermissions("android.permission.POST_NOTIFICATIONS")
        Reminders.sync(c, listOf(Job("w", "Remind me to water the plants", "08:00", "daily", ""), Job("s", "Summarize my emails", "08:00", "daily", "")))
        val alarms = shadowOf(c.getSystemService(android.app.AlarmManager::class.java))
        assertEquals(1, alarms.scheduledAlarms.size)
        Alarm().onReceive(c, android.content.Intent("ring").putExtra("i", 0))
        assertEquals("Water the plants", shadowOf(c.getSystemService(NotificationManager::class.java)).allNotifications.single().extras.getString("android.title"))
        Reminders.sync(c, emptyList())
        assertEquals(0, alarms.scheduledAlarms.size)
    }

    /** The key changes when the laptop app restarts; the phone picks up the new one by itself. */
    @Test fun connection() {
        var key = "one"; var code = 200
        val server = ServerSocket(0)
        kotlin.concurrent.thread(isDaemon = true) {
            while (true) try { server.accept().use { x ->
                val lines = x.getInputStream().bufferedReader().let { r -> generateSequence { r.readLine() }.takeWhile { it.isNotEmpty() }.toList() }
                val path = lines[0].split(" ")[1]
                fun head(name: String) = lines.firstOrNull { it.startsWith("$name: ") }?.substringAfter(": ")
                val body = if (path == "/api/key") """{"token":"$key"}""" else if (head("X-Seen") == "m1") """{"same":true}"""
                    else """{"chat":[{"who":"you","text":"hi","mode":"do"},{"who":"qwen","text":"yo","mode":"do","job":null,"seconds":2.1,"steps":[]}],"question":null,"mark":"m1","gmail":"on"}"""
                val say = if (code != 200) code else if (path == "/api/key" || head("X-Token") == key) 200 else 404
                x.getOutputStream().write("HTTP/1.1 $say x\r\nContent-Length: ${body.length}\r\nConnection: close\r\n\r\n$body".toByteArray())
            } } catch (e: java.net.SocketException) { break }
        }
        val api = Api("127.0.0.1:${server.localPort}", "http")
        assertEquals(listOf("hi", "yo"), api.look()!!.chat.map { it.text })
        key = "two"
        assertEquals("", api.look()!!.chat[1].job)
        assertNull(api.look("m1"))
        code = 502
        assertEquals(Trouble.CLOSED, assertThrows(Unreachable::class.java) { api.look() }.trouble)
        server.close()
        assertEquals(Trouble.PHONE, assertThrows(Unreachable::class.java) { Api("nowhere.invalid").look() }.trouble)
    }
}
