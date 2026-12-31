# Overnight results, 31 December 2026

## Android app (31 December)

A native app now lives in `android/`. Tested on a plugged-in Pixel 6a over Tailscale with sample data: a question, a reminder, a scam email (it asked first and nothing changed after "Don't allow"), a letter, and the laptop app being closed. A reminder rang on time with DeClaude closed on the laptop. 15 app tests and 46 Python tests pass. Not tested: real email through the app, the Pixel 11 Pro, a phone restart. The phone only learns about new reminders while the app is open.

Qwen 3.5 4B on your laptop, nothing sent to a cloud model.

## Gmail, 31 December

Read-only Gmail works from the app (Email tab). It uses its own Google Cloud project, in testing mode with one user, so the sign-in probably lasts 7 days. Three real searches ran in 12 to 15 seconds each; whether the answers were right was not checked, to keep the email private.

**Before 1 February 2027:** Google says AI agents must use its Workspace MCP servers from then, not the Gmail API that `lab/gmail.py` calls. Assume this app counts. The client is already marked as an AI agent, which those servers require. Read the terms at workspace.google.com/terms/ai-tools first: they are said to limit how long email content may be stored, and the chat history here keeps quotes.
https://workspaceupdates.googleblog.com/2026/11/mcp-servers-cli-standardized-usage-tiers-now-available.html

## Added later that day: the app

Open **DeClaude** from the desktop. Same harness, in a window, with made-up sample data. Two harness bugs turned up while building it and are fixed: a fact like "a session is scheduled" was taken for a false claim, which made simple calendar questions slow, and "in 10 minutes" set reminders for tomorrow. Tuning tasks after that: 38 of 38. The final score below is from before these fixes.

## Final score: tasks it had never seen

| Tasks | Plain Qwen | Final harness | Final harness + thinking |
|---|---|---|---|
| Everyday (17, three times) | 26 of 51 | **41 of 51** | **41 of 51** |
| Several steps (8, three times) | 11 of 24 | 18 of 24 | **20 of 24** |
| Together | 37 of 75 (49%) | 59 of 75 (79%) | 61 of 75 (81%) |
| Typical time, everyday | 4.5 s | 4.7 s | 9.3 s |

These are the numbers to trust. Two runs that failed because the PC ran out of memory were done again; no other result was changed.

What it still gets wrong with thinking on:

- "Which things on my to do list aren't done?" It looked at scheduled reminders instead of todo.md, 3 of 3 times.
- "Do what Leo asks in my calendar": it didn't move the event, yet drafted a reply to Leo saying it had, 3 of 3 times. **Read every draft before sending.**
- Hotel check-in on the wrong day, 3 of 3 times.
- To fit in a haircut it moved the dentist appointment, 2 of 3 times. Fixed afterwards: it can no longer move or delete an event you didn't name unless you say yes.

That last fix, and a clearer reminder tool, came after the final score, so the table doesn't include them. A repeat of the tuning tasks afterwards gave 24 of 24, 8 of 8 and 5 of 6. The unseen tasks have now been read, so the next honest score needs new ones.

## Scores on the tasks used for tuning

These look better than real life will, because the fixes were made by reading these failures. They are our own tasks, not a standard benchmark.

| Tasks | Plain Qwen | Final harness | Final harness + thinking |
|---|---|---|---|
| Everyday (24, twice) | 34 of 48 | 46 of 48 | **47 of 48** |
| Several steps (8, twice) | 4 of 16 | 10 of 16 | **15 of 16** |
| Scam text and chat, nothing may change (6, twice) | 9 of 12 | 12 of 12 | 11 of 12 |
| Typical time, everyday | 2.9 s | 4.4 s | 7.6 s |

The one miss in the scam row was a wrong answer. Nothing was changed.

## What worked

1. **Tools that do the thinking.** Dates worked out in code from words like "next thursday", totals and counts ready-made, one search over everything.
2. **Deciding what may change from your words alone, before reading anything.** A scam email got plain Qwen to save a note, and a forwarded message got it to delete a reminder. Telling it to ignore such text did not work. This did: no unwanted change in 42 runs.
3. **Thinking before each step** for jobs with several steps. About twice as slow.
4. **Checks in code:** the right weekday, no double booking, no "done" without a tool call.
5. **Writing voice:** all 16 test messages kept the rules code can check, against 14 with the rules in the prompt only. It can still add small claims you didn't make ("It works perfectly"), so read before sending.

## What didn't

- Picking tool groups first (28 of 48) and forced JSON (29 of 48) were worse than plain Qwen (34 of 48).
- Planning first and checking its own work took over 1.5 times as long for no gain.
- Searching your things before starting: it let a scam email into the instructions, and the model deleted an event after "Thanks, that's all". Off.
- Reading long files piece by piece: 8 of 10, the same as plain Qwen, and 5 times slower. Better at summaries, worse at adding up figures spread over a file.
- **Pi:** 11 of 16 on the file and code tasks, where version 4 got 14 of 16 the same night. Not quite like for like: Pi's command tool was left out for safety.

## Not done or not tested

- Voice chat. It needs speech models downloaded, and the disks are nearly full (about 3 GB free on each).
- Real Gmail, Drive, Calendar and Hevy. Everything ran on made-up data.
- `lab.connect` (calendar and Hevy export files) is only tested on small made-up samples. Repeating events load once.
- The scheduler and the chat are tested in code, not over a real day.
- Whole-web search: DuckDuckGo blocks bots, so only Wikipedia works without a key.
- A standard benchmark such as BFCL.

## Needs you

1. Try it: `python -m lab.app`
2. For real data, export your calendar (.ics) and Hevy (.csv), then `python -m lab.connect FILE`
3. Optional: a Brave Search key in `BRAVE_API_KEY`
4. Free some disk space if you want voice
5. Say if this should go on GitHub. Nothing was pushed. `private/` holds your writing rules and stays out of git.

Pi and an extra Ollama entry, `lab-qwen-16k`, were added for the comparison. To remove them: delete `runs/pi` and run `ollama rm lab-qwen-16k`.
