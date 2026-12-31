package declaude.app

import android.app.Application
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext

class Model(app: Application) : AndroidViewModel(app) {
    private val saved = app.getSharedPreferences("laptop", 0)
    var host by mutableStateOf(saved.getString("host", BuildConfig.HOST)!!); private set
    var look by mutableStateOf<Look?>(null); private set
    var trouble by mutableStateOf<Trouble?>(null); private set
    var sending by mutableStateOf<String?>(null); private set
    private var api = Api(host)
    private val one = Mutex()

    suspend fun refresh() = one.withLock {
        if (host.isEmpty()) return@withLock
        val using = api
        try {
            val new = withContext(Dispatchers.IO) { using.look(look?.mark ?: "") }
            if (using !== api) return@withLock
            if (new != null) { look = new; if (!new.sample) Reminders.sync(getApplication(), new.jobs) }
            trouble = null
        } catch (e: Unreachable) { if (using === api) trouble = e.trouble }
    }

    fun connect(to: String) {
        host = Api.clean(to); saved.edit().putString("host", host).apply()
        api = Api(host); look = null; trouble = null
        viewModelScope.launch { refresh() }
    }

    fun retry() { viewModelScope.launch { refresh() } }

    fun post(path: String, vararg args: Pair<String, Any>, then: (Boolean) -> Unit = {}) {
        viewModelScope.launch {
            val ok = try { withContext(Dispatchers.IO) { api.post(path, *args) } } catch (e: Unreachable) { trouble = e.trouble; false }
            then(ok); refresh()
        }
    }

    /** [then] is told whether the laptop took it, so the words stay in the box if it didn't. */
    fun ask(text: String, letter: Boolean, then: (Boolean) -> Unit = {}) {
        if (text.isBlank() || sending != null || look?.busy == true) return then(false)
        sending = text
        viewModelScope.launch {
            val ok = try { withContext(Dispatchers.IO) { api.post("ask", "text" to text, "mode" to if (letter) "write" else "do") } } catch (e: Unreachable) { trouble = e.trouble; false }
            then(ok); refresh(); sending = null
        }
    }
}

class MainActivity : ComponentActivity() {
    private val model: Model by viewModels()

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        enableEdgeToEdge()
        lifecycleScope.launch { repeatOnLifecycle(Lifecycle.State.RESUMED) { while (true) { model.refresh(); delay(if (model.look?.busy == true) 700 else 3000) } } }
        setContent { Theme { Screen(model.look, model.trouble, model.host, model.sending, model::ask, { path, args -> model.post(path, *args.toList().toTypedArray()) }, model::connect, model::retry) } }
    }
}
