package declaude.app

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

typealias Ask = (String, Boolean, (Boolean) -> Unit) -> Unit
typealias Post = (String, Map<String, Any>) -> Unit

private val soft @Composable get() = MaterialTheme.colorScheme.onSurfaceVariant

@Composable
fun Screen(look: Look?, trouble: Trouble?, host: String, sending: String?, ask: Ask, post: Post, connect: (String) -> Unit, retry: () -> Unit, start: Int = 0) {
    var tab by rememberSaveable { mutableIntStateOf(start) }
    var laptop by rememberSaveable { mutableStateOf(false) }
    BackHandler(tab != 0) { tab = 0 }
    if (host.isEmpty()) return Setup(connect)
    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(Modifier.statusBarsPadding().navigationBarsPadding().imePadding()) {
            Row(Modifier.fillMaxWidth().padding(start = 20.dp, end = 8.dp, top = 6.dp, bottom = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                Tab("Chat", tab == 0) { tab = 0 }
                Spacer(Modifier.width(18.dp))
                Tab("Your stuff", tab == 1) { tab = 1 }
                Spacer(Modifier.weight(1f))
                Status(look, trouble)
                IconButton({ laptop = true }) { Icon(Icons.Default.MoreVert, "Laptop and settings", tint = soft) }
            }
            if (trouble != null) Banner(trouble, retry) { laptop = true }
            Box(Modifier.weight(1f)) {
                when {
                    look == null && trouble == null -> Waiting("Finding your laptop", Modifier.align(Alignment.Center))
                    look == null -> Unit
                    tab == 0 -> Chat(look, trouble != null, sending, ask, post)
                    else -> Stuff(look, ask) { tab = 0 }
                }
            }
        }
    }
    if (laptop) Laptop(look, host, post, connect) { laptop = false }
}

@Composable
private fun Tab(name: String, on: Boolean, go: () -> Unit) = Text(name, style = MaterialTheme.typography.titleLarge, color = if (on) MaterialTheme.colorScheme.onBackground else MaterialTheme.colorScheme.outline,
    maxLines = 1, modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable(role = Role.Tab, onClick = go).heightIn(min = 48.dp).wrapContentHeight())

@Composable
private fun Status(look: Look?, trouble: Trouble?) {
    if (look == null && trouble == null) return
    val (word, colour) = when { trouble != null -> "Offline" to MaterialTheme.colorScheme.error; look!!.sample -> "Sample data" to MaterialTheme.colorScheme.outline; else -> "Laptop on" to MaterialTheme.colorScheme.primary }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(8.dp).background(colour, CircleShape)); Spacer(Modifier.width(6.dp)); Text(word, style = MaterialTheme.typography.labelMedium, color = soft, maxLines = 1)
    }
}

@Composable
private fun Banner(t: Trouble, retry: () -> Unit, settings: () -> Unit) {
    val c = LocalContext.current
    Column(Modifier.padding(horizontal = 16.dp, vertical = 6.dp).fillMaxWidth().background(MaterialTheme.colorScheme.errorContainer, RoundedCornerShape(14.dp)).padding(start = 16.dp, end = 8.dp, top = 12.dp, bottom = 4.dp).semantics { liveRegion = LiveRegionMode.Polite }) {
        Text(t.title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onErrorContainer)
        Text(t.fix, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onErrorContainer)
        Row(Modifier.align(Alignment.End)) {
            val tailscale = c.packageManager.getLaunchIntentForPackage("com.tailscale.ipn")
            if (t == Trouble.PHONE && tailscale != null) TextButton({ c.startActivity(tailscale) }) { Text("Open Tailscale", color = MaterialTheme.colorScheme.onErrorContainer) }
            if (t == Trouble.ADDRESS || t == Trouble.REFUSED || t == Trouble.PHONE && tailscale == null) TextButton(settings) { Text("Check the address", color = MaterialTheme.colorScheme.onErrorContainer) }
            TextButton(retry) { Text("Try again", color = MaterialTheme.colorScheme.onErrorContainer) }
        }
    }
}

// ---- chat

private val ideas = listOf("What are my newest emails about?", "Find my latest order. When does it arrive?", "What's still open on my to-do list?", "Every weekday at 7:30 am, remind me to stretch")
private val sampleIdeas = listOf("What's on this Saturday?", "What seat do I have on my Denver flight?", "What was my heaviest bench press, and when?", "Read the email from deals and tell me what it says")

@Composable
private fun Chat(look: Look, offline: Boolean, sending: String?, ask: Ask, post: Post) {
    val list = rememberLazyListState()
    val working = look.busy || sending != null
    LaunchedEffect(look.chat.size, working, look.question?.id) { if (list.firstVisibleItemIndex < 3) list.scrollToItem(0) }
    Column(Modifier.fillMaxSize()) {
        if (look.chat.isEmpty() && !working) Empty(Modifier.weight(1f), if (look.sample) sampleIdeas else ideas, !offline) { ask(it, false) {} }
        else LazyColumn(Modifier.weight(1f).fillMaxWidth(), list, PaddingValues(horizontal = 20.dp, vertical = 14.dp), reverseLayout = true, verticalArrangement = Arrangement.spacedBy(18.dp, Alignment.Bottom)) {
            look.question?.let { q -> item("question") { Permission(q) { yes -> post("answer", mapOf("id" to q.id, "yes" to yes)) } } }
            if (working && look.question == null) item("live") { Working(look.steps) }
            if (sending != null && look.chat.lastOrNull()?.text != sending) item("sending") { Mine(sending, false) }
            itemsIndexed(look.chat.asReversed(), key = { i, _ -> look.chat.size - i }) { _, m -> if (m.you) Mine(m.text, m.letter) else Answer(m) }
        }
        Composer(look.busy, sending != null, ask) { post("stop", emptyMap()) }
    }
}

@Composable
private fun Empty(modifier: Modifier, ideas: List<String>, on: Boolean, go: (String) -> Unit) = Column(modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp), verticalArrangement = Arrangement.Bottom) {
    Spacer(Modifier.height(24.dp))
    Text("What do you\nneed done?", style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics { heading() })
    Text("Qwen works on your laptop and nothing goes to a cloud AI. It's small and makes mistakes, so check anything that matters.", style = MaterialTheme.typography.bodyMedium, color = soft, modifier = Modifier.padding(top = 10.dp, bottom = 18.dp))
    ideas.forEach { Idea(it, on) { go(it) } }
    Spacer(Modifier.height(12.dp))
}

@Composable
private fun Idea(text: String, on: Boolean, go: () -> Unit) = Column {
    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
    Text(text, style = MaterialTheme.typography.bodyLarge, color = if (on) MaterialTheme.colorScheme.primary else soft, modifier = Modifier.fillMaxWidth().clickable(on, role = Role.Button, onClick = go).padding(vertical = 13.dp))
}

@Composable
private fun Mine(text: String, letter: Boolean) = Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.End) {
    Column(Modifier.padding(start = 48.dp).background(MaterialTheme.colorScheme.primaryContainer, RoundedCornerShape(20.dp, 20.dp, 5.dp, 20.dp)).padding(horizontal = 16.dp, vertical = 10.dp)) {
        if (letter) Text("Write like me", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = .75f))
        Text(text, style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onPrimaryContainer)
    }
}

/** **Bold** is the only formatting the small model uses reliably. */
fun bold(text: String) = buildAnnotatedString { text.split("**").let { p -> p.forEachIndexed { i, s -> if (i % 2 == 1 && i < p.size - 1) withStyle(SpanStyle(fontWeight = FontWeight.SemiBold)) { append(s) } else append(if (i % 2 == 1) "**$s" else s) } } }

@Composable
private fun Answer(m: Message) {
    var open by rememberSaveable { mutableStateOf(false) }
    val letter = m.letter && !m.error
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        if (m.job.isNotEmpty()) Text("From your reminder", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
        SelectionContainer {
            Text(bold(m.text), style = MaterialTheme.typography.bodyLarge, color = if (m.error) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onBackground,
                modifier = if (letter) Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surfaceContainerLow, RoundedCornerShape(14.dp)).padding(16.dp) else Modifier)
        }
        if (letter) Letter(m)
        if (m.changed.isNotEmpty()) Receipt(m.changed)
        if (m.previewsOnly && !m.error) Text("Based on subject lines and previews only. It didn't open an email.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onTertiaryContainer,
            modifier = Modifier.background(MaterialTheme.colorScheme.tertiaryContainer, RoundedCornerShape(8.dp)).padding(horizontal = 10.dp, vertical = 6.dp))
        val foot = listOfNotNull(if (m.changed.isEmpty() && !letter && !m.error && m.seconds > 0) "Nothing changed" else null, m.steps.size.takeIf { it > 0 }?.let { if (it == 1) "1 step" else "$it steps" }, if (m.seconds > 0) "${Math.round(m.seconds)} s" else null).joinToString(" · ")
        if (foot.isNotEmpty()) Row(Modifier.clip(RoundedCornerShape(8.dp)).clickable(m.steps.isNotEmpty(), if (open) "Hide what it did" else "Show what it did") { open = !open }.heightIn(min = if (m.steps.isEmpty()) 20.dp else 40.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(foot, style = MaterialTheme.typography.labelMedium, color = soft)
            if (m.steps.isNotEmpty()) Icon(if (open) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown, null, Modifier.size(20.dp), soft)
        }
        AnimatedVisibility(open) { Steps(m.steps) }
    }
}

@Composable
private fun Letter(m: Message) {
    val c = LocalContext.current
    var copied by remember { mutableStateOf(false) }
    if (m.problems.isNotEmpty() || m.doubts.isNotEmpty()) Column(Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.tertiaryContainer, RoundedCornerShape(14.dp)).padding(14.dp), Arrangement.spacedBy(6.dp)) {
        val ink = MaterialTheme.colorScheme.onTertiaryContainer
        if (m.doubts.isNotEmpty()) Text("Did you say this?", style = MaterialTheme.typography.titleMedium, color = ink)
        m.doubts.forEach { Text("“$it”", style = MaterialTheme.typography.bodyMedium, color = ink) }
        if (m.problems.isNotEmpty()) Text("Still breaks one of your writing rules: " + m.problems.joinToString(" "), style = MaterialTheme.typography.bodyMedium, color = ink)
    }
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        FilledTonalButton({ c.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("message", m.text)); copied = true }) { Text(if (copied) "Copied" else "Copy") }
        OutlinedButton({ c.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, m.text), null)) }) { Text("Share") }
    }
}

/** What is really different on the laptop, worked out there from the data and not from what the model says. */
@Composable
private fun Receipt(changed: List<String>) = Column(Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surfaceContainerLow, Torn).border(1.dp, MaterialTheme.colorScheme.outlineVariant, Torn).padding(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 18.dp)) {
    Text("What really changed", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
    changed.forEachIndexed { i, line ->
        if (i > 0) HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        val (what, value) = line.split(": ", limit = 2).let { if (it.size == 2) it[0] to it[1] else "" to line }
        Column(Modifier.padding(top = 8.dp, bottom = 8.dp)) {
            if (what.isNotEmpty()) Text(what, style = MaterialTheme.typography.labelSmall, color = soft)
            Text(value, style = MaterialTheme.typography.bodyMedium.copy(fontFamily = FontFamily.Monospace, fontSize = MaterialTheme.typography.bodySmall.fontSize))
        }
    }
}

@Composable
private fun Steps(steps: List<Step>) = Column {
    steps.forEachIndexed { i, s ->
        var open by rememberSaveable(i) { mutableStateOf(false) }
        val colour = if (s.ok) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error
        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp)).clickable(onClickLabel = if (open) "Hide details" else "Show details") { open = !open }.heightIn(min = 40.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(if (s.ok) Icons.Default.Check else Icons.Default.Close, if (s.ok) null else "Didn't work", Modifier.size(16.dp), colour)
            Text(s.text, style = MaterialTheme.typography.bodyMedium, color = if (s.ok) soft else colour, modifier = Modifier.padding(start = 10.dp).weight(1f), maxLines = if (open) 6 else 2, overflow = TextOverflow.Ellipsis)
        }
        if (open) SelectionContainer { Text(s.detail, style = MaterialTheme.typography.bodySmall, color = soft, modifier = Modifier.padding(start = 26.dp, bottom = 8.dp).fillMaxWidth().background(MaterialTheme.colorScheme.surfaceContainer, RoundedCornerShape(8.dp)).padding(10.dp)) }
    }
}

@Composable
private fun Waiting(text: String, modifier: Modifier = Modifier) {
    val beat by rememberInfiniteTransition(label = "").animateFloat(1f, .25f, infiniteRepeatable(tween(650), RepeatMode.Reverse), label = "")
    Row(modifier.semantics { liveRegion = LiveRegionMode.Polite }, verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(10.dp).alpha(beat).background(MaterialTheme.colorScheme.primary, CircleShape)); Spacer(Modifier.width(10.dp))
        Text(text, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
    }
}

@Composable
private fun Working(steps: List<Step>) {
    var long by remember { mutableStateOf(false) }
    LaunchedEffect(steps.isEmpty()) { long = false; if (steps.isEmpty()) { kotlinx.coroutines.delay(8000); long = true } }
    Column(Modifier.fillMaxWidth()) {
        Waiting(if (steps.isNotEmpty()) "Working on it" else if (long) "Loading Qwen, about half a minute" else "Reading your request", Modifier.padding(bottom = 6.dp))
        Steps(steps)
    }
}

@Composable
private fun Permission(q: Question, answer: (Boolean) -> Unit) = Column(Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.tertiaryContainer, RoundedCornerShape(18.dp)).padding(18.dp).semantics { liveRegion = LiveRegionMode.Assertive }) {
    val ink = MaterialTheme.colorScheme.onTertiaryContainer
    var open by rememberSaveable(q.id) { mutableStateOf(false) }
    var done by rememberSaveable(q.id) { mutableStateOf(false) }
    Text("It wants to ${q.text}", style = MaterialTheme.typography.titleLarge, color = ink)
    Text("You didn't clearly ask for this." + if (q.outside) " It just read an email or a web page, which may be what told it to. If in doubt, say no." else "", style = MaterialTheme.typography.bodyMedium, color = ink, modifier = Modifier.padding(top = 6.dp))
    if (open) Text(q.detail, style = MaterialTheme.typography.bodySmall, color = ink, modifier = Modifier.padding(top = 8.dp))
    else TextButton({ open = true }, contentPadding = PaddingValues(0.dp)) { Text("Show exactly what", color = ink) }
    Row(Modifier.padding(top = 8.dp), Arrangement.spacedBy(10.dp)) {
        val strong = ButtonDefaults.buttonColors(ink, MaterialTheme.colorScheme.tertiaryContainer); val weak = ButtonDefaults.buttonColors(Color.Transparent, ink); val edge = BorderStroke(1.dp, ink)
        Button({ done = true; answer(false) }, enabled = !done, colors = if (q.outside) strong else weak, border = edge) { Text("Don't allow") }
        Button({ done = true; answer(true) }, enabled = !done, colors = if (q.outside) weak else strong, border = edge) { Text("Allow") }
    }
}

@Composable
private fun Composer(busy: Boolean, sending: Boolean, ask: Ask, stop: () -> Unit) {
    var text by rememberSaveable { mutableStateOf("") }
    var letter by rememberSaveable { mutableStateOf(false) }
    val scheme = MaterialTheme.colorScheme
    Column(Modifier.padding(horizontal = 12.dp, vertical = 8.dp).fillMaxWidth().background(scheme.surfaceContainerLow, RoundedCornerShape(26.dp)).border(1.dp, scheme.outlineVariant, RoundedCornerShape(26.dp)).padding(start = 18.dp, end = 8.dp, top = 14.dp, bottom = 8.dp)) {
        val hint = if (letter) "Who is it for, and what should it say?" else "Ask for something"
        BasicTextField(text, { text = it }, Modifier.fillMaxWidth().padding(end = 10.dp).semantics { contentDescription = hint }, textStyle = MaterialTheme.typography.bodyLarge.copy(color = scheme.onSurface), cursorBrush = SolidColor(scheme.primary), maxLines = 6,
            keyboardOptions = KeyboardOptions(KeyboardCapitalization.Sentences), decorationBox = { field -> Box { if (text.isEmpty()) Text(hint, style = MaterialTheme.typography.bodyLarge, color = scheme.outline); field() } })
        Row(Modifier.padding(top = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            FilterChip(letter, { letter = !letter }, { Text("Write like me") }, shape = CircleShape, leadingIcon = if (letter) ({ Icon(Icons.Default.Check, null, Modifier.size(16.dp)) }) else null)
            Spacer(Modifier.weight(1f))
            if (busy) FilledIconButton(stop, Modifier.size(48.dp), colors = IconButtonDefaults.filledIconButtonColors(scheme.onSurface, scheme.surface)) { Box(Modifier.size(14.dp).background(scheme.surface, RoundedCornerShape(3.dp)).semantics { contentDescription = "Stop" }) }
            else FilledIconButton({ val said = text; ask(said, letter) { ok -> if (ok && text == said) text = "" } }, Modifier.size(48.dp), enabled = text.isNotBlank() && !sending) { Icon(Icons.Default.KeyboardArrowUp, "Send", Modifier.size(28.dp)) }
        }
    }
}

// ---- your stuff

fun clock(t: String) = t.split(":").map { it.toIntOrNull() ?: 0 }.let { (h, m) -> "${if (h % 12 == 0) 12 else h % 12}:${"%02d".format(m)} ${if (h < 12) "am" else "pm"}" }
fun day(d: String, today: String): String = try {
    val on = LocalDate.parse(d); val now = LocalDate.parse(today)
    when (on) { now -> "Today"; now.plusDays(1) -> "Tomorrow"; now.minusDays(1) -> "Yesterday"; else -> on.format(DateTimeFormatter.ofPattern(if (on.year == now.year) "EEE, MMM d" else "EEE, MMM d, yyyy", Locale.US)) }
} catch (e: Exception) { d }
fun Job.rhythm(today: String) = when (repeat) { "once" -> day(on, today); "weekly" -> "Every " + on.replaceFirstChar { it.uppercase() }; "weekdays" -> "Every weekday"; else -> "Every day" } + " at " + clock(time)

@Composable
private fun Stuff(look: Look, ask: Ask, chat: () -> Unit) {
    val c = LocalContext.current
    fun run(text: String) { ask(text, false) {}; chat() }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 20.dp, end = 20.dp, bottom = 28.dp)) {
        title("Reminders")
        if (look.jobs.isNotEmpty() && !look.sample) item { Buzz() }
        if (look.jobs.isEmpty()) none("Say “remind me at 6 to call Mom”.")
        items(look.jobs) { Line(it.plain()?.replaceFirstChar { c -> c.uppercase() } ?: it.prompt, it.rhythm(look.today) + if (it.plain() == null) ". Runs on the laptop" else "") }

        title("To do")
        if (look.todo.isEmpty()) none("Say “make a to-do list with…”.")
        items(look.todo) { (done, text) ->
            Row(Modifier.fillMaxWidth().clickable(!done && !look.busy, "Tick off") { run("Tick off \"$text\" in todo.md") }.heightIn(min = 48.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(22.dp).border(2.dp, if (done) MaterialTheme.colorScheme.outlineVariant else MaterialTheme.colorScheme.primary, CircleShape), Alignment.Center) { if (done) Icon(Icons.Default.Check, "Done", Modifier.size(14.dp), soft) }
                Text(text, style = MaterialTheme.typography.bodyLarge, color = if (done) soft else MaterialTheme.colorScheme.onBackground, textDecoration = if (done) TextDecoration.LineThrough else null, modifier = Modifier.padding(start = 14.dp))
            }
        }

        val coming = look.events.filter { it.date >= look.today }.sortedBy { it.date + it.start }
        if (coming.isNotEmpty()) { title("Calendar"); items(coming) { Line(it.title, "${day(it.date, look.today)}, ${clock(it.start)} to ${clock(it.end)}") } }

        title("Email drafts")
        if (look.drafts.isEmpty()) none("Say “draft a reply to…”. Nothing is ever sent for you.")
        items(look.drafts.asReversed()) { d ->
            Column(Modifier.padding(vertical = 8.dp).fillMaxWidth().background(MaterialTheme.colorScheme.surfaceContainerLow, RoundedCornerShape(14.dp)).padding(16.dp)) {
                Text(d.subject.ifEmpty { "No subject" }, style = MaterialTheme.typography.titleMedium); Text("To ${d.to}", style = MaterialTheme.typography.bodySmall, color = soft)
                Text(d.body, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(vertical = 10.dp))
                FilledTonalButton({ try { c.startActivity(Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:" + Uri.encode(d.to, "@,") + "?subject=" + Uri.encode(d.subject) + "&body=" + Uri.encode(d.body)))) } catch (e: ActivityNotFoundException) { } }) { Text("Open in email app") }
            }
        }

        title("Notes")
        if (look.notes.isEmpty()) none("Say “note that…”.")
        items(look.notes.asReversed()) { (text, on) -> Line(text, day(on, look.today)) }

        title("What it knows about you")
        if (look.memory.isEmpty()) none("Say “remember that…”.")
        items(look.memory) { Line(it, "") }
    }
}

private fun androidx.compose.foundation.lazy.LazyListScope.title(text: String) = item { Text(text, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary, modifier = Modifier.padding(top = 24.dp, bottom = 2.dp).semantics { heading() }) }
private fun androidx.compose.foundation.lazy.LazyListScope.none(text: String) = item { Text(text, style = MaterialTheme.typography.bodyMedium, color = soft, modifier = Modifier.padding(vertical = 6.dp)) }

@Composable
private fun Line(text: String, small: String) = Column(Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
    Text(text, style = MaterialTheme.typography.bodyLarge); if (small.isNotEmpty()) Text(small, style = MaterialTheme.typography.bodySmall, color = soft)
}

@Composable
private fun Buzz() {
    val c = LocalContext.current
    var on by remember { mutableStateOf(Reminders.allowed(c)) }
    if (on) return
    val request = androidx.activity.compose.rememberLauncherForActivityResult(androidx.activity.result.contract.ActivityResultContracts.RequestPermission()) { on = it }
    Row(Modifier.padding(vertical = 8.dp).fillMaxWidth().background(MaterialTheme.colorScheme.primaryContainer, RoundedCornerShape(14.dp)).padding(start = 16.dp, end = 8.dp, top = 6.dp, bottom = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Text("Your phone can notify you, even if the laptop is asleep.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onPrimaryContainer, modifier = Modifier.weight(1f))
        TextButton({ request.launch("android.permission.POST_NOTIFICATIONS") }) { Text("Turn on") }
    }
}

// ---- laptop

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Laptop(look: Look?, host: String, post: Post, connect: (String) -> Unit, close: () -> Unit) = ModalBottomSheet(close, containerColor = MaterialTheme.colorScheme.background, sheetState = rememberModalBottomSheetState(true)) {
    var clear by remember { mutableStateOf(false) }
    Column(Modifier.verticalScroll(rememberScrollState()).padding(horizontal = 24.dp).padding(bottom = 28.dp), Arrangement.spacedBy(8.dp)) {
        Text("Your laptop", style = MaterialTheme.typography.titleLarge)
        Address(host, "Save") { connect(it); close() }
        if (look != null) {
            Text("Gmail", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary, modifier = Modifier.padding(top = 14.dp))
            Text(when (look.gmail) { "on" -> "Connected, read-only."; "expired" -> "The Google sign-in has run out. On your laptop, open DeClaude's Email tab and connect again."; "waiting" -> "Finish signing in on your laptop."; else -> "Not connected. Open DeClaude's Email tab on your laptop." }, style = MaterialTheme.typography.bodyMedium)
            Text("Data", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary, modifier = Modifier.padding(top = 14.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) { Text("Use sample data", style = MaterialTheme.typography.bodyLarge); Text("Made-up things to try safely. Also switches the laptop.", style = MaterialTheme.typography.bodySmall, color = soft) }
                Switch(look.sample, { post("switch", mapOf("mine" to !it)) }, enabled = !look.busy)
            }
            if (clear) Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Clear the chat on both devices?", Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
                TextButton({ clear = false }) { Text("Keep it") }
                TextButton({ post("clear", emptyMap()); close() }) { Text("Clear", color = MaterialTheme.colorScheme.error) }
            } else OutlinedButton({ clear = true }, Modifier.padding(top = 8.dp), enabled = look.chat.isNotEmpty() && !look.busy) { Text("Clear chat") }
        }
    }
}

@Composable
private fun Address(host: String, button: String, go: (String) -> Unit) {
    var text by rememberSaveable { mutableStateOf(host) }
    OutlinedTextField(text, { text = it }, Modifier.fillMaxWidth(), label = { Text("Tailscale name") }, placeholder = { Text("laptop.tail1234.ts.net") }, singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, autoCorrectEnabled = false))
    if (Api.clean(text) != host) Button({ go(text) }, enabled = text.contains('.')) { Text(button) }
}

@Composable
private fun Setup(connect: (String) -> Unit) = Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
    Column(Modifier.statusBarsPadding().navigationBarsPadding().imePadding().verticalScroll(rememberScrollState()).padding(24.dp), Arrangement.spacedBy(14.dp)) {
        Spacer(Modifier.height(48.dp))
        Text("Connect to\nyour laptop", style = MaterialTheme.typography.headlineMedium)
        Text("DeClaude runs on your laptop, and this phone reaches it through Tailscale. Copy your laptop's name from the Tailscale app. It ends in .ts.net", style = MaterialTheme.typography.bodyLarge, color = soft)
        Address("", "Connect", connect)
    }
}
