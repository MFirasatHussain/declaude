# Overnight results, 31 December 2026

Qwen 3.5 4B on your laptop, nothing sent to a cloud model.

**The final score isn't finished.** The unseen tasks were paused at about 04:20: DaVinci Resolve and a `live_check.py` job from `resolve-mcp` were running, and with the model loaded the PC had about 1 GB of memory left to give out. The run continues by itself when 9 GB is free. Results go to `results/07-final-hold` and `results/07-final-hard-hold`.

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
