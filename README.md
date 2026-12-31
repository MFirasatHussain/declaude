# DeClaude

How much everyday assistant work can a 4-billion-parameter model do on a laptop, if the code around it is good enough?

The model is Qwen 3.5 4B in Ollama. It only produces text. The harness decides what it sees, checks each tool call, runs it, and catches mistakes. Python standard library only, nothing to install.

## Use it

The app: open **DeClaude** from the desktop, or run `python -m lab.gui`. It starts with made-up sample data in `sample/`.
Use `python -m lab.gui --workspace workspace` for your own folder. It only listens on this computer. Reminders go off while it is open.
After each request it compares your data before and after and lists what really changed, whatever the model says.

The same thing in the terminal:

```
python -m lab.app                      chat
python -m lab.app "what's on friday"   one request
python -m lab.app --write "tell Kim the export is fixed"
python -m lab.app --jobs               run scheduled tasks while this stays open
```

It works in the `workspace` folder. It can't reach files outside it, and it never sends email: it only saves drafts.
From a phone: install Tailscale on both devices, put `{"host": "NAME.ts.net", "login": "YOUR TAILSCALE LOGIN"}` in `private/phone.json`, restart the app and run `tailscale serve --bg 8765`. Then open `https://NAME.ts.net` on the phone. Only that login gets in. Don't use `tailscale funnel`, which is public; the app refuses those visitors anyway. With this file in place the app stays on after its window closes, until you press Turn off. `tailscale serve reset` ends phone access.
There is also a native Android app in `android/` (Kotlin, Compose). It talks to the same laptop over the same Tailscale link, and copies reminders into the phone's own alarms, so they go off with the laptop asleep. Build it with JDK 17: `cd android`, then `gradlew :app:assembleRelease`. Put `declaude.host=NAME.ts.net` in `android/local.properties` to have the address filled in. Once built, the phone can install it from `https://NAME.ts.net/app.apk`. Headings use Bricolage Grotesque (SIL Open Font License, `android/FONT-LICENSE.txt`).
Calendar and gym read JSON files in `workspace/.lab`. They aren't connected to live accounts.
Gmail can be connected, read-only: put a desktop app file from your own Google Cloud project at `private/google.json`, then press Connect Gmail in the Email tab. Google enforces the read-only part. Once a request has read real email, the web is off for the rest of it, so an email can't get private details sent out in a web address.
Chats that quote your email are saved in `workspace/.lab`, on this computer only. Clear chat removes them.
Load your own calendar or gym history from an export: `python -m lab.connect calendar.ics` or `python -m lab.connect workouts.csv`.
Before it reads anything, the harness decides from your words alone which kinds of change are allowed. If the model wants another one, it asks you first.
Web search covers Wikipedia. Set `BRAVE_API_KEY` for the whole web.
Scripts the model writes are fenced (few imports, workspace files only, 10 seconds). That stops accidents, not a determined attacker.

## Measure it

```
python -m unittest                                              code tests, no model
python -m lab.evals --configs native,smart --out results/try    scorecard
python -m lab.why results/try                                   what went wrong, step by step
```

These are our own tasks, not a standard benchmark. Each check looks at what really changed: the right event on the right day, and nothing else touched. All data is made up.

| Tasks | Used for |
|---|---|
| dev (24), hard (8), long (5) | tuning |
| hold (17), hard-hold (8) | final score only |

Scores are in `results`. Each technique is a switch in `lab/harness.py`, so it can be measured alone.

## Files

- `lab/harness.py`: the loop and its switches
- `lab/tools.py`: the tools
- `lab/gui.py`, `lab/gui.html`: the app window; `lab/sample.py`: its sample data
- `lab/gmail.py`: the Gmail connector
- `android/`: the phone app
- `lab/voice.py`: writes in your voice; rules in `private/voice.json`, or `voice.example.json`
- `lab/tasks.py`, `lab/evals.py`: tasks, checks and scoring
- `lab/pi_eval.py`: the same tasks through the Pi harness
