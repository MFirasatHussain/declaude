package declaude.app

import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.SocketTimeoutException
import java.net.URL
import java.net.UnknownHostException

data class Step(val text: String, val ok: Boolean, val detail: String)
data class Message(
    val you: Boolean, val text: String, val letter: Boolean, val error: Boolean, val problems: List<String>, val doubts: List<String>,
    val changed: List<String>, val steps: List<Step>, val seconds: Double, val job: String,
) {
    /** It listed emails but opened none, so the answer rests on subject lines and previews. */
    val previewsOnly get() = steps.any { Regex("(?m)^(id m\\d+: from|\\[email id )").containsMatchIn(it.detail) } && steps.none { it.text.startsWith("Read an email") }
}
data class Question(val id: String, val text: String, val detail: String, val outside: Boolean)
data class Event(val title: String, val date: String, val start: String, val end: String)
data class Job(val name: String, val prompt: String, val time: String, val repeat: String, val on: String)
data class Draft(val to: String, val subject: String, val body: String)
data class Look(
    val chat: List<Message> = emptyList(), val busy: Boolean = false, val steps: List<Step> = emptyList(), val question: Question? = null, val sample: Boolean = false,
    val gmail: String = "off", val problem: String = "", val today: String = "", val events: List<Event> = emptyList(), val notes: List<Pair<String, String>> = emptyList(),
    val memory: List<String> = emptyList(), val jobs: List<Job> = emptyList(), val drafts: List<Draft> = emptyList(), val files: Map<String, String> = emptyMap(), val mark: String = "",
) {
    /** Lines of todo.md: done, and what it says. */
    val todo get() = Regex("(?mi)^\\s*[-*] \\[([ x])] (.+)$").findAll(files["todo.md"] ?: "").map { (it.groupValues[1] != " ") to it.groupValues[2].trim() }.toList()
}

private fun <T> JSONArray?.each(f: (JSONObject) -> T) = if (this == null) emptyList() else (0 until length()).map { f(getJSONObject(it)) }
private fun JSONArray?.words() = if (this == null) emptyList() else (0 until length()).map { getString(it) }
private fun JSONObject.word(k: String) = if (isNull(k)) "" else optString(k)
private fun steps(a: JSONArray?) = a.each { Step(it.word("text"), it.optBoolean("ok", true), it.word("detail")) }

fun look(j: JSONObject): Look {
    val s = j.optJSONObject("stuff") ?: JSONObject()
    val files = s.optJSONObject("files") ?: JSONObject()
    return Look(
        j.optJSONArray("chat").each {
            Message(it.word("who") == "you", it.word("text"), it.word("mode") == "write", it.optBoolean("error"), it.optJSONArray("problems").words(), it.optJSONArray("doubts").words(),
                it.optJSONArray("changed").words(), steps(it.optJSONArray("steps")), it.optDouble("seconds", 0.0), it.word("job"))
        },
        j.optBoolean("busy"), steps(j.optJSONArray("steps")), j.optJSONObject("question")?.let { Question(it.word("id"), it.word("text"), it.word("detail"), it.optBoolean("outside")) },
        j.optBoolean("sample"), j.word("gmail"), j.word("problem"), j.word("today"),
        s.optJSONArray("events").each { Event(it.word("title"), it.word("date"), it.word("start"), it.word("end")) }, s.optJSONArray("notes").each { it.word("text") to it.word("date") },
        s.optJSONArray("memory").words(), s.optJSONArray("jobs").each { Job(it.word("name"), it.word("prompt"), it.word("time"), it.word("repeat"), it.word("on")) },
        s.optJSONArray("drafts").each { Draft(it.word("to"), it.word("subject"), it.word("body")) }, files.keys().asSequence().associateWith { files.word(it) }, j.word("mark"),
    )
}

/** Why the laptop can't be reached, in words that say what to do about it. */
enum class Trouble(val title: String, val fix: String) {
    PHONE("Tailscale is off on this phone", "Turn it on, then try again."),
    LAPTOP("Your laptop isn't answering", "Check that it's on, awake and online."),
    CLOSED("DeClaude isn't open on your laptop", "Open it from the desktop icon."),
    REFUSED("Your laptop didn't let this phone in", "Both need the same Tailscale account, and phone access has to be set up."),
    ADDRESS("That address didn't work", "Copy your laptop's name from the Tailscale app. It ends in .ts.net"),
}
class Unreachable(val trouble: Trouble) : IOException(trouble.title)

/** Talks to DeClaude on the laptop. Tailscale carries and encrypts it, and tells the laptop who is asking. */
class Api(host: String, scheme: String = "https") {
    private val base = "$scheme://${clean(host)}"
    private var token = ""

    private fun call(path: String, body: JSONObject? = null, seen: String = ""): JSONObject {
        val c = try { URL(base + path).openConnection() as HttpURLConnection } catch (e: Exception) { throw Unreachable(Trouble.ADDRESS) }
        try {
            c.connectTimeout = 8000; c.readTimeout = 15000; c.instanceFollowRedirects = false; c.useCaches = false
            c.setRequestProperty("X-App", "1"); c.setRequestProperty("X-Token", token)
            if (seen.isNotEmpty()) c.setRequestProperty("X-Seen", seen)
            if (body != null) { c.doOutput = true; c.outputStream.use { it.write(body.put("token", token).toString().toByteArray()) } }
            when (c.responseCode) {
                200 -> return JSONObject(c.inputStream.use { it.readBytes().decodeToString() })
                502, 503, 504 -> throw Unreachable(Trouble.CLOSED)
                else -> throw Unreachable(Trouble.REFUSED)
            }
        } catch (e: Unreachable) { throw e
        } catch (e: UnknownHostException) { throw Unreachable(Trouble.PHONE)
        } catch (e: SocketTimeoutException) { throw Unreachable(Trouble.LAPTOP)
        } catch (e: Exception) { throw Unreachable(Trouble.LAPTOP)
        } finally { c.disconnect() }
    }

    /** The laptop makes a new key each time DeClaude starts, so an old one is swapped once. */
    @Synchronized private fun keyed(path: String, body: JSONObject? = null, seen: String = ""): JSONObject {
        if (token.isEmpty()) token = call("/api/key").getString("token")
        return try { call(path, body, seen) } catch (e: Unreachable) {
            if (e.trouble != Trouble.REFUSED) throw e
            token = ""; token = call("/api/key").getString("token")
            call(path, body, seen)
        }
    }

    /** Null if nothing is new since [seen]. */
    fun look(seen: String = ""): Look? = keyed("/api/look", seen = seen).let { if (it.optBoolean("same")) null else look(it) }
    fun post(path: String, vararg args: Pair<String, Any>): Boolean = keyed("/api/$path", JSONObject(args.toMap())).optBoolean("ok")

    companion object { fun clean(host: String) = host.trim().removePrefix("https://").removePrefix("http://").trimEnd('/').lowercase() }
}
