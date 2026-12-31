"""The DeClaude app: a window on this computer around the same harness.

python -m lab.gui                       opens the window: sample data, or your own once Gmail is connected
python -m lab.gui --workspace FOLDER    uses another folder
python -m lab.gui --no-window           only the server

It listens on 127.0.0.1 only, so nothing else on the network can reach it.
A phone gets in through Tailscale Serve, and only from the account named in private/phone.json (see README).
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import ollama, sample, voice
from .app import due
from .gmail import Gmail, MailError
from .harness import CONFIGS, run
from .tools import Toolbox

ROOT = Path(__file__).resolve().parent.parent
SAMPLE, MINE = ROOT / "sample", ROOT / "workspace"
KINDS = ("events", "notes", "memory", "jobs", "drafts", "mail", "workouts")
PHONE = ROOT / "private" / "phone.json"  # {"host": this computer's Tailscale name, "login": the one account that may use it}
PAGES = {"/icon.png": "image/png", "/icon-192.png": "image/png", "/icon-512.png": "image/png", "/icon-mask.png": "image/png", "/app.webmanifest": "application/manifest+json"}
APK = ROOT / "android" / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"
FONT = ROOT / "android" / "app" / "src" / "main" / "res" / "font" / "bricolage.ttf"
ANSWER_WAIT = 300  # seconds to wait for Allow or Don't allow; no answer means don't


class Stopped(Exception):
    pass


def clock(t):
    h, m = map(int, t.split(":"))
    return f"{h % 12 or 12}:{m:02} {'am' if h < 12 else 'pm'}"


def day(d):
    d = dt.date.fromisoformat(d)
    return f"{d:%a} {d.day} {d:%b}"


def when(e):
    return f"{day(e['date'])}, {clock(e['start'])}"


def rhythm(j):
    return {"once": f"on {day(j['on'])}" if j["repeat"] == "once" else "", "weekly": f"every {j['on'].title()}", "weekdays": "every weekday", "daily": "every day"}.get(j["repeat"], j["repeat"]) + f" at {clock(j['time'])}"


STEPS = {
    "search_mine": "Searched your stuff for “{query}”", "list_files": "Listed your files", "read_file": "Read {path}", "ask_file": "Read all of {path}",
    "write_file": "Wrote {path}", "edit_file": "Edited {path}", "search_files": "Searched your files for “{text}”", "web_search": "Searched the web for “{query}”",
    "web_read": "Read {url}", "add_note": "Saved a note", "find_notes": "Looked through your notes", "remember": "Remembered: {fact}", "recall": "Checked what it knows about you",
    "list_events": "Checked your calendar", "add_event": "Added {title} to your calendar", "move_event": "Moved a calendar event", "delete_event": "Deleted a calendar event",
    "add_job": "Set a reminder", "list_jobs": "Checked your reminders", "remove_job": "Removed a reminder", "search_mail": "Searched your email for “{query}”", "read_mail": "Read an email",
    "draft_mail": "Drafted an email to {to}", "run_python": "Ran a small calculation", "list_workouts": "Checked your workouts", "exercise_history": "Checked your {exercise} history",
}


class Blank(dict):
    def __missing__(self, key):
        return "…"


def step(name, args, ok, result, refused=False):
    text = STEPS.get(name, name).format_map(Blank({k: str(v)[:80] for k, v in args.items()}))
    detail = "\n".join(f"{k}: {v}" for k, v in args.items()) + "\n\n" + result
    if not ok:
        does = wants(name, {"title": "an event", **args})
        text = f"You didn't allow it to {does}" if refused else f"Tried to {does}, but it didn't work" if does != name else f"Didn't work: {text[0].lower() + text[1:]}"
    return {"text": text, "ok": ok, "outside": ok and name in ("read_mail", "search_mail", "web_search", "web_read"), "detail": detail.strip()[:3000]}


def snapshot(box):
    return {**{k: box.load(k) for k in KINDS}, "files": {n: (box.root / n).read_text("utf-8", "replace") for n in box.names()}}


def changes(a, b):
    """What is really different, worked out from the data and not from what the model says."""
    out = []
    old, new = ({e["id"]: e for e in s["events"]} for s in (a, b))
    out += [f"Added to calendar: {e['title']}, {when(e)}" for i, e in new.items() if i not in old]
    out += [f"Removed from calendar: {e['title']}, {when(e)}" for i, e in old.items() if i not in new]
    out += [f"Moved: {e['title']}, from {when(old[i])} to {when(e)}" for i, e in new.items() if i in old and e != old[i]]
    for kind, one, show in (("notes", "note", lambda x: x["text"]), ("memory", "fact about you", str), ("jobs", "reminder", lambda j: f"{j['name']}, {rhythm(j)}"), ("drafts", "email draft", lambda d: f"to {d['to']}. Not sent")):
        out += [f"New {one}: {show(x)}" for x in b[kind] if x not in a[kind]] + [f"Removed {one}: {show(x)}" for x in a[kind] if x not in b[kind]]
    out += [f"New file: {n}" for n in b["files"] if n not in a["files"]] + [f"Deleted file: {n}" for n in a["files"] if n not in b["files"]]
    out += [f"Edited file: {n}" for n, t in b["files"].items() if n in a["files"] and a["files"][n] != t]
    return out


class App:
    def __init__(self, root, model=None, config="v4+think+docs", gmail=None):
        self.root, self.config, self.gmail = Path(root).resolve(), CONFIGS[config], gmail or Gmail()
        self.model = model or ollama.Model()
        self.turn = threading.Lock()   # one request at a time: there is one graphics card
        self.guard = threading.Lock()
        self.busy = self.stopping = False
        self.steps, self.question, self.reply = [], None, threading.Event()
        self.allow, self.stuff = False, {}
        self.said_yes, self.said_no = set(), set()
        self.last_seen, self.leaving, self.quitting = time.time(), None, False
        self.open(self.root)

    def open(self, root):
        self.root = Path(root).resolve()
        self.is_sample = self.root == SAMPLE.resolve()
        if self.is_sample and not (self.root / ".lab").exists():
            sample.fill(self.root)
        self.box()
        self.chat = self.saved()

    def switch(self, mine):
        """Between the sample and the user's own data."""
        if not self.turn.acquire(blocking=False):
            return False
        try:
            self.open(MINE if mine else SAMPLE)
        finally:
            self.turn.release()
        return True

    def connect(self):
        """Opens Google's sign-in in the browser. The window shows how it went."""
        if self.gmail.status() in ("waiting", "setup"):
            return False
        self.gmail.waiting = True

        def go():
            try:
                self.gmail.sign_in()
            except MailError:
                pass  # kept in gmail.problem
            except Exception as e:
                log(f"Gmail sign-in: {type(e).__name__}")
                self.gmail.problem = "The sign-in broke. Try again."
        threading.Thread(target=go, daemon=True).start()
        return True

    # saved chat
    def saved(self):
        p = self.root / ".lab" / "chat.json"
        try:
            return json.loads(p.read_text("utf-8"))
        except (OSError, ValueError):
            return []

    def say(self, **message):
        with self.guard:
            self.chat = (self.chat + [{"at": f"{dt.datetime.now():%Y-%m-%d %H:%M}", **message}])[-80:]
            (self.root / ".lab" / "chat.json").write_text(json.dumps(self.chat, ensure_ascii=False), "utf-8")

    def history(self):
        """Earlier requests and answers, for follow-ups like 'move it to 5'."""
        out, asked = [], None
        for m in self.chat:
            if m["who"] == "you" and m.get("mode") == "do":
                asked = m["text"]
            elif m["who"] == "qwen" and asked and not m.get("error"):
                out += [{"role": "user", "content": asked}, {"role": "assistant", "content": m["text"]}]
                asked = None
        return out[-6:]

    # one request
    def box(self, ask=False):
        app = self

        class Box(Toolbox):
            def run(self, name, args):
                app.halt()
                if name == "add_job" and re.search(r"\bremind me (to|about|that)\b", self.request or "", re.I) and isinstance(p := args.get("prompt"), str) and p and not re.match(r"(?i)\s*(please )?remind", p):
                    args = {**args, "prompt": "Remind me to " + p[0].lower() + p[1:]}  # so it is simply shown when it's due
                result, ok = super().run(name, args)
                app.steps = app.steps + [step(name, self.log[-1]["args"] if isinstance(self.log[-1]["args"], dict) else {}, ok, result, not ok and name in app.said_no)]
                return result, ok

        box = Box(self.root)
        box.confirm = self.confirm if ask else None
        if not self.is_sample and self.gmail.status() in ("on", "expired"):
            box.gmail = self.gmail
        return box

    def halt(self):
        if self.stopping:
            raise Stopped

    def confirm(self, name, args):
        """Asks once per change. After a no, that kind of change stays off for the rest of the request."""
        same = (name, json.dumps({k: v for k, v in args.items() if k != "title" or name == "add_event"}, sort_keys=True))
        if name in self.said_no or same in self.said_yes:
            return same in self.said_yes
        if name in ("move_event", "delete_event"):
            args = {**args, "title": next((e["title"] for e in self.box().load("events") if e["id"] == str(args.get("id")).strip()), "an event that isn't there")}
        self.allow = False
        self.reply.clear()
        self.question = {"id": secrets.token_hex(4), "text": wants(name, args), "detail": "\n".join(f"{k}: {v}" for k, v in args.items())[:3000],
                         "outside": any(s["outside"] for s in self.steps)}
        self.reply.wait(ANSWER_WAIT)
        self.question = None
        self.halt()
        self.said_yes.add(same) if self.allow else self.said_no.add(name)
        return self.allow

    def answer(self, id, yes):
        if self.question and self.question["id"] == id:
            self.allow = yes is True
            self.reply.set()

    def stop(self):
        self.stopping = True
        self.reply.set()

    def ask(self, text, mode="do"):
        """Starts a request. False if one is already running."""
        text = str(text).strip()[:8000]
        if not text or not self.turn.acquire(blocking=False):
            return False
        history = self.history()
        self.busy, self.stopping, self.steps = True, False, []
        self.say(who="you", text=text, mode=mode)
        threading.Thread(target=self.work, args=(text, mode, history), daemon=True).start()
        return True

    def work(self, text, mode, history=(), job=None):
        """Runs with the turn lock held, and lets go of it."""
        start, out = time.time(), {"who": "qwen", "mode": mode}
        self.said_yes, self.said_no = set(), set()
        box = self.box(ask=job is None)
        before = snapshot(box)
        try:
            app, real = self, self.model

            class Watched:  # lets Stop take effect between model calls
                def chat(self, *a, **k):
                    app.halt()
                    reply = real.chat(*a, **k)
                    app.halt()
                    return reply

            if mode == "write":
                out["text"], problems = voice.write(Watched(), text)
                out["problems"], out["doubts"] = problems, voice.made_up(Watched(), text, out["text"], voice.load())
            else:
                out["text"], info = run(Watched(), box, text, self.config, history)
                out["text"] = out["text"] or "I couldn't finish that."
        except Stopped:
            out.update(text="Stopped.", error=True)
        except urllib.error.HTTPError as e:
            out.update(text="Qwen couldn't load. The computer is probably low on memory: close something big, then try again." if e.code == 500 else f"Ollama gave an error ({e.code}).", error=True)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            out.update(text="Can't reach Qwen. Open the Ollama app, then try again.", error=True)
        except Exception as e:
            log(traceback.format_exc())
            out.update(text=f"Something broke in the app: {type(e).__name__}: {e}", error=True)
        try:
            out.update(changed=changes(before, snapshot(box)), steps=self.steps, seconds=round(time.time() - start, 1), job=job)
            self.say(**out)
        finally:
            self.busy, self.steps, self.question = False, [], None
            self.turn.release()

    # reminders, only while the app is open
    def remind(self, last, now):
        box = self.box()
        for job in [j for j in box.load("jobs") if due(j, last, now)]:
            if job["repeat"] == "once":
                box.save("jobs", [j for j in box.load("jobs") if j != job])
            plain = re.match(r"(?i)\s*(?:please )?remind (?:me|the user)(?: to| that| about|:) (.+)", job["prompt"], re.S)
            if plain:  # nothing to look up, so no model is needed, and it never waits for a running request
                self.say(who="qwen", mode="do", text="Reminder: " + plain[1].strip(), job=job["name"], changed=[], steps=[])
                continue
            self.turn.acquire()
            self.busy, self.stopping, self.steps = True, False, []
            self.work(job["prompt"], "do", (), job["name"])

    def look(self):
        """Everything the window shows."""
        self.last_seen, self.leaving = time.time(), None
        try:
            self.stuff = snapshot(self.box())
        except (OSError, ValueError):
            pass  # caught halfway through a save; the next look gets it
        return {"chat": self.chat, "busy": self.busy, "steps": self.steps, "question": self.question, "stuff": self.stuff, "sample": self.is_sample, "gmail": self.gmail.status(), "problem": self.gmail.problem, "today": str(dt.date.today())}

    def reset(self):
        if not self.is_sample or not self.turn.acquire(blocking=False):
            return False
        try:
            sample.fill(self.root)
            self.chat = []
        finally:
            self.turn.release()
        return True

    def clear(self):
        with self.guard:
            self.chat = []
            (self.root / ".lab" / "chat.json").write_text("[]", "utf-8")


def wants(name, args):
    a = Blank({k: str(v)[:200] for k, v in args.items()})
    return {
        "write_file": "write the file {path}", "edit_file": "edit the file {path}", "add_note": "save a note: “{text}”", "remember": "remember this about you: “{fact}”",
        "add_event": "add “{title}” to your calendar on {date}, {start} to {end}", "move_event": "move “{title}” to {date}, {start} to {end}", "delete_event": "delete “{title}” from your calendar",
        "add_job": "set a reminder: “{prompt}”", "remove_job": "remove the reminder “{name}”", "draft_mail": "draft an email to {to}. It won't be sent",
    }.get(name, name).format_map(a)


def log(text):
    (ROOT / "runs").mkdir(exist_ok=True)
    with open(ROOT / "runs" / "gui.log", "a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")


def phone():
    """The Tailscale name and account from private/phone.json, or None if phone access isn't set up."""
    try:
        p = json.loads(PHONE.read_text("utf-8"))
        return (p["host"].lower(), p["login"].lower()) if p["host"] and p["login"] else None
    except (OSError, ValueError, KeyError, AttributeError):
        return None


def handler(app, port, token, remote=None):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            for k, v in (("Content-Type", kind if "android" in kind else kind + "; charset=utf-8"), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                         ("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; font-src 'self'; manifest-src 'self'; frame-ancestors 'none'; base-uri 'none'")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def fits(self, key):
            """Other websites open in the browser must not be able to use this."""
            return (self.local() or self.owner()) and (key is None or secrets.compare_digest(str(key).encode(), token.encode()))

        def local(self):
            """From this computer. Anything passed on by a proxy, such as Tailscale, is not, whatever Host it claims."""
            return self.headers.get("Host") in hosts and not any(h.lower().startswith(("x-forwarded", "tailscale-", "forwarded")) for h in self.headers)

        def owner(self):
            """From the owner's own devices. Tailscale checks who is asking and sets this header itself; public Funnel visitors have none."""
            return bool(remote) and self.headers.get("Host", "").lower() == remote[0] and self.headers.get_all("Tailscale-User-Login", []) != [] and [x.lower() for x in self.headers.get_all("Tailscale-User-Login")] == [remote[1]]

        def do_GET(self):
            if self.path == "/" and self.fits(None):
                return self.send(200, (Path(__file__).parent / "gui.html").read_text("utf-8").replace("{{TOKEN}}", token).encode(), "text/html")
            if self.path in PAGES and self.fits(None):
                return self.send(200, (Path(__file__).parent / self.path[1:]).read_bytes(), PAGES[self.path])
            if self.path == "/font.ttf" and self.fits(None) and FONT.exists():
                return self.send(200, FONT.read_bytes(), "font/ttf")
            if self.path == "/api/key" and self.headers.get("X-App") and self.fits(None):  # for the Android app. A web page can't send that header here, or read the reply.
                return self.send(200, {"token": token})
            if self.path == "/app.apk" and self.fits(None) and APK.exists():
                return self.send(200, APK.read_bytes(), "application/vnd.android.package-archive")
            if self.path == "/api/look" and self.fits(self.headers.get("X-Token", "")):
                look = {**app.look(), "here": self.local(), "phone": bool(remote)}
                look["mark"] = hashlib.sha1(json.dumps(look, sort_keys=True).encode()).hexdigest()
                return self.send(200, {"same": True} if self.headers.get("X-Seen") == look["mark"] else look)  # saves mobile data
            self.send(404, {"error": "not here"})

        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            if size > 100_000:
                self.close_connection = True
                return self.send(413, {"error": "too long"})
            try:
                body = json.loads(self.rfile.read(size) or b"{}")
                body = body if isinstance(body, dict) else {}
            except ValueError:
                return self.send(400, {"error": "not JSON"})
            if not self.fits(body.get("token", "")):
                return self.send(403, {"error": "not allowed"})
            does = {
                "/api/ask": lambda: app.ask(body.get("text", ""), "write" if body.get("mode") == "write" else "do"),
                "/api/answer": lambda: app.answer(body.get("id"), body.get("yes")), "/api/stop": app.stop, "/api/reset": app.reset, "/api/clear": app.clear,
                "/api/switch": lambda: app.switch(body.get("mine") is True), "/api/gmail/on": app.connect, "/api/gmail/off": app.gmail.sign_out,
                "/api/bye": lambda: setattr(app, "leaving", time.time()),
                "/api/quit": lambda: self.local() and setattr(app, "quitting", True),
            }.get(self.path)
            if not does:
                return self.send(404, {"error": "not here"})
            self.send(200, {"ok": does() is not False})

    return Handler


def wake_ollama():
    """Starts Ollama if it isn't running."""
    try:
        urllib.request.urlopen(ollama.URL + "/api/version", timeout=2).close()
    except OSError:
        if exe := shutil.which("ollama"):
            subprocess.Popen([exe, "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def window(url):
    for exe in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
        if Path(exe).exists():
            return subprocess.Popen([exe, f"--app={url}", "--window-size=1280,860"])
    webbrowser.open(url)


def already(url):
    try:
        with urllib.request.urlopen(url, timeout=1) as r:
            return b"<title>DeClaude</title>" in r.read()
    except OSError:
        return False


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows, reuse would let two copies share the port
    daemon_threads = True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workspace", default=None)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-window", action="store_true")
    args = p.parse_args()
    url = f"http://127.0.0.1:{args.port}/"
    if already(url):
        return args.no_window or window(url)
    remote = phone()
    app = App(args.workspace or (MINE if Gmail().status() in ("on", "expired") else SAMPLE))
    server = Server(("127.0.0.1", args.port), handler(app, args.port, secrets.token_urlsafe(24), remote))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    wake_ollama()
    if not args.no_window:
        window(url)
    last = dt.datetime.now()
    while True:
        time.sleep(5)
        if app.quitting:
            return
        now = dt.datetime.now()
        try:
            app.remind(last, now)
        except Exception:
            log(traceback.format_exc())
        last = now
        # close with the window. A reload, or another window that is still open, looks again well before this.
        # With a phone set up it stays on, so the phone still works with the window closed.
        if not args.no_window and not remote and app.leaving and time.time() - app.leaving > 90 and not app.busy:
            return


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log(traceback.format_exc())
        raise
