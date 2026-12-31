"""The assistant itself, in the terminal.

python -m lab.app                  chat
python -m lab.app "do this"        one request
python -m lab.app --write "..."    a message in your voice
python -m lab.app --jobs           run scheduled tasks as they come due (keep it open)
"""
import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

from . import voice
from .gmail import Gmail
from .harness import CONFIGS, run
from .ollama import Model
from .tools import DAYS, Toolbox

ROOT = Path(__file__).resolve().parent.parent


def due(job, last, now):
    """True if the job's time has passed since it last ran."""
    hour, minute = map(int, job["time"].split(":"))
    if job["repeat"] == "once":
        at = dt.datetime.combine(dt.date.fromisoformat(job["on"]), dt.time(hour, minute))
    else:
        at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if job["repeat"] == "weekdays" and at.weekday() > 4 or job["repeat"] == "weekly" and DAYS[at.weekday()] != job["on"]:
            return False
    return last < at <= now


def request(model, box, text, config, history=(), show=True):
    box.now = dt.datetime.now()
    answer, info = run(model, box, text, config, history)
    if show:
        for c in box.log:
            print(f"  {'·' if c['ok'] else '!'} {c['tool']} {json.dumps(c['args'], ensure_ascii=False)[:110]}")
    return answer or f"(stopped: {info['stopped']})"


def confirm(name, args):
    """Shown when the model wants a change that the request doesn't clearly ask for."""
    print(f"  ? It wants to use {name} {json.dumps(args, ensure_ascii=False)[:300]}")
    return input("    You didn't clearly ask for that. Allow it? y/n ").strip().lower() == "y"


def jobs(model, box, config):
    print("Waiting for scheduled tasks. Results go to inbox.md in the workspace. Ctrl+C stops.")
    last = dt.datetime.now()
    while True:
        now = dt.datetime.now()
        for job in [j for j in box.load("jobs") if due(j, last, now)]:
            answer = request(model, box, job["prompt"], config)
            with open(box.root / "inbox.md", "a", encoding="utf-8") as f:
                f.write(f"## {job['name']}, {now:%Y-%m-%d %H:%M}\n{answer}\n\n")
            print(f"{now:%H:%M} {job['name']}: {answer}")
            if job["repeat"] == "once":
                box.run("remove_job", {"name": job["name"]})
        last = now
        time.sleep(20)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("request", nargs="*")
    p.add_argument("--model", default="qwen3.5:4b")
    p.add_argument("--config", default="v4+think+docs", choices=list(CONFIGS))
    p.add_argument("--workspace", default=str(ROOT / "workspace"))
    p.add_argument("--write", action="store_true")
    p.add_argument("--jobs", action="store_true")
    args = p.parse_args()
    model, config = Model(args.model), CONFIGS[args.config]
    box, text = Toolbox(args.workspace), " ".join(args.request)
    if (mail := Gmail()).status() == "on" and box.root == ROOT / "workspace":
        box.gmail = mail
    if not args.jobs and sys.stdin.isatty():
        box.confirm = confirm
    if args.jobs:
        return jobs(model, box, config)
    if args.write:
        message, problems = voice.write(model, text)
        for s in voice.made_up(model, text, message, voice.load()):
            problems.append(f'check this, you may not have said it: "{s}"')
        return print(message + ("\n\nBefore you send it: " + "; ".join(problems) if problems else ""))
    if text:
        return print(request(model, box, text, config))
    history = []
    print("Type a request. Empty line quits.")
    while text := input("\n> ").strip():
        answer = request(model, box, text, config, history)
        print(answer)
        history = (history + [{"role": "user", "content": text}, {"role": "assistant", "content": answer}])[-12:]


if __name__ == "__main__":
    main()
